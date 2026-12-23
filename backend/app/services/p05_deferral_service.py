from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.manager import ObligationDeferral
from app.db.models.obligations import Obligation


class P05DeferralService:
    """Governed, auditable manager deferrals.

    A deferral records a manager decision. It deliberately does not alter
    the obligation's original deadline or its calendar/policy evidence.
    """

    @staticmethod
    def defer(
        db: Session,
        manager: AppUser,
        obligation_id: UUID,
        deferred_until,
        reason: str,
        expected_row_version: int,
        idempotency_key: str,
    ) -> ObligationDeferral:
        if manager.role != "manager" or manager.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="Only team managers can request obligation deferrals.",
            )

        reason = reason.strip() if reason else ""
        idempotency_key = idempotency_key.strip() if idempotency_key else ""

        if not reason or len(reason) > 500:
            raise HTTPException(422, "A nonblank deferral reason is required.")
        if not idempotency_key or len(idempotency_key) > 150:
            raise HTTPException(422, "A valid idempotency key is required.")

        try:
            obligation = db.scalar(
                select(Obligation)
                .where(
                    Obligation.id == obligation_id,
                    Obligation.organization_id == manager.organization_id,
                )
                .with_for_update()
            )

            if obligation is None or obligation.team_id != manager.team_id:
                db.add(
                    AuditEvent(
                        organization_id=manager.organization_id,
                        team_id=manager.team_id,
                        actor_id=manager.id,
                        action="obligation.deferral.denied",
                        entity_type="obligation",
                        entity_id=str(obligation_id),
                        before_snapshot=None,
                        after_snapshot=None,
                        evidence={
                            "operation": "p05_manager_deferral",
                            "reason": "OUT_OF_SCOPE_OR_NOT_FOUND",
                        },
                        correlation_id=str(obligation_id),
                        idempotency_key=None,
                    )
                )
                db.commit()
                raise HTTPException(404, "Obligation not found.")

            existing = db.scalar(
                select(ObligationDeferral).where(
                    ObligationDeferral.organization_id == manager.organization_id,
                    ObligationDeferral.idempotency_key == idempotency_key,
                )
            )
            if existing is not None:
                same_request = (
                    existing.obligation_id == obligation.id
                    and existing.actor_id == manager.id
                    and existing.deferred_until == deferred_until
                    and existing.reason == reason
                    and existing.row_version == expected_row_version
                )
                if same_request:
                    # This is a read-only replay. Keep the loaded ORM
                    # attributes available for response serialization.
                    return existing

                raise HTTPException(
                    409,
                    "The deferral idempotency key was already used for a different request.",
                )

            if obligation.row_version != expected_row_version:
                raise HTTPException(
                    409,
                    detail={
                        "code": "STALE_UPDATE",
                        "message": "The obligation changed; refresh before deferring.",
                        "current_row_version": obligation.row_version,
                    },
                )

            if deferred_until <= obligation.due_at:
                raise HTTPException(
                    422,
                    "The requested deferral date must be later than the original deadline.",
                )

            original_due_at = obligation.due_at
            original_calendar_id = obligation.calendar_id
            original_calendar_version = obligation.calendar_version
            original_policy_id = obligation.policy_id
            original_policy_version = obligation.policy_version

            decision = ObligationDeferral(
                organization_id=obligation.organization_id,
                team_id=obligation.team_id,
                obligation_id=obligation.id,
                actor_id=manager.id,
                previous_due_at=original_due_at,
                deferred_until=deferred_until,
                reason=reason,
                row_version=obligation.row_version,
                idempotency_key=idempotency_key,
            )
            db.add(decision)
            db.flush()

            # Advance the obligation revision to reject competing stale
            # deferral requests, without changing its original deadline.
            obligation.row_version += 1

            db.add(
                AuditEvent(
                    organization_id=obligation.organization_id,
                    team_id=obligation.team_id,
                    actor_id=manager.id,
                    action="obligation.deferral.created",
                    entity_type="obligation_deferral",
                    entity_id=str(decision.id),
                    before_snapshot={
                        "due_at": original_due_at.isoformat(),
                        "row_version": obligation.row_version,
                    },
                    after_snapshot={
                        "deferral_id": str(decision.id),
                        "deferred_until": deferred_until.isoformat(),
                        "reason": reason,
                        "row_version": obligation.row_version,
                    },
                    evidence={
                        "operation": "p05_manager_deferral",
                        "idempotency_key": idempotency_key,
                        "original_due_at": original_due_at.isoformat(),
                        "calendar_id": original_calendar_id,
                        "calendar_version": original_calendar_version,
                        "policy_id": original_policy_id,
                        "policy_version": original_policy_version,
                        "deadline_mutated": False,
                    },
                    correlation_id=str(obligation.id),
                    idempotency_key=(
                        f"p05-deferral:{manager.organization_id}:{idempotency_key}"
                    )[:150],
                )
            )

            db.commit()
            db.refresh(decision)
            return decision

        except HTTPException:
            if db.in_transaction():
                db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            existing = db.scalar(
                select(ObligationDeferral).where(
                    ObligationDeferral.organization_id == manager.organization_id,
                    ObligationDeferral.idempotency_key == idempotency_key,
                )
            )
            if existing is not None:
                same_request = (
                    existing.obligation_id == obligation_id
                    and existing.actor_id == manager.id
                    and existing.deferred_until == deferred_until
                    and existing.reason == reason
                    and existing.row_version == expected_row_version
                )
                if same_request:
                    return existing
                raise HTTPException(
                    409,
                    "The deferral idempotency key conflicts with another request.",
                ) from exc
            raise
        except Exception:
            db.rollback()
            raise

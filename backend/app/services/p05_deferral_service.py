from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation


class P05DeferralService:
    """Fail-closed deferral boundary pending approved customer policy."""

    @staticmethod
    def defer(
        db: Session,
        manager: AppUser,
        obligation_id: UUID,
        deferred_until,
        reason: str,
        expected_row_version: int,
        idempotency_key: str,
    ):
        if manager.role != "manager" or manager.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="Only team managers can request obligation deferrals.",
            )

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

            db.add(
                AuditEvent(
                    organization_id=manager.organization_id,
                    team_id=manager.team_id,
                    actor_id=manager.id,
                    action="obligation.deferral.blocked",
                    entity_type="obligation",
                    entity_id=str(obligation.id),
                    before_snapshot={
                        "due_at": obligation.due_at.isoformat(),
                        "row_version": obligation.row_version,
                    },
                    after_snapshot=None,
                    evidence={
                        "operation": "p05_manager_deferral",
                        "reason": "DEFERRAL_POLICY_NOT_APPROVED",
                        "requested_row_version": expected_row_version,
                        "requested_deferred_until": deferred_until.isoformat(),
                        "idempotency_key": idempotency_key,
                    },
                    correlation_id=str(obligation.id),
                    idempotency_key=None,
                )
            )
            db.commit()

        except HTTPException:
            if db.in_transaction():
                db.rollback()
            raise
        except Exception:
            db.rollback()
            raise

        raise HTTPException(
            status_code=409,
            detail=(
                "Deferral is disabled until permitted durations, limits, "
                "and approval rules are approved."
            ),
        )

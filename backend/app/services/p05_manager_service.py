import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.actions import ActionEvent
from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.models.p05_api import P05ReassignmentRequest, P05ReassignmentResponse


class P05ManagerService:
    ACTIVE_STATUSES = {"pending", "assigned", "in_progress"}

    @staticmethod
    def _fingerprint(request: P05ReassignmentRequest) -> str:
        payload = request.model_dump(mode="json")
        payload.pop("idempotency_key", None)
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _find_existing(db: Session, user: AppUser, key: str):
        return db.scalar(
            select(ActionEvent).where(
                ActionEvent.organization_id == user.organization_id,
                ActionEvent.actor_id == user.id,
                ActionEvent.idempotency_key == key,
            )
        )

    @staticmethod
    def _existing_response(
        event: ActionEvent,
        obligation_id: UUID,
        fingerprint: str,
    ) -> P05ReassignmentResponse:
        evidence = event.evidence or {}

        if (
            event.obligation_id != obligation_id
            or evidence.get("request_fingerprint") != fingerprint
        ):
            raise HTTPException(
                status_code=409,
                detail="Idempotency key was already used for a different action.",
            )

        return P05ReassignmentResponse(
            obligation_id=str(event.obligation_id),
            previous_assigned_user_id=evidence.get(
                "previous_assigned_user_id"
            ),
            assigned_user_id=evidence["assigned_user_id"],
            assigned_username=evidence["assigned_username"],
            due_at=datetime.fromisoformat(evidence["due_at"]),
            row_version=int(evidence["row_version_after"]),
        )

    @classmethod
    def reassign(
        cls,
        db: Session,
        user: AppUser,
        obligation_id: UUID,
        request: P05ReassignmentRequest,
    ) -> P05ReassignmentResponse:
        if user.role != "manager" or user.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="Only team managers can reassign obligations.",
            )

        fingerprint = cls._fingerprint(request)

        try:
            obligation = db.scalar(
                select(Obligation)
                .where(
                    Obligation.id == obligation_id,
                    Obligation.organization_id == user.organization_id,
                )
                .with_for_update()
            )

            # Record denied attempts in the authenticated manager's own
            # authorized scope. Do not disclose target-scope information.
            if obligation is None or obligation.team_id != user.team_id:
                db.add(
                    AuditEvent(
                        organization_id=user.organization_id,
                        team_id=user.team_id,
                        actor_id=user.id,
                        action="obligation.reassignment.denied",
                        entity_type="obligation",
                        entity_id=str(obligation_id),
                        before_snapshot=None,
                        after_snapshot=None,
                        evidence={
                            "operation": "p05_manager_reassignment",
                            "reason": "OUT_OF_SCOPE_OR_NOT_FOUND",
                            "requested_obligation_id": str(obligation_id),
                        },
                        correlation_id=str(obligation_id),
                        idempotency_key=None,
                    )
                )
                db.commit()
                raise HTTPException(
                    status_code=404,
                    detail="Obligation not found.",
                )

            # Check retries after obtaining the row lock.
            existing = cls._find_existing(
                db, user, request.idempotency_key
            )
            if existing is not None:
                db.rollback()
                return cls._existing_response(
                    existing, obligation_id, fingerprint
                )

            if obligation.status not in cls.ACTIVE_STATUSES:
                raise HTTPException(
                    status_code=409,
                    detail="Only active obligations can be reassigned.",
                )

            if obligation.row_version != request.expected_row_version:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "STALE_UPDATE",
                        "message": "The obligation changed. Refresh before retrying.",
                        "expected_row_version": request.expected_row_version,
                        "current_row_version": obligation.row_version,
                    },
                )

            recipient = db.scalar(
                select(AppUser).where(
                    AppUser.id == request.assigned_user_id,
                    AppUser.organization_id == user.organization_id,
                    AppUser.team_id == user.team_id,
                    AppUser.role == "rep",
                    AppUser.is_active.is_(True),
                )
            )

            if recipient is None:
                raise HTTPException(
                    status_code=422,
                    detail="The selected representative is not active in your team.",
                )

            if obligation.assigned_user_id == recipient.id:
                raise HTTPException(
                    status_code=409,
                    detail="The obligation is already assigned to this representative.",
                )

            now = datetime.now(timezone.utc)
            previous_user_id = obligation.assigned_user_id
            previous_due_at = obligation.due_at
            previous_version = obligation.row_version

            # Ownership changes only. Preserve due time and all policy snapshots.
            obligation.assigned_user_id = recipient.id
            obligation.status = "assigned"
            obligation.row_version += 1
            obligation.updated_at = now

            evidence = {
                "operation": "p05_manager_reassignment",
                "request_fingerprint": fingerprint,
                "previous_assigned_user_id": (
                    str(previous_user_id) if previous_user_id else None
                ),
                "assigned_user_id": str(recipient.id),
                "assigned_username": recipient.username,
                "due_at": previous_due_at.isoformat(),
                "row_version_before": previous_version,
                "row_version_after": obligation.row_version,
            }

            db.add(
                ActionEvent(
                    organization_id=obligation.organization_id,
                    team_id=obligation.team_id,
                    actor_id=user.id,
                    obligation_id=obligation.id,
                    action_type="reassignment",
                    outcome="reassigned",
                    channel="manager_workspace",
                    evidence=evidence,
                    idempotency_key=request.idempotency_key,
                    occurred_at=now,
                )
            )

            db.add(
                AuditEvent(
                    organization_id=obligation.organization_id,
                    team_id=obligation.team_id,
                    actor_id=user.id,
                    action="obligation.reassigned",
                    entity_type="obligation",
                    entity_id=str(obligation.id),
                    before_snapshot={
                        "assigned_user_id": (
                            str(previous_user_id) if previous_user_id else None
                        ),
                        "due_at": previous_due_at.isoformat(),
                        "row_version": previous_version,
                    },
                    after_snapshot={
                        "assigned_user_id": str(recipient.id),
                        "assigned_username": recipient.username,
                        "due_at": obligation.due_at.isoformat(),
                        "row_version": obligation.row_version,
                        "calendar_id": obligation.calendar_id,
                        "calendar_version": obligation.calendar_version,
                        "policy_id": obligation.policy_id,
                        "policy_version": obligation.policy_version,
                    },
                    evidence=evidence,
                    correlation_id=str(obligation.id),
                    idempotency_key=None,
                    occurred_at=now,
                )
            )

            db.commit()

            return P05ReassignmentResponse(
                obligation_id=str(obligation.id),
                previous_assigned_user_id=(
                    str(previous_user_id) if previous_user_id else None
                ),
                assigned_user_id=str(recipient.id),
                assigned_username=recipient.username,
                due_at=obligation.due_at,
                row_version=obligation.row_version,
            )

        except HTTPException:
            if db.in_transaction():
                db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            existing = cls._find_existing(
                db, user, request.idempotency_key
            )
            if existing is not None:
                return cls._existing_response(
                    existing, obligation_id, fingerprint
                )
            raise HTTPException(
                status_code=409,
                detail="Reassignment conflicts with an existing record. Refresh and retry.",
            ) from exc
        except Exception:
            db.rollback()
            raise

    @classmethod
    def get_manager_queue(
        cls,
        db: Session,
        user: AppUser,
        queue: str,
    ):
        if user.role != "manager" or user.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="Only team managers can access manager queues.",
            )

        if queue not in {"unassigned", "overdue"}:
            raise HTTPException(status_code=422, detail="Unknown queue.")

        now = datetime.now(timezone.utc)

        statement = (
            select(Obligation, ScopedLead, AppUser)
            .join(
                ScopedLead,
                (ScopedLead.id == Obligation.lead_id)
                & (ScopedLead.organization_id == Obligation.organization_id)
                & (ScopedLead.team_id == Obligation.team_id),
            )
            .outerjoin(AppUser, AppUser.id == Obligation.assigned_user_id)
            .where(
                Obligation.organization_id == user.organization_id,
                Obligation.team_id == user.team_id,
                Obligation.status.in_(cls.ACTIVE_STATUSES),
                ScopedLead.identity_status == "accepted",
            )
        )

        if queue == "unassigned":
            statement = statement.where(
                Obligation.assigned_user_id.is_(None)
            )
        else:
            statement = statement.where(Obligation.due_at < now)

        statement = statement.order_by(
            Obligation.due_at.asc(),
            Obligation.created_at.asc(),
        )

        rows = db.execute(statement).all()

        from app.models.p05_api import P05ManagerQueueItemResponse

        return [
            P05ManagerQueueItemResponse(
                obligation_id=str(obligation.id),
                lead_id=str(lead.id),
                external_lead_id=lead.lead_id,
                kind=obligation.kind,
                status=obligation.status,
                assigned_user_id=(
                    str(obligation.assigned_user_id)
                    if obligation.assigned_user_id else None
                ),
                assigned_username=owner.username if owner else None,
                due_at=obligation.due_at,
                due_state="overdue" if obligation.due_at < now else "upcoming",
                row_version=obligation.row_version,
            )
            for obligation, lead, owner in rows
        ]

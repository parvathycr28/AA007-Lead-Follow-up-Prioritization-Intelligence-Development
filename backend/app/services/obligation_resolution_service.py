from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation
from app.models.p03_api import P03ObligationResolutionResponse
from app.services.obligation_deadline_service import get_deadline_state


class ObligationResolutionService:
    """Resolve an existing obligation without changing its deadline."""

    ACTIVE_STATUSES = {"pending", "assigned", "in_progress"}

    @staticmethod
    def resolve(
        db: Session,
        user: AppUser,
        obligation_id: UUID,
        resolved_at: datetime,
    ) -> P03ObligationResolutionResponse:
        """Record a resolution and its deadline outcome transactionally."""

        if user.role not in ("rep", "manager", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unsupported user role.",
            )

        if resolved_at.tzinfo is None or resolved_at.utcoffset() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="resolved_at must include a timezone.",
            )

        query = (
            select(Obligation)
            .where(
                Obligation.id == obligation_id,
                Obligation.organization_id == user.organization_id,
            )
            .with_for_update()
        )

        if user.role != "admin":
            if user.team_id is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resource not found.",
                )

            query = query.where(
                Obligation.team_id == user.team_id
            )

        obligation = db.scalar(query)

        if obligation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found.",
            )

        if obligation.status not in ObligationResolutionService.ACTIVE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Obligation is not in a resolvable state.",
            )

        try:
            now = datetime.now(timezone.utc)

            before_snapshot = {
                "status": obligation.status,
                "due_at": obligation.due_at.isoformat(),
                "resolved_at": None,
                "row_version": obligation.row_version,
            }

            # Set the timestamp before calculating the deadline state.
            # The deadline service uses resolved_at to distinguish
            # completed obligations from unresolved obligations.
            obligation.resolved_at = resolved_at

            deadline_state = get_deadline_state(
                obligation=obligation,
                as_of=resolved_at,
            )

            obligation.status = "resolved"
            obligation.row_version += 1
            obligation.updated_at = now

            after_snapshot = {
                "status": obligation.status,
                "due_at": obligation.due_at.isoformat(),
                "resolved_at": obligation.resolved_at.isoformat(),
                "deadline_state": deadline_state,
                "calendar_id": obligation.calendar_id,
                "calendar_version": obligation.calendar_version,
                "policy_id": obligation.policy_id,
                "policy_version": obligation.policy_version,
                "row_version": obligation.row_version,
            }

            audit = AuditEvent(
                organization_id=obligation.organization_id,
                team_id=obligation.team_id,
                actor_id=user.id,
                action="obligation.resolved",
                entity_type="obligation",
                entity_id=str(obligation.id),
                before_snapshot=before_snapshot,
                after_snapshot=after_snapshot,
                evidence={
                    "operation": "obligation_resolution",
                    "deadline_state": deadline_state,
                    "resolved_at": resolved_at.isoformat(),
                },
                correlation_id=str(obligation.id),
                idempotency_key=None,
                occurred_at=now,
            )

            db.add(audit)
            db.commit()
            db.refresh(obligation)

        except Exception:
            db.rollback()
            raise

        return P03ObligationResolutionResponse(
            obligation_id=obligation.id,
            organization_id=obligation.organization_id,
            team_id=obligation.team_id,
            lead_id=obligation.lead_id,
            kind=obligation.kind,
            logical_sequence=obligation.logical_sequence,
            status=obligation.status,
            due_at=obligation.due_at,
            resolved_at=obligation.resolved_at,
            deadline_state=deadline_state,
            calendar_id=obligation.calendar_id,
            calendar_version=obligation.calendar_version,
            policy_id=obligation.policy_id,
            policy_version=obligation.policy_version,
            row_version=obligation.row_version,
        )

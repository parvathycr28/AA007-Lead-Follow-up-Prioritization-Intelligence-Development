import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.actions import ActionEvent
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.models.p04_api import (
    P04ActionCreateRequest,
    P04ActionResponse,
)
from app.services.response_deadline_service import (
    build_callback_obligation,
)
from app.services.obligation_deadline_service import get_deadline_state
from app.db.models.audits import AuditEvent


class P04ActionService:
    ACTIVE_STATUSES = {"pending", "assigned", "in_progress"}

    @staticmethod
    def _fingerprint(request: P04ActionCreateRequest) -> str:
        payload = request.model_dump(mode="json")
        payload.pop("idempotency_key", None)

        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _find_existing(db: Session, user, idempotency_key: str):
        return db.scalar(
            select(ActionEvent).where(
                ActionEvent.organization_id == user.organization_id,
                ActionEvent.actor_id == user.id,
                ActionEvent.idempotency_key == idempotency_key,
            )
        )

    @classmethod
    def _existing_response(
        cls,
        event: ActionEvent,
        obligation_id: UUID,
        fingerprint: str,
    ) -> P04ActionResponse:
        if (
            event.obligation_id != obligation_id
            or event.evidence.get("request_fingerprint") != fingerprint
        ):
            raise HTTPException(
                status_code=409,
                detail="Idempotency key was already used for a different action.",
            )

        return P04ActionResponse(
            action_event_id=str(event.id),
            obligation_id=str(event.obligation_id),
            callback_obligation_id=event.evidence.get(
                "callback_obligation_id"
            ),
            action_type=event.action_type,
            outcome=event.outcome,
            channel=event.channel,
            occurred_at=event.occurred_at,
            recorded_at=event.recorded_at,
            row_version=int(event.evidence["row_version_after"]),
        )

    @classmethod
    def record(
        cls,
        db: Session,
        user,
        obligation_id: UUID,
        request: P04ActionCreateRequest,
    ) -> P04ActionResponse:
        if user.role != "rep":
            raise HTTPException(
                status_code=403,
                detail="Only representatives can record rep actions.",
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

            if (
                obligation is None
                or obligation.team_id != user.team_id
                or obligation.assigned_user_id != user.id
            ):
                raise HTTPException(
                    status_code=404,
                    detail="Obligation not found.",
                )

            # Recheck after acquiring the obligation lock. This allows
            # a concurrent retry to return the committed original event.
            existing = cls._find_existing(
                db,
                user,
                request.idempotency_key,
            )
            if existing is not None:
                db.rollback()
                return cls._existing_response(
                    existing,
                    obligation_id,
                    fingerprint,
                )

            if obligation.status not in cls.ACTIVE_STATUSES:
                raise HTTPException(
                    status_code=409,
                    detail="Obligation is not available for further actions.",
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

            now = datetime.now(timezone.utc)
            before_status = obligation.status
            before_version = obligation.row_version

            callback_obligation = None

            if request.action_type == "attempt":
                obligation.status = "in_progress"

            response_deadline_state = None

            if (
                request.action_type == "response"
                and request.qualifies_as_response is True
            ):
                obligation.resolved_at = request.occurred_at
                response_deadline_state = get_deadline_state(
                    obligation=obligation,
                    as_of=request.occurred_at,
                )
                obligation.status = "resolved"

            if (
                request.action_type == "callback"
                or (
                    request.action_type == "response"
                    and request.callback_at is not None
                )
            ):
                # Serialize callback sequence allocation for this lead.
                lead = db.scalar(
                    select(ScopedLead)
                    .where(
                        ScopedLead.id == obligation.lead_id,
                        ScopedLead.organization_id == obligation.organization_id,
                        ScopedLead.team_id == obligation.team_id,
                    )
                    .with_for_update()
                )

                if lead is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Lead not found.",
                    )

                latest_sequence = db.scalar(
                    select(func.max(Obligation.logical_sequence)).where(
                        Obligation.organization_id == obligation.organization_id,
                        Obligation.lead_id == obligation.lead_id,
                        Obligation.kind == "callback",
                    )
                )

                next_sequence = (latest_sequence or 0) + 1

                callback_obligation = build_callback_obligation(
                    organization_id=obligation.organization_id,
                    team_id=obligation.team_id,
                    lead_id=obligation.lead_id,
                    committed_callback_at=request.callback_at,
                    logical_sequence=next_sequence,
                )
                callback_obligation.assigned_user_id = user.id
                callback_obligation.created_at = now
                callback_obligation.updated_at = now

                db.add(callback_obligation)
                db.flush()

            obligation.row_version += 1
            obligation.updated_at = now

            evidence = dict(request.evidence)
            evidence.update(
                {
                    "request_fingerprint": fingerprint,
                    "row_version_before": before_version,
                    "row_version_after": obligation.row_version,
                    "status_before": before_status,
                    "status_after": obligation.status,
                    "recorded_outcome": request.outcome,
                }
            )

            if request.disposition is not None:
                evidence["disposition"] = request.disposition

            if request.action_type == "response":
                evidence["qualifies_as_response"] = (
                    request.qualifies_as_response
                )
                evidence["deadline_state"] = response_deadline_state

            if callback_obligation is not None:
                evidence["callback_obligation_id"] = str(
                    callback_obligation.id
                )
                evidence["callback_due_at"] = (
                    callback_obligation.due_at.isoformat()
                )
                evidence["callback_logical_sequence"] = (
                    callback_obligation.logical_sequence
                )

            event = ActionEvent(
                organization_id=obligation.organization_id,
                team_id=obligation.team_id,
                actor_id=user.id,
                obligation_id=obligation.id,
                action_type=request.action_type,
                outcome=request.outcome,
                channel=request.channel,
                evidence=evidence,
                idempotency_key=request.idempotency_key,
                occurred_at=request.occurred_at,
            )

            db.add(event)
            db.flush()

            if response_deadline_state is not None:
                db.add(
                    AuditEvent(
                        organization_id=obligation.organization_id,
                        team_id=obligation.team_id,
                        actor_id=user.id,
                        action="obligation.resolved",
                        entity_type="obligation",
                        entity_id=str(obligation.id),
                        before_snapshot={
                            "status": before_status,
                            "due_at": obligation.due_at.isoformat(),
                            "resolved_at": None,
                            "row_version": before_version,
                        },
                        after_snapshot={
                            "status": obligation.status,
                            "due_at": obligation.due_at.isoformat(),
                            "resolved_at": obligation.resolved_at.isoformat(),
                            "deadline_state": response_deadline_state,
                            "calendar_id": obligation.calendar_id,
                            "calendar_version": obligation.calendar_version,
                            "policy_id": obligation.policy_id,
                            "policy_version": obligation.policy_version,
                            "row_version": obligation.row_version,
                        },
                        evidence={
                            "operation": "p04_qualified_response",
                            "deadline_state": response_deadline_state,
                            "resolved_at": obligation.resolved_at.isoformat(),
                            "action_event_id": str(event.id),
                        },
                        correlation_id=str(obligation.id),
                        idempotency_key=None,
                        occurred_at=now,
                    )
                )

            db.flush()
            db.commit()
            db.refresh(event)

            return P04ActionResponse(
                action_event_id=str(event.id),
                obligation_id=str(obligation.id),
                callback_obligation_id=(
                    str(callback_obligation.id)
                    if callback_obligation is not None
                    else None
                ),
                action_type=event.action_type,
                outcome=event.outcome,
                channel=event.channel,
                occurred_at=event.occurred_at,
                recorded_at=event.recorded_at,
                row_version=obligation.row_version,
            )

        except IntegrityError as exc:
            db.rollback()

            existing = cls._find_existing(
                db,
                user,
                request.idempotency_key,
            )
            if existing is not None:
                return cls._existing_response(
                    existing,
                    obligation_id,
                    fingerprint,
                )

            raise HTTPException(
                status_code=409,
                detail="Action conflicts with an existing record. Refresh and retry.",
            ) from exc

        except Exception:
            db.rollback()
            raise

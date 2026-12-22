import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.models.p03_api import (
    P03CallbackCreateRequest,
    P03CallbackCreateResponse,
)
from app.services.response_deadline_service import (
    build_callback_obligation,
)


class CallbackObligationService:
    """Create durable callback obligations within authorized scope."""

    @staticmethod
    def _request_fingerprint(
        request: P03CallbackCreateRequest,
    ) -> str:
        payload = request.model_dump(
            mode="json",
            exclude={"idempotency_key"},
        )
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _audit_idempotency_key(key: str) -> str:
        digest = hashlib.sha256(
            key.encode("utf-8")
        ).hexdigest()
        return f"callback:{digest}"

    @staticmethod
    def _response(
        obligation: Obligation,
    ) -> P03CallbackCreateResponse:
        return P03CallbackCreateResponse(
            obligation_id=obligation.id,
            organization_id=obligation.organization_id,
            team_id=obligation.team_id,
            lead_id=obligation.lead_id,
            kind="callback",
            logical_sequence=obligation.logical_sequence,
            status=obligation.status,
            due_at=obligation.due_at,
            calendar_id=obligation.calendar_id,
            calendar_version=obligation.calendar_version,
            policy_id=obligation.policy_id,
            policy_version=obligation.policy_version,
            row_version=obligation.row_version,
            created_at=obligation.created_at,
            updated_at=obligation.updated_at,
        )

    @staticmethod
    def create(
        db: Session,
        user: AppUser,
        request: P03CallbackCreateRequest,
    ) -> P03CallbackCreateResponse:
        """Persist a callback obligation and its audit event."""

        if user.role not in ("rep", "manager", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unsupported user role.",
            )

        committed_at = request.committed_callback_at

        if (
            committed_at.tzinfo is None
            or committed_at.utcoffset() is None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="committed_callback_at must include a timezone.",
            )

        lead = db.scalar(
            select(ScopedLead).where(
                ScopedLead.id == request.lead_id,
                ScopedLead.organization_id == user.organization_id,
            )
        )

        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found.",
            )

        if user.role != "admin" and user.team_id != lead.team_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found.",
            )

        audit_key = CallbackObligationService._audit_idempotency_key(
            request.idempotency_key
        )
        fingerprint = CallbackObligationService._request_fingerprint(
            request
        )

        existing_audit = db.scalar(
            select(AuditEvent).where(
                AuditEvent.organization_id == user.organization_id,
                AuditEvent.idempotency_key == audit_key,
            )
        )

        if existing_audit is not None:
            existing_obligation = db.scalar(
                select(Obligation).where(
                    Obligation.id == UUID(existing_audit.entity_id),
                    Obligation.organization_id == user.organization_id,
                    Obligation.team_id == lead.team_id,
                )
            )

            if (
                existing_obligation is None
                or existing_audit.evidence.get("request_fingerprint")
                != fingerprint
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Idempotency key was already used "
                        "for another request."
                    ),
                )

            return CallbackObligationService._response(
                existing_obligation
            )

        now = datetime.now(timezone.utc)

        obligation = build_callback_obligation(
            organization_id=user.organization_id,
            team_id=lead.team_id,
            lead_id=lead.id,
            committed_callback_at=committed_at,
            logical_sequence=request.logical_sequence,
        )
        obligation.created_at = now
        obligation.updated_at = now

        try:
            db.add(obligation)
            db.flush()

            audit = AuditEvent(
                organization_id=user.organization_id,
                team_id=lead.team_id,
                actor_id=user.id,
                action="obligation.callback_created",
                entity_type="obligation",
                entity_id=str(obligation.id),
                after_snapshot={
                    "lead_id": str(lead.id),
                    "kind": obligation.kind,
                    "logical_sequence": obligation.logical_sequence,
                    "status": obligation.status,
                    "due_at": obligation.due_at.isoformat(),
                    "calendar_id": obligation.calendar_id,
                    "calendar_version": obligation.calendar_version,
                    "policy_id": obligation.policy_id,
                    "policy_version": obligation.policy_version,
                    "row_version": obligation.row_version,
                },
                evidence={
                    "operation": "callback_obligation_creation",
                    "committed_callback_at": committed_at.isoformat(),
                    "deadline_source": "explicit_callback_commitment",
                    "request_fingerprint": fingerprint,
                },
                correlation_id=str(obligation.id),
                idempotency_key=audit_key,
                occurred_at=now,
            )

            db.add(audit)
            db.commit()
            db.refresh(obligation)

        except IntegrityError as exc:
            db.rollback()

            existing_audit = db.scalar(
                select(AuditEvent).where(
                    AuditEvent.organization_id == user.organization_id,
                    AuditEvent.idempotency_key == audit_key,
                )
            )

            if existing_audit is not None:
                existing_obligation = db.scalar(
                    select(Obligation).where(
                        Obligation.id == UUID(existing_audit.entity_id),
                        Obligation.organization_id == user.organization_id,
                        Obligation.team_id == lead.team_id,
                    )
                )

                if (
                    existing_obligation is not None
                    and existing_audit.evidence.get("request_fingerprint")
                    == fingerprint
                ):
                    return CallbackObligationService._response(
                        existing_obligation
                    )

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Callback obligation conflicts with an existing record.",
            ) from exc

        return CallbackObligationService._response(obligation)

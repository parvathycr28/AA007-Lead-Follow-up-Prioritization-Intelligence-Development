import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.manager import EscalationAlert
from app.db.models.obligations import Obligation


class P05EscalationService:
    @staticmethod
    def _fingerprint(level: str, recipient_id: UUID, payload: dict) -> str:
        canonical = json.dumps(
            {
                "level": level,
                "recipient_user_id": str(recipient_id),
                "payload": payload,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def _create_alert(
        cls,
        db: Session,
        actor: AppUser,
        obligation_id: UUID,
        level: str,
        recipient_user_id: UUID,
        payload: dict | None = None,
    ) -> EscalationAlert:
        if actor.team_id is None:
            raise HTTPException(403, "The initiating user must belong to a team.")

        if not level or not level.strip() or len(level) > 50:
            raise HTTPException(422, "A valid explicit escalation level is required.")

        payload = payload or {}
        fingerprint = cls._fingerprint(level, recipient_user_id, payload)

        try:
            obligation = db.scalar(
                select(Obligation)
                .where(
                    Obligation.id == obligation_id,
                    Obligation.organization_id == actor.organization_id,
                    Obligation.team_id == actor.team_id,
                )
                .with_for_update()
            )
            if obligation is None:
                raise HTTPException(404, "Obligation not found.")

            # Bounded trigger for P05: an obligation must already be overdue.
            # Customer-specific thresholds remain an open configuration decision.
            now = datetime.now(timezone.utc)
            if obligation.due_at > now:
                raise HTTPException(
                    409,
                    "The obligation has not reached the overdue escalation condition.",
                )

            recipient = db.scalar(
                select(AppUser).where(
                    AppUser.id == recipient_user_id,
                    AppUser.organization_id == actor.organization_id,
                    AppUser.team_id == actor.team_id,
                    AppUser.is_active.is_(True),
                    AppUser.role.in_(["rep", "manager"]),
                )
            )
            if recipient is None:
                raise HTTPException(
                    422,
                    "The escalation recipient must be active in the initiating user's team.",
                )

            revision = obligation.row_version
            existing = db.scalar(
                select(EscalationAlert).where(
                    EscalationAlert.organization_id == obligation.organization_id,
                    EscalationAlert.obligation_id == obligation.id,
                    EscalationAlert.obligation_revision == revision,
                    EscalationAlert.level == level,
                )
            )
            if existing is not None:
                if (existing.payload or {}).get("_request_fingerprint") != fingerprint:
                    raise HTTPException(
                        409,
                        "An escalation already exists for this revision and level with different details.",
                    )
                alert_id = existing.id
                db.rollback()
                return db.get(EscalationAlert, alert_id)

            alert = EscalationAlert(
                organization_id=obligation.organization_id,
                team_id=obligation.team_id,
                obligation_id=obligation.id,
                obligation_revision=revision,
                level=level,
                status="pending",
                triggered_by_user_id=actor.id,
                recipient_user_id=recipient.id,
                payload={**payload, "_request_fingerprint": fingerprint},
            )
            db.add(alert)
            db.flush()

            db.add(
                AuditEvent(
                    organization_id=obligation.organization_id,
                    team_id=obligation.team_id,
                    actor_id=actor.id,
                    action="obligation.escalation.created",
                    entity_type="escalation_alert",
                    entity_id=str(alert.id),
                    before_snapshot=None,
                    after_snapshot={
                        "obligation_id": str(obligation.id),
                        "obligation_revision": revision,
                        "level": level,
                        "recipient_user_id": str(recipient.id),
                        "status": "pending",
                    },
                    evidence={
                        "operation": "p05_escalation_creation",
                        "request_fingerprint": fingerprint,
                        "trigger_condition": "SYNTHETIC_OVERDUE",
                        "trigger_evaluated_at": now.isoformat(),
                        "obligation_due_at": obligation.due_at.isoformat(),
                        "initiating_user_id": str(actor.id),
                        "original_deadline_preserved": True,
                    },
                    correlation_id=str(obligation.id),
                    idempotency_key=(
                        f"p05-escalation:{obligation.id}:{revision}:{level}"
                    )[:150],
                )
            )
            db.commit()
            db.refresh(alert)
            return alert

        except IntegrityError as exc:
            db.rollback()
            existing = db.scalar(
                select(EscalationAlert).where(
                    EscalationAlert.organization_id == actor.organization_id,
                    EscalationAlert.obligation_id == obligation_id,
                    EscalationAlert.obligation_revision == revision,
                    EscalationAlert.level == level,
                )
            ) if "revision" in locals() else None
            if existing is not None:
                if (existing.payload or {}).get("_request_fingerprint") == fingerprint:
                    return existing
                raise HTTPException(409, "Conflicting escalation already exists.") from exc
            raise HTTPException(
                409,
                "Escalation creation conflicted with another transaction.",
            ) from exc
        except Exception:
            db.rollback()
            raise

    @classmethod
    def create_alert(
        cls,
        db: Session,
        manager: AppUser,
        obligation_id: UUID,
        level: str,
        recipient_user_id: UUID,
        payload: dict | None = None,
    ) -> EscalationAlert:
        if manager.role != "manager" or manager.team_id is None:
            raise HTTPException(403, "Only team managers can create escalation alerts.")
        return cls._create_alert(
            db, manager, obligation_id, level, recipient_user_id, payload
        )

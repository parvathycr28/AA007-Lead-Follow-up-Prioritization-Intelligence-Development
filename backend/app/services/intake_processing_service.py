
import hashlib
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select

from app.db.models import (
    AuditEvent,
    IntakeBatch,
    IntakeRow,
    ScopedLead,
    SourceObservation,
    WorkflowJob,
)
from app.services.eligibility_service import evaluate_eligibility
from app.services.response_deadline_service import (
    build_initial_response_obligation,
)


def _source_key(source: str, external_record_id: str) -> str:
    normalized = f"{source.strip().lower()}\0{external_record_id.strip()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _datetime_value(values: dict, field: str):
    value = values.get(field)
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _business_snapshot(values: dict) -> dict:
    fields = (
        "lead_id",
        "declared_need",
        "stage",
        "last_contact_at",
        "contact_available",
        "synthetic_outreach_status",
        "pending_follow_up",
        "follow_up_due_at",
        "received_at",
        "source_occurred_at",
        "engagement_events",
    )
    return {field: values.get(field) for field in fields}


def _mark_review(row: IntakeRow, code: str, message: str) -> None:
    row.status = "needs_review"
    row.validation_errors = [
        *row.validation_errors,
        {"field": "source_identity", "code": code, "message": message},
    ]
    row.row_version += 1


def _initial_response_clock_snapshot(obligation) -> dict | None:
    """Capture the original versioned clock when the job is created."""

    if obligation is None:
        return None

    return {
        "obligation_id": str(obligation.id),
        "kind": obligation.kind,
        "due_at": obligation.due_at.isoformat(),
        "calendar_id": obligation.calendar_id,
        "calendar_version": obligation.calendar_version,
        "policy_id": obligation.policy_id,
        "policy_version": obligation.policy_version,
    }


def process_intake_batch(db, user, batch_id, *, commit=True):
    """Process staged rows without overwriting existing source identities."""

    batch = db.scalar(
        select(IntakeBatch)
        .where(
            IntakeBatch.id == batch_id,
            IntakeBatch.organization_id == user.organization_id,
        )
        .with_for_update()
    )

    if batch is None:
        raise HTTPException(status_code=404, detail="Intake batch not found.")

    if user.role != "admin" and batch.team_id != user.team_id:
        raise HTTPException(status_code=404, detail="Intake batch not found.")

    rows = db.scalars(
        select(IntakeRow)
        .where(
            IntakeRow.batch_id == batch.id,
            IntakeRow.organization_id == user.organization_id,
            IntakeRow.team_id == batch.team_id,
            IntakeRow.status == "staged",
        )
        .order_by(IntakeRow.row_number)
        .with_for_update()
    ).all()

    now = datetime.now(timezone.utc)

    try:
        for row in rows:
            values = dict(row.requested_values)
            source = row.source.strip().lower()
            external_id = row.external_record_id.strip()
            source_key = _source_key(source, external_id)

            observation = db.scalar(
                select(SourceObservation).where(
                    SourceObservation.organization_id == user.organization_id,
                    SourceObservation.source == source,
                    SourceObservation.external_record_id == external_id,
                    SourceObservation.source_revision == row.source_revision,
                )
            )

            if observation is not None:
                if observation.payload_hash != row.payload_hash:
                    _mark_review(
                        row,
                        "SOURCE_REVISION_CONFLICT",
                        "This source revision already exists with different content.",
                    )
                    continue

                existing_lead = db.scalar(
                    select(ScopedLead).where(
                        ScopedLead.organization_id == user.organization_id,
                        ScopedLead.source_record_key == source_key,
                    )
                )

                if existing_lead is None or existing_lead.team_id != batch.team_id:
                    _mark_review(
                        row,
                        "SOURCE_IDENTITY_SCOPE_CONFLICT",
                        "The source revision exists but its lead is not available in this team.",
                    )
                    continue

                row.status = "accepted"
                row.accepted_values = values
                row.lead_id = existing_lead.id
                row.source_observation_id = observation.id
                row.row_version += 1
                continue

            existing_lead = db.scalar(
                select(ScopedLead).where(
                    ScopedLead.organization_id == user.organization_id,
                    ScopedLead.source_record_key == source_key,
                )
            )

            if existing_lead is not None:
                if existing_lead.team_id != batch.team_id:
                    _mark_review(
                        row,
                        "CROSS_TEAM_SOURCE_IDENTITY",
                        "This source identity is already associated with another team.",
                    )
                    continue

                _mark_review(
                    row,
                    "NEW_SOURCE_REVISION_REVIEW",
                    "A new revision exists for this inquiry. Review is required before changing accepted data.",
                )
                continue

            lead_id = values["lead_id"].strip()

            if db.scalar(
                select(ScopedLead).where(
                    ScopedLead.organization_id == user.organization_id,
                    ScopedLead.team_id == batch.team_id,
                    ScopedLead.lead_id == lead_id,
                )
            ):
                _mark_review(
                    row,
                    "LEAD_ID_CONFLICT",
                    "This lead ID is already used in the selected team.",
                )
                continue

            received_at = _datetime_value(values, "received_at") or now
            last_contact_at = _datetime_value(values, "last_contact_at")
            follow_up_due_at = _datetime_value(values, "follow_up_due_at")
            source_occurred_at = _datetime_value(values, "source_occurred_at")

            lead = ScopedLead(
                organization_id=user.organization_id,
                team_id=batch.team_id,
                lead_id=lead_id,
                source=source,
                source_record_key=source_key,
                identity_status="accepted",
                declared_need=values.get("declared_need"),
                stage=values["stage"].strip(),
                last_contact_at=last_contact_at,
                contact_available=values.get("contact_available", True),
                pending_follow_up=values.get("pending_follow_up", False),
                follow_up_due_at=follow_up_due_at,
                row_version=1,
                received_at=received_at,
                source_occurred_at=source_occurred_at,
            )
            db.add(lead)
            db.flush()

            eligibility = evaluate_eligibility(
                contact_available=lead.contact_available,
                synthetic_outreach_status=values.get(
                    "synthetic_outreach_status"
                ),
            )

            initial_obligation = None

            if eligibility.eligible:
                initial_obligation = build_initial_response_obligation(
                    organization_id=user.organization_id,
                    team_id=batch.team_id,
                    lead_id=lead.id,
                    received_at=lead.received_at,
                )
                db.add(initial_obligation)
                db.flush()

            initial_response_clock = (
                _initial_response_clock_snapshot(initial_obligation)
            )

            observation = SourceObservation(
                organization_id=user.organization_id,
                source=source,
                external_record_id=external_id,
                source_revision=row.source_revision,
                payload_hash=row.payload_hash,
                payload_snapshot=values,
                observed_at=now,
            )
            db.add(observation)
            db.flush()

            job_key = f"intake:{source_key}"

            job_payload = {
                "lead_id": lead.lead_id,
                "source": lead.source,
                "source_record_key": lead.source_record_key,
                "declared_need": lead.declared_need,
                "stage": lead.stage,
                "last_contact_at": (
                    lead.last_contact_at.isoformat()
                    if lead.last_contact_at else None
                ),
                "contact_available": lead.contact_available,
                "synthetic_outreach_status": values.get(
                    "synthetic_outreach_status"
                ),
                "eligibility": {
                    "eligible": eligibility.eligible,
                    "reason_codes": list(eligibility.reason_codes),
                },
                "initial_obligation_id": (
                    str(initial_obligation.id)
                    if initial_obligation else None
                ),
                "initial_response_clock": initial_response_clock,
                "pending_follow_up": lead.pending_follow_up,
                "follow_up_due_at": (
                    lead.follow_up_due_at.isoformat()
                    if lead.follow_up_due_at else None
                ),
                "received_at": lead.received_at.isoformat(),
                "source_occurred_at": (
                    lead.source_occurred_at.isoformat()
                    if lead.source_occurred_at else None
                ),
                "engagement_events": values.get("engagement_events", []),
            }

            job = WorkflowJob(
                organization_id=user.organization_id,
                team_id=batch.team_id,
                lead_id=lead.id,
                job_type="evaluate_lead",
                status="queued",
                idempotency_key=job_key,
                payload=job_payload,
                attempts=0,
                max_attempts=3,
                available_at=now,
            )
            db.add(job)
            db.flush()

            audit = AuditEvent(
                organization_id=user.organization_id,
                team_id=batch.team_id,
                actor_id=user.id,
                action="lead.created",
                entity_type="scoped_lead",
                entity_id=str(lead.id),
                after_snapshot={
                    "external_lead_id": lead.lead_id,
                    "identity_status": lead.identity_status,
                    "row_version": lead.row_version,
                    "eligible": eligibility.eligible,
                    "eligibility_reason_codes": list(
                        eligibility.reason_codes
                    ),
                    "initial_obligation_id": (
                        str(initial_obligation.id)
                        if initial_obligation else None
                    ),
                },
                evidence={
                    "job_id": str(job.id),
                    "source": lead.source,
                    "operation": "durable_lead_creation",
                    "intake_batch_id": str(batch.id),
                    "intake_row_id": str(row.id),
                    "eligibility": {
                        "eligible": eligibility.eligible,
                        "reason_codes": list(eligibility.reason_codes),
                    },
                    "initial_obligation": initial_response_clock,
                },
                correlation_id=str(job.id),
                idempotency_key=f"intake-lead:{source_key}",
                occurred_at=now,
            )
            db.add(audit)

            row.status = "accepted"
            row.accepted_values = values
            row.lead_id = lead.id
            row.source_observation_id = observation.id
            row.row_version += 1

        db.flush()

        remaining = db.scalar(
            select(IntakeRow.id).where(
                IntakeRow.batch_id == batch.id,
                IntakeRow.status.in_(("staged",)),
            ).limit(1)
        )

        review_exists = db.scalar(
            select(IntakeRow.id).where(
                IntakeRow.batch_id == batch.id,
                IntakeRow.status == "needs_review",
            ).limit(1)
        )

        invalid_exists = db.scalar(
            select(IntakeRow.id).where(
                IntakeRow.batch_id == batch.id,
                IntakeRow.status == "invalid",
            ).limit(1)
        )

        if review_exists:
            batch.status = "needs_review"
        elif invalid_exists:
            batch.status = "completed_with_errors"
        elif remaining:
            batch.status = "staged"
        else:
            batch.status = "completed"

        if batch.status != "staged":
            batch.completed_at = now

        if commit:
            db.commit()

    except Exception:
        if commit:
            db.rollback()
        raise

    if commit:
        db.refresh(batch)

    final_rows = db.scalars(
        select(IntakeRow)
        .where(
            IntakeRow.batch_id == batch.id,
            IntakeRow.organization_id == user.organization_id,
        )
        .order_by(IntakeRow.row_number)
    ).all()

    return batch, final_rows
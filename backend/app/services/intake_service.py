import hashlib
import json
from datetime import datetime
from typing import Any


REQUIRED_LEAD_FIELDS = (
    "lead_id",
    "contact_name",
    "contact_email",
    "source",
    "stage",
)


def calculate_payload_hash(values: dict[str, Any]) -> str:
    """Return a deterministic SHA-256 hash for a submitted row."""
    canonical = json.dumps(
        values,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_lead_values(values: dict[str, Any]) -> list[dict[str, str]]:
    """Return field-level errors without modifying submitted values."""
    import re

    errors: list[dict[str, str]] = []

    for field in REQUIRED_LEAD_FIELDS:
        value = values.get(field)

        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append({
                "field": field,
                "code": "MISSING_REQUIRED_FIELD",
                "message": f"{field} is required.",
            })

    email = values.get("contact_email")
    if isinstance(email, str) and email.strip():
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
            errors.append({
                "field": "contact_email",
                "code": "INVALID_EMAIL",
                "message": "Enter a valid email address.",
            })

    datetime_fields = (
        "last_contact_at",
        "follow_up_due_at",
        "received_at",
        "source_occurred_at",
    )

    for field in datetime_fields:
        value = values.get(field)

        if value is None:
            continue

        try:
            if isinstance(value, datetime):
                parsed = value
            elif isinstance(value, str):
                parsed = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )
            else:
                raise TypeError("Datetime value must be a string or datetime.")

        except (TypeError, ValueError):
            errors.append({
                "field": field,
                "code": "INVALID_DATETIME",
                "message": f"{field} must be a valid ISO 8601 datetime.",
            })
            continue

        if parsed.tzinfo is None or parsed.utcoffset() is None:
            errors.append({
                "field": field,
                "code": "TIMEZONE_REQUIRED",
                "message": (
                    f"{field} must include an explicit timezone or UTC offset."
                ),
            })

    for field in ("contact_available", "pending_follow_up"):
        value = values.get(field)
        if value is not None and not isinstance(value, bool):
            errors.append({
                "field": field,
                "code": "INVALID_BOOLEAN",
                "message": f"{field} must be true or false.",
            })

    return errors


def stage_intake_batch(db, user, request, *, commit=True):
    """Persist a submitted intake batch and its validated row snapshots."""
    from uuid import uuid4

    from fastapi import HTTPException
    from sqlalchemy import select

    from app.db.models import IntakeBatch, IntakeRow, Team

    if user.role == "admin":
        if request.team_id is None:
            raise HTTPException(status_code=422, detail="Admin must specify a team.")
        team_id = request.team_id
    else:
        if user.team_id is None:
            raise HTTPException(status_code=403, detail="User has no assigned team.")
        if request.team_id is not None and request.team_id != user.team_id:
            raise HTTPException(status_code=404, detail="Team not found.")
        team_id = user.team_id

    team = db.scalar(
        select(Team).where(
            Team.id == team_id,
            Team.organization_id == user.organization_id,
        )
    )
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found.")

    row_snapshots = []
    for row in request.rows:
        values = dict(row.values)
        errors = validate_lead_values(values)
        row_snapshots.append({
            "source": row.source,
            "external_record_id": row.external_record_id,
            "source_revision": row.source_revision,
            "payload_hash": calculate_payload_hash(values),
            "requested_values": values,
            "validation_errors": errors,
            "status": "invalid" if errors else "staged",
        })

    existing = db.scalar(
        select(IntakeBatch).where(
            IntakeBatch.organization_id == user.organization_id,
            IntakeBatch.idempotency_key == request.idempotency_key,
        )
    )
    if existing is not None:
        existing_rows = db.scalars(
            select(IntakeRow)
            .where(IntakeRow.batch_id == existing.id)
            .order_by(IntakeRow.row_number)
        ).all()
        same_request = (
            existing.team_id == team_id
            and existing.intake_type == request.intake_type
            and existing.source == request.source
            and len(existing_rows) == len(row_snapshots)
            and all(
                old.source == new["source"]
                and old.external_record_id == new["external_record_id"]
                and old.source_revision == new["source_revision"]
                and old.payload_hash == new["payload_hash"]
                for old, new in zip(existing_rows, row_snapshots)
            )
        )
        if not same_request:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key was already used with different intake data.",
            )
        return existing, existing_rows, True

    batch = IntakeBatch(
        id=uuid4(),
        organization_id=user.organization_id,
        team_id=team_id,
        actor_id=user.id,
        intake_type=request.intake_type,
        status="staged" if any(r["status"] == "staged" for r in row_snapshots)
        else "completed_with_errors",
        idempotency_key=request.idempotency_key,
        source=request.source,
        filename=request.filename,
        row_count=len(row_snapshots),
    )
    db.add(batch)
    db.flush()

    rows = []
    for number, snapshot in enumerate(row_snapshots, start=1):
        intake_row = IntakeRow(
            id=uuid4(),
            batch_id=batch.id,
            organization_id=user.organization_id,
            team_id=team_id,
            row_number=number,
            source=snapshot["source"],
            external_record_id=snapshot["external_record_id"],
            source_revision=snapshot["source_revision"],
            payload_hash=snapshot["payload_hash"],
            requested_values=snapshot["requested_values"],
            accepted_values=None,
            validation_errors=snapshot["validation_errors"],
            status=snapshot["status"],
            row_version=1,
        )
        db.add(intake_row)
        rows.append(intake_row)

    if commit:
        db.commit()
        db.refresh(batch)
        for row in rows:
            db.refresh(row)
    return batch, rows, False


def create_intake_correction(db, user, row_id, request):
    """Create a new corrected row while preserving the original row."""
    from uuid import uuid4

    from fastapi import HTTPException
    from sqlalchemy import func, select

    from app.db.models import IntakeBatch, IntakeCorrection, IntakeRow

    try:
        original = db.scalar(
            select(IntakeRow)
            .where(
                IntakeRow.id == row_id,
                IntakeRow.organization_id == user.organization_id,
            )
            .with_for_update()
        )

        if original is None:
            raise HTTPException(status_code=404, detail="Intake row not found.")

        if user.role != "admin" and original.team_id != user.team_id:
            raise HTTPException(status_code=404, detail="Intake row not found.")

        batch = db.scalar(
            select(IntakeBatch)
            .where(
                IntakeBatch.id == original.batch_id,
                IntakeBatch.organization_id == user.organization_id,
                IntakeBatch.team_id == original.team_id,
            )
            .with_for_update()
        )

        if batch is None:
            raise HTTPException(status_code=404, detail="Intake batch not found.")

        existing = db.scalar(
            select(IntakeCorrection).where(
                IntakeCorrection.organization_id == user.organization_id,
                IntakeCorrection.idempotency_key == request.idempotency_key,
            )
        )

        if existing is not None:
            corrected_row = db.scalar(
                select(IntakeRow).where(
                    IntakeRow.id == existing.corrected_row_id,
                    IntakeRow.organization_id == user.organization_id,
                )
            )

            if (
                existing.original_row_id != original.id
                or corrected_row is None
                or corrected_row.requested_values != request.corrected_values
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Correction idempotency key was used with different data.",
                )

            return existing, corrected_row, True

        if original.status != "invalid":
            raise HTTPException(
                status_code=409,
                detail="Only invalid rows can currently receive corrections.",
            )

        if original.row_version != request.expected_row_version:
            raise HTTPException(
                status_code=409,
                detail="The intake row has changed. Refresh before correcting it.",
            )

        corrected_values = dict(request.corrected_values)
        errors = validate_lead_values(corrected_values)

        changed_fields = {
            key: {
                "original": original.requested_values.get(key),
                "corrected": corrected_values.get(key),
            }
            for key in set(original.requested_values) | set(corrected_values)
            if original.requested_values.get(key) != corrected_values.get(key)
        }

        next_row_number = db.scalar(
            select(func.max(IntakeRow.row_number)).where(
                IntakeRow.batch_id == batch.id
            )
        ) or 0
        next_row_number += 1

        corrected_row = IntakeRow(
            id=uuid4(),
            batch_id=batch.id,
            organization_id=user.organization_id,
            team_id=original.team_id,
            row_number=next_row_number,
            source=original.source,
            external_record_id=original.external_record_id,
            source_revision=original.source_revision,
            payload_hash=calculate_payload_hash(corrected_values),
            requested_values=corrected_values,
            accepted_values=None,
            validation_errors=errors,
            status="invalid" if errors else "staged",
            row_version=1,
        )

        db.add(corrected_row)
        db.flush()

        correction = IntakeCorrection(
            id=uuid4(),
            organization_id=user.organization_id,
            original_row_id=original.id,
            corrected_row_id=corrected_row.id,
            actor_id=user.id,
            idempotency_key=request.idempotency_key,
            changed_fields=changed_fields,
        )

        db.add(correction)
        batch.row_count += 1

        if not errors:
            batch.status = "staged"
            batch.completed_at = None

        db.commit()
        db.refresh(correction)
        db.refresh(corrected_row)

        return correction, corrected_row, False

    except Exception:
        db.rollback()
        raise

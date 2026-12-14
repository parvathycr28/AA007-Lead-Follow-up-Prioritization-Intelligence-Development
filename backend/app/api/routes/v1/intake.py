from fastapi import APIRouter, Depends
from uuid import UUID
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.intake_api import IntakeBatchCreate, IntakeCorrectionCreate
from app.security.authentication import get_current_user
from app.services.intake_service import (
    stage_intake_batch,
    create_intake_correction,
)
from app.services.intake_processing_service import process_intake_batch

router = APIRouter(
    prefix="/api/v1/intake-batches",
    tags=["P02 - Manual and CSV Intake"],
)


@router.post("", status_code=201)
def create_intake_batch(
    request: IntakeBatchCreate,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Stage a manual or CSV intake batch with row-level validation."""

    batch, rows, replayed = stage_intake_batch(
        db=db,
        user=user,
        request=request,
    )

    return {
        "batch_id": str(batch.id),
        "intake_type": batch.intake_type,
        "status": batch.status,
        "row_count": batch.row_count,
        "replayed": replayed,
        "rows": [
            {
                "row_id": str(row.id),
                "row_number": row.row_number,
                "status": row.status,
                "validation_errors": row.validation_errors,
                "row_version": row.row_version,
            }
            for row in rows
        ],
    }


@router.post("/{batch_id}/process")
def process_batch(
    batch_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Process staged rows in an intake batch."""

    batch, rows = process_intake_batch(db, user, batch_id)

    return {
        "batch_id": str(batch.id),
        "status": batch.status,
        "row_count": batch.row_count,
        "rows": [
            {
                "row_id": str(row.id),
                "row_number": row.row_number,
                "status": row.status,
                "lead_id": str(row.lead_id) if row.lead_id else None,
                "validation_errors": row.validation_errors,
            }
            for row in rows
        ],
    }


@router.post("/rows/{row_id}/corrections", status_code=201)
def correct_intake_row(
    row_id: UUID,
    request: IntakeCorrectionCreate,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Create a linked correction without modifying the original row."""

    correction, corrected_row, replayed = create_intake_correction(
        db=db,
        user=user,
        row_id=row_id,
        request=request,
    )

    return {
        "correction_id": str(correction.id),
        "original_row_id": str(correction.original_row_id),
        "corrected_row_id": str(corrected_row.id),
        "row_number": corrected_row.row_number,
        "status": corrected_row.status,
        "row_version": corrected_row.row_version,
        "validation_errors": corrected_row.validation_errors,
        "replayed": replayed,
    }
@router.get("/review-queue")
def get_intake_review_queue(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Return intake rows requiring staff review within the user's scope."""

    from sqlalchemy import select

    from app.db.models import IntakeBatch, IntakeRow

    statement = (
        select(IntakeRow, IntakeBatch)
        .join(IntakeBatch, IntakeRow.batch_id == IntakeBatch.id)
        .where(
            IntakeRow.organization_id == user.organization_id,
            IntakeRow.status == "needs_review",
        )
        .order_by(IntakeRow.created_at, IntakeRow.row_number)
    )

    if user.role != "admin":
        if user.team_id is None:
            return {"count": 0, "rows": []}
        statement = statement.where(IntakeRow.team_id == user.team_id)

    results = db.execute(statement).all()

    return {
        "count": len(results),
        "rows": [
            {
                "row_id": str(row.id),
                "batch_id": str(batch.id),
                "row_number": row.row_number,
                "source": row.source,
                "external_record_id": row.external_record_id,
                "source_revision": row.source_revision,
                "status": row.status,
                "row_version": row.row_version,
                "requested_values": row.requested_values,
                "validation_errors": row.validation_errors,
            }
            for row, batch in results
        ],
    }
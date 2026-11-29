
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p01_api import (
    P01ExportResponse,
    P01LeadCreateRequest,
    P01LeadCreateResponse,
    P01LeadDetailResponse,
)
from app.security.authentication import get_current_user
from app.services.persistence_service import PersistenceService


router = APIRouter(
    prefix="/api/v1/leads",
    tags=["P01 - Durable Leads"],
)


@router.post(
    "",
    response_model=P01LeadCreateResponse,
    status_code=202,
)
def create_lead(
    request: P01LeadCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Accept a lead and queue its durable workflow evaluation."""

    return PersistenceService.create_lead(
        db=db,
        user=user,
        request=request,
    )


@router.get(
    "/export",
    response_model=P01ExportResponse,
)
def export_leads(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Export leads within the authenticated user's authorized scope."""

    return PersistenceService.export_leads(
        db=db,
        user=user,
    )


@router.get(
    "/{lead_id}",
    response_model=P01LeadDetailResponse,
)
def get_lead(
    lead_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Retrieve a lead and its latest decision within the user's scope."""

    return PersistenceService.get_lead(
        db=db,
        user=user,
        lead_id=lead_id,
    )

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p01_api import (
    P01ObligationCreateRequest,
    P01ObligationResponse,
)
from app.security.authentication import get_current_user
from app.services.obligation_service import ObligationService


router = APIRouter(
    prefix="/api/v1/obligations",
    tags=["P01 - Durable Obligations"],
)


@router.post(
    "",
    response_model=P01ObligationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_obligation(
    request: P01ObligationCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Create an obligation within the authenticated user's scope."""

    return ObligationService.create(
        db=db,
        user=user,
        request=request,
    )


@router.get(
    "/{obligation_id}",
    response_model=P01ObligationResponse,
)
def get_obligation(
    obligation_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Retrieve an obligation within the authenticated user's scope."""

    return ObligationService.get(
        db=db,
        user=user,
        obligation_id=obligation_id,
    )
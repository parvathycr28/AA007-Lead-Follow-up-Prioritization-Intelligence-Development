from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p01_api import (
    P01ObligationCreateRequest,
    P01ObligationResponse,
)
from app.models.p03_api import (
    P03CallbackCreateRequest,
    P03CallbackCreateResponse,
    P03ObligationResolutionRequest,
    P03ObligationResolutionResponse,
)
from app.security.authentication import get_current_user
from app.services.callback_obligation_service import (
    CallbackObligationService,
)
from app.services.obligation_service import ObligationService
from app.services.obligation_resolution_service import (
    ObligationResolutionService,
)


router = APIRouter(
    prefix="/api/v1/obligations",
    tags=["P01/P03 - Durable Obligations"],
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


@router.post(
    "/callbacks",
    response_model=P03CallbackCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_callback_obligation(
    request: P03CallbackCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Create a callback from an explicit committed callback time."""

    return CallbackObligationService.create(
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


@router.post(
    "/{obligation_id}/resolve",
    response_model=P03ObligationResolutionResponse,
)
def resolve_obligation(
    obligation_id: UUID,
    request: P03ObligationResolutionRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Resolve an obligation and record its deadline outcome."""

    return ObligationResolutionService.resolve(
        db=db,
        user=user,
        obligation_id=obligation_id,
        resolved_at=request.resolved_at,
    )

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p08_api import (
    P08ConnectionCreateRequest,
    P08ConnectionListResponse,
    P08ConnectionResponse,
    P08ConnectionStatusResponse,
    P08FieldMappingCreateRequest,
    P08FieldMappingListResponse,
    P08FieldMappingResponse,
    P08FieldMappingReviewRequest,
    P08FieldMappingReviewResponse,
    P08CRMPageIngestRequest,
    P08CRMPageIngestResponse,
)
from app.security.authentication import get_current_user
from app.services.p08_crm_service import P08CRMService


router = APIRouter(
    prefix="/api/v1/crm",
    tags=["P08 - Read-only CRM Feed"],
)


@router.post(
    "/connections",
    response_model=P08ConnectionResponse,
    status_code=201,
)
def create_connection(
    request: P08ConnectionCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.create_draft(db, user, request)


@router.get(
    "/connections",
    response_model=P08ConnectionListResponse,
)
def list_connections(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.list_connections(db, user)

@router.get(
    "/connections/{connection_id}/status",
    response_model=P08ConnectionStatusResponse,
)
def connection_status(
    connection_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.connection_status(db, user, connection_id)


@router.post(
    "/connections/{connection_id}/revoke",
    response_model=P08ConnectionResponse,
)
def revoke_connection(
    connection_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.revoke_connection(db, user, connection_id)


@router.post(
    "/connections/{connection_id}/mappings",
    response_model=P08FieldMappingResponse,
    status_code=201,
)
def create_mapping(
    connection_id: UUID,
    request: P08FieldMappingCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.create_mapping(db, user, connection_id, request)


@router.get(
    "/connections/{connection_id}/mappings",
    response_model=P08FieldMappingListResponse,
)
def list_mappings(
    connection_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.list_mappings(db, user, connection_id)


@router.post(
    "/mappings/{mapping_id}/review",
    response_model=P08FieldMappingReviewResponse,
)
def review_mapping(
    mapping_id: UUID,
    request: P08FieldMappingReviewRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.review_mapping(db, user, mapping_id, request)



@router.post(
    "/connections/{connection_id}/pages",
    response_model=P08CRMPageIngestResponse,
)
def ingest_page(
    connection_id: UUID,
    request: P08CRMPageIngestRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P08CRMService.ingest_page(db, user, connection_id, request)

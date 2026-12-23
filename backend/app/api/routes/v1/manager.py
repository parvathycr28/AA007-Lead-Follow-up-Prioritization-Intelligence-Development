from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p05_api import (
    P05ManagerQueueItemResponse,
    P05ReassignmentRequest,
    P05ReassignmentResponse,
    P05TeamRepresentativeResponse,
    P05EscalationCreateRequest,
    P05EscalationResponse,
    P05DeferralRequest,
)
from app.security.authentication import get_current_user
from app.services.p05_manager_service import P05ManagerService


router = APIRouter(
    prefix="/api/v1/manager",
    tags=["P05 - Manager Workspace"],
)


def require_manager(user: AppUser):
    if user.role != "manager" or user.team_id is None:
        raise HTTPException(
            status_code=403,
            detail="This workspace is available to team managers.",
        )


@router.get(
    "/queues/unassigned",
    response_model=list[P05ManagerQueueItemResponse],
)
def get_unassigned_queue(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)
    return P05ManagerService.get_manager_queue(db, user, "unassigned")


@router.get(
    "/queues/overdue",
    response_model=list[P05ManagerQueueItemResponse],
)
def get_overdue_queue(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)
    return P05ManagerService.get_manager_queue(db, user, "overdue")


@router.get(
    "/team-representatives",
    response_model=list[P05TeamRepresentativeResponse],
)
def get_team_representatives(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)

    representatives = db.scalars(
        select(AppUser)
        .where(
            AppUser.organization_id == user.organization_id,
            AppUser.team_id == user.team_id,
            AppUser.role == "rep",
            AppUser.is_active.is_(True),
        )
        .order_by(AppUser.username.asc())
    ).all()

    return [
        P05TeamRepresentativeResponse(
            user_id=str(rep.id),
            username=rep.username,
        )
        for rep in representatives
    ]


@router.post(
    "/obligations/{obligation_id}/reassign",
    response_model=P05ReassignmentResponse,
)
def reassign_obligation(
    obligation_id: UUID,
    request: P05ReassignmentRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)
    return P05ManagerService.reassign(
        db,
        user,
        obligation_id,
        request,
    )


@router.post(
    "/obligations/{obligation_id}/escalations",
    response_model=P05EscalationResponse,
)
def create_escalation(
    obligation_id: UUID,
    request: P05EscalationCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)

    from app.services.p05_escalation_service import P05EscalationService

    alert = P05EscalationService.create_alert(
        db,
        user,
        obligation_id,
        request.level,
        request.recipient_user_id,
        request.payload,
    )

    return P05EscalationResponse(
        id=str(alert.id),
        obligation_id=str(alert.obligation_id),
        obligation_revision=alert.obligation_revision,
        level=alert.level,
        status=alert.status,
        recipient_user_id=str(alert.recipient_user_id),
        created_at=alert.created_at,
        delivered_at=alert.delivered_at,
    )


@router.get(
    "/escalations",
    response_model=list[P05EscalationResponse],
)
def list_escalations(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)

    from app.db.models.manager import EscalationAlert

    alerts = db.scalars(
        select(EscalationAlert)
        .where(
            EscalationAlert.organization_id == user.organization_id,
            EscalationAlert.team_id == user.team_id,
        )
        .order_by(EscalationAlert.created_at.desc())
    ).all()

    return [
        P05EscalationResponse(
            id=str(alert.id),
            obligation_id=str(alert.obligation_id),
            obligation_revision=alert.obligation_revision,
            level=alert.level,
            status=alert.status,
            recipient_user_id=str(alert.recipient_user_id),
            created_at=alert.created_at,
            delivered_at=alert.delivered_at,
        )
        for alert in alerts
    ]



@router.post("/obligations/{obligation_id}/defer")
def defer_obligation(
    obligation_id: UUID,
    request: P05DeferralRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    require_manager(user)

    from app.services.p05_deferral_service import P05DeferralService

    return P05DeferralService.defer(
        db=db,
        manager=user,
        obligation_id=obligation_id,
        deferred_until=request.deferred_until,
        reason=request.reason,
        expected_row_version=request.expected_row_version,
        idempotency_key=request.idempotency_key,
    )

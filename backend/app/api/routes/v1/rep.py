from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.actions import ActionEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.db.models.runs import WorkflowRun
from app.db.session import get_db
from app.models.p04_api import (
    P04ActionCreateRequest,
    P04ActionResponse,
    P04LeadContextResponse,
    P04LeadDetailResponse,
    P04QueueItemResponse,
)
from app.security.authentication import get_current_user
from app.services.p04_action_service import P04ActionService


router = APIRouter(
    prefix="/api/v1/rep",
    tags=["P04 - Representative Workspace"],
)

ACTIVE_STATUSES = ("pending", "assigned", "in_progress")
VISIBLE_STATUSES = (*ACTIVE_STATUSES, "held")


def require_rep(user: AppUser):
    if user.role != "rep" or user.team_id is None:
        raise HTTPException(
            status_code=403,
            detail="This workspace is available to assigned representatives.",
        )


def latest_run_id_for_lead(lead_id):
    return (
        select(WorkflowRun.id)
        .where(WorkflowRun.lead_id == lead_id)
        .order_by(
            WorkflowRun.created_at.desc(),
            WorkflowRun.id.desc(),
        )
        .limit(1)
        .correlate_except(WorkflowRun)
        .scalar_subquery()
    )


def build_queue_item(
    obligation: Obligation,
    lead: ScopedLead,
) -> P04QueueItemResponse:
    now = datetime.now(timezone.utc)

    if now > obligation.due_at:
        due_state = "overdue"
    elif now == obligation.due_at:
        due_state = "due"
    else:
        due_state = "upcoming"

    return P04QueueItemResponse(
        obligation_id=str(obligation.id),
        lead_id=str(lead.id),
        external_lead_id=lead.lead_id,
        kind=obligation.kind,
        status=obligation.status,
        due_at=obligation.due_at,
        due_state=due_state,
        row_version=obligation.row_version,
    )


def build_action_response(event: ActionEvent) -> P04ActionResponse:
    return P04ActionResponse(
        action_event_id=str(event.id),
        obligation_id=str(event.obligation_id),
        callback_obligation_id=event.evidence.get(
            "callback_obligation_id"
        ),
        action_type=event.action_type,
        outcome=event.outcome,
        channel=event.channel,
        occurred_at=event.occurred_at,
        recorded_at=event.recorded_at,
        row_version=int(
            event.evidence.get("row_version_after", 1)
        ),
    )


@router.get(
    "/queue",
    response_model=list[P04QueueItemResponse],
)
def get_rep_queue(
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Return eligible active and held obligations assigned to this representative."""

    require_rep(user)

    latest_run_id = latest_run_id_for_lead(ScopedLead.id)

    statement = (
        select(Obligation, ScopedLead)
        .join(
            ScopedLead,
            (ScopedLead.id == Obligation.lead_id)
            & (
                ScopedLead.organization_id
                == Obligation.organization_id
            )
            & (ScopedLead.team_id == Obligation.team_id),
        )
        .join(
            WorkflowRun,
            WorkflowRun.id == latest_run_id,
        )
        .where(
            Obligation.organization_id == user.organization_id,
            Obligation.team_id == user.team_id,
            Obligation.assigned_user_id == user.id,
            Obligation.status.in_(VISIBLE_STATUSES),
            ScopedLead.identity_status == "accepted",
            WorkflowRun.organization_id == user.organization_id,
            WorkflowRun.team_id == user.team_id,
            WorkflowRun.eligible.is_(True),
        )
        .order_by(Obligation.due_at.asc(), Obligation.created_at.asc())
    )

    rows = db.execute(statement).all()

    return [
        build_queue_item(obligation, lead)
        for obligation, lead in rows
    ]


@router.get(
    "/leads/{lead_id}",
    response_model=P04LeadDetailResponse,
)
def get_rep_lead_detail(
    lead_id: UUID,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Return assigned lead context, persisted decision and action history."""

    require_rep(user)

    lead = db.scalar(
        select(ScopedLead).where(
            ScopedLead.id == lead_id,
            ScopedLead.organization_id == user.organization_id,
            ScopedLead.team_id == user.team_id,
            ScopedLead.identity_status == "accepted",
        )
    )

    if lead is None:
        raise HTTPException(
            status_code=404,
            detail="Lead not found.",
        )

    run = db.scalar(
        select(WorkflowRun)
        .where(
            WorkflowRun.lead_id == lead.id,
            WorkflowRun.organization_id == user.organization_id,
            WorkflowRun.team_id == user.team_id,
        )
        .order_by(
            WorkflowRun.created_at.desc(),
            WorkflowRun.id.desc(),
        )
        .limit(1)
    )

    if run is None or not run.eligible:
        raise HTTPException(
            status_code=404,
            detail="Eligible lead decision not found.",
        )

    obligation = db.scalar(
        select(Obligation)
        .where(
            Obligation.lead_id == lead.id,
            Obligation.organization_id == user.organization_id,
            Obligation.team_id == user.team_id,
            Obligation.assigned_user_id == user.id,
            Obligation.status.in_((*VISIBLE_STATUSES, "resolved")),
        )
        .order_by(
            Obligation.status.notin_(ACTIVE_STATUSES),
            Obligation.due_at.asc(),
        )
        .limit(1)
    )

    if obligation is None:
        raise HTTPException(
            status_code=404,
            detail="No active obligation is assigned to this representative.",
        )

    events = db.scalars(
        select(ActionEvent)
        .join(
            Obligation,
            (Obligation.id == ActionEvent.obligation_id)
            & (
                Obligation.organization_id
                == ActionEvent.organization_id
            )
            & (Obligation.team_id == ActionEvent.team_id),
        )
        .where(
            Obligation.lead_id == lead.id,
            ActionEvent.organization_id == user.organization_id,
            ActionEvent.team_id == user.team_id,
        )
        .order_by(
            ActionEvent.occurred_at.asc(),
            ActionEvent.recorded_at.asc(),
        )
    ).all()

    return P04LeadDetailResponse(
        lead_id=str(lead.id),
        external_lead_id=lead.lead_id,
        organization_id=str(lead.organization_id),
        team_id=str(lead.team_id),
        lead_context=P04LeadContextResponse(
            external_lead_id=lead.lead_id,
            source=lead.source,
            stage=lead.stage,
            declared_need=lead.declared_need,
            last_contact_at=lead.last_contact_at,
            contact_available=lead.contact_available,
            pending_follow_up=lead.pending_follow_up,
            follow_up_due_at=lead.follow_up_due_at,
            received_at=lead.received_at,
            source_occurred_at=lead.source_occurred_at,
        ),
        eligibility={
            "eligible": run.eligible,
            "reason_codes": run.reason_codes,
            "input_snapshot": run.input_snapshot,
        },
        recommendation={
            "action": run.recommendation,
            "score": float(run.score),
            "reason_codes": run.reason_codes,
            "decision_snapshot": run.decision_snapshot,
        },
        obligation=build_queue_item(obligation, lead),
        action_history=[
            build_action_response(event)
            for event in events
        ],
    )


@router.post(
    "/obligations/{obligation_id}/actions",
    response_model=P04ActionResponse,
)
def record_rep_action(
    obligation_id: UUID,
    request: P04ActionCreateRequest,
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    """Record a representative action with version and assignment checks."""

    require_rep(user)

    return P04ActionService.record(
        db=db,
        user=user,
        obligation_id=obligation_id,
        request=request,
    )

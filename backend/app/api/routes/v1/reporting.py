from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.session import get_db
from app.models.p06_api import P06ExportResponse, P06TeamReportResponse
from app.security.authentication import get_current_user
from app.services.p06_reporting_service import P06ReportingService


router = APIRouter(
    prefix="/api/v1/reports",
    tags=["P06 - Team Reporting and Evidence"],
)


@router.get("/team", response_model=P06TeamReportResponse)
def get_team_report(
    cutoff: datetime = Query(...),
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    return P06ReportingService.build_report(
        db=db,
        user=user,
        cutoff=cutoff,
    )


@router.get("/team/export", response_model=P06ExportResponse)
def export_team_report(
    cutoff: datetime = Query(...),
    db: Session = Depends(get_db),
    user: AppUser = Depends(get_current_user),
):
    report = P06ReportingService.build_report(
        db=db,
        user=user,
        cutoff=cutoff,
    )

    exported_at = datetime.now(timezone.utc)
    records = report.drill_down

    db.add(
        AuditEvent(
            organization_id=user.organization_id,
            team_id=user.team_id,
            actor_id=user.id,
            action="team_report.exported",
            entity_type="team_report",
            entity_id=str(uuid4()),
            before_snapshot=None,
            after_snapshot={
                "count": len(records),
                "cutoff": report.cutoff.isoformat(),
            },
            evidence={
                "operation": "p06_team_report_export",
                "record_count": len(records),
                "cutoff": report.cutoff.isoformat(),
                "export_scope": "authenticated_manager_team",
                "fields": [
                    "obligation_id",
                    "obligation_kind",
                    "status",
                    "due_at",
                    "resolved_at",
                    "deadline_state",
                    "response_minutes",
                    "policy_version",
                    "calendar_version",
                ],
            },
            correlation_id=str(uuid4()),
            idempotency_key=None,
        )
    )
    db.commit()

    return P06ExportResponse(
        organization_scope=report.organization_scope,
        team_scope=report.team_scope,
        cutoff=report.cutoff,
        exported_at=exported_at,
        count=len(records),
        records=records,
    )

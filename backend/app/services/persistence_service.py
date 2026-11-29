
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.jobs import WorkflowJob
from app.db.models.leads import ScopedLead
from app.db.models.runs import WorkflowRun
from app.db.models.tenancy import Team
from app.models.p01_api import (
    P01ExportResponse,
    P01LeadCreateRequest,
    P01LeadCreateResponse,
    P01LeadDetailResponse,
)


class PersistenceService:
    """Database operations for the P01 durable workflow."""

    @staticmethod
    def create_lead(
        db: Session,
        user: AppUser,
        request: P01LeadCreateRequest,
    ) -> P01LeadCreateResponse:
        """Create a scoped lead, processing job and audit atomically."""

        # Resolve the team from the authenticated user's permissions.
        if user.role == "admin":
            if request.team_id is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="An admin must specify a team.",
                )

            team_id = request.team_id

            team = db.scalar(
                select(Team).where(
                    Team.id == team_id,
                    Team.organization_id == user.organization_id,
                )
            )

            if team is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Team not found.",
                )

        elif user.role in ("rep", "manager"):
            if (
                request.team_id is not None
                and request.team_id != user.team_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Team not found.",
                )

            team_id = user.team_id

        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unsupported user role.",
            )

        # Normalize the request for durable job storage and replay checks.
        job_payload = request.model_dump(
            mode="json",
            exclude={"idempotency_key", "team_id"},
        )

        # Return the original result for an identical idempotent request.
        existing_job = db.scalar(
            select(WorkflowJob).where(
                WorkflowJob.organization_id == user.organization_id,
                WorkflowJob.idempotency_key == request.idempotency_key,
            )
        )

        if existing_job is not None:
            existing_lead = db.scalar(
                select(ScopedLead).where(
                    ScopedLead.id == existing_job.lead_id,
                    ScopedLead.organization_id == user.organization_id,
                    ScopedLead.team_id == team_id,
                )
            )

            if (
                existing_lead is None
                or existing_job.team_id != team_id
                or existing_job.payload != job_payload
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Idempotency key was already used "
                        "for a different request."
                    ),
                )

            return P01LeadCreateResponse(
                lead_id=existing_lead.id,
                external_lead_id=existing_lead.lead_id,
                organization_id=existing_lead.organization_id,
                team_id=existing_lead.team_id,
                job_id=existing_job.id,
                job_status=existing_job.status,
                row_version=existing_lead.row_version,
            )

        now = datetime.now(timezone.utc)
        received_at = request.received_at or now

        lead = ScopedLead(
            organization_id=user.organization_id,
            team_id=team_id,
            lead_id=request.lead_id.strip(),
            source=request.source.strip(),
            source_record_key=request.source_record_key,
            identity_status="accepted",
            declared_need=request.declared_need,
            stage=request.stage.strip(),
            last_contact_at=request.last_contact_at,
            contact_available=request.contact_available,
            pending_follow_up=request.pending_follow_up,
            follow_up_due_at=request.follow_up_due_at,
            row_version=1,
            received_at=received_at,
            source_occurred_at=request.source_occurred_at,
        )

        try:
            db.add(lead)
            db.flush()

            job = WorkflowJob(
                organization_id=user.organization_id,
                team_id=team_id,
                lead_id=lead.id,
                job_type="evaluate_lead",
                status="queued",
                idempotency_key=request.idempotency_key,
                payload=job_payload,
                attempts=0,
                max_attempts=3,
                available_at=now,
            )

            db.add(job)
            db.flush()

            audit = AuditEvent(
                organization_id=user.organization_id,
                team_id=team_id,
                actor_id=user.id,
                action="lead.created",
                entity_type="scoped_lead",
                entity_id=str(lead.id),
                after_snapshot={
                    "external_lead_id": lead.lead_id,
                    "identity_status": lead.identity_status,
                    "row_version": lead.row_version,
                },
                evidence={
                    "job_id": str(job.id),
                    "source": lead.source,
                    "operation": "durable_lead_creation",
                },
                correlation_id=str(job.id),
                idempotency_key=request.idempotency_key,
                occurred_at=now,
            )

            db.add(audit)
            db.commit()

            db.refresh(lead)
            db.refresh(job)

        except IntegrityError as exc:
            db.rollback()

            # Another request may have won an idempotency race.
            existing_job = db.scalar(
                select(WorkflowJob).where(
                    WorkflowJob.organization_id == user.organization_id,
                    WorkflowJob.idempotency_key == request.idempotency_key,
                )
            )

            if existing_job is not None:
                existing_lead = db.scalar(
                    select(ScopedLead).where(
                        ScopedLead.id == existing_job.lead_id,
                        ScopedLead.organization_id == user.organization_id,
                        ScopedLead.team_id == team_id,
                    )
                )

                if (
                    existing_lead is not None
                    and existing_job.team_id == team_id
                    and existing_job.payload == job_payload
                ):
                    return P01LeadCreateResponse(
                        lead_id=existing_lead.id,
                        external_lead_id=existing_lead.lead_id,
                        organization_id=existing_lead.organization_id,
                        team_id=existing_lead.team_id,
                        job_id=existing_job.id,
                        job_status=existing_job.status,
                        row_version=existing_lead.row_version,
                    )

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lead creation conflicts with an existing record.",
            ) from exc

        return P01LeadCreateResponse(
            lead_id=lead.id,
            external_lead_id=lead.lead_id,
            organization_id=lead.organization_id,
            team_id=lead.team_id,
            job_id=job.id,
            job_status=job.status,
            row_version=lead.row_version,
        )

    @staticmethod
    def get_lead(
        db: Session,
        user: AppUser,
        lead_id: UUID,
    ) -> P01LeadDetailResponse:
        """Return a lead and its latest decision within the user's scope."""

        query = select(ScopedLead).where(
            ScopedLead.id == lead_id,
            ScopedLead.organization_id == user.organization_id,
        )

        if user.role != "admin":
            if user.role not in ("rep", "manager") or user.team_id is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resource not found.",
                )

            query = query.where(
                ScopedLead.team_id == user.team_id
            )

        lead = db.scalar(query)

        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found.",
            )

        latest_run = db.scalar(
            select(WorkflowRun)
            .where(
                WorkflowRun.lead_id == lead.id,
                WorkflowRun.organization_id == user.organization_id,
                WorkflowRun.team_id == lead.team_id,
            )
            .order_by(
                WorkflowRun.as_of.desc(),
                WorkflowRun.created_at.desc(),
            )
            .limit(1)
        )

        latest_job = db.scalar(
            select(WorkflowJob)
            .where(
                WorkflowJob.lead_id == lead.id,
                WorkflowJob.organization_id == user.organization_id,
                WorkflowJob.team_id == lead.team_id,
            )
            .order_by(WorkflowJob.created_at.desc())
            .limit(1)
        )

        latest_decision = None

        if latest_run is not None:
            latest_decision = {
                "run_id": str(latest_run.id),
                "as_of": latest_run.as_of.isoformat(),
                "engine_version": latest_run.engine_version,
                "policy_version": latest_run.policy_version,
                "eligible": latest_run.eligible,
                "recommendation": latest_run.recommendation,
                "score": float(latest_run.score),
                "reason_codes": latest_run.reason_codes,
            }

        latest_job_data = None

        if latest_job is not None:
            latest_job_data = {
                "job_id": str(latest_job.id),
                "job_type": latest_job.job_type,
                "status": latest_job.status,
                "attempts": latest_job.attempts,
                "created_at": latest_job.created_at.isoformat(),
                "completed_at": (
                    latest_job.completed_at.isoformat()
                    if latest_job.completed_at
                    else None
                ),
            }

        return P01LeadDetailResponse(
            lead_id=lead.id,
            external_lead_id=lead.lead_id,
            organization_id=lead.organization_id,
            team_id=lead.team_id,
            source=lead.source,
            stage=lead.stage,
            identity_status=lead.identity_status,
            row_version=lead.row_version,
            received_at=lead.received_at,
            created_at=lead.created_at,
            updated_at=lead.updated_at,
            latest_decision=latest_decision,
            latest_job=latest_job_data,
        )

    @staticmethod
    def export_leads(
        db: Session,
        user: AppUser,
    ) -> P01ExportResponse:
        """Export leads limited to the authenticated user's scope."""

        query = select(ScopedLead).where(
            ScopedLead.organization_id == user.organization_id
        )

        export_team_id = None

        if user.role in ("rep", "manager"):
            if user.team_id is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resource not found.",
                )

            query = query.where(
                ScopedLead.team_id == user.team_id
            )
            export_team_id = user.team_id

        elif user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unsupported user role.",
            )

        leads = db.scalars(
            query.order_by(
                ScopedLead.created_at.asc(),
                ScopedLead.id.asc(),
            )
        ).all()

        exported_at = datetime.now(timezone.utc)

        export_rows = [
            {
                "lead_id": str(lead.id),
                "external_lead_id": lead.lead_id,
                "team_id": str(lead.team_id),
                "source": lead.source,
                "stage": lead.stage,
                "identity_status": lead.identity_status,
                "row_version": lead.row_version,
                "received_at": lead.received_at.isoformat(),
                "created_at": lead.created_at.isoformat(),
                "updated_at": lead.updated_at.isoformat(),
            }
            for lead in leads
        ]

        audit = AuditEvent(
            organization_id=user.organization_id,
            team_id=export_team_id,
            actor_id=user.id,
            action="leads.exported",
            entity_type="scoped_lead_export",
            entity_id=str(user.organization_id),
            evidence={
                "record_count": len(export_rows),
                "export_scope": (
                    "organization"
                    if user.role == "admin"
                    else "team"
                ),
                "team_id": (
                    str(export_team_id)
                    if export_team_id is not None
                    else None
                ),
                "operation": "scoped_lead_export",
            },
            correlation_id=str(uuid4()),
            occurred_at=exported_at,
        )

        try:
            db.add(audit)
            db.commit()
        except Exception:
            db.rollback()
            raise

        return P01ExportResponse(
            organization_id=user.organization_id,
            team_id=export_team_id,
            exported_at=exported_at,
            count=len(export_rows),
            leads=export_rows,
        )
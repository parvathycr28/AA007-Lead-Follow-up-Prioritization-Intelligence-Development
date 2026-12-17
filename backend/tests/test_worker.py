
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.seed_leads import get_seed_scenarios
from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.jobs import WorkflowJob
from app.db.models.runs import WorkflowRun
from app.db.models.tenancy import Organization, Team
from app.security.authentication import hash_access_token
from app.models.p01_api import P01LeadCreateRequest
from app.services.persistence_service import PersistenceService
from app.worker import process_one_job


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_test_user(db):
    """Create an organization, team, and representative."""

    organization = Organization(
        name="P01 Integration Test Organization",
        slug="p01-integration-test",
    )
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name="Integration Test Team",
    )
    db.add(team)
    db.flush()

    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username="p01-test-rep",
        role="rep",
        token_hash=hash_access_token(
            "p01-integration-test-token"
        ),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return organization, team, user


def create_hot_lead(db, user):
    """Create a durable job from the original P00 Hot scenario."""

    scenario = get_seed_scenarios()["hot"]
    lead = scenario["lead"]

    request = P01LeadCreateRequest(
        lead_id=lead.lead_id,
        source=lead.source,
        declared_need=lead.declared_need,
        stage=lead.stage,
        last_contact_at=lead.last_contact_at,
        contact_available=lead.contact_available,
        pending_follow_up=lead.pending_follow_up,
        follow_up_due_at=lead.follow_up_due_at,
        received_at=lead.created_at,
        engagement_events=[
            event.model_dump()
            for event in scenario["engagement_events"]
        ],
        idempotency_key="p01-worker-integration-001",
    )

    return PersistenceService.create_lead(
        db=db,
        user=user,
        request=request,
    )


def test_worker_persists_decision_and_audit_across_sessions(
    p01_db_session,
):
    """Verify durable processing and fail-closed eligibility persistence."""

    engine = p01_db_session.get_bind()

    with Session(
        bind=engine,
        expire_on_commit=False,
    ) as db:
        organization, team, user = create_test_user(db)

        created = create_hot_lead(db, user)

        assert created.external_lead_id == "LEAD-HOT-001"
        assert created.job_status == "queued"

        assert process_one_job(
            db,
            worker_id="p01-integration-worker",
        )

        job = db.scalar(
            select(WorkflowJob).where(
                WorkflowJob.id == created.job_id
            )
        )

        assert job is not None
        assert job.status == "completed"
        assert job.completed_at is not None
        assert job.locked_by is None

        run = db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.lead_id == created.lead_id,
                WorkflowRun.organization_id == organization.id,
                WorkflowRun.team_id == team.id,
            )
        )

        assert run is not None
        assert run.recommendation == "FOLLOW_UP_NOW"
        assert float(run.score) == 95.0

        # P01 direct creation does not provide P03 eligibility evidence.
        # The worker must therefore fail closed.
        assert run.eligible is False
        assert run.input_snapshot["eligibility"] == {
            "eligible": False,
            "reason_codes": ["ELIGIBILITY_NOT_EVALUATED"],
        }

        assert run.reason_codes
        assert run.input_snapshot["external_lead_id"] == "LEAD-HOT-001"
        assert run.decision_snapshot["workflow_status"] == "completed"
        assert run.decision_snapshot["eligibility"]["eligible"] is False

        audit_events = db.scalars(
            select(AuditEvent).where(
                AuditEvent.organization_id == organization.id,
                AuditEvent.correlation_id == str(created.job_id),
            )
        ).all()

        audit_actions = {event.action for event in audit_events}

        assert "lead.created" in audit_actions
        assert "workflow.evaluated" in audit_actions

        evaluation_audit = next(
            event
            for event in audit_events
            if event.action == "workflow.evaluated"
        )

        assert evaluation_audit.actor_id == user.id
        assert evaluation_audit.evidence["worker_id"] == (
            "p01-integration-worker"
        )
        assert evaluation_audit.evidence["engine_version"]
        assert evaluation_audit.evidence["scoring_policy_version"]
        assert evaluation_audit.evidence["eligibility"] == {
            "eligible": False,
            "reason_codes": ["ELIGIBILITY_NOT_EVALUATED"],
        }

        saved_run_id = run.id
        saved_job_id = job.id
        saved_audit_id = evaluation_audit.id

    # A fresh database session simulates a process restart.
    with Session(
        bind=engine,
        expire_on_commit=False,
    ) as restarted_db:

        persisted_run = restarted_db.get(
            WorkflowRun,
            saved_run_id,
        )
        persisted_job = restarted_db.get(
            WorkflowJob,
            saved_job_id,
        )
        persisted_audit = restarted_db.get(
            AuditEvent,
            saved_audit_id,
        )

        assert persisted_run is not None
        assert persisted_run.recommendation == "FOLLOW_UP_NOW"
        assert persisted_run.eligible is False

        assert persisted_job is not None
        assert persisted_job.status == "completed"

        assert persisted_audit is not None
        assert persisted_audit.action == "workflow.evaluated"


def test_separate_worker_process_picks_up_and_persists_job(
    p01_db_session,
):
    """Verify a newly launched worker process can process a queued job."""

    database_url = os.environ.get("P01_TEST_DATABASE_URL")

    assert database_url is not None

    engine = p01_db_session.get_bind()

    with Session(
        bind=engine,
        expire_on_commit=False,
    ) as db:
        organization, team, user = create_test_user(db)

        created = create_hot_lead(db, user)

        assert created.job_status == "queued"

        saved_lead_id = created.lead_id
        saved_job_id = created.job_id

    # Start a separate Python worker process with the test DB URL.
    worker_environment = os.environ.copy()
    worker_environment["DATABASE_URL"] = database_url
    worker_environment["PYTHONPATH"] = (
        str(PROJECT_ROOT / "backend")
        + os.pathsep
        + worker_environment.get("PYTHONPATH", "")
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.worker",
            "--once",
        ],
        cwd=PROJECT_ROOT,
        env=worker_environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, (
        "Worker process failed.\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )

    # Verify durable results using a new database session.
    with Session(
        bind=engine,
        expire_on_commit=False,
    ) as restarted_db:

        persisted_job = restarted_db.get(
            WorkflowJob,
            saved_job_id,
        )

        assert persisted_job is not None
        assert persisted_job.status == "completed"
        assert persisted_job.completed_at is not None

        persisted_run = restarted_db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.lead_id == saved_lead_id,
                WorkflowRun.organization_id == organization.id,
                WorkflowRun.team_id == team.id,
            )
        )

        assert persisted_run is not None
        assert persisted_run.recommendation == "FOLLOW_UP_NOW"
        assert float(persisted_run.score) == 95.0
        assert persisted_run.eligible is False

        evaluation_audit = restarted_db.scalar(
            select(AuditEvent).where(
                AuditEvent.organization_id == organization.id,
                AuditEvent.correlation_id == str(saved_job_id),
                AuditEvent.action == "workflow.evaluated",
            )
        )

        assert evaluation_audit is not None
        assert evaluation_audit.evidence["worker_id"]
        assert evaluation_audit.actor_id == user.id
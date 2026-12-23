import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.models.audits import AuditEvent
from app.db.models.escalation_tasks import EscalationTask
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.manager import EscalationAlert
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.security.authentication import hash_access_token
from app.services.obligation_service import ObligationService
from app.services.persistence_service import PersistenceService
from app.models.p01_api import P01LeadCreateRequest, P01ObligationCreateRequest
from app.services import obligation_service
from app.p05_escalation_worker import (
    claim_task,
    complete_task,
    process_one_task,
    record_task_failure,
    run_worker,
)


def create_task_fixture(db, suffix=None):
    suffix = suffix or uuid4().hex[:12]

    organization = Organization(
        name=f"P05 Worker Org {suffix}",
        slug=f"p05-worker-{suffix}",
    )
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name=f"P05 Worker Team {suffix}",
    )
    db.add(team)
    db.flush()

    def make_user(username, role):
        token = f"p05-worker-token-{suffix}-{username}"
        user = AppUser(
            organization_id=organization.id,
            team_id=team.id,
            username=f"{username}-{suffix}",
            role=role,
            token_hash=hash_access_token(token),
            is_active=True,
        )
        db.add(user)
        db.flush()
        return user

    manager = make_user("manager", "manager")
    recipient = make_user("recipient", "rep")

    lead_request = P01LeadCreateRequest(
        lead_id=f"P05-WORKER-{suffix}",
        source="p05_worker_test",
        declared_need="P05 escalation worker test",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key=f"p05-worker-lead-{suffix}",
    )
    created_lead = PersistenceService.create_lead(
        db=db,
        user=manager,
        request=lead_request,
    )

    lead = db.get(ScopedLead, created_lead.lead_id)

    obligation_request = P01ObligationCreateRequest(
        lead_id=lead.id,
        kind="initial",
        logical_sequence=1,
        due_at=datetime.now(timezone.utc) + timedelta(hours=2),
        calendar_id="P05-WORKER-CALENDAR",
        policy_version="P05-WORKER-POLICY-1",
        idempotency_key=f"p05-worker-obligation-{suffix}",
    )
    created_obligation = ObligationService.create(
        db,
        manager,
        obligation_request,
    )
    obligation = db.get(Obligation, created_obligation.obligation_id)

    task = EscalationTask(
        organization_id=organization.id,
        team_id=team.id,
        obligation_id=obligation.id,
        obligation_revision=obligation.row_version,
        level="synthetic-test-only",
        triggered_by_user_id=manager.id,
        recipient_user_id=recipient.id,
        idempotency_key=f"p05-worker-task-{suffix}",
        payload={"test_fixture": True},
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    return task.id, manager.id, organization.id


def test_claim_task_sets_lease_and_increments_attempts(p01_db_session):
    task_id, _, _ = create_task_fixture(p01_db_session)

    claimed_id = claim_task(
        p01_db_session,
        worker_id="worker-claim-test",
    )

    assert claimed_id == task_id

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "running"
    assert task.attempts == 1
    assert task.locked_by == "worker-claim-test"
    assert task.locked_at is not None

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action == "obligation.escalation_task.claimed",
        )
    )
    assert audit is not None
    assert audit.evidence["worker_id"] == "worker-claim-test"
    assert audit.evidence["recovered_expired_lease"] is False


def test_claim_task_recovers_expired_worker_lease(p01_db_session):
    task_id, _, _ = create_task_fixture(p01_db_session)

    task = p01_db_session.get(EscalationTask, task_id)
    task.status = "running"
    task.attempts = 1
    task.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    task.locked_by = "interrupted-worker"
    p01_db_session.commit()

    claimed_id = claim_task(
        p01_db_session,
        worker_id="replacement-worker",
        lease_seconds=30,
    )

    assert claimed_id == task_id

    recovered = p01_db_session.get(EscalationTask, task_id)
    assert recovered.status == "running"
    assert recovered.attempts == 2
    assert recovered.locked_by == "replacement-worker"

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action == "obligation.escalation_task.claimed",
            AuditEvent.evidence["attempt"].astext == "2",
        )
    )
    assert audit is not None
    assert audit.evidence["recovered_expired_lease"] is True


def test_retryable_failure_requeues_task_with_backoff(p01_db_session):
    task_id, _, _ = create_task_fixture(p01_db_session)

    task = p01_db_session.get(EscalationTask, task_id)
    task.status = "running"
    task.attempts = 1
    task.locked_by = "retry-worker"
    task.locked_at = datetime.now(timezone.utc)
    p01_db_session.commit()

    before = datetime.now(timezone.utc)

    record_task_failure(
        p01_db_session,
        task_id,
        "retry-worker",
        RuntimeError("test failure"),
        retryable=True,
    )

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "queued"
    assert task.attempts == 1
    assert task.locked_by is None
    assert task.locked_at is None
    assert task.last_error == "RuntimeError"
    assert task.available_at >= before + timedelta(seconds=29)

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action == (
                "obligation.escalation_task.retry_scheduled"
            ),
        )
    )
    assert audit is not None


def test_maximum_attempt_failure_is_terminal(p01_db_session):
    task_id, _, _ = create_task_fixture(p01_db_session)

    task = p01_db_session.get(EscalationTask, task_id)
    task.status = "running"
    task.attempts = task.max_attempts
    task.locked_by = "final-attempt-worker"
    task.locked_at = datetime.now(timezone.utc)
    p01_db_session.commit()

    record_task_failure(
        p01_db_session,
        task_id,
        "final-attempt-worker",
        RuntimeError("final failure"),
        retryable=True,
    )

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "failed"
    assert task.locked_by is None
    assert task.locked_at is None
    assert task.last_error == "RuntimeError"


def test_worker_cannot_complete_task_owned_by_another_worker(
    p01_db_session,
):
    task_id, _, _ = create_task_fixture(p01_db_session)

    task = p01_db_session.get(EscalationTask, task_id)
    task.status = "running"
    task.attempts = 1
    task.locked_by = "actual-owner"
    task.locked_at = datetime.now(timezone.utc)
    p01_db_session.commit()

    completed = complete_task(
        p01_db_session,
        task_id,
        "different-worker",
    )

    assert completed is False

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "running"
    assert task.locked_by == "actual-owner"
    assert task.completed_at is None


def test_default_handler_fails_closed_without_creating_alert(
    p01_db_session,
):
    task_id, _, organization_id = create_task_fixture(p01_db_session)

    processed = process_one_task(
        p01_db_session,
        worker_id="policy-gate-worker",
    )

    assert processed is True

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "failed"
    assert task.last_error == "EscalationPolicyNotApproved"
    assert task.locked_by is None

    alert_count = p01_db_session.scalar(
        select(EscalationAlert).where(
            EscalationAlert.organization_id == organization_id,
        ).with_only_columns(
            __import__("sqlalchemy").func.count()
        )
    )
    assert alert_count == 0

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action == "obligation.escalation_task.failed",
        )
    )
    assert audit is not None
    assert audit.evidence["retryable"] is False



def test_process_one_task_schedules_retry_after_transient_handler_failure(
    p01_db_session,
):
    task_id, _, _ = create_task_fixture(p01_db_session)

    def transient_handler(task):
        raise RuntimeError("simulated transient failure")

    processed = process_one_task(
        p01_db_session,
        worker_id="transient-handler-worker",
        handler=transient_handler,
    )

    assert processed is True

    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "queued"
    assert task.attempts == 1
    assert task.last_error == "RuntimeError"
    assert task.locked_by is None
    assert task.available_at > datetime.now(timezone.utc)

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action
            == "obligation.escalation_task.retry_scheduled",
        )
    )
    assert audit is not None
    assert audit.evidence["retryable"] is True


def test_worker_interruption_after_alert_persistence_recovers_without_duplicate(
    p01_db_session,
):
    from app.services.p05_escalation_service import P05EscalationService

    task_id, manager_id, organization_id = create_task_fixture(p01_db_session)

    task = p01_db_session.get(EscalationTask, task_id)
    obligation = p01_db_session.get(Obligation, task.obligation_id)

    # Deterministic synthetic trigger: overdue by 30 minutes.
    original_due_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    obligation.due_at = original_due_at
    p01_db_session.commit()

    def persist_in_app_alert(task):
        manager = p01_db_session.get(AppUser, task.triggered_by_user_id)
        return P05EscalationService.create_alert(
            db=p01_db_session,
            manager=manager,
            obligation_id=task.obligation_id,
            level=task.level,
            recipient_user_id=task.recipient_user_id,
            payload=task.payload,
        )

    # Worker A claims the task and persists the alert.
    claimed_id = claim_task(
        p01_db_session,
        worker_id="interrupted-worker",
        lease_seconds=1,
    )
    assert claimed_id == task_id

    task = p01_db_session.get(EscalationTask, task_id)
    first_alert = persist_in_app_alert(task)
    first_alert_id = first_alert.id

    # Simulate a process crash after alert commit but before complete_task.
    task = p01_db_session.get(EscalationTask, task_id)
    assert task.status == "running"
    assert task.locked_by == "interrupted-worker"
    task.locked_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    p01_db_session.commit()

    # Worker B recovers the expired lease and retries the same logical alert.
    processed = process_one_task(
        p01_db_session,
        worker_id="replacement-worker",
        handler=persist_in_app_alert,
        lease_seconds=1,
    )
    assert processed is True

    recovered_task = p01_db_session.get(EscalationTask, task_id)
    assert recovered_task.status == "completed"
    assert recovered_task.attempts == 2
    assert recovered_task.locked_by is None
    assert recovered_task.completed_at is not None

    alerts = p01_db_session.scalars(
        select(EscalationAlert).where(
            EscalationAlert.organization_id == organization_id,
            EscalationAlert.obligation_id == obligation.id,
            EscalationAlert.obligation_revision == task.obligation_revision,
            EscalationAlert.level == task.level,
        )
    ).all()
    assert len(alerts) == 1
    assert alerts[0].id == first_alert_id
    assert alerts[0].recipient_user_id == task.recipient_user_id

    persisted_obligation = p01_db_session.get(Obligation, obligation.id)
    assert persisted_obligation.due_at == original_due_at

    recovery_audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(task_id),
            AuditEvent.action == "obligation.escalation_task.claimed",
            AuditEvent.evidence["worker_id"].astext == "replacement-worker",
        )
    )
    assert recovery_audit is not None
    assert recovery_audit.evidence["recovered_expired_lease"] is True

    alert_audits = p01_db_session.scalars(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(first_alert_id),
            AuditEvent.action == "obligation.escalation.created",
        )
    ).all()
    assert len(alert_audits) == 1


def test_run_worker_rejects_nonpositive_lease_without_database_access():
    with pytest.raises(ValueError, match="lease_seconds"):
        run_worker(once=True, lease_seconds=0)

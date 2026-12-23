from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.db.session import get_db
from app.main import app
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.security.authentication import hash_access_token
from app.services.obligation_service import ObligationService
from app.services.persistence_service import PersistenceService


def create_scope(db, name):
    organization = Organization(name=name, slug=name.lower().replace(" ", "-"))
    db.add(organization)
    db.flush()

    team = Team(organization_id=organization.id, name=f"{name} Team")
    db.add(team)
    db.flush()
    return organization, team


def create_user(db, organization, team, username, role="rep"):
    token = f"p05-api-token-{username}"
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username=username,
        role=role,
        token_hash=hash_access_token(token),
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, token


def create_obligation(db, user, suffix, due_at=None):
    lead_request = P01LeadCreateRequest(
        lead_id=f"P05-API-{suffix}",
        source="p05_api_test",
        declared_need="P05 manager test",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key=f"p05-lead-{suffix}",
    )
    created_lead = PersistenceService.create_lead(
        db=db,
        user=user,
        request=lead_request,
    )
    lead = db.get(ScopedLead, created_lead.lead_id)

    obligation_request = P01ObligationCreateRequest(
        lead_id=lead.id,
        kind="initial",
        logical_sequence=1,
        due_at=due_at or datetime.now(timezone.utc) + timedelta(hours=2),
        calendar_id="P05-TEST-CALENDAR",
        policy_version="P05-TEST-POLICY-1",
        idempotency_key=f"p05-obligation-{suffix}",
    )
    created = ObligationService.create(db, user, obligation_request)
    obligation = db.get(Obligation, created.obligation_id)
    db.flush()
    return lead, obligation


@pytest.fixture
def api_client(p01_db_session):
    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_manager_routes_require_authentication(api_client):
    assert api_client.get("/api/v1/manager/queues/unassigned").status_code == 401


def test_representative_cannot_access_manager_workspace(api_client, p01_db_session):
    organization, team = create_scope(p01_db_session, "P05 Role Org")
    _, token = create_user(
        p01_db_session, organization, team, "p05-role-rep", role="rep"
    )

    response = api_client.get(
        "/api/v1/manager/queues/unassigned",
        headers=auth(token),
    )
    assert response.status_code == 403


def test_manager_queues_are_team_scoped(api_client, p01_db_session):
    organization, team_a = create_scope(p01_db_session, "P05 Queue Org")
    team_b = Team(organization_id=organization.id, name="Other Team")
    p01_db_session.add(team_b)
    p01_db_session.flush()

    manager, manager_token = create_user(
        p01_db_session, organization, team_a, "p05-queue-manager", "manager"
    )
    rep_a, _ = create_user(
        p01_db_session, organization, team_a, "p05-queue-rep-a"
    )
    rep_b, _ = create_user(
        p01_db_session, organization, team_b, "p05-queue-rep-b"
    )

    _, unassigned = create_obligation(p01_db_session, manager, "UNASSIGNED")
    _, overdue = create_obligation(
        p01_db_session,
        manager,
        "OVERDUE",
        datetime.now(timezone.utc) - timedelta(hours=1),
    )
    _, other_team = create_obligation(p01_db_session, rep_b, "OTHER-TEAM")
    other_team.assigned_user_id = None

    p01_db_session.commit()

    response = api_client.get(
        "/api/v1/manager/queues/unassigned",
        headers=auth(manager_token),
    )
    assert response.status_code == 200
    ids = {item["obligation_id"] for item in response.json()}
    assert str(unassigned.id) in ids
    assert str(overdue.id) in ids
    assert str(other_team.id) not in ids

    response = api_client.get(
        "/api/v1/manager/queues/overdue",
        headers=auth(manager_token),
    )
    assert response.status_code == 200
    overdue_ids = {item["obligation_id"] for item in response.json()}
    assert str(overdue.id) in overdue_ids
    assert str(unassigned.id) not in overdue_ids

    reps_response = api_client.get(
        "/api/v1/manager/team-representatives",
        headers=auth(manager_token),
    )
    assert reps_response.status_code == 200
    assert {item["user_id"] for item in reps_response.json()} == {str(rep_a.id)}


def test_reassignment_preserves_deadline_and_policy_and_is_idempotent(
    api_client, p01_db_session
):
    organization, team = create_scope(p01_db_session, "P05 Reassign Org")
    manager, manager_token = create_user(
        p01_db_session, organization, team, "p05-reassign-manager", "manager"
    )
    rep, _ = create_user(
        p01_db_session, organization, team, "p05-reassign-rep"
    )
    _, obligation = create_obligation(p01_db_session, manager, "REASSIGN")

    original_due_at = obligation.due_at
    original_calendar_id = obligation.calendar_id
    original_calendar_version = obligation.calendar_version
    original_policy_id = obligation.policy_id
    original_policy_version = obligation.policy_version
    original_version = obligation.row_version
    obligation_id = obligation.id
    rep_id = rep.id
    p01_db_session.commit()

    payload = {
        "assigned_user_id": str(rep_id),
        "expected_row_version": original_version,
        "idempotency_key": "p05-reassign-once",
    }

    response = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/reassign",
        json=payload,
        headers=auth(manager_token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["assigned_user_id"] == str(rep_id)
    assert body["row_version"] == original_version + 1
    assert datetime.fromisoformat(body["due_at"]) == original_due_at

    persisted = p01_db_session.get(Obligation, obligation_id)
    assert persisted.assigned_user_id == rep_id
    assert persisted.due_at == original_due_at
    assert persisted.calendar_id == original_calendar_id
    assert persisted.calendar_version == original_calendar_version
    assert persisted.policy_id == original_policy_id
    assert persisted.policy_version == original_policy_version

    retry = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/reassign",
        json=payload,
        headers=auth(manager_token),
    )
    assert retry.status_code == 200
    assert retry.json() == body


def test_reassignment_rejects_stale_version(api_client, p01_db_session):
    organization, team = create_scope(p01_db_session, "P05 Stale Org")
    manager, manager_token = create_user(
        p01_db_session, organization, team, "p05-stale-manager", "manager"
    )
    rep, _ = create_user(p01_db_session, organization, team, "p05-stale-rep")
    _, obligation = create_obligation(p01_db_session, manager, "STALE")
    obligation_id = obligation.id
    p01_db_session.commit()

    response = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/reassign",
        json={
            "assigned_user_id": str(rep.id),
            "expected_row_version": obligation.row_version + 10,
            "idempotency_key": "p05-stale-key",
        },
        headers=auth(manager_token),
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "STALE_UPDATE"


def test_out_of_scope_reassignment_is_denied_and_audited(
    api_client, p01_db_session
):
    organization, team_a = create_scope(p01_db_session, "P05 Scope Org")
    team_b = Team(organization_id=organization.id, name="P05 Other Team")
    p01_db_session.add(team_b)
    p01_db_session.flush()

    manager, manager_token = create_user(
        p01_db_session, organization, team_a, "p05-scope-manager", "manager"
    )
    rep_b, _ = create_user(
        p01_db_session, organization, team_b, "p05-scope-rep"
    )
    _, target = create_obligation(p01_db_session, rep_b, "SCOPE")
    target_id = target.id
    p01_db_session.commit()

    response = api_client.post(
        f"/api/v1/manager/obligations/{target_id}/reassign",
        json={
            "assigned_user_id": str(rep_b.id),
            "expected_row_version": target.row_version,
            "idempotency_key": "p05-out-of-scope",
        },
        headers=auth(manager_token),
    )
    assert response.status_code == 404

    persisted = p01_db_session.get(Obligation, target_id)
    assert persisted.assigned_user_id is None

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.actor_id == manager.id,
            AuditEvent.action == "obligation.reassignment.denied",
            AuditEvent.entity_id == str(target_id),
        )
    )
    assert audit is not None
    assert audit.team_id == team_a.id
    assert audit.evidence["reason"] == "OUT_OF_SCOPE_OR_NOT_FOUND"


def test_two_managers_racing_to_assign_same_obligation(
    p01_db_session,
    p01_test_engine,
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from fastapi import HTTPException
    from sqlalchemy.orm import Session

    from app.db.models.actions import ActionEvent
    from app.models.p05_api import P05ReassignmentRequest
    from app.services.p05_manager_service import P05ManagerService

    organization, team = create_scope(p01_db_session, "P05 Race Org")

    manager_a, _ = create_user(
        p01_db_session, organization, team, "p05-race-manager-a", "manager"
    )
    manager_b, _ = create_user(
        p01_db_session, organization, team, "p05-race-manager-b", "manager"
    )
    rep_a, _ = create_user(
        p01_db_session, organization, team, "p05-race-rep-a"
    )
    rep_b, _ = create_user(
        p01_db_session, organization, team, "p05-race-rep-b"
    )

    _, obligation = create_obligation(
        p01_db_session, manager_a, "RACE"
    )

    obligation_id = obligation.id
    expected_version = obligation.row_version
    manager_a_id = manager_a.id
    manager_b_id = manager_b.id
    rep_a_id = rep_a.id
    rep_b_id = rep_b.id

    p01_db_session.commit()

    barrier = Barrier(2)

    def attempt(manager_id, recipient_id, key):
        with Session(
            bind=p01_test_engine,
            autoflush=False,
            expire_on_commit=False,
        ) as session:
            manager = session.get(AppUser, manager_id)
            request = P05ReassignmentRequest(
                assigned_user_id=recipient_id,
                expected_row_version=expected_version,
                idempotency_key=key,
            )

            barrier.wait(timeout=10)

            try:
                P05ManagerService.reassign(
                    session,
                    manager,
                    obligation_id,
                    request,
                )
                return "success"
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(
                attempt,
                manager_a_id,
                rep_a_id,
                "p05-race-manager-a",
            ),
            executor.submit(
                attempt,
                manager_b_id,
                rep_b_id,
                "p05-race-manager-b",
            ),
        ]
        outcomes = [future.result(timeout=30) for future in futures]

    assert outcomes.count("success") == 1
    assert outcomes.count(409) == 1

    p01_db_session.expire_all()
    persisted = p01_db_session.get(Obligation, obligation_id)

    assert persisted.assigned_user_id in {rep_a_id, rep_b_id}
    assert persisted.row_version == expected_version + 1

    events = p01_db_session.scalars(
        select(ActionEvent).where(
            ActionEvent.obligation_id == obligation_id,
            ActionEvent.action_type == "reassignment",
        )
    ).all()

    assert len(events) == 1



def test_synthetic_escalation_service_creation_is_durable_idempotent_and_scoped(
    api_client, p01_db_session
):
    from datetime import datetime, timedelta, timezone
    from fastapi import HTTPException
    from app.db.models.manager import EscalationAlert
    from app.services.p05_escalation_service import P05EscalationService

    organization, team = create_scope(
        p01_db_session, "P05 Synthetic Escalation Org"
    )
    manager, manager_token = create_user(
        p01_db_session,
        organization,
        team,
        "p05-escalation-initiator",
        "manager",
    )
    recipient, _ = create_user(
        p01_db_session,
        organization,
        team,
        "p05-escalation-recipient",
        "manager",
    )
    _, obligation = create_obligation(
        p01_db_session, manager, "ESC_SYNTHETIC"
    )

    original_due_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    obligation.due_at = original_due_at
    p01_db_session.commit()

    # Public API remains blocked until customer policy is approved.
    api_response = api_client.post(
        f"/api/v1/manager/obligations/{obligation.id}/escalations",
        json={
            "level": "SYNTHETIC_LEVEL_1",
            "recipient_user_id": str(recipient.id),
            "payload": {"test_fixture": True},
        },
        headers=auth(manager_token),
    )
    assert api_response.status_code == 409, api_response.text

    # Isolated synthetic validation exercises the service directly.
    alert = P05EscalationService.create_alert(
        p01_db_session,
        manager,
        obligation.id,
        "SYNTHETIC_LEVEL_1",
        recipient.id,
        {
            "test_fixture": True,
            "trigger": "synthetic_overdue",
        },
    )
    alert_id = alert.id

    assert alert.status == "pending"
    assert alert.recipient_user_id == recipient.id
    assert alert.payload["test_fixture"] is True

    # Same logical request returns the existing alert.
    replay = P05EscalationService.create_alert(
        p01_db_session,
        manager,
        obligation.id,
        "SYNTHETIC_LEVEL_1",
        recipient.id,
        {
            "test_fixture": True,
            "trigger": "synthetic_overdue",
        },
    )
    assert replay.id == alert_id

    # Conflicting recipient cannot reuse the same logical alert identity.
    try:
        P05EscalationService.create_alert(
            p01_db_session,
            manager,
            obligation.id,
            "SYNTHETIC_LEVEL_1",
            manager.id,
            {
                "test_fixture": True,
                "trigger": "synthetic_overdue",
            },
        )
        raise AssertionError("Conflicting alert identity was accepted.")
    except HTTPException as exc:
        assert exc.status_code == 409

    p01_db_session.expire_all()
    persisted_obligation = p01_db_session.get(Obligation, obligation.id)
    assert persisted_obligation.due_at == original_due_at

    alerts = p01_db_session.scalars(
        select(EscalationAlert).where(
            EscalationAlert.organization_id == organization.id,
            EscalationAlert.obligation_id == obligation.id,
        )
    ).all()
    assert len(alerts) == 1
    assert alerts[0].id == alert_id
    assert alerts[0].recipient_user_id == recipient.id
    assert alerts[0].status == "pending"

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(alert_id),
            AuditEvent.action == "obligation.escalation.created",
        )
    )
    assert audit is not None
    assert audit.evidence["trigger_condition"] == "SYNTHETIC_OVERDUE"
    assert audit.evidence["original_deadline_preserved"] is True

    # A future-due obligation does not satisfy the synthetic trigger.
    _, future_obligation = create_obligation(
        p01_db_session, manager, "ESC_NOT_OVERDUE"
    )
    p01_db_session.commit()

    try:
        P05EscalationService.create_alert(
            p01_db_session,
            manager,
            future_obligation.id,
            "SYNTHETIC_LEVEL_1",
            recipient.id,
            {"test_fixture": True},
        )
        raise AssertionError("A future-due obligation was escalated.")
    except HTTPException as exc:
        assert exc.status_code == 409


def test_manager_deferral_persists_idempotently_and_preserves_original_deadline(
    api_client, p01_db_session
):
    from app.db.models.manager import ObligationDeferral

    organization, team = create_scope(
        p01_db_session, "P05 Deferral Success Org"
    )
    manager, manager_token = create_user(
        p01_db_session,
        organization,
        team,
        "p05-deferral-success-manager",
        "manager",
    )
    _, obligation = create_obligation(
        p01_db_session, manager, "DEFERRAL_SUCCESS"
    )

    original_due_at = obligation.due_at
    original_row_version = obligation.row_version
    original_calendar_id = obligation.calendar_id
    original_calendar_version = obligation.calendar_version
    original_policy_id = obligation.policy_id
    original_policy_version = obligation.policy_version
    obligation_id = str(obligation.id)

    deferred_until = original_due_at + timedelta(hours=1)
    request_payload = {
        "deferred_until": deferred_until.isoformat(),
        "reason": "Synthetic P05 validation deferral",
        "expected_row_version": original_row_version,
        "idempotency_key": "p05-deferral-success-once",
    }
    p01_db_session.commit()

    response = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/defer",
        json=request_payload,
        headers=auth(manager_token),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["obligation_id"] == obligation_id
    assert body["reason"] == request_payload["reason"]
    assert body["row_version"] == original_row_version

    p01_db_session.expire_all()
    persisted = p01_db_session.get(Obligation, obligation.id)

    assert persisted.due_at == original_due_at
    assert persisted.row_version == original_row_version + 1
    assert persisted.calendar_id == original_calendar_id
    assert persisted.calendar_version == original_calendar_version
    assert persisted.policy_id == original_policy_id
    assert persisted.policy_version == original_policy_version

    decisions = p01_db_session.scalars(
        select(ObligationDeferral).where(
            ObligationDeferral.organization_id == organization.id,
            ObligationDeferral.obligation_id == obligation.id,
        )
    ).all()
    assert len(decisions) == 1
    assert decisions[0].previous_due_at == original_due_at
    assert decisions[0].deferred_until == deferred_until
    assert decisions[0].reason == request_payload["reason"]
    assert decisions[0].actor_id == manager.id

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == body["id"],
            AuditEvent.action == "obligation.deferral.created",
        )
    )
    assert audit is not None
    assert audit.evidence["deadline_mutated"] is False
    assert audit.evidence["policy_version"] == original_policy_version

    retry = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/defer",
        json=request_payload,
        headers=auth(manager_token),
    )
    assert retry.status_code == 200, retry.text
    assert retry.json()["id"] == body["id"]

    conflict_payload = {
        **request_payload,
        "reason": "Conflicting reuse of the same key",
    }
    conflict = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/defer",
        json=conflict_payload,
        headers=auth(manager_token),
    )
    assert conflict.status_code == 409

    stale_payload = {
        **request_payload,
        "idempotency_key": "p05-deferral-stale-version",
    }
    stale = api_client.post(
        f"/api/v1/manager/obligations/{obligation_id}/defer",
        json=stale_payload,
        headers=auth(manager_token),
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "STALE_UPDATE"

    assert p01_db_session.query(ObligationDeferral).filter_by(
        organization_id=organization.id,
        obligation_id=obligation.id,
    ).count() == 1


def test_out_of_scope_deferral_is_denied_and_audited(
    api_client, p01_db_session
):
    organization, team_a = create_scope(
        p01_db_session, "P05 Deferral Scope Org"
    )
    team_b = Team(organization_id=organization.id, name="P05 Deferral Other Team")
    p01_db_session.add(team_b)
    p01_db_session.flush()

    manager, manager_token = create_user(
        p01_db_session,
        organization,
        team_a,
        "p05-deferral-scope-manager",
        "manager",
    )
    rep_b, _ = create_user(
        p01_db_session,
        organization,
        team_b,
        "p05-deferral-scope-rep",
    )
    _, target = create_obligation(
        p01_db_session, rep_b, "DEFERRAL_SCOPE"
    )

    target_id = target.id
    original_due_at = target.due_at
    original_row_version = target.row_version
    p01_db_session.commit()

    response = api_client.post(
        f"/api/v1/manager/obligations/{target_id}/defer",
        json={
            "deferred_until": (
                datetime.now(timezone.utc) + timedelta(days=1)
            ).isoformat(),
            "reason": "Out-of-scope deferral attempt",
            "expected_row_version": original_row_version,
            "idempotency_key": "p05-out-of-scope-deferral",
        },
        headers=auth(manager_token),
    )

    assert response.status_code == 404

    p01_db_session.expire_all()
    persisted = p01_db_session.get(Obligation, target_id)
    assert persisted.due_at == original_due_at
    assert persisted.row_version == original_row_version

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.actor_id == manager.id,
            AuditEvent.action == "obligation.deferral.denied",
            AuditEvent.entity_id == str(target_id),
        )
    )
    assert audit is not None
    assert audit.team_id == team_a.id
    assert audit.evidence["reason"] == "OUT_OF_SCOPE_OR_NOT_FOUND"

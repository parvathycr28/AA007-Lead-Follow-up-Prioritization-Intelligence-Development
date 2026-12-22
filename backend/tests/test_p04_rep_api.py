from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.runs import WorkflowRun
from app.db.session import get_db
from app.db.models.tenancy import Organization, Team
from app.main import app
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.security.authentication import hash_access_token
from app.services.obligation_service import ObligationService
from app.services.persistence_service import PersistenceService
from app.db.models.obligations import Obligation


def create_scope(db, name):
    organization = Organization(name=name, slug=name.lower().replace(" ", "-"))
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name=f"{name} Team",
    )
    db.add(team)
    db.flush()
    return organization, team


def create_user(db, organization, team, username, role="rep"):
    token = f"p04-api-token-{username}"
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


def create_lead_and_obligation(db, user, suffix, assigned=True):
    lead_request = P01LeadCreateRequest(
        lead_id=f"P04-API-{suffix}",
        source="p04_api_test",
        declared_need="API test requirement",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key=f"p04-api-lead-{suffix}",
    )
    created_lead = PersistenceService.create_lead(
        db=db,
        user=user,
        request=lead_request,
    )

    lead = db.get(ScopedLead, created_lead.lead_id)
    if lead is None:
        raise AssertionError("Created lead was not persisted.")

    obligation_request = P01ObligationCreateRequest(
        lead_id=lead.id,
        kind="initial",
        logical_sequence=1,
        due_at=datetime.now(timezone.utc) + timedelta(hours=2),
        calendar_id="P04-API-CALENDAR",
        policy_version="P04-API-POLICY-1",
        idempotency_key=f"p04-api-obligation-{suffix}",
    )
    created_obligation = ObligationService.create(
        db,
        user,
        obligation_request,
    )

    obligation = db.get(Obligation, created_obligation.obligation_id)
    if assigned:
        obligation.assigned_user_id = user.id

    db.flush()
    return lead, obligation


def create_workflow_run(db, lead, eligible=True):
    run = WorkflowRun(
        organization_id=lead.organization_id,
        team_id=lead.team_id,
        lead_id=lead.id,
        as_of=datetime.now(timezone.utc),
        engine_version="p04-api-test-engine",
        policy_version="p04-api-test-policy",
        eligible=eligible,
        recommendation="FOLLOW_UP_NOW",
        score=75,
        reason_codes=[] if eligible else ["OUTREACH_SUPPRESSED"],
        input_snapshot={"test": True},
        decision_snapshot={"recommendation": "FOLLOW_UP_NOW"},
    )
    db.add(run)
    db.flush()
    return run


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


def test_rep_queue_requires_authentication(api_client):
    response = api_client.get("/api/v1/rep/queue")
    assert response.status_code == 401


def test_rep_queue_only_returns_assigned_eligible_obligations(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Queue API Org"
    )
    user, token = create_user(
        p01_db_session, organization, team, "p04-queue-rep"
    )

    assigned_lead, assigned_obligation = create_lead_and_obligation(
        p01_db_session, user, "ASSIGNED", assigned=True
    )
    create_workflow_run(p01_db_session, assigned_lead, eligible=True)

    unassigned_lead, _ = create_lead_and_obligation(
        p01_db_session, user, "UNASSIGNED", assigned=False
    )
    create_workflow_run(p01_db_session, unassigned_lead, eligible=True)

    ineligible_lead, ineligible_obligation = create_lead_and_obligation(
        p01_db_session, user, "INELIGIBLE", assigned=True
    )
    create_workflow_run(p01_db_session, ineligible_lead, eligible=False)

    p01_db_session.commit()

    response = api_client.get(
        "/api/v1/rep/queue",
        headers=auth(token),
    )

    assert response.status_code == 200
    queue_items = response.json()
    returned_ids = {item["obligation_id"] for item in queue_items}

    assert str(assigned_obligation.id) in returned_ids
    assigned_item = next(
        item for item in queue_items
        if item["obligation_id"] == str(assigned_obligation.id)
    )
    assert assigned_item["lead_id"] == str(assigned_lead.id)
    assert assigned_item["external_lead_id"] == assigned_lead.lead_id
    assert str(ineligible_obligation.id) not in returned_ids


def test_rep_can_read_assigned_lead_detail(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Detail API Org"
    )
    user, token = create_user(
        p01_db_session, organization, team, "p04-detail-rep"
    )

    lead, obligation = create_lead_and_obligation(
        p01_db_session, user, "DETAIL", assigned=True
    )
    create_workflow_run(p01_db_session, lead, eligible=True)
    p01_db_session.commit()

    response = api_client.get(
        f"/api/v1/rep/leads/{lead.id}",
        headers=auth(token),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["lead_id"] == str(lead.id)
    assert body["external_lead_id"] == lead.lead_id
    assert body["eligibility"]["eligible"] is True

    context = body["lead_context"]
    assert context["external_lead_id"] == "P04-API-DETAIL"
    assert context["source"] == "p04_api_test"
    assert context["stage"] == "new"
    assert context["declared_need"] == "API test requirement"
    assert context["contact_available"] is True
    assert context["pending_follow_up"] is False
    assert context["received_at"] is not None

    assert body["obligation"]["obligation_id"] == str(obligation.id)
    assert body["action_history"] == []


def test_rep_cannot_read_another_reps_unassigned_lead(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Assignment API Org"
    )
    owner, _ = create_user(
        p01_db_session, organization, team, "p04-owner-rep"
    )
    other_rep, other_token = create_user(
        p01_db_session, organization, team, "p04-other-rep"
    )

    lead, _ = create_lead_and_obligation(
        p01_db_session, owner, "OTHER-OWNER", assigned=True
    )
    create_workflow_run(p01_db_session, lead, eligible=True)
    p01_db_session.commit()

    response = api_client.get(
        f"/api/v1/rep/leads/{lead.id}",
        headers=auth(other_token),
    )

    assert response.status_code == 404


def test_non_rep_cannot_access_rep_queue(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Role API Org"
    )
    manager, token = create_user(
        p01_db_session, organization, team, "p04-manager", role="manager"
    )

    response = api_client.get(
        "/api/v1/rep/queue",
        headers=auth(token),
    )

    assert response.status_code == 403


def test_rep_lead_detail_returns_recorded_action_history(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Action History API Org"
    )
    user, token = create_user(
        p01_db_session, organization, team, "p04-history-rep"
    )

    lead, obligation = create_lead_and_obligation(
        p01_db_session, user, "HISTORY", assigned=True
    )
    create_workflow_run(p01_db_session, lead, eligible=True)
    p01_db_session.commit()

    action_response = api_client.post(
        f"/api/v1/rep/obligations/{obligation.id}/actions",
        headers=auth(token),
        json={
            "action_type": "attempt",
            "outcome": "connected",
            "channel": "phone",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "expected_row_version": 1,
            "idempotency_key": "p04-history-attempt-1",
            "evidence": {"test_reference": "history-check"},
        },
    )

    assert action_response.status_code == 200
    action_body = action_response.json()

    detail_response = api_client.get(
        f"/api/v1/rep/leads/{lead.id}",
        headers=auth(token),
    )

    assert detail_response.status_code == 200
    history = detail_response.json()["action_history"]

    assert len(history) == 1
    assert history[0]["action_event_id"] == action_body["action_event_id"]
    assert history[0]["obligation_id"] == str(obligation.id)
    assert history[0]["action_type"] == "attempt"
    assert history[0]["outcome"] == "connected"

    response_action = api_client.post(
        f"/api/v1/rep/obligations/{obligation.id}/actions",
        headers=auth(token),
        json={
            "action_type": "response",
            "outcome": "qualified_response",
            "channel": "phone",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "expected_row_version": 2,
            "idempotency_key": "p04-history-qualified-response-1",
            "qualifies_as_response": True,
        },
    )

    assert response_action.status_code == 200

    resolved_detail = api_client.get(
        f"/api/v1/rep/leads/{lead.id}",
        headers=auth(token),
    )

    assert resolved_detail.status_code == 200
    resolved_body = resolved_detail.json()
    assert resolved_body["obligation"]["status"] == "resolved"

    resolved_history = resolved_body["action_history"]
    assert len(resolved_history) == 2
    assert resolved_history[1]["action_type"] == "response"
    assert resolved_history[1]["outcome"] == "qualified_response"


def test_held_obligation_is_visible_but_not_actionable(
    api_client,
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Held Visibility Org"
    )
    user, token = create_user(
        p01_db_session, organization, team, "p04-held-visibility"
    )
    lead, obligation = create_lead_and_obligation(
        p01_db_session, user, "HELD-VISIBILITY", assigned=True
    )
    create_workflow_run(p01_db_session, lead, eligible=True)

    obligation.status = "held"
    p01_db_session.commit()

    headers = auth(token)

    queue_response = api_client.get(
        "/api/v1/rep/queue",
        headers=headers,
    )
    assert queue_response.status_code == 200
    held_item = next(
        item for item in queue_response.json()
        if item["obligation_id"] == str(obligation.id)
    )
    assert held_item["status"] == "held"

    detail_response = api_client.get(
        f"/api/v1/rep/leads/{lead.id}",
        headers=headers,
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["obligation"]["status"] == "held"

    action_response = api_client.post(
        f"/api/v1/rep/obligations/{obligation.id}/actions",
        headers=headers,
        json={
            "action_type": "attempt",
            "outcome": "attempted",
            "channel": "phone",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "expected_row_version": obligation.row_version,
            "idempotency_key": "p04-held-action-rejected",
        },
    )

    assert action_response.status_code == 409
    p01_db_session.refresh(obligation)
    assert obligation.status == "held"
    assert obligation.row_version == 1

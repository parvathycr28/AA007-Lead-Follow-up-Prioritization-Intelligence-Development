from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.main import app
from app.db.session import get_db
from app.security.authentication import hash_access_token


def create_org_team(db, name, slug):
    organization = Organization(name=name, slug=slug)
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
    token = f"p01-api-token-{username}"

    user = AppUser(
        organization_id=organization.id,
        team_id=team.id if team else None,
        username=username,
        role=role,
        token_hash=hash_access_token(token),
        is_active=True,
    )
    db.add(user)
    db.flush()

    return user, token


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def lead_payload(lead_id, key, team_id=None):
    payload = {
        "lead_id": lead_id,
        "source": "api-integration-test",
        "declared_need": "Test requirement",
        "stage": "new",
        "contact_available": True,
        "pending_follow_up": False,
        "idempotency_key": key,
    }

    if team_id is not None:
        payload["team_id"] = str(team_id)

    return payload


@pytest.fixture
def api_client(p01_db_session):
    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def test_p01_api_requires_authentication(api_client):
    assert api_client.get("/api/v1/leads/export").status_code == 401

    assert api_client.get(
        "/api/v1/leads/00000000-0000-0000-0000-000000000001"
    ).status_code == 401

    assert api_client.post(
        "/api/v1/leads",
        json=lead_payload("UNAUTH-001", "unauth-lead"),
    ).status_code == 401

    assert api_client.post(
        "/api/v1/obligations",
        json={
            "lead_id": "00000000-0000-0000-0000-000000000001",
            "kind": "initial",
            "logical_sequence": 1,
            "due_at": (
                datetime.now(timezone.utc) + timedelta(hours=1)
            ).isoformat(),
            "calendar_id": "TEST-CALENDAR",
            "policy_version": "TEST-POLICY",
            "idempotency_key": "unauth-obligation",
        },
    ).status_code == 401


def test_rep_and_manager_are_limited_to_their_team(api_client, p01_db_session):
    organization, team_a = create_org_team(
        p01_db_session,
        "API Team Scope Organization",
        "api-team-scope-org",
    )

    team_b = Team(
        organization_id=organization.id,
        name="API Other Team",
    )
    p01_db_session.add(team_b)
    p01_db_session.flush()

    rep, rep_token = create_user(
        p01_db_session,
        organization,
        team_a,
        "api-scope-rep",
    )
    manager, manager_token = create_user(
        p01_db_session,
        organization,
        team_a,
        "api-scope-manager",
        "manager",
    )
    other_rep, other_token = create_user(
        p01_db_session,
        organization,
        team_b,
        "api-other-team-rep",
    )

    p01_db_session.commit()

    own_response = api_client.post(
        "/api/v1/leads",
        headers=auth(rep_token),
        json=lead_payload("TEAM-OWN-001", "api-team-own"),
    )
    assert own_response.status_code == 202, own_response.text
    own_lead = own_response.json()

    other_response = api_client.post(
        "/api/v1/leads",
        headers=auth(other_token),
        json=lead_payload("TEAM-OTHER-001", "api-team-other"),
    )
    assert other_response.status_code == 202, other_response.text
    other_lead = other_response.json()

    # Representatives and managers cannot create for another team.
    denied_create = api_client.post(
        "/api/v1/leads",
        headers=auth(rep_token),
        json=lead_payload(
            "TEAM-FORBIDDEN-001",
            "api-team-forbidden",
            team_id=team_b.id,
        ),
    )
    assert denied_create.status_code == 404

    # Both roles can read their own team's lead.
    assert api_client.get(
        f"/api/v1/leads/{own_lead['lead_id']}",
        headers=auth(rep_token),
    ).status_code == 200

    assert api_client.get(
        f"/api/v1/leads/{own_lead['lead_id']}",
        headers=auth(manager_token),
    ).status_code == 200

    # Neither role can read another team's lead.
    assert api_client.get(
        f"/api/v1/leads/{other_lead['lead_id']}",
        headers=auth(rep_token),
    ).status_code == 404

    assert api_client.get(
        f"/api/v1/leads/{other_lead['lead_id']}",
        headers=auth(manager_token),
    ).status_code == 404

    # Team exports must not disclose the other team's lead.
    rep_export = api_client.get(
        "/api/v1/leads/export",
        headers=auth(rep_token),
    )
    assert rep_export.status_code == 200
    assert rep_export.json()["count"] == 1
    assert rep_export.json()["leads"][0]["external_lead_id"] == (
        "TEAM-OWN-001"
    )

    manager_export = api_client.get(
        "/api/v1/leads/export",
        headers=auth(manager_token),
    )
    assert manager_export.status_code == 200
    assert manager_export.json()["count"] == 1


def test_admin_can_access_organization_teams_but_not_other_org(
    api_client,
    p01_db_session,
):
    organization_a, team_a = create_org_team(
        p01_db_session,
        "API Admin Organization A",
        "api-admin-org-a",
    )
    organization_b, team_b = create_org_team(
        p01_db_session,
        "API Admin Organization B",
        "api-admin-org-b",
    )

    admin, admin_token = create_user(
        p01_db_session,
        organization_a,
        None,
        "api-admin-user",
        "admin",
    )
    rep_a, rep_a_token = create_user(
        p01_db_session,
        organization_a,
        team_a,
        "api-admin-org-a-rep",
    )
    rep_b, rep_b_token = create_user(
        p01_db_session,
        organization_b,
        team_b,
        "api-admin-org-b-rep",
    )

    p01_db_session.commit()

    lead_a_response = api_client.post(
        "/api/v1/leads",
        headers=auth(rep_a_token),
        json=lead_payload("ADMIN-LEAD-A", "admin-lead-a"),
    )
    assert lead_a_response.status_code == 202

    lead_b_response = api_client.post(
        "/api/v1/leads",
        headers=auth(rep_b_token),
        json=lead_payload("ADMIN-LEAD-B", "admin-lead-b"),
    )
    assert lead_b_response.status_code == 202

    # Admin can create a lead for a team in their own organization.
    admin_create = api_client.post(
        "/api/v1/leads",
        headers=auth(admin_token),
        json=lead_payload(
            "ADMIN-CREATED-LEAD",
            "admin-created-lead",
            team_id=team_a.id,
        ),
    )
    assert admin_create.status_code == 202, admin_create.text

    # Admin can read a lead in another team of their organization.
    assert api_client.get(
        f"/api/v1/leads/{lead_a_response.json()['lead_id']}",
        headers=auth(admin_token),
    ).status_code == 200

    # Admin cannot read a lead belonging to another organization.
    assert api_client.get(
        f"/api/v1/leads/{lead_b_response.json()['lead_id']}",
        headers=auth(admin_token),
    ).status_code == 404

    # Admin export is organization-wide, not global.
    admin_export = api_client.get(
        "/api/v1/leads/export",
        headers=auth(admin_token),
    )
    assert admin_export.status_code == 200
    assert admin_export.json()["count"] == 2

    assert {
        row["external_lead_id"]
        for row in admin_export.json()["leads"]
    } == {"ADMIN-LEAD-A", "ADMIN-CREATED-LEAD"}


def test_duplicate_external_lead_ids_do_not_cross_organizations(
    api_client,
    p01_db_session,
):
    organization_a, team_a = create_org_team(
        p01_db_session,
        "Duplicate ID Organization A",
        "api-duplicate-org-a",
    )
    organization_b, team_b = create_org_team(
        p01_db_session,
        "Duplicate ID Organization B",
        "api-duplicate-org-b",
    )

    user_a, token_a = create_user(
        p01_db_session,
        organization_a,
        team_a,
        "duplicate-id-user-a",
    )
    user_b, token_b = create_user(
        p01_db_session,
        organization_b,
        team_b,
        "duplicate-id-user-b",
    )

    p01_db_session.commit()

    response_a = api_client.post(
        "/api/v1/leads",
        headers=auth(token_a),
        json=lead_payload("DUPLICATE-EXT-001", "duplicate-org-a"),
    )
    response_b = api_client.post(
        "/api/v1/leads",
        headers=auth(token_b),
        json=lead_payload("DUPLICATE-EXT-001", "duplicate-org-b"),
    )

    assert response_a.status_code == 202, response_a.text
    assert response_b.status_code == 202, response_b.text

    lead_a = response_a.json()
    lead_b = response_b.json()

    assert lead_a["external_lead_id"] == lead_b["external_lead_id"]
    assert lead_a["lead_id"] != lead_b["lead_id"]

    # Each user can read their own internal record.
    assert api_client.get(
        f"/api/v1/leads/{lead_a['lead_id']}",
        headers=auth(token_a),
    ).status_code == 200

    assert api_client.get(
        f"/api/v1/leads/{lead_b['lead_id']}",
        headers=auth(token_b),
    ).status_code == 200

    # The other organization cannot read either internal record.
    assert api_client.get(
        f"/api/v1/leads/{lead_b['lead_id']}",
        headers=auth(token_a),
    ).status_code == 404

    assert api_client.get(
        f"/api/v1/leads/{lead_a['lead_id']}",
        headers=auth(token_b),
    ).status_code == 404

    export_a = api_client.get(
        "/api/v1/leads/export",
        headers=auth(token_a),
    )
    export_b = api_client.get(
        "/api/v1/leads/export",
        headers=auth(token_b),
    )

    assert export_a.status_code == 200
    assert export_b.status_code == 200
    assert export_a.json()["count"] == 1
    assert export_b.json()["count"] == 1

    # Each export contains only the caller's own organization record.
    assert export_a.json()["leads"][0]["lead_id"] == lead_a["lead_id"]
    assert export_b.json()["leads"][0]["lead_id"] == lead_b["lead_id"]


def test_obligation_api_create_read_and_scope(api_client, p01_db_session):
    organization_a, team_a = create_org_team(
        p01_db_session,
        "Obligation API Organization A",
        "obligation-api-org-a",
    )
    organization_b, team_b = create_org_team(
        p01_db_session,
        "Obligation API Organization B",
        "obligation-api-org-b",
    )

    user_a, token_a = create_user(
        p01_db_session,
        organization_a,
        team_a,
        "obligation-api-user-a",
    )
    user_b, token_b = create_user(
        p01_db_session,
        organization_b,
        team_b,
        "obligation-api-user-b",
    )

    p01_db_session.commit()

    lead_a = api_client.post(
        "/api/v1/leads",
        headers=auth(token_a),
        json=lead_payload("OBL-API-DUPLICATE", "obl-api-lead-a"),
    )
    lead_b = api_client.post(
        "/api/v1/leads",
        headers=auth(token_b),
        json=lead_payload("OBL-API-DUPLICATE", "obl-api-lead-b"),
    )

    assert lead_a.status_code == 202
    assert lead_b.status_code == 202

    due_at = (
        datetime.now(timezone.utc) + timedelta(hours=3)
    ).isoformat()

    obligation_response = api_client.post(
        "/api/v1/obligations",
        headers=auth(token_b),
        json={
            "lead_id": lead_b.json()["lead_id"],
            "kind": "initial",
            "logical_sequence": 1,
            "due_at": due_at,
            "calendar_id": "API-TEST-CALENDAR",
            "policy_version": "API-TEST-POLICY-1",
            "idempotency_key": "api-obligation-create-b",
        },
    )

    assert obligation_response.status_code == 201, (
        obligation_response.text
    )

    obligation = obligation_response.json()
    obligation_id = obligation["obligation_id"]

    assert api_client.get(
        f"/api/v1/obligations/{obligation_id}",
        headers=auth(token_b),
    ).status_code == 200

    # Another organization cannot read the obligation or create
    # an obligation against the other organization's lead.
    assert api_client.get(
        f"/api/v1/obligations/{obligation_id}",
        headers=auth(token_a),
    ).status_code == 404

    forbidden_create = api_client.post(
        "/api/v1/obligations",
        headers=auth(token_a),
        json={
            "lead_id": lead_b.json()["lead_id"],
            "kind": "initial",
            "logical_sequence": 1,
            "due_at": due_at,
            "calendar_id": "API-TEST-CALENDAR",
            "policy_version": "API-TEST-POLICY-1",
            "idempotency_key": "api-obligation-forbidden-a",
        },
    )

    assert forbidden_create.status_code == 404


def test_obligation_api_enforces_team_scope_and_admin_access(
    api_client,
    p01_db_session,
):
    organization, team_a = create_org_team(
        p01_db_session,
        "Obligation Team Scope Organization",
        "obligation-team-scope-org",
    )

    team_b = Team(
        organization_id=organization.id,
        name="Obligation Team B",
    )
    p01_db_session.add(team_b)
    p01_db_session.flush()

    rep_a, token_a = create_user(
        p01_db_session,
        organization,
        team_a,
        "obligation-team-scope-rep-a",
    )
    rep_b, token_b = create_user(
        p01_db_session,
        organization,
        team_b,
        "obligation-team-scope-rep-b",
    )
    admin, admin_token = create_user(
        p01_db_session,
        organization,
        None,
        "obligation-team-scope-admin",
        "admin",
    )

    p01_db_session.commit()

    lead_a = api_client.post(
        "/api/v1/leads",
        headers=auth(token_a),
        json=lead_payload("OBL-TEAM-A-001", "obl-team-a-lead"),
    )
    lead_b = api_client.post(
        "/api/v1/leads",
        headers=auth(token_b),
        json=lead_payload("OBL-TEAM-B-001", "obl-team-b-lead"),
    )

    assert lead_a.status_code == 202
    assert lead_b.status_code == 202

    due_at = (
        datetime.now(timezone.utc) + timedelta(hours=2)
    ).isoformat()

    obligation_b_response = api_client.post(
        "/api/v1/obligations",
        headers=auth(token_b),
        json={
            "lead_id": lead_b.json()["lead_id"],
            "kind": "initial",
            "logical_sequence": 1,
            "due_at": due_at,
            "calendar_id": "TEAM-SCOPE-CALENDAR",
            "policy_version": "TEAM-SCOPE-POLICY-1",
            "idempotency_key": "obl-team-b-create",
        },
    )

    assert obligation_b_response.status_code == 201, (
        obligation_b_response.text
    )
    obligation_b_id = obligation_b_response.json()["obligation_id"]

    # A representative from Team A cannot read Team B's obligation.
    assert api_client.get(
        f"/api/v1/obligations/{obligation_b_id}",
        headers=auth(token_a),
    ).status_code == 404

    # Team A cannot create an obligation against Team B's lead.
    forbidden_create = api_client.post(
        "/api/v1/obligations",
        headers=auth(token_a),
        json={
            "lead_id": lead_b.json()["lead_id"],
            "kind": "initial",
            "logical_sequence": 1,
            "due_at": due_at,
            "calendar_id": "TEAM-SCOPE-CALENDAR",
            "policy_version": "TEAM-SCOPE-POLICY-1",
            "idempotency_key": "obl-team-a-forbidden",
        },
    )
    assert forbidden_create.status_code == 404

    # An organization admin can read Team B's obligation.
    admin_read = api_client.get(
        f"/api/v1/obligations/{obligation_b_id}",
        headers=auth(admin_token),
    )
    assert admin_read.status_code == 200

    # An organization admin can create an obligation for Team B's lead.
    admin_create = api_client.post(
        "/api/v1/obligations",
        headers=auth(admin_token),
        json={
            "lead_id": lead_b.json()["lead_id"],
            "kind": "callback",
            "logical_sequence": 1,
            "due_at": due_at,
            "calendar_id": "TEAM-SCOPE-CALENDAR",
            "policy_version": "TEAM-SCOPE-POLICY-1",
            "idempotency_key": "obl-admin-team-b-create",
        },
    )
    assert admin_create.status_code == 201, admin_create.text

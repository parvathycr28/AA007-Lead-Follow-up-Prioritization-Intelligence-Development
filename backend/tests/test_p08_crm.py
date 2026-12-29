import pytest
from datetime import datetime, timezone
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.models.audits import AuditEvent
from app.db.models.crm import (
    CRMCheckpoint,
    CRMConnection,
    CRMFieldMapping,
    CRMImportRun,
    CRMPageReceipt,
    CRMSourceEvent,
)
from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.db.models.leads import ScopedLead
from app.db.models.observations import SourceObservation
from app.db.models.obligations import Obligation
from app.db.models.jobs import WorkflowJob
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token


def create_scope(db, name):
    organization = Organization(
        name=f"{name} Organization",
        slug=f"{name.lower().replace(' ', '-')}-org",
    )
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name=f"{name} Team",
    )
    db.add(team)
    db.flush()
    return organization, team


def create_user(db, organization, team, username, role):
    token = f"p08-crm-token-{username}"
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


@pytest.fixture
def p08_client(p01_db_session, monkeypatch):
    monkeypatch.setenv("P08_CRM_INGESTION_ENABLED", "true")

    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_p08_connections_require_authentication(p08_client):
    response = p08_client.get("/api/v1/crm/connections")
    assert response.status_code == 401

    response = p08_client.post(
        "/api/v1/crm/connections",
        json={"team_id": "00000000-0000-0000-0000-000000000001", "name": "CRM"},
    )
    assert response.status_code == 401


def test_p08_rep_cannot_manage_connections(p08_client, p01_db_session):
    organization, team = create_scope(p01_db_session, "P08 Rep")
    _, token = create_user(
        p01_db_session, organization, team, "p08-rep", "rep"
    )
    p01_db_session.commit()

    headers = auth(token)
    listed = p08_client.get("/api/v1/crm/connections", headers=headers)
    created = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json={"team_id": str(team.id), "name": "Rep CRM"},
    )

    assert listed.status_code == 403
    assert created.status_code == 403


def test_p08_manager_can_create_and_list_own_team_connection(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Manager")
    _, token = create_user(
        p01_db_session, organization, team, "p08-manager", "manager"
    )
    p01_db_session.commit()

    headers = auth(token)
    created = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json={"team_id": str(team.id), "name": "Approved Later"},
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["organization_id"] == str(organization.id)
    assert body["team_id"] == str(team.id)
    assert body["name"] == "Approved Later"
    assert body["provider_key"] == "unqualified"
    assert body["status"] == "draft"
    assert "credential_reference" not in body
    assert "configuration" not in body

    listed = p08_client.get(
        "/api/v1/crm/connections",
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["count"] == 1
    assert listed.json()["connections"][0]["id"] == body["id"]

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "crm_connection.draft_created"
        )
    )
    assert audit is not None
    assert audit.organization_id == organization.id
    assert audit.team_id == team.id
    assert audit.evidence["provider_qualification"] == "not_approved"
    assert audit.evidence["credentials_configured"] is False
    assert audit.evidence["write_back_enabled"] is False


def test_p08_manager_cannot_create_or_list_other_team_connections(
    p08_client,
    p01_db_session,
):
    organization, own_team = create_scope(p01_db_session, "P08 Own")
    other_team = Team(
        organization_id=organization.id,
        name="P08 Other Team",
    )
    p01_db_session.add(other_team)
    p01_db_session.flush()

    _, token = create_user(
        p01_db_session, organization, own_team, "p08-scoped-manager", "manager"
    )

    other_connection = CRMConnection(
        organization_id=organization.id,
        team_id=other_team.id,
        created_by_user_id=(
            p01_db_session.scalar(
                select(AppUser.id).where(AppUser.username == "p08-scoped-manager")
            )
        ),
        name="Other Team Connection",
        provider_key="unqualified",
        status="draft",
        configuration={},
    )
    p01_db_session.add(other_connection)
    p01_db_session.commit()

    headers = auth(token)
    created = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json={"team_id": str(other_team.id), "name": "Cross Team"},
    )
    listed = p08_client.get(
        "/api/v1/crm/connections",
        headers=headers,
    )

    assert created.status_code == 404
    assert listed.status_code == 200
    assert listed.json()["count"] == 0


def test_p08_admin_is_scoped_to_own_organization(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Admin")
    other_org, other_team = create_scope(p01_db_session, "P08 Other Org")
    _, token = create_user(
        p01_db_session, organization, team, "p08-admin", "admin"
    )

    own_connection = CRMConnection(
        organization_id=organization.id,
        team_id=team.id,
        created_by_user_id=(
            p01_db_session.scalar(
                select(AppUser.id).where(AppUser.username == "p08-admin")
            )
        ),
        name="Own Organization Connection",
        provider_key="unqualified",
        status="draft",
        configuration={},
    )
    other_admin, _ = create_user(
        p01_db_session, other_org, other_team, "p08-other-admin", "admin"
    )
    other_connection = CRMConnection(
        organization_id=other_org.id,
        team_id=other_team.id,
        created_by_user_id=other_admin.id,
        name="Other Organization Connection",
        provider_key="unqualified",
        status="draft",
        configuration={},
    )
    p01_db_session.add_all([own_connection, other_connection])
    p01_db_session.commit()

    response = p08_client.get(
        "/api/v1/crm/connections",
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 1
    assert body["connections"][0]["name"] == "Own Organization Connection"


def test_p08_rejects_blank_connection_name(p08_client, p01_db_session):
    organization, team = create_scope(p01_db_session, "P08 Blank")
    _, token = create_user(
        p01_db_session, organization, team, "p08-blank-manager", "manager"
    )
    p01_db_session.commit()

    response = p08_client.post(
        "/api/v1/crm/connections",
        headers=auth(token),
        json={"team_id": str(team.id), "name": "   "},
    )

    assert response.status_code == 422


def test_p08_duplicate_connection_name_returns_conflict(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Duplicate")
    _, token = create_user(
        p01_db_session, organization, team, "p08-duplicate-manager", "manager"
    )
    p01_db_session.commit()

    headers = auth(token)
    payload = {"team_id": str(team.id), "name": "Same CRM"}

    first = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json=payload,
    )
    second = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 409, second.text

    count = p01_db_session.scalar(
        select(func.count()).select_from(CRMConnection).where(
            CRMConnection.organization_id == organization.id,
            CRMConnection.team_id == team.id,
        )
    )
    assert count == 1


def test_p08_inactive_manager_cannot_manage_connections(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Inactive")
    user, token = create_user(
        p01_db_session, organization, team, "p08-inactive-manager", "manager"
    )
    user.is_active = False
    p01_db_session.commit()

    headers = auth(token)
    listed = p08_client.get("/api/v1/crm/connections", headers=headers)
    created = p08_client.post(
        "/api/v1/crm/connections",
        headers=headers,
        json={"team_id": str(team.id), "name": "Inactive CRM"},
    )

    assert listed.status_code == 401
    assert created.status_code == 401
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMConnection).where(
            CRMConnection.organization_id == organization.id,
            CRMConnection.team_id == team.id,
        )
    ) == 0


def test_p08_admin_cannot_create_connection_in_other_organization(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Own Admin")
    _, other_team = create_scope(p01_db_session, "P08 Foreign Admin")
    _, token = create_user(
        p01_db_session, organization, team, "p08-cross-org-admin", "admin"
    )
    p01_db_session.commit()

    response = p08_client.post(
        "/api/v1/crm/connections",
        headers=auth(token),
        json={
            "team_id": str(other_team.id),
            "name": "Cross Organization CRM",
        },
    )

    assert response.status_code == 404
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMConnection).where(
            CRMConnection.organization_id == organization.id,
            CRMConnection.team_id == other_team.id,
        )
    ) == 0


P08_VALID_MAPPING = {
    "lead_id": "Id",
    "contact_name": "Name",
    "contact_email": "Email",
    "stage": "Status",
    "declared_need": "Description",
}


def create_p08_connection(client, team, token, name="Mapping CRM"):
    response = client.post(
        "/api/v1/crm/connections",
        headers=auth(token),
        json={"team_id": str(team.id), "name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_p08_ingestion_fixture(
    client,
    db,
    organization,
    team,
    user,
    token,
    name="Simulated CRM Adapter",
):
    connection_data = create_p08_connection(client, team, token, name)
    created_mapping = client.post(
        f"/api/v1/crm/connections/{connection_data['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": P08_VALID_MAPPING},
    )
    assert created_mapping.status_code == 201, created_mapping.text

    connection = db.get(CRMConnection, connection_data["id"])
    mapping = db.get(CRMFieldMapping, created_mapping.json()["id"])
    assert connection is not None
    assert mapping is not None

    # Test-only simulated adapter state. This is not provider qualification.
    connection.provider_key = "simulated_test_adapter"
    connection.status = "active"
    connection.credential_reference = "test-vault://simulated-credential"

    mapping.status = "active"
    mapping.review_decision = "accept"
    mapping.reviewed_by_user_id = user.id
    mapping.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(connection)
    db.refresh(mapping)

    return connection, mapping


def test_p08_manager_can_create_versioned_mapping_and_list_it(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Mapping Create")
    _, token = create_user(
        p01_db_session, organization, team, "p08-mapping-create", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    headers = auth(token)
    payload = {"mapping_definition": P08_VALID_MAPPING}

    first = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=headers,
        json=payload,
    )
    second = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    first_body = first.json()
    second_body = second.json()

    assert first_body["version"] == 1
    assert second_body["version"] == 2
    assert first_body["status"] == "draft"
    assert first_body["mapping_hash"] == second_body["mapping_hash"]
    assert len(first_body["mapping_hash"]) == 64

    listed = p08_client.get(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["count"] == 2
    assert [item["version"] for item in listed.json()["mappings"]] == [2, 1]


def test_p08_mapping_review_is_audited_but_does_not_activate_mapping(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Mapping Review")
    user, token = create_user(
        p01_db_session, organization, team, "p08-mapping-review", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    created = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": P08_VALID_MAPPING},
    )
    assert created.status_code == 201, created.text
    mapping_id = created.json()["id"]

    reviewed = p08_client.post(
        f"/api/v1/crm/mappings/{mapping_id}/review",
        headers=auth(token),
        json={"decision": "accept", "notes": "Field names checked."},
    )

    assert reviewed.status_code == 200, reviewed.text
    body = reviewed.json()
    assert body["decision"] == "accept"
    assert body["mapping_status"] == "draft"
    assert body["provider_qualification"] == "not_approved"

    mapping = p01_db_session.get(CRMFieldMapping, mapping_id)
    assert mapping is not None
    p01_db_session.refresh(mapping)
    assert mapping.status == "draft"
    assert mapping.review_decision == "accept"
    assert mapping.reviewed_by_user_id == user.id
    assert mapping.reviewed_at is not None
    assert mapping.review_notes == "Field names checked."

    listed = p08_client.get(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
    )
    assert listed.status_code == 200, listed.text
    listed_mapping = listed.json()["mappings"][0]
    assert listed_mapping["review_decision"] == "accept"
    assert listed_mapping["reviewed_by_user_id"] == str(user.id)
    assert listed_mapping["reviewed_at"] is not None
    assert listed_mapping["review_notes"] == "Field names checked."
    assert listed_mapping["status"] == "draft"

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "crm_field_mapping.reviewed",
            AuditEvent.entity_id == mapping_id,
        )
    )
    assert audit is not None
    assert audit.actor_id == user.id
    assert audit.after_snapshot["decision"] == "accept"
    assert audit.evidence["mapping_activated"] is False
    assert audit.evidence["provider_qualification"] == "not_approved"


def test_p08_manager_cannot_access_other_team_mapping(
    p08_client,
    p01_db_session,
):
    organization, own_team = create_scope(p01_db_session, "P08 Mapping Own")
    other_team = Team(organization_id=organization.id, name="P08 Mapping Other")
    p01_db_session.add(other_team)
    p01_db_session.flush()

    _, token = create_user(
        p01_db_session, organization, own_team, "p08-mapping-scope", "manager"
    )
    other_user, _ = create_user(
        p01_db_session, organization, other_team, "p08-mapping-other", "manager"
    )
    p01_db_session.flush()

    other_connection = CRMConnection(
        organization_id=organization.id,
        team_id=other_team.id,
        created_by_user_id=other_user.id,
        name="Other Team CRM",
        provider_key="unqualified",
        status="draft",
        configuration={},
    )
    p01_db_session.add(other_connection)
    p01_db_session.flush()

    other_mapping = CRMFieldMapping(
        organization_id=organization.id,
        team_id=other_team.id,
        connection_id=other_connection.id,
        created_by_user_id=other_user.id,
        version=1,
        status="draft",
        mapping_definition=P08_VALID_MAPPING,
        mapping_hash="a" * 64,
    )
    p01_db_session.add(other_mapping)
    p01_db_session.commit()

    response = p08_client.get(
        f"/api/v1/crm/connections/{other_connection.id}/mappings",
        headers=auth(token),
    )
    review = p08_client.post(
        f"/api/v1/crm/mappings/{other_mapping.id}/review",
        headers=auth(token),
        json={"decision": "accept"},
    )

    assert response.status_code == 404
    assert review.status_code == 404


def test_p08_mapping_rejects_unsupported_or_incomplete_targets(p08_client, p01_db_session):
    organization, team = create_scope(p01_db_session, "P08 Mapping Invalid")
    _, token = create_user(
        p01_db_session, organization, team, "p08-mapping-invalid", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    url = f"/api/v1/crm/connections/{connection['id']}/mappings"
    headers = auth(token)

    forbidden_targets = (
        "last_contact_at",
        "contact_available",
        "pending_follow_up",
        "follow_up_due_at",
        "source",
        "source_revision",
        "source_occurred_at",
    )
    incomplete = {"lead_id": "Id", "contact_name": "Name"}

    for target in forbidden_targets:
        unsupported = dict(P08_VALID_MAPPING)
        unsupported[target] = "ProviderField"
        response = p08_client.post(
            url, headers=headers, json={"mapping_definition": unsupported}
        )
        assert response.status_code == 422, (target, response.text)

    assert p08_client.post(
        url, headers=headers, json={"mapping_definition": incomplete}
    ).status_code == 422


def test_p08_mapping_rejects_duplicate_normalized_targets(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Mapping Duplicate Target")
    _, token = create_user(
        p01_db_session, organization, team, "p08-mapping-duplicate-target", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    mapping = dict(P08_VALID_MAPPING)
    mapping[" lead_id "] = "ExternalId"

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": mapping},
    )

    assert response.status_code == 422



def test_p08_repeated_mapping_reviews_update_state_and_preserve_audit_history(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Repeated Mapping Review")
    user, token = create_user(
        p01_db_session, organization, team, "p08-repeated-review", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    created = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": P08_VALID_MAPPING},
    )
    assert created.status_code == 201, created.text
    mapping_id = created.json()["id"]

    rejected = p08_client.post(
        f"/api/v1/crm/mappings/{mapping_id}/review",
        headers=auth(token),
        json={"decision": "reject", "notes": "Email mapping needs correction."},
    )
    assert rejected.status_code == 200, rejected.text

    accepted = p08_client.post(
        f"/api/v1/crm/mappings/{mapping_id}/review",
        headers=auth(token),
        json={"decision": "accept", "notes": "Correction verified."},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["decision"] == "accept"
    assert accepted.json()["mapping_status"] == "draft"
    assert accepted.json()["provider_qualification"] == "not_approved"

    mapping = p01_db_session.get(CRMFieldMapping, mapping_id)
    p01_db_session.refresh(mapping)
    assert mapping.review_decision == "accept"
    assert mapping.reviewed_by_user_id == user.id
    assert mapping.review_notes == "Correction verified."
    assert mapping.status == "draft"

    audits = p01_db_session.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.action == "crm_field_mapping.reviewed",
            AuditEvent.entity_id == mapping_id,
        )
        .order_by(AuditEvent.occurred_at.asc())
    ).all()
    assert len(audits) == 2
    assert audits[0].after_snapshot["decision"] == "reject"
    assert audits[1].before_snapshot["review"]["decision"] == "reject"
    assert audits[1].after_snapshot["decision"] == "accept"
    assert all(audit.evidence["mapping_activated"] is False for audit in audits)


def test_p08_ingestion_is_disabled_without_explicit_configuration(
    p08_client,
    p01_db_session,
    monkeypatch,
):
    organization, team = create_scope(p01_db_session, "P08 Ingestion Gate")
    user, token = create_user(
        p01_db_session, organization, team, "p08-ingestion-gate", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
        name="P08 Disabled Gate CRM",
    )
    monkeypatch.delenv("P08_CRM_INGESTION_ENABLED")

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection.id}/pages",
        headers=auth(token),
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "disabled-gate-1",
            "page_key": "disabled-gate-page-1",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-disabled-gate-cursor",
            "records": [],
        },
    )

    assert response.status_code == 503, response.text
    assert "disabled pending provider qualification" in response.json()["detail"]
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMCheckpoint).where(
            CRMCheckpoint.organization_id == organization.id
        )
    ) == 0

def test_p08_draft_connection_rejects_page_ingestion(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Draft Ingestion")
    _, token = create_user(
        p01_db_session, organization, team, "p08-draft-ingest", "manager"
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    mapping_response = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": P08_VALID_MAPPING},
    )
    assert mapping_response.status_code == 201, mapping_response.text

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/pages",
        headers=auth(token),
        json={
            "mapping_id": mapping_response.json()["id"],
            "stream_key": "contacts",
            "idempotency_key": "draft-ingest-1",
            "page_key": "page-1",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-test-cursor-1",
            "records": [],
        },
    )

    assert response.status_code == 409, response.text
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMCheckpoint).where(
            CRMCheckpoint.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 0


def test_p08_simulated_ingestion_persists_shared_intake_outcomes(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Simulated Ingestion")
    user, token = create_user(
        p01_db_session, organization, team, "p08-simulated-ingest", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection.id}/pages",
        headers=auth(token),
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "simulated-ingest-1",
            "page_key": "simulated-page-1",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-test-cursor-1",
            "records": [
                {
                    "external_record_id": "external-lead-001",
                    "source_revision": "revision-001",
                    "source_occurred_at": "2026-12-29T10:00:00Z",
                    "payload": {
                        "Id": "external-lead-001",
                        "Name": "Example Contact",
                        "Email": "example@example.test",
                        "Status": "new",
                        "Description": "Requested product information",
                        "UnmappedPrivateField": "must-not-be-stored",
                    },
                }
            ],
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["replayed"] is False
    assert body["cursor_version"] == 1
    assert body["records_received"] == 1
    assert body["records_inserted"] == 1
    assert body["records_duplicates"] == 0
    assert body["records_conflicts"] == 0

    event = p01_db_session.scalar(
        select(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id,
            CRMSourceEvent.connection_id == connection.id,
            CRMSourceEvent.external_record_id == "external-lead-001",
        )
    )
    assert event is not None
    assert event.processing_status == "accepted"
    assert event.review_reason is None
    assert event.payload_snapshot == {
        "lead_id": "external-lead-001",
        "contact_name": "Example Contact",
        "contact_email": "example@example.test",
        "stage": "new",
        "declared_need": "Requested product information",
    }
    assert "UnmappedPrivateField" not in event.payload_snapshot

    receipt = p01_db_session.get(CRMPageReceipt, body["page_receipt_id"])
    run = p01_db_session.get(CRMImportRun, body["import_run_id"])
    checkpoint = p01_db_session.get(CRMCheckpoint, body["checkpoint_id"])

    assert receipt is not None
    assert receipt.import_run_id == run.id
    assert receipt.checkpoint_id == checkpoint.id
    assert receipt.records_inserted == 1
    assert run.status == "completed"
    assert run.connection_id == connection.id
    assert run.mapping_id == mapping.id
    assert checkpoint.cursor_version == 1
    assert checkpoint.status == "ready"
    assert checkpoint.cursor_reference == "opaque-test-cursor-1"
    assert checkpoint.last_successful_sync_at is None

    assert p01_db_session.scalar(
        select(func.count()).select_from(ScopedLead).where(
            ScopedLead.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(SourceObservation).where(
            SourceObservation.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(Obligation).where(
            Obligation.organization_id == organization.id
        )
    ) == 0

    workflow_job = p01_db_session.scalar(
        select(WorkflowJob).where(
            WorkflowJob.organization_id == organization.id
        )
    )
    assert workflow_job is not None
    assert workflow_job.payload["eligibility"] == {
        "eligible": False,
        "reason_codes": ["OUTREACH_STATUS_UNKNOWN"],
    }
    assert p01_db_session.scalar(
        select(func.count()).select_from(WorkflowJob).where(
            WorkflowJob.organization_id == organization.id
        )
    ) == 1

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "crm.page_ingested",
            AuditEvent.entity_id == str(run.id),
        )
    )
    assert audit is not None
    assert audit.evidence["write_back"] is False
    assert audit.evidence["provider_qualification"] == "not_independently_verified"
    assert audit.evidence["intake_accepted"] == 1
    assert audit.evidence["intake_review"] == 0
    assert audit.evidence["intake_batch_id"] is not None


def test_p08_exact_page_replay_returns_original_receipt_without_advancing_cursor(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Exact Page Replay")
    user, token = create_user(
        p01_db_session, organization, team, "p08-exact-replay", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)
    payload = {
        "mapping_id": str(mapping.id),
        "stream_key": "contacts",
        "idempotency_key": "exact-replay-1",
        "page_key": "exact-page-1",
        "expected_cursor_version": 0,
        "next_cursor_reference": "opaque-cursor-after-page-1",
        "records": [
            {
                "external_record_id": "replay-lead-001",
                "source_revision": "revision-001",
                "source_occurred_at": "2026-12-29T10:00:00Z",
                "payload": {
                    "Id": "replay-lead-001",
                    "Name": "Replay Contact",
                    "Email": "replay@example.test",
                    "Status": "new",
                    "Description": "Replay test",
                },
            }
        ],
    }

    first = p08_client.post(url, headers=headers, json=payload)
    assert first.status_code == 200, first.text

    downstream_models = (ScopedLead, SourceObservation, Obligation, WorkflowJob)
    downstream_counts_before_replay = tuple(
        p01_db_session.scalar(
            select(func.count()).select_from(model).where(
                model.organization_id == organization.id
            )
        )
        for model in downstream_models
    )

    second = p08_client.post(url, headers=headers, json=payload)
    assert second.status_code == 200, second.text

    first_body = first.json()
    second_body = second.json()
    assert first_body["replayed"] is False
    assert second_body["replayed"] is True
    assert second_body["status"] == "replayed"
    assert second_body["page_receipt_id"] == first_body["page_receipt_id"]
    assert second_body["import_run_id"] == first_body["import_run_id"]
    assert second_body["cursor_version"] == 1

    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 1

    downstream_counts_after_replay = tuple(
        p01_db_session.scalar(
            select(func.count()).select_from(model).where(
                model.organization_id == organization.id
            )
        )
        for model in downstream_models
    )
    assert downstream_counts_after_replay == downstream_counts_before_replay

    checkpoint = p01_db_session.get(CRMCheckpoint, first_body["checkpoint_id"])
    assert checkpoint.cursor_version == 1
    assert checkpoint.cursor_reference == "opaque-cursor-after-page-1"


def test_p08_changed_content_with_existing_page_key_is_rejected(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Changed Page Replay")
    user, token = create_user(
        p01_db_session, organization, team, "p08-changed-replay", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)
    payload = {
        "mapping_id": str(mapping.id),
        "stream_key": "contacts",
        "idempotency_key": "changed-replay-1",
        "page_key": "same-page-key",
        "expected_cursor_version": 0,
        "next_cursor_reference": "opaque-cursor-original",
        "records": [
            {
                "external_record_id": "changed-lead-001",
                "source_revision": "revision-001",
                "source_occurred_at": "2026-12-29T10:00:00Z",
                "payload": {
                    "Id": "changed-lead-001",
                    "Name": "Original Contact",
                    "Email": "original@example.test",
                    "Status": "new",
                    "Description": "Original content",
                },
            }
        ],
    }

    first = p08_client.post(url, headers=headers, json=payload)
    assert first.status_code == 200, first.text

    changed_payload = {
        **payload,
        "records": [
            {
                **payload["records"][0],
                "payload": {
                    **payload["records"][0]["payload"],
                    "Name": "Changed Contact",
                },
            }
        ],
    }
    second = p08_client.post(url, headers=headers, json=changed_payload)

    assert second.status_code == 409, second.text
    assert "different content" in second.json()["detail"]

    checkpoint = p01_db_session.get(
        CRMCheckpoint, first.json()["checkpoint_id"]
    )
    assert checkpoint.cursor_version == 1
    assert checkpoint.cursor_reference == "opaque-cursor-original"

    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 1


def test_p08_same_revision_changed_payload_is_retained_as_review_conflict(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Revision Conflict")
    user, token = create_user(
        p01_db_session, organization, team, "p08-revision-conflict", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)

    def page_payload(page_number, idempotency_key, name):
        return {
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": idempotency_key,
            "page_key": f"revision-page-{page_number}",
            "expected_cursor_version": page_number - 1,
            "next_cursor_reference": f"opaque-cursor-{page_number}",
            "records": [
                {
                    "external_record_id": "same-external-record",
                    "source_revision": "same-provider-revision",
                    "source_occurred_at": "2026-12-29T10:00:00Z",
                    "payload": {
                        "Id": "same-external-record",
                        "Name": name,
                        "Email": "revision@example.test",
                        "Status": "new",
                        "Description": "Same revision conflict test",
                    },
                }
            ],
        }

    first = p08_client.post(
        url,
        headers=headers,
        json=page_payload(1, "revision-conflict-1", "Original Name"),
    )
    assert first.status_code == 200, first.text
    assert first.json()["records_inserted"] == 1
    assert first.json()["records_conflicts"] == 0

    second = p08_client.post(
        url,
        headers=headers,
        json=page_payload(2, "revision-conflict-2", "Changed Name"),
    )
    assert second.status_code == 200, second.text
    assert second.json()["status"] == "completed_with_errors"
    assert second.json()["records_inserted"] == 1
    assert second.json()["records_conflicts"] == 1

    from uuid import UUID

    first_run = p01_db_session.get(
        CRMImportRun, UUID(first.json()["import_run_id"])
    )
    second_run = p01_db_session.get(
        CRMImportRun, UUID(second.json()["import_run_id"])
    )
    assert first_run is not None
    assert first_run.records_received == 1
    assert first_run.records_processed == 1
    assert first_run.records_rejected == 0
    assert first_run.records_conflicts == 0

    assert second_run is not None
    assert second_run.records_received == 1
    assert second_run.records_processed == 1
    assert second_run.records_rejected == 0
    assert second_run.records_conflicts == 1

    events = p01_db_session.scalars(
        select(CRMSourceEvent)
        .where(
            CRMSourceEvent.organization_id == organization.id,
            CRMSourceEvent.connection_id == connection.id,
            CRMSourceEvent.external_record_id == "same-external-record",
            CRMSourceEvent.source_revision == "same-provider-revision",
        )
        .order_by(CRMSourceEvent.received_at.asc())
    ).all()

    assert len(events) == 2
    assert events[0].processing_status == "accepted"
    assert events[0].review_reason is None
    assert events[1].processing_status == "needs_review"
    assert events[1].review_reason == "same_revision_payload_conflict"
    assert events[0].payload_snapshot["contact_name"] == "Original Name"
    assert events[1].payload_snapshot["contact_name"] == "Changed Name"
    assert events[0].payload_hash != events[1].payload_hash

    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 2
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 2


def test_p08_stale_expected_cursor_version_rejects_page_without_writes(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Stale Cursor")
    user, token = create_user(
        p01_db_session, organization, team, "p08-stale-cursor", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)

    first_payload = {
        "mapping_id": str(mapping.id),
        "stream_key": "contacts",
        "idempotency_key": "stale-cursor-first",
        "page_key": "stale-cursor-page-1",
        "expected_cursor_version": 0,
        "next_cursor_reference": "opaque-cursor-version-1",
        "records": [],
    }
    first = p08_client.post(url, headers=headers, json=first_payload)
    assert first.status_code == 200, first.text
    assert first.json()["cursor_version"] == 1

    stale_payload = {
        **first_payload,
        "idempotency_key": "stale-cursor-second",
        "page_key": "stale-cursor-page-2",
        "next_cursor_reference": "opaque-cursor-should-not-commit",
    }
    second = p08_client.post(url, headers=headers, json=stale_payload)

    assert second.status_code == 409, second.text
    assert "cursor version" in second.json()["detail"]

    checkpoint = p01_db_session.get(
        CRMCheckpoint, first.json()["checkpoint_id"]
    )
    assert checkpoint.cursor_version == 1
    assert checkpoint.cursor_reference == "opaque-cursor-version-1"

    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 0


def test_p08_ingestion_rejects_naive_source_occurrence_timestamp(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Naive Timestamp")
    user, token = create_user(
        p01_db_session, organization, team, "p08-naive-timestamp", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection.id}/pages",
        headers=auth(token),
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "naive-timestamp-1",
            "page_key": "naive-timestamp-page-1",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-naive-timestamp-cursor",
            "records": [
                {
                    "external_record_id": "naive-time-record",
                    "source_revision": "revision-1",
                    "source_occurred_at": "2026-12-29T10:00:00",
                    "payload": {
                        "Id": "naive-time-record",
                        "Name": "Naive Time Contact",
                        "Email": "naive@example.test",
                        "Status": "new",
                        "Description": "Timestamp validation",
                    },
                }
            ],
        },
    )

    assert response.status_code == 422, response.text
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMCheckpoint).where(
            CRMCheckpoint.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 0


def test_p08_same_source_revision_and_payload_on_new_page_is_deduplicated(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Source Dedup")
    user, token = create_user(
        p01_db_session, organization, team, "p08-source-dedup", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)

    record = {
        "external_record_id": "dedup-contact-1",
        "source_revision": "revision-1",
        "source_occurred_at": "2026-12-29T10:00:00Z",
        "payload": {
            "Id": "dedup-contact-1",
            "Name": "Dedup Contact",
            "Email": "dedup@example.test",
            "Status": "new",
        },
    }

    first = p08_client.post(
        url,
        headers=headers,
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "source-dedup-first",
            "page_key": "source-dedup-page-1",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-dedup-cursor-1",
            "records": [record],
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["records_inserted"] == 1
    assert first.json()["records_duplicates"] == 0

    second = p08_client.post(
        url,
        headers=headers,
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "source-dedup-second",
            "page_key": "source-dedup-page-2",
            "expected_cursor_version": 1,
            "next_cursor_reference": "opaque-dedup-cursor-2",
            "records": [record],
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["records_inserted"] == 0
    assert second.json()["records_duplicates"] == 1
    assert second.json()["cursor_version"] == 2

    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 1
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMImportRun).where(
            CRMImportRun.organization_id == organization.id
        )
    ) == 2
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMPageReceipt).where(
            CRMPageReceipt.organization_id == organization.id
        )
    ) == 2


def test_p08_distinct_revisions_are_retained_for_review_without_chronology_assumption(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Revision Review")
    user, token = create_user(
        p01_db_session, organization, team, "p08-revision-review", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client,
        p01_db_session,
        organization,
        team,
        user,
        token,
    )
    url = f"/api/v1/crm/connections/{connection.id}/pages"
    headers = auth(token)

    def submit_page(revision, occurred_at, name, cursor_version, suffix):
        return p08_client.post(
            url,
            headers=headers,
            json={
                "mapping_id": str(mapping.id),
                "stream_key": "contacts",
                "idempotency_key": f"revision-review-{suffix}",
                "page_key": f"revision-review-page-{suffix}",
                "expected_cursor_version": cursor_version,
                "next_cursor_reference": f"opaque-revision-cursor-{suffix}",
                "records": [
                    {
                        "external_record_id": "revision-review-contact",
                        "source_revision": revision,
                        "source_occurred_at": occurred_at,
                        "payload": {
                            "Id": "revision-review-contact",
                            "Name": name,
                            "Email": "revision@example.test",
                            "Status": "new",
                        },
                    }
                ],
            },
        )

    first = submit_page(
        "provider-revision-A",
        "2026-12-29T10:00:00Z",
        "Original Name",
        0,
        "first",
    )
    assert first.status_code == 200, first.text

    second = submit_page(
        "provider-revision-B",
        "2026-12-29T09:00:00Z",
        "Earlier Occurrence Name",
        1,
        "second",
    )
    assert second.status_code == 200, second.text
    assert second.json()["records_inserted"] == 1
    assert second.json()["records_conflicts"] == 1
    assert second.json()["status"] == "completed_with_errors"

    events = list(
        p01_db_session.scalars(
            select(CRMSourceEvent)
            .where(
                CRMSourceEvent.organization_id == organization.id,
                CRMSourceEvent.external_record_id == "revision-review-contact",
            )
            .order_by(CRMSourceEvent.received_at)
        )
    )
    assert len(events) == 2
    assert {event.source_revision for event in events} == {
        "provider-revision-A",
        "provider-revision-B",
    }
    assert events[0].processing_status == "accepted"
    assert events[0].review_reason is None
    assert events[1].processing_status == "needs_review"
    assert events[1].review_reason == "existing_identity_revision_review"
    assert {
        event.payload_snapshot["contact_name"] for event in events
    } == {"Original Name", "Earlier Occurrence Name"}

    accepted_lead = p01_db_session.scalar(
        select(ScopedLead).where(
            ScopedLead.organization_id == organization.id,
            ScopedLead.team_id == team.id,
            ScopedLead.lead_id == "revision-review-contact",
        )
    )
    assert accepted_lead is not None
    assert accepted_lead.lead_id == "revision-review-contact"
    assert accepted_lead.stage == "new"
    assert p01_db_session.scalar(
        select(func.count()).select_from(SourceObservation).where(
            SourceObservation.organization_id == organization.id,
            SourceObservation.external_record_id == "revision-review-contact",
        )
    ) == 1


@pytest.mark.parametrize(
    "mutation",
    [
        "definition",
        "hash",
        "clear_review",
        "id",
        "organization_id",
        "team_id",
        "connection_id",
        "version",
        "created_by_user_id",
        "created_at",
    ],
)
def test_p08_database_prevents_mutating_reviewed_mapping(
    p08_client,
    p01_db_session,
    mutation,
):
    organization, team = create_scope(
        p01_db_session,
        f"P08 Immutable Mapping {mutation}",
    )
    user, token = create_user(
        p01_db_session,
        organization,
        team,
        f"p08-immutable-{mutation}",
        "manager",
    )
    p01_db_session.commit()

    connection = create_p08_connection(p08_client, team, token)
    created = p08_client.post(
        f"/api/v1/crm/connections/{connection['id']}/mappings",
        headers=auth(token),
        json={"mapping_definition": P08_VALID_MAPPING},
    )
    assert created.status_code == 201, created.text
    mapping_id = created.json()["id"]

    reviewed = p08_client.post(
        f"/api/v1/crm/mappings/{mapping_id}/review",
        headers=auth(token),
        json={"decision": "accept", "notes": "Reviewed for immutability test."},
    )
    assert reviewed.status_code == 200, reviewed.text

    mapping = p01_db_session.get(CRMFieldMapping, mapping_id)
    assert mapping is not None
    p01_db_session.refresh(mapping)

    original_definition = dict(mapping.mapping_definition)
    original_hash = mapping.mapping_hash
    original_reviewer = mapping.reviewed_by_user_id
    original_reviewed_at = mapping.reviewed_at
    original_identity = {
        "id": mapping.id,
        "organization_id": mapping.organization_id,
        "team_id": mapping.team_id,
        "connection_id": mapping.connection_id,
        "version": mapping.version,
        "created_by_user_id": mapping.created_by_user_id,
        "created_at": mapping.created_at,
    }

    if mutation == "definition":
        mapping.mapping_definition = {
            **original_definition,
            "contact_name": "ChangedName",
        }
    elif mutation == "hash":
        mapping.mapping_hash = "f" * 64
    elif mutation == "clear_review":
        mapping.review_decision = None
        mapping.reviewed_by_user_id = None
        mapping.reviewed_at = None
        mapping.review_notes = None
    elif mutation == "created_at":
        mapping.created_at = datetime.now(timezone.utc)
    elif mutation == "version":
        mapping.version += 1
    elif mutation == "id":
        mapping.id = uuid4()
    elif mutation == "organization_id":
        mapping.organization_id = uuid4()
    elif mutation == "team_id":
        mapping.team_id = uuid4()
    elif mutation == "connection_id":
        mapping.connection_id = uuid4()
    elif mutation == "created_by_user_id":
        mapping.created_by_user_id = uuid4()

    with pytest.raises(IntegrityError):
        p01_db_session.commit()

    p01_db_session.rollback()

    persisted = p01_db_session.get(CRMFieldMapping, mapping_id)
    assert persisted is not None
    p01_db_session.refresh(persisted)
    assert persisted.mapping_definition == original_definition
    assert persisted.mapping_hash == original_hash
    assert persisted.review_decision == "accept"
    assert persisted.reviewed_by_user_id == original_reviewer
    assert persisted.reviewed_at == original_reviewed_at
    assert {
        "id": persisted.id,
        "organization_id": persisted.organization_id,
        "team_id": persisted.team_id,
        "connection_id": persisted.connection_id,
        "version": persisted.version,
        "created_by_user_id": persisted.created_by_user_id,
        "created_at": persisted.created_at,
    } == original_identity


def test_p08_duplicate_source_revision_within_page_is_deduplicated(
    p08_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session, "P08 Intra-page Dedup")
    user, token = create_user(
        p01_db_session, organization, team, "p08-intra-page-dedup", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client, p01_db_session, organization, team, user, token
    )
    record = {
        "external_record_id": "intra-page-contact-1",
        "source_revision": "revision-1",
        "source_occurred_at": "2026-12-29T10:00:00Z",
        "payload": {
            "Id": "intra-page-contact-1",
            "Name": "Repeated Contact",
            "Email": "repeated@example.test",
            "Status": "new",
        },
    }

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection.id}/pages",
        headers=auth(token),
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "intra-page-dedup-run",
            "page_key": "intra-page-dedup-page",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-intra-page-dedup-cursor",
            "records": [record, record],
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["records_received"] == 2
    assert response.json()["records_inserted"] == 1
    assert response.json()["records_duplicates"] == 1
    assert response.json()["records_conflicts"] == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ) == 1


@pytest.mark.parametrize("reverse_order", [False, True])
def test_p08_changed_payload_same_revision_within_page_is_conflicted(
    p08_client,
    p01_db_session,
    reverse_order,
):
    organization, team = create_scope(p01_db_session, "P08 Intra-page Conflict")
    user, token = create_user(
        p01_db_session, organization, team, "p08-intra-page-conflict", "manager"
    )
    p01_db_session.commit()

    connection, mapping = create_p08_ingestion_fixture(
        p08_client, p01_db_session, organization, team, user, token
    )
    first_record = {
        "external_record_id": "intra-page-conflict-contact",
        "source_revision": "revision-1",
        "source_occurred_at": "2026-12-29T10:00:00Z",
        "payload": {
            "Id": "intra-page-conflict-contact",
            "Name": "First Version",
            "Email": "first@example.test",
            "Status": "new",
        },
    }
    changed_record = {
        **first_record,
        "payload": {
            **first_record["payload"],
            "Name": "Changed Version",
            "Email": "changed@example.test",
        },
    }

    response = p08_client.post(
        f"/api/v1/crm/connections/{connection.id}/pages",
        headers=auth(token),
        json={
            "mapping_id": str(mapping.id),
            "stream_key": "contacts",
            "idempotency_key": "intra-page-conflict-run",
            "page_key": "intra-page-conflict-page",
            "expected_cursor_version": 0,
            "next_cursor_reference": "opaque-intra-page-conflict-cursor",
            "records": (
                [changed_record, first_record]
                if reverse_order
                else [first_record, changed_record]
            ),
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["records_received"] == 2
    assert response.json()["records_inserted"] == 2
    assert response.json()["records_duplicates"] == 0
    assert response.json()["records_conflicts"] == 2
    events = p01_db_session.scalars(
        select(CRMSourceEvent).where(
            CRMSourceEvent.organization_id == organization.id
        )
    ).all()
    assert len(events) == 2
    accepted_events = [
        event for event in events if event.processing_status == "accepted"
    ]
    review_events = [
        event for event in events if event.processing_status == "needs_review"
    ]
    assert accepted_events == []
    assert len(review_events) == 2
    assert all(
        event.review_reason == "same_revision_payload_conflict"
        for event in review_events
    )

    assert p01_db_session.scalar(
        select(func.count()).select_from(ScopedLead).where(
            ScopedLead.organization_id == organization.id
        )
    ) == 0
    assert p01_db_session.scalar(
        select(func.count()).select_from(SourceObservation).where(
            SourceObservation.organization_id == organization.id
        )
    ) == 0

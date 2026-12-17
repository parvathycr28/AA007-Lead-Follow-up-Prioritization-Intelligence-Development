from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.db.models.identity import AppUser
from app.db.models.runs import WorkflowRun
from app.db.models.tenancy import Organization, Team
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token


@pytest.fixture
def eligibility_api_client(p01_db_session):
    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("eligible", "expected_actionable"),
    [
        (False, False),
        (True, True),
    ],
)
def test_lead_detail_exposes_actionability_without_changing_decision(
    eligibility_api_client,
    p01_db_session,
    eligible,
    expected_actionable,
):
    organization = Organization(
        name=f"Eligibility Test Organization {eligible}",
        slug=f"eligibility-test-{str(eligible).lower()}",
    )
    p01_db_session.add(organization)
    p01_db_session.flush()

    team = Team(
        organization_id=organization.id,
        name="Eligibility Test Team",
    )
    p01_db_session.add(team)
    p01_db_session.flush()

    token = f"eligibility-test-token-{eligible}"

    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username=f"eligibility-test-user-{str(eligible).lower()}",
        role="rep",
        token_hash=hash_access_token(token),
        is_active=True,
    )
    p01_db_session.add(user)
    p01_db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}

    create_response = eligibility_api_client.post(
        "/api/v1/leads",
        headers=headers,
        json={
            "lead_id": f"ELIGIBILITY-{str(eligible).upper()}",
            "source": "eligibility-test",
            "declared_need": "Test requirement",
            "stage": "new",
            "contact_available": True,
            "pending_follow_up": False,
            "idempotency_key": f"eligibility-test-{eligible}",
        },
    )

    assert create_response.status_code == 202, create_response.text
    lead_id = create_response.json()["lead_id"]

    run = WorkflowRun(
        organization_id=organization.id,
        team_id=team.id,
        lead_id=lead_id,
        as_of=datetime.now(timezone.utc),
        engine_version="test-engine-1",
        policy_version="test-policy-1",
        eligible=eligible,
        recommendation="FOLLOW_UP_NOW",
        score=95,
        reason_codes=["HIGH_PRIORITY_SCORE"],
        input_snapshot={},
        decision_snapshot={},
    )
    p01_db_session.add(run)
    p01_db_session.commit()

    detail_response = eligibility_api_client.get(
        f"/api/v1/leads/{lead_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200, detail_response.text

    decision = detail_response.json()["latest_decision"]

    assert decision["eligible"] is eligible
    assert decision["actionable"] is expected_actionable

    # P02 scoring evidence remains unchanged.
    assert decision["recommendation"] == "FOLLOW_UP_NOW"
    assert decision["score"] == 95.0
    assert decision["reason_codes"] == ["HIGH_PRIORITY_SCORE"]

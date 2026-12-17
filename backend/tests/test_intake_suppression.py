from fastapi.testclient import TestClient
from sqlalchemy import select, func

from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.db.models import Obligation, ScopedLead, WorkflowJob
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token


def test_high_fit_suppressed_lead_gets_no_initial_clock(
    p01_db_session,
):
    organization = Organization(
        name="P03 Suppression Test Organization",
        slug="p03-suppression-test-org",
    )
    p01_db_session.add(organization)
    p01_db_session.flush()

    team = Team(
        organization_id=organization.id,
        name="P03 Suppression Test Team",
    )
    p01_db_session.add(team)
    p01_db_session.flush()

    token = "p03-suppression-test-token"
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username="p03-suppression-test-user",
        role="rep",
        token_hash=hash_access_token(token),
        is_active=True,
    )
    p01_db_session.add(user)
    p01_db_session.commit()

    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            headers = {"Authorization": f"Bearer {token}"}

            staged = client.post(
                "/api/v1/intake-batches",
                headers=headers,
                json={
                    "intake_type": "manual",
                    "idempotency_key": "p03-suppression-batch-001",
                    "source": "manual",
                    "rows": [
                        {
                            "source": "manual",
                            "external_record_id": "suppressed-lead-001",
                            "source_revision": "revision-1",
                            "values": {
                                "lead_id": "P03-SUPPRESSED-001",
                                "contact_name": "Suppressed Contact",
                                "contact_email": "suppressed@example.com",
                                "source": "manual",
                                "stage": "Hot",
                                "declared_need": "Product demonstration",
                                "contact_available": True,
                                "synthetic_outreach_status": "suppressed",
                                "pending_follow_up": False,
                                "engagement_events": [],
                                "received_at": "2026-11-23T09:00:00+05:30",
                            },
                        }
                    ],
                },
            )

            assert staged.status_code == 201, staged.text
            batch_id = staged.json()["batch_id"]

            processed = client.post(
                f"/api/v1/intake-batches/{batch_id}/process",
                headers=headers,
            )

            assert processed.status_code == 200, processed.text
            assert processed.json()["rows"][0]["status"] == "accepted"

        lead = p01_db_session.scalar(select(ScopedLead))
        assert lead is not None
        assert lead.declared_need == "Product demonstration"

        job = p01_db_session.scalar(select(WorkflowJob))
        assert job is not None
        assert job.payload["eligibility"]["eligible"] is False
        assert job.payload["eligibility"]["reason_codes"] == [
            "OUTREACH_SUPPRESSED"
        ]
        assert job.payload["initial_obligation_id"] is None
        assert job.payload["initial_response_clock"] is None

        initial_clock_count = p01_db_session.scalar(
            select(func.count()).select_from(Obligation).where(
                Obligation.kind == "initial"
            )
        )
        assert initial_clock_count == 0

    finally:
        app.dependency_overrides.clear()

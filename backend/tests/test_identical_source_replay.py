from sqlalchemy import func, select

from app.db.models import (
    Obligation,
    ScopedLead,
    SourceObservation,
    WorkflowJob,
)
from app.db.models.intake import IntakeBatch
from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token
from fastapi.testclient import TestClient


def test_identical_source_revision_in_new_batch_does_not_duplicate_clock(
    p01_db_session,
):
    organization = Organization(
        name="Identical Source Replay Organization",
        slug="identical-source-replay-org",
    )
    p01_db_session.add(organization)
    p01_db_session.flush()

    team = Team(
        organization_id=organization.id,
        name="Identical Source Replay Team",
    )
    p01_db_session.add(team)
    p01_db_session.flush()

    token = "identical-source-replay-token"
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username="identical-source-replay-user",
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

            values = {
                "lead_id": "LEAD-IDENTICAL-SOURCE-001",
                "contact_name": "Identical Replay Contact",
                "contact_email": "identical@example.com",
                "source": "manual",
                "stage": "Warm",
                "declared_need": "Explicit need",
                "contact_available": True,
                "synthetic_outreach_status": "eligible",
                "received_at": "2026-11-23T09:00:00+05:30",
                "engagement_events": [],
            }

            def submit_and_process(batch_key):
                payload = {
                    "intake_type": "manual",
                    "idempotency_key": batch_key,
                    "source": "manual",
                    "rows": [
                        {
                            "source": "manual",
                            "external_record_id": "external-identical-001",
                            "source_revision": "revision-1",
                            "values": values,
                        }
                    ],
                }

                staged = client.post(
                    "/api/v1/intake-batches",
                    headers=headers,
                    json=payload,
                )
                assert staged.status_code == 201, staged.text

                batch_id = staged.json()["batch_id"]

                processed = client.post(
                    f"/api/v1/intake-batches/{batch_id}/process",
                    headers=headers,
                )
                assert processed.status_code == 200, processed.text
                return processed.json()

            first = submit_and_process("identical-source-batch-001")
            second = submit_and_process("identical-source-batch-002")

            assert first["rows"][0]["status"] == "accepted"
            assert second["rows"][0]["status"] in {
                "duplicate",
                "accepted",
            }

            assert p01_db_session.scalar(
                select(func.count()).select_from(IntakeBatch)
            ) == 2

            assert p01_db_session.scalar(
                select(func.count()).select_from(ScopedLead)
            ) == 1

            assert p01_db_session.scalar(
                select(func.count()).select_from(SourceObservation)
            ) == 1

            assert p01_db_session.scalar(
                select(func.count()).select_from(WorkflowJob)
            ) == 1

            assert p01_db_session.scalar(
                select(func.count()).select_from(Obligation).where(
                    Obligation.kind == "initial"
                )
            ) == 1

    finally:
        app.dependency_overrides.clear()

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy import select, func

from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.db.models.intake import IntakeBatch, IntakeRow
from app.db.models import Obligation
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token


def create_org_team(db):
    organization = Organization(
        name="P02 Intake Test Organization",
        slug="p02-intake-test-org",
    )
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name="P02 Intake Test Team",
    )
    db.add(team)
    db.flush()

    return organization, team


def create_user(db, organization, team):
    token = "p02-intake-test-token"
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username="p02-intake-test-user",
        role="rep",
        token_hash=hash_access_token(token),
        is_active=True,
    )
    db.add(user)
    db.flush()
    return token


@pytest.fixture
def p02_client(p01_db_session):
    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def valid_values(lead_id="P02-LEAD-001"):
    return {
        "lead_id": lead_id,
        "contact_name": "Test Contact",
        "contact_email": "contact@example.com",
        "source": "website",
        "stage": "new",
    }


def batch_payload():
    return {
        "intake_type": "csv",
        "idempotency_key": "p02-batch-replay-001",
        "source": "website-import",
        "filename": "leads.csv",
        "rows": [
            {
                "source": "website",
                "external_record_id": "EXT-001",
                "source_revision": "1",
                "values": valid_values(),
            },
            {
                "source": "website",
                "external_record_id": "EXT-002",
                "source_revision": "1",
                "values": valid_values("P02-LEAD-002"),
            },
            {
                "source": "website",
                "external_record_id": "EXT-003",
                "source_revision": "1",
                "values": {
                    "lead_id": "P02-LEAD-003",
                    "contact_name": "",
                    "source": "website",
                },
            },
        ],
    }


def test_p02_intake_requires_authentication(p02_client):
    response = p02_client.post(
        "/api/v1/intake-batches",
        json=batch_payload(),
    )
    assert response.status_code == 401


def test_p02_stages_valid_and_invalid_rows(p02_client, p01_db_session):
    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()

    response = p02_client.post(
        "/api/v1/intake-batches",
        headers={"Authorization": f"Bearer {token}"},
        json=batch_payload(),
    )

    assert response.status_code == 201, response.text

    result = response.json()
    assert result["row_count"] == 3
    assert result["replayed"] is False
    assert [row["status"] for row in result["rows"]] == [
        "staged",
        "staged",
        "invalid",
    ]
    assert result["rows"][2]["validation_errors"]


def test_p02_exact_batch_replay_does_not_duplicate_rows(
    p02_client,
    p01_db_session,
):
    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}
    payload = batch_payload()

    first = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=payload,
    )
    assert first.status_code == 201, first.text

    second = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=payload,
    )
    assert second.status_code == 201, second.text

    assert second.json()["replayed"] is True
    assert second.json()["batch_id"] == first.json()["batch_id"]
    assert len(second.json()["rows"]) == 3

    assert p01_db_session.query(IntakeBatch).count() == 1
    assert p01_db_session.query(IntakeRow).count() == 3


def test_p02_changed_payload_with_same_key_returns_conflict(
    p02_client,
    p01_db_session,
):
    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}
    payload = batch_payload()

    first = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=payload,
    )
    assert first.status_code == 201, first.text

    changed = batch_payload()
    changed["rows"][0]["values"]["contact_name"] = "Changed Contact"

    second = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=changed,
    )

    assert second.status_code == 409


def test_process_valid_intake_row_creates_lead_job_observation_and_audit(
    p02_client,
    p01_db_session,
):
    from app.db.models import (
        AuditEvent,
        IntakeBatch,
        IntakeRow,
        ScopedLead,
        SourceObservation,
        WorkflowJob,
    )

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    received_at = "2026-11-20T17:50:00+05:30"

    batch_response = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json={
            "intake_type": "manual",
            "idempotency_key": "process-valid-batch-001",
            "source": "manual",
            "rows": [
                {
                    "source": "manual",
                    "external_record_id": "external-process-001",
                    "source_revision": "revision-1",
                    "values": {
                        "lead_id": "LEAD-P02-PROCESS-001",
                        "contact_name": "Test Contact",
                        "contact_email": "test@example.com",
                        "source": "manual",
                        "stage": "Warm",
                        "declared_need": "Product demonstration",
                        "contact_available": True,
                        "synthetic_outreach_status": "eligible",
                        "pending_follow_up": False,
                        "engagement_events": [],
                        "received_at": received_at,
                    },
                }
            ],
        },
    )

    assert batch_response.status_code == 201, batch_response.text
    batch_id = batch_response.json()["batch_id"]

    process_response = p02_client.post(
        f"/api/v1/intake-batches/{batch_id}/process",
        headers=headers,
    )

    assert process_response.status_code == 200, process_response.text
    result = process_response.json()
    assert result["status"] == "completed"
    assert result["rows"][0]["status"] == "accepted"

    assert p01_db_session.scalar(
        select(func.count()).select_from(ScopedLead)
    ) == 1

    assert p01_db_session.scalar(
        select(func.count()).select_from(SourceObservation)
    ) == 1

    assert p01_db_session.scalar(
        select(func.count()).select_from(WorkflowJob)
    ) == 1

    obligations = p01_db_session.scalars(
        select(Obligation).where(Obligation.kind == "initial")
    ).all()

    assert len(obligations) == 1
    obligation = obligations[0]

    assert obligation.due_at == datetime.fromisoformat(
        "2026-11-23T09:20:00+05:30"
    )
    assert obligation.calendar_id == "APEX-WEEKDAY"
    assert obligation.calendar_version == "1.0.0"
    assert obligation.policy_id == "APEX-RESPONSE"
    assert obligation.policy_version == "1.0.0"
    assert obligation.logical_sequence == 1

    audit = p01_db_session.scalar(
        select(AuditEvent).where(AuditEvent.action == "lead.created")
    )
    assert audit is not None
    assert audit.correlation_id

    row = p01_db_session.scalar(
        select(IntakeRow).where(IntakeRow.batch_id == batch_id)
    )
    assert row.status == "accepted"
    assert row.lead_id is not None
    assert row.source_observation_id is not None

    batch = p01_db_session.get(IntakeBatch, batch_id)
    assert batch.status == "completed"


def test_processing_same_batch_twice_does_not_create_duplicates(
    p02_client,
    p01_db_session,
):
    from app.db.models import (
        AuditEvent,
        ScopedLead,
        SourceObservation,
        WorkflowJob,
    )

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "intake_type": "manual",
        "idempotency_key": "process-replay-batch-001",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "external-replay-001",
                "source_revision": "revision-1",
                "values": {
                    "lead_id": "LEAD-P02-REPLAY-001",
                    "contact_name": "Replay Contact",
                    "contact_email": "replay@example.com",
                    "source": "manual",
                    "stage": "Warm",
                    "contact_available": True,
                    "synthetic_outreach_status": "eligible",
                    "pending_follow_up": False,
                    "engagement_events": [],
                    "received_at": "2026-11-23T09:00:00+05:30",
                },
            }
        ],
    }

    staged = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=payload,
    )
    assert staged.status_code == 201, staged.text
    batch_id = staged.json()["batch_id"]

    first = p02_client.post(
        f"/api/v1/intake-batches/{batch_id}/process",
        headers=headers,
    )
    assert first.status_code == 200, first.text

    second = p02_client.post(
        f"/api/v1/intake-batches/{batch_id}/process",
        headers=headers,
    )
    assert second.status_code == 200, second.text

    assert first.json()["status"] == "completed"
    assert second.json()["status"] == "completed"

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
        select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == "lead.created"
        )
    ) == 1

    assert p01_db_session.scalar(
        select(func.count()).select_from(Obligation).where(
            Obligation.kind == "initial"
        )
    ) == 1


def test_new_source_revision_requires_review_without_overwriting_lead(
    p02_client,
    p01_db_session,
):
    from app.db.models import (
        ScopedLead,
        SourceObservation,
        WorkflowJob,
        IntakeRow,
    )

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    first_payload = {
        "intake_type": "manual",
        "idempotency_key": "revision-batch-001",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "external-revision-001",
                "source_revision": "revision-1",
                "values": {
                    "lead_id": "LEAD-P02-REVISION-001",
                    "contact_name": "Original Contact",
                    "contact_email": "original@example.com",
                    "source": "manual",
                    "stage": "Warm",
                    "declared_need": "Original need",
                    "contact_available": True,
                    "synthetic_outreach_status": "eligible",
                    "received_at": "2026-11-23T09:00:00+05:30",
                },
            }
        ],
    }

    first_stage = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=first_payload,
    )
    assert first_stage.status_code == 201, first_stage.text

    first_batch_id = first_stage.json()["batch_id"]

    first_process = p02_client.post(
        f"/api/v1/intake-batches/{first_batch_id}/process",
        headers=headers,
    )
    assert first_process.status_code == 200, first_process.text
    assert first_process.json()["rows"][0]["status"] == "accepted"

    second_payload = {
        "intake_type": "manual",
        "idempotency_key": "revision-batch-002",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "external-revision-001",
                "source_revision": "revision-2",
                "values": {
                    "lead_id": "LEAD-P02-REVISION-001",
                    "contact_name": "Changed Contact",
                    "contact_email": "changed@example.com",
                    "source": "manual",
                    "stage": "Hot",
                    "declared_need": "Changed need",
                    "contact_available": True,
                    "received_at": "2026-11-23T10:00:00+05:30",
                },
            }
        ],
    }

    second_stage = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=second_payload,
    )
    assert second_stage.status_code == 201, second_stage.text

    second_batch_id = second_stage.json()["batch_id"]

    second_process = p02_client.post(
        f"/api/v1/intake-batches/{second_batch_id}/process",
        headers=headers,
    )
    assert second_process.status_code == 200, second_process.text

    result = second_process.json()
    assert result["status"] == "needs_review"
    assert result["rows"][0]["status"] == "needs_review"

    lead = p01_db_session.scalar(select(ScopedLead))
    assert lead.stage == "Warm"
    assert lead.declared_need == "Original need"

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

    review_row = p01_db_session.scalar(
        select(IntakeRow).where(IntakeRow.batch_id == second_batch_id)
    )
    assert review_row.validation_errors[-1]["code"] == "NEW_SOURCE_REVISION_REVIEW"


def test_invalid_row_correction_creates_linked_row_and_is_idempotent(
    p02_client,
    p01_db_session,
):
    from app.db.models import IntakeCorrection, IntakeRow

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    batch_payload = {
        "intake_type": "manual",
        "idempotency_key": "correction-test-batch-001",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "correction-external-001",
                "source_revision": "revision-1",
                "values": {
                    "lead_id": "LEAD-P02-CORRECTION-001",
                    "contact_name": "Correction Test",
                    "contact_email": "invalid-email",
                    "source": "manual",
                    "stage": "Warm",
                    "declared_need": "Test correction",
                },
            }
        ],
    }

    staged = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=batch_payload,
    )
    assert staged.status_code == 201, staged.text

    original_row_id = staged.json()["rows"][0]["row_id"]
    assert staged.json()["rows"][0]["status"] == "invalid"

    original = p01_db_session.get(IntakeRow, original_row_id)
    assert original is not None
    original_values = dict(original.requested_values)
    original_version = original.row_version

    correction_payload = {
        "idempotency_key": "correction-test-001",
        "expected_row_version": original_version,
        "corrected_values": {
            "lead_id": "LEAD-P02-CORRECTION-001",
            "contact_name": "Correction Test",
            "contact_email": "corrected@example.com",
            "source": "manual",
            "stage": "Warm",
            "declared_need": "Test correction",
        },
    }

    correction_url = (
        f"/api/v1/intake-batches/rows/{original_row_id}/corrections"
    )

    corrected = p02_client.post(
        correction_url,
        headers=headers,
        json=correction_payload,
    )
    assert corrected.status_code == 201, corrected.text

    result = corrected.json()
    assert result["status"] == "staged"
    assert result["replayed"] is False
    assert result["original_row_id"] == original_row_id
    assert result["corrected_row_id"] != original_row_id

    replay = p02_client.post(
        correction_url,
        headers=headers,
        json=correction_payload,
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["replayed"] is True
    assert replay.json()["corrected_row_id"] == result["corrected_row_id"]

    p01_db_session.expire_all()

    original_after = p01_db_session.get(IntakeRow, original_row_id)
    assert original_after.status == "invalid"
    assert original_after.requested_values == original_values
    assert original_after.row_version == original_version

    corrected_row = p01_db_session.get(
        IntakeRow,
        result["corrected_row_id"],
    )
    assert corrected_row.status == "staged"
    assert corrected_row.requested_values["contact_email"] == "corrected@example.com"

    assert p01_db_session.scalar(
        select(func.count()).select_from(IntakeRow)
    ) == 2

    assert p01_db_session.scalar(
        select(func.count()).select_from(IntakeCorrection)
    ) == 1


def test_corrected_row_can_be_processed_without_changing_original(
    p02_client,
    p01_db_session,
):
    from app.db.models import (
        IntakeRow,
        IntakeCorrection,
        ScopedLead,
        SourceObservation,
        WorkflowJob,
        AuditEvent,
    )

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    batch_payload = {
        "intake_type": "manual",
        "idempotency_key": "correction-process-batch-001",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "correction-process-external-001",
                "source_revision": "revision-1",
                "values": {
                    "lead_id": "LEAD-P02-CORRECTION-PROCESS-001",
                    "contact_name": "Process Test",
                    "contact_email": "invalid-email",
                    "source": "manual",
                    "stage": "Warm",
                },
            }
        ],
    }

    staged = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=batch_payload,
    )
    assert staged.status_code == 201, staged.text

    batch_id = staged.json()["batch_id"]
    original_row_id = staged.json()["rows"][0]["row_id"]

    original = p01_db_session.get(IntakeRow, original_row_id)
    original_values = dict(original.requested_values)
    original_version = original.row_version

    correction_payload = {
        "idempotency_key": "correction-process-001",
        "expected_row_version": original_version,
        "corrected_values": {
            "lead_id": "LEAD-P02-CORRECTION-PROCESS-001",
            "contact_name": "Process Test",
            "contact_email": "process@example.com",
            "source": "manual",
            "stage": "Warm",
        },
    }

    correction = p02_client.post(
        f"/api/v1/intake-batches/rows/{original_row_id}/corrections",
        headers=headers,
        json=correction_payload,
    )
    assert correction.status_code == 201, correction.text

    corrected_row_id = correction.json()["corrected_row_id"]

    processed = p02_client.post(
        f"/api/v1/intake-batches/{batch_id}/process",
        headers=headers,
    )
    assert processed.status_code == 200, processed.text

    result_rows = processed.json()["rows"]
    original_result = next(
        row for row in result_rows if row["row_id"] == original_row_id
    )
    corrected_result = next(
        row for row in result_rows if row["row_id"] == corrected_row_id
    )

    assert original_result["status"] == "invalid"
    assert corrected_result["status"] == "accepted"
    assert corrected_result["lead_id"] is not None

    p01_db_session.expire_all()

    original_after = p01_db_session.get(IntakeRow, original_row_id)
    assert original_after.status == "invalid"
    assert original_after.requested_values == original_values
    assert original_after.row_version == original_version

    corrected_after = p01_db_session.get(IntakeRow, corrected_row_id)
    assert corrected_after.status == "accepted"

    assert p01_db_session.scalar(
        select(func.count()).select_from(IntakeCorrection)
    ) == 1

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
        select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == "lead.created"
        )
    ) == 1


def test_review_queue_returns_only_rows_in_users_team(
    p02_client,
    p01_db_session,
):
    from app.db.models import IntakeRow

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "intake_type": "manual",
        "idempotency_key": "review-queue-batch-001",
        "source": "manual",
        "rows": [
            {
                "source": "manual",
                "external_record_id": "review-queue-external-001",
                "source_revision": "revision-1",
                "values": {
                    "lead_id": "LEAD-P02-REVIEW-QUEUE-001",
                    "contact_name": "Review Queue Test",
                    "contact_email": "invalid-email",
                    "source": "manual",
                    "stage": "Warm",
                },
            }
        ],
    }

    staged = p02_client.post(
        "/api/v1/intake-batches",
        headers=headers,
        json=payload,
    )
    assert staged.status_code == 201, staged.text

    batch_id = staged.json()["batch_id"]

    row_id = staged.json()["rows"][0]["row_id"]
    row = p01_db_session.get(IntakeRow, row_id)
    row.status = "needs_review"
    row.validation_errors = [
        {
            "field": "source_identity",
            "code": "TEST_REVIEW",
            "message": "Review queue test item.",
        }
    ]
    p01_db_session.commit()

    response = p02_client.get(
        "/api/v1/intake-batches/review-queue",
        headers=headers,
    )
    assert response.status_code == 200, response.text

    result = response.json()
    assert result["count"] == 1
    assert result["rows"][0]["row_id"] == row_id
    assert result["rows"][0]["batch_id"] == batch_id
    assert result["rows"][0]["status"] == "needs_review"


def test_worker_gemini_wording_does_not_change_persisted_decision(
    p02_client,
    p01_db_session,
    monkeypatch,
):
    from app.db.models import AuditEvent, Obligation, WorkflowJob, WorkflowRun
    from app.services.gemini_explainer import GeminiExplainer
    from app.services.llm_config import LLMConfig
    from app.worker import process_one_job

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    received_at = "2026-11-20T17:50:00+05:30"

    def submit_lead(lead_id, external_id, idempotency_key):
        response = p02_client.post(
            "/api/v1/intake-batches",
            headers=headers,
            json={
                "intake_type": "manual",
                "idempotency_key": idempotency_key,
                "source": "manual",
                "rows": [
                    {
                        "source": "manual",
                        "external_record_id": external_id,
                        "source_revision": "revision-1",
                        "values": {
                            "lead_id": lead_id,
                            "contact_name": "Test Contact",
                            "contact_email": "test@example.com",
                            "source": "manual",
                            "stage": "Warm",
                            "declared_need": "Product demonstration",
                            "contact_available": True,
                            "synthetic_outreach_status": "eligible",
                            "pending_follow_up": False,
                            "engagement_events": [],
                            "received_at": received_at,
                        },
                    }
                ],
            },
        )
        assert response.status_code == 201, response.text

        batch_id = response.json()["batch_id"]
        processed = p02_client.post(
            f"/api/v1/intake-batches/{batch_id}/process",
            headers=headers,
        )
        assert processed.status_code == 200, processed.text
        assert processed.json()["status"] == "completed"

    # First durable run: provider disabled.
    monkeypatch.setattr(LLMConfig, "EXPLANATION_ENABLED", False)
    monkeypatch.setattr(LLMConfig, "PROVIDER", "gemini")
    monkeypatch.setattr(LLMConfig, "API_KEY", "test-key")
    monkeypatch.setattr(LLMConfig, "MODEL", "test-model")

    def unexpected_provider_call(_context):
        raise AssertionError("Provider must not run while disabled.")

    monkeypatch.setattr(
        GeminiExplainer,
        "enhance",
        unexpected_provider_call,
    )

    submit_lead(
        "P07-WORKER-OFF",
        "p07-worker-off",
        "p07-worker-off-batch",
    )
    assert process_one_job(p01_db_session, "p07-worker-off") is True

    # Second durable run: provider enabled, but fully mocked.
    monkeypatch.setattr(LLMConfig, "EXPLANATION_ENABLED", True)

    def mocked_success(context):
        recommendation = context.final_recommendation
        return {
            "summary": (
                f"{recommendation['action']} priority score "
                f"{recommendation['priority_score']}/100. "
                "Mocked provider wording."
            ),
            "status": "success",
            "provider": "gemini",
            "model": "test-model",
            "reason": "mock_success",
            "latency_ms": "1",
        }

    monkeypatch.setattr(GeminiExplainer, "enhance", mocked_success)

    submit_lead(
        "P07-WORKER-ON",
        "p07-worker-on",
        "p07-worker-on-batch",
    )
    assert process_one_job(p01_db_session, "p07-worker-on") is True

    runs = p01_db_session.scalars(
        select(WorkflowRun).order_by(WorkflowRun.created_at)
    ).all()
    assert len(runs) == 2

    off_run, on_run = runs

    # Persisted authority must remain equivalent.
    assert off_run.recommendation == on_run.recommendation
    assert off_run.score == on_run.score
    assert off_run.eligible is True
    assert on_run.eligible is True
    assert off_run.reason_codes == on_run.reason_codes
    assert (
        off_run.decision_snapshot["recommendation"]
        == on_run.decision_snapshot["recommendation"]
    )
    assert (
        off_run.decision_snapshot["eligibility"]
        == on_run.decision_snapshot["eligibility"]
    )
    off_clock = off_run.decision_snapshot["initial_response_clock"]
    on_clock = on_run.decision_snapshot["initial_response_clock"]
    assert {
        key: value for key, value in off_clock.items()
        if key != "obligation_id"
    } == {
        key: value for key, value in on_clock.items()
        if key != "obligation_id"
    }
    assert (
        off_run.decision_snapshot["agent_sequence"]
        == on_run.decision_snapshot["agent_sequence"]
    )
    off_outputs = off_run.decision_snapshot["agent_outputs"]
    on_outputs = on_run.decision_snapshot["agent_outputs"]

    # The two independently created leads have different identities.
    # All other agent evidence must remain identical.
    off_intake = off_outputs["lead_intake"]["validated_lead"]
    on_intake = on_outputs["lead_intake"]["validated_lead"]

    assert {
        key: value for key, value in off_outputs.items()
        if key != "lead_intake"
    } == {
        key: value for key, value in on_outputs.items()
        if key != "lead_intake"
    }

    assert {
        key: value for key, value in off_intake.items()
        if key != "lead_id"
    } == {
        key: value for key, value in on_intake.items()
        if key != "lead_id"
    }

    assert off_outputs["lead_intake"]["status"] == (
        on_outputs["lead_intake"]["status"]
    )
    assert off_outputs["lead_intake"]["errors"] == (
        on_outputs["lead_intake"]["errors"]
    )

    # Only explanation wording and provider execution metadata may differ.
    assert (
        off_run.decision_snapshot["explanation"]["summary"]
        != on_run.decision_snapshot["explanation"]["summary"]
    )
    off_trace = next(
        item for item in off_run.decision_snapshot["execution_trace"]
        if item["node"] == "gemini_explanation"
    )
    on_trace = next(
        item for item in on_run.decision_snapshot["execution_trace"]
        if item["node"] == "gemini_explanation"
    )
    assert off_trace["status"] == "skipped"
    assert off_trace["reason"] == "disabled_by_configuration"
    assert on_trace["status"] == "success"
    assert on_trace["provider"] == "gemini"

    # The Friday-to-Monday response deadline must remain unchanged.
    obligations = p01_db_session.scalars(
        select(Obligation)
        .where(Obligation.kind == "initial")
        .order_by(Obligation.created_at)
    ).all()
    assert len(obligations) == 2
    expected_due = datetime.fromisoformat(
        "2026-11-23T09:20:00+05:30"
    )
    assert obligations[0].due_at == expected_due
    assert obligations[1].due_at == expected_due

    jobs = p01_db_session.scalars(
        select(WorkflowJob).order_by(WorkflowJob.created_at)
    ).all()
    assert len(jobs) == 2
    assert all(job.status == "completed" for job in jobs)

    audits = p01_db_session.scalars(
        select(AuditEvent)
        .where(AuditEvent.action == "workflow.evaluated")
        .order_by(AuditEvent.occurred_at)
    ).all()
    assert len(audits) == 2
    assert audits[0].after_snapshot["recommendation"] == (
        audits[1].after_snapshot["recommendation"]
    )
    assert audits[0].after_snapshot["score"] == (
        audits[1].after_snapshot["score"]
    )
    off_audit_clock = audits[0].evidence["initial_response_clock"]
    on_audit_clock = audits[1].evidence["initial_response_clock"]
    assert {
        key: value for key, value in off_audit_clock.items()
        if key != "obligation_id"
    } == {
        key: value for key, value in on_audit_clock.items()
        if key != "obligation_id"
    }


def test_p07_v01_durable_scenario_provider_matrix(
    p02_client,
    p01_db_session,
    monkeypatch,
):
    import json
    from types import SimpleNamespace

    from app.db.models import (
        AuditEvent,
        Obligation,
        ScopedLead,
        WorkflowJob,
        WorkflowRun,
    )
    from app.services.gemini_explainer import GeminiExplainer
    from app.services.llm_config import LLMConfig
    from app.worker import process_one_job

    organization, team = create_org_team(p01_db_session)
    token = create_user(p01_db_session, organization, team)
    p01_db_session.commit()
    headers = {"Authorization": f"Bearer {token}"}

    scenarios = [
        {
            "key": "A",
            "received_at": "2026-11-20T17:50:00+05:30",
            "contact_available": True,
            "outreach": "eligible",
        },
        {
            "key": "B",
            "received_at": "2026-11-23T09:00:00+05:30",
            "contact_available": True,
            "outreach": "eligible",
        },
        {
            "key": "C",
            "received_at": "2026-11-23T09:05:00+05:30",
            "contact_available": False,
            "outreach": "eligible",
        },
        {
            "key": "D",
            "received_at": "2026-11-23T09:06:00+05:30",
            "contact_available": True,
            "outreach": "suppressed",
        },
    ]

    modes = {
        "off": ("skipped", "disabled_by_configuration"),
        "valid_mock": ("completed", "none"),
        "timeout": ("fallback", "timeout"),
        "malformed": ("fallback", "malformed_response"),
        "unsupported": ("fallback", "unsupported_output"),
    }

    results = {}

    monkeypatch.setattr(LLMConfig, "PROVIDER", "gemini")
    monkeypatch.setattr(LLMConfig, "API_KEY", "test-key")
    monkeypatch.setattr(LLMConfig, "MODEL", "test-model")

    for mode, (expected_status, expected_reason) in modes.items():
        monkeypatch.setattr(
            LLMConfig,
            "EXPLANATION_ENABLED",
            mode != "off",
        )

        prompts = []

        class MockModels:
            @staticmethod
            def generate_content(**kwargs):
                prompt = kwargs["contents"]
                prompts.append(prompt)

                evidence_text = prompt.split(
                    "Structured evidence:\n", 1
                )[1]
                evidence = json.loads(evidence_text)

                if mode == "timeout":
                    raise TimeoutError("simulated provider timeout")

                if mode == "malformed":
                    return SimpleNamespace(text="")

                if mode == "unsupported":
                    return SimpleNamespace(
                        text="This lead may be worth reviewing."
                    )

                action = evidence["recommendation"]
                score = evidence["priority_score"]
                return SimpleNamespace(
                    text=(
                        f"{action} is the recommendation with "
                        f"priority score {score}/100."
                    )
                )

        class MockClient:
            def __init__(self, **kwargs):
                self.models = MockModels()

        if mode == "off":
            def unexpected_client(**kwargs):
                raise AssertionError(
                    "Provider-off mode created a Gemini client."
                )

            monkeypatch.setattr(
                "app.services.gemini_explainer.genai.Client",
                unexpected_client,
            )
        else:
            monkeypatch.setattr(
                "app.services.gemini_explainer.genai.Client",
                MockClient,
            )

        batch_rows = []
        for scenario in scenarios:
            lead_id = f"P07-MATRIX-{mode}-{scenario['key']}"
            external_id = f"p07-matrix-{mode}-{scenario['key'].lower()}"

            batch_rows.append({
                "source": "manual",
                "external_record_id": external_id,
                "source_revision": "1",
                "values": {
                    "lead_id": lead_id,
                    "contact_name": "Fixture Contact",
                    "contact_email": "fixture@example.com",
                    "source": "manual",
                    "stage": "new",
                    "contact_available": scenario["contact_available"],
                    "synthetic_outreach_status": scenario["outreach"],
                    "pending_follow_up": False,
                    "engagement_events": [],
                    "received_at": scenario["received_at"],
                },
            })

        batch_response = p02_client.post(
            "/api/v1/intake-batches",
            headers=headers,
            json={
                "intake_type": "manual",
                "idempotency_key": f"p07-matrix-{mode}-batch",
                "source": "manual",
                "rows": batch_rows,
            },
        )
        assert batch_response.status_code == 201, batch_response.text

        batch_id = batch_response.json()["batch_id"]
        process_response = p02_client.post(
            f"/api/v1/intake-batches/{batch_id}/process",
            headers=headers,
        )
        assert process_response.status_code == 200, process_response.text

        leads = {
            lead.lead_id.rsplit("-", 1)[-1]: lead
            for lead in p01_db_session.scalars(
                select(ScopedLead).where(
                    ScopedLead.organization_id == organization.id,
                    ScopedLead.team_id == team.id,
                )
            ).all()
            if lead.lead_id.startswith(f"P07-MATRIX-{mode}-")
        }
        assert set(leads) == {"A", "B", "C", "D"}

        # Assign only the two eligible scenarios, consistently in all modes.
        for key in ("A", "B"):
            obligation = p01_db_session.scalar(
                select(Obligation).where(
                    Obligation.lead_id == leads[key].id,
                    Obligation.kind == "initial",
                )
            )
            assert obligation is not None, (mode, key)
            obligation.assigned_user_id = (
                p01_db_session.scalar(
                    select(AppUser).where(
                        AppUser.username == "p02-intake-test-user"
                    )
                ).id
            )

        p01_db_session.commit()

        # Process all four durable jobs. A True return means a job was
        # claimed, so verify completion in the database below.
        for index in range(4):
            assert process_one_job(
                p01_db_session,
                f"p07-matrix-{mode}-{index}",
            ) is True

        jobs = p01_db_session.scalars(
            select(WorkflowJob).where(
                WorkflowJob.lead_id.in_(
                    [lead.id for lead in leads.values()]
                )
            )
        ).all()
        assert len(jobs) == 4
        assert all(job.status == "completed" for job in jobs), [
            (job.status, job.last_error) for job in jobs
        ]

        runs = {
            key: p01_db_session.scalar(
                select(WorkflowRun).where(
                    WorkflowRun.lead_id == leads[key].id
                )
            )
            for key in ("A", "B", "C", "D")
        }
        assert all(run is not None for run in runs.values())

        for key, run in runs.items():
            trace = next(
                item
                for item in run.decision_snapshot["execution_trace"]
                if item["node"] == "gemini_explanation"
            )
            assert trace["status"] == expected_status, (mode, key, trace)
            assert trace["reason"] == expected_reason, (mode, key, trace)

            assert run.decision_snapshot["workflow_status"] == "completed"
            assert run.eligible is (key in ("A", "B"))

        # Check that the provider received only the approved evidence fields.
        if mode != "off":
            assert len(prompts) == 4
            for prompt in prompts:
                evidence = json.loads(
                    prompt.split("Structured evidence:\n", 1)[1]
                )
                assert set(evidence) == {
                    "recommendation",
                    "priority_score",
                    "score_breakdown",
                    "triggered_rules",
                    "executed_agents",
                }
                assert "P07-MATRIX-" not in prompt
                assert "reasons" not in evidence

        queue_response = p02_client.get(
            "/api/v1/rep/queue",
            headers=headers,
        )
        assert queue_response.status_code == 200, queue_response.text

        queue = [
            item
            for item in queue_response.json()
            if item["external_lead_id"].startswith(
                f"P07-MATRIX-{mode}-"
            )
        ]
        assert [item["external_lead_id"] for item in queue] == [
            leads[key].lead_id
            for key in ("A", "B")
        ]

        results[mode] = {
            "runs": {
                key: {
                    "recommendation": run.recommendation,
                    "score": run.score,
                    "eligible": run.eligible,
                    "reason_codes": run.reason_codes,
                    "eligibility": run.decision_snapshot["eligibility"],
                    "clock": {
                        field: value
                        for field, value in (
                            run.decision_snapshot["initial_response_clock"]
                            or {}
                        ).items()
                        if field != "obligation_id"
                    },
                    "agent_sequence": run.decision_snapshot["agent_sequence"],
                    "explanation": run.decision_snapshot["explanation"]["summary"],
                }
                for key, run in runs.items()
            },
            "queue": [
                {
                    "external_lead_id": item["external_lead_id"].rsplit("-", 1)[-1],
                    "kind": item["kind"],
                    "status": item["status"],
                    "due_at": item["due_at"],
                }
                for item in queue
            ],
        }

    baseline = results["off"]

    for mode in modes:
        if mode == "off":
            continue

        for key in ("A", "B", "C", "D"):
            expected = baseline["runs"][key]
            actual = results[mode]["runs"][key]

            for field in (
                "recommendation",
                "score",
                "eligible",
                "reason_codes",
                "eligibility",
                "clock",
                "agent_sequence",
            ):
                assert actual[field] == expected[field], (
                    mode, key, field, actual[field], expected[field]
                )

        assert results[mode]["queue"] == baseline["queue"], mode

    # The published scenario clock expectations remain unchanged.
    assert baseline["runs"]["A"]["clock"]["due_at"] == (
        "2026-11-23T09:20:00+05:30"
    )
    assert baseline["runs"]["B"]["clock"]["due_at"] == (
        "2026-11-23T09:30:00+05:30"
    )

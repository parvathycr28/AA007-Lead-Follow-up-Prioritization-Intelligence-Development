from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.db.models.identity import AppUser
from app.db.models.tenancy import Organization, Team
from app.db.session import get_db
from app.main import app
from app.security.authentication import hash_access_token


def create_scope(db):
    organization = Organization(
        name="P06 Reporting Test Organization",
        slug="p06-reporting-test-org",
    )
    db.add(organization)
    db.flush()

    team = Team(
        organization_id=organization.id,
        name="P06 Reporting Test Team",
    )
    db.add(team)
    db.flush()
    return organization, team


def create_user(db, organization, team, username, role):
    token = f"p06-reporting-token-{username}"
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


@pytest.fixture
def p06_client(p01_db_session):
    def override_get_db():
        yield p01_db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_p06_report_requires_authentication(p06_client):
    response = p06_client.get(
        "/api/v1/reports/team",
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )
    assert response.status_code == 401


def test_p06_export_requires_authentication(p06_client):
    response = p06_client.get(
        "/api/v1/reports/team/export",
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )
    assert response.status_code == 401


def test_p06_report_rejects_rep_role(p06_client, p01_db_session):
    organization, team = create_scope(p01_db_session)
    _, token = create_user(
        p01_db_session, organization, team, "rep-user", "rep"
    )
    p01_db_session.commit()

    response = p06_client.get(
        "/api/v1/reports/team",
        headers=auth(token),
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )
    assert response.status_code == 403


def test_p06_export_rejects_rep_role(p06_client, p01_db_session):
    organization, team = create_scope(p01_db_session)
    _, token = create_user(
        p01_db_session, organization, team, "rep-export-user", "rep"
    )
    p01_db_session.commit()

    response = p06_client.get(
        "/api/v1/reports/team/export",
        headers=auth(token),
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )
    assert response.status_code == 403


def test_p06_manager_can_read_scoped_report(p06_client, p01_db_session):
    organization, team = create_scope(p01_db_session)
    _, token = create_user(
        p01_db_session, organization, team, "manager-read", "manager"
    )
    p01_db_session.commit()

    response = p06_client.get(
        "/api/v1/reports/team",
        headers=auth(token),
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["organization_scope"] == str(organization.id)
    assert body["team_scope"] == str(team.id)
    assert body["sla"]["denominator"] == 0
    assert body["sla"]["on_time_percentage"] is None
    assert body["backlog"]["historical_reconstruction"] == "CURRENT_STATE_ONLY"
    assert any("denominator is zero" in item for item in body["evidence_limitations"])


def test_p06_manager_export_is_audited_and_pii_minimized(
    p06_client,
    p01_db_session,
):
    from sqlalchemy import select
    from app.db.models.audits import AuditEvent

    organization, team = create_scope(p01_db_session)
    _, token = create_user(
        p01_db_session, organization, team, "manager-export", "manager"
    )
    p01_db_session.commit()

    response = p06_client.get(
        "/api/v1/reports/team/export",
        headers=auth(token),
        params={"cutoff": datetime.now(timezone.utc).isoformat()},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 0
    assert body["records"] == []

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "team_report.exported"
        )
    )
    assert audit is not None
    assert audit.organization_id == organization.id
    assert audit.team_id == team.id
    assert audit.evidence["operation"] == "p06_team_report_export"
    assert "contact_email" not in audit.evidence["fields"]
    assert "lead_id" not in audit.evidence["fields"]


def test_p06_deactivated_manager_cannot_read_or_export(
    p06_client,
    p01_db_session,
):
    organization, team = create_scope(p01_db_session)
    manager, token = create_user(
        p01_db_session, organization, team, "manager-revoked", "manager"
    )
    manager.is_active = False
    p01_db_session.commit()

    headers = auth(token)
    cutoff = datetime.now(timezone.utc).isoformat()

    report = p06_client.get(
        "/api/v1/reports/team",
        headers=headers,
        params={"cutoff": cutoff},
    )
    export = p06_client.get(
        "/api/v1/reports/team/export",
        headers=headers,
        params={"cutoff": cutoff},
    )

    assert report.status_code == 401
    assert export.status_code == 401


def test_p06_v01_monday_1000_reconciliation_fixture(
    p06_client,
    p01_db_session,
):
    from sqlalchemy import select

    from app.db.models.actions import ActionEvent
    from app.db.models.audits import AuditEvent
    from app.db.models.leads import ScopedLead
    from app.db.models.obligations import Obligation

    organization, team = create_scope(p01_db_session)
    rep, rep_token = create_user(
        p01_db_session, organization, team, "v01-rep", "rep"
    )
    manager, manager_token = create_user(
        p01_db_session, organization, team, "v01-manager", "manager"
    )
    p01_db_session.commit()

    rep_headers = auth(rep_token)
    manager_headers = auth(manager_token)

    fixture_rows = [
        {
            "lead_id": "P06-V01-A",
            "external_record_id": "P06-V01-EXT-A",
            "received_at": "2026-11-20T17:50:00+05:30",
            "contact_available": True,
            "synthetic_outreach_status": "eligible",
        },
        {
            "lead_id": "P06-V01-B",
            "external_record_id": "P06-V01-EXT-B",
            "received_at": "2026-11-23T09:00:00+05:30",
            "contact_available": True,
            "synthetic_outreach_status": "eligible",
        },
        {
            "lead_id": "P06-V01-C",
            "external_record_id": "P06-V01-EXT-C",
            "received_at": "2026-11-23T09:05:00+05:30",
            "contact_available": False,
            "synthetic_outreach_status": "eligible",
        },
        {
            "lead_id": "P06-V01-D",
            "external_record_id": "P06-V01-EXT-D",
            "received_at": "2026-11-23T09:06:00+05:30",
            "contact_available": True,
            "synthetic_outreach_status": "suppressed",
        },
    ]

    batch = p06_client.post(
        "/api/v1/intake-batches",
        headers=rep_headers,
        json={
            "intake_type": "manual",
            "idempotency_key": "p06-v01-fixture-batch",
            "source": "manual",
            "rows": [
                {
                    "source": "manual",
                    "external_record_id": item["external_record_id"],
                    "source_revision": "1",
                    "values": {
                        "lead_id": item["lead_id"],
                        "contact_name": "Fixture Contact",
                        "contact_email": "fixture@example.com",
                        "source": "manual",
                        "stage": "new",
                        "contact_available": item["contact_available"],
                        "synthetic_outreach_status": item[
                            "synthetic_outreach_status"
                        ],
                        "pending_follow_up": False,
                        "engagement_events": [],
                        "received_at": item["received_at"],
                    },
                }
                for item in fixture_rows
            ],
        },
    )
    assert batch.status_code == 201, batch.text

    processed = p06_client.post(
        f"/api/v1/intake-batches/{batch.json()['batch_id']}/process",
        headers=rep_headers,
    )
    assert processed.status_code == 200, processed.text

    leads = {
        lead.lead_id: lead
        for lead in p01_db_session.scalars(
            select(ScopedLead).where(
                ScopedLead.organization_id == organization.id,
                ScopedLead.team_id == team.id,
            )
        ).all()
    }
    assert len(leads) == 4

    fixture_times = {
        "P06-V01-A": "2026-11-20T17:50:00+05:30",
        "P06-V01-B": "2026-11-23T09:00:00+05:30",
        "P06-V01-C": "2026-11-23T09:05:00+05:30",
        "P06-V01-D": "2026-11-23T09:06:00+05:30",
    }

    for lead_id, timestamp in fixture_times.items():
        audit = p01_db_session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "lead.created",
                AuditEvent.entity_id == str(leads[lead_id].id),
            )
        )
        assert audit is not None
        audit.occurred_at = datetime.fromisoformat(timestamp)

    initial_a = p01_db_session.scalar(
        select(Obligation).where(
            Obligation.lead_id == leads["P06-V01-A"].id,
            Obligation.kind == "initial",
        )
    )
    initial_b = p01_db_session.scalar(
        select(Obligation).where(
            Obligation.lead_id == leads["P06-V01-B"].id,
            Obligation.kind == "initial",
        )
    )
    assert initial_a is not None
    assert initial_b is not None

    initial_a.assigned_user_id = rep.id
    initial_b.assigned_user_id = rep.id
    p01_db_session.commit()

    response = p06_client.post(
        f"/api/v1/rep/obligations/{initial_a.id}/actions",
        headers=rep_headers,
        json={
            "action_type": "response",
            "outcome": "qualified_response",
            "channel": "phone",
            "occurred_at": "2026-11-23T09:18:00+05:30",
            "expected_row_version": initial_a.row_version,
            "idempotency_key": "p06-v01-qualified-response-a",
            "qualifies_as_response": True,
        },
    )
    assert response.status_code == 200, response.text

    response_event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.obligation_id == initial_a.id,
            ActionEvent.action_type == "response",
        )
    )
    assert response_event is not None
    response_event.recorded_at = datetime.fromisoformat(
        "2026-11-23T09:19:00+05:30"
    )

    callback = p06_client.post(
        "/api/v1/obligations/callbacks",
        headers=rep_headers,
        json={
            "lead_id": str(leads["P06-V01-A"].id),
            "committed_callback_at": "2026-11-23T11:30:00+05:30",
            "logical_sequence": 2,
            "idempotency_key": "p06-v01-callback-a",
        },
    )
    assert callback.status_code == 201, callback.text

    callback_obligation = p01_db_session.get(
        Obligation, callback.json()["obligation_id"]
    )
    assert callback_obligation is not None
    callback_obligation.created_at = datetime.fromisoformat(
        "2026-11-23T09:19:00+05:30"
    )

    callback_audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "callback.created",
            AuditEvent.entity_id == str(callback_obligation.id),
        )
    )
    if callback_audit is not None:
        callback_audit.occurred_at = datetime.fromisoformat(
            "2026-11-23T09:19:00+05:30"
        )

    p01_db_session.commit()

    from app.services.p06_reporting_service import P06ReportingService

    report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=datetime.fromisoformat(
            "2026-11-23T10:00:00+05:30"
        ),
        generated_at=datetime.fromisoformat(
            "2026-11-23T10:00:00+05:30"
        ),
    )

    assert report.sla.denominator == 2
    assert report.sla.on_time == 1
    assert report.sla.late == 0
    assert report.sla.open_breaches == 1
    assert report.sla.on_time_percentage == 50.0

    assert report.callbacks.pending == 1
    assert report.callbacks.overdue == 0

    assert report.coverage.eligible_records == 2
    assert report.coverage.excluded_records == 2
    assert report.coverage.exclusion_reason_counts == {
        "MISSING_CONTACT_DATA": 1,
        "OUTREACH_SUPPRESSED": 1,
    }

    assert len(report.drill_down) == 2

    audit_b = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "lead.created",
            AuditEvent.entity_id == str(leads["P06-V01-B"].id),
        )
    )
    assert audit_b is not None
    audit_b.evidence["initial_obligation"]["obligation_id"] = (
        "00000000-0000-4000-8000-000000000000"
    )
    p01_db_session.commit()

    incomplete_clock_report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=datetime.fromisoformat(
            "2026-11-23T10:00:00+05:30"
        ),
        generated_at=datetime.fromisoformat(
            "2026-11-23T10:00:00+05:30"
        ),
    )

    assert incomplete_clock_report.coverage.eligible_records == 2
    assert incomplete_clock_report.coverage.missing_clock_records == 1
    assert incomplete_clock_report.sla.denominator == 1


def test_p06_zero_denominator_percentage_is_undefined(
    p06_client,
    p01_db_session,
):
    from app.services.p06_reporting_service import P06ReportingService

    organization, team = create_scope(p01_db_session)
    manager, _ = create_user(
        p01_db_session, organization, team, "zero-denominator-manager", "manager"
    )
    p01_db_session.commit()

    cutoff = datetime(2026, 11, 23, 10, 0, tzinfo=timezone.utc)
    report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=cutoff,
        generated_at=cutoff,
    )

    assert report.sla.denominator == 0
    assert report.sla.confirmed_outcome_basis == 0
    assert report.sla.on_time_percentage is None
    assert report.sla.confirmed_response_count == 0
    assert any(
        "denominator is zero" in item
        for item in report.evidence_limitations
    )


def test_p06_late_qualifying_response_is_not_an_open_breach(
    p06_client,
    p01_db_session,
):
    from sqlalchemy import select

    from app.db.models.actions import ActionEvent
    from app.db.models.audits import AuditEvent
    from app.db.models.leads import ScopedLead
    from app.db.models.obligations import Obligation
    from app.services.p06_reporting_service import P06ReportingService

    organization, team = create_scope(p01_db_session)
    rep, rep_token = create_user(
        p01_db_session, organization, team, "late-response-rep", "rep"
    )
    manager, _ = create_user(
        p01_db_session, organization, team, "late-response-manager", "manager"
    )
    p01_db_session.commit()

    received_at = "2026-11-20T17:50:00+05:30"
    batch = p06_client.post(
        "/api/v1/intake-batches",
        headers=auth(rep_token),
        json={
            "intake_type": "manual",
            "idempotency_key": "p06-late-response-batch",
            "source": "manual",
            "rows": [{
                "source": "manual",
                "external_record_id": "P06-LATE-EXT-001",
                "source_revision": "1",
                "values": {
                    "lead_id": "P06-LATE-001",
                    "contact_name": "Fixture Contact",
                    "contact_email": "fixture@example.com",
                    "source": "manual",
                    "stage": "new",
                    "contact_available": True,
                    "synthetic_outreach_status": "eligible",
                    "pending_follow_up": False,
                    "engagement_events": [],
                    "received_at": received_at,
                },
            }],
        },
    )
    assert batch.status_code == 201, batch.text

    processed = p06_client.post(
        f"/api/v1/intake-batches/{batch.json()['batch_id']}/process",
        headers=auth(rep_token),
    )
    assert processed.status_code == 200, processed.text

    lead = p01_db_session.scalar(
        select(ScopedLead).where(
            ScopedLead.organization_id == organization.id,
            ScopedLead.team_id == team.id,
        )
    )
    assert lead is not None

    lead_audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "lead.created",
            AuditEvent.entity_id == str(lead.id),
        )
    )
    assert lead_audit is not None
    lead_audit.occurred_at = datetime.fromisoformat(received_at)

    obligation = p01_db_session.scalar(
        select(Obligation).where(
            Obligation.lead_id == lead.id,
            Obligation.kind == "initial",
        )
    )
    assert obligation is not None
    obligation.assigned_user_id = rep.id
    p01_db_session.commit()

    response = p06_client.post(
        f"/api/v1/rep/obligations/{obligation.id}/actions",
        headers=auth(rep_token),
        json={
            "action_type": "response",
            "outcome": "qualified_response",
            "channel": "phone",
            "occurred_at": "2026-11-23T09:30:00+05:30",
            "expected_row_version": obligation.row_version,
            "idempotency_key": "p06-late-response-action",
            "qualifies_as_response": True,
        },
    )
    assert response.status_code == 200, response.text

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.obligation_id == obligation.id,
            ActionEvent.action_type == "response",
        )
    )
    assert event is not None
    event.recorded_at = datetime.fromisoformat(
        "2026-11-23T09:31:00+05:30"
    )
    p01_db_session.commit()

    cutoff = datetime.fromisoformat("2026-11-23T10:00:00+05:30")
    report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=cutoff,
        generated_at=cutoff,
    )

    assert report.sla.denominator == 1
    assert report.sla.on_time == 0
    assert report.sla.late == 1
    assert report.sla.open_breaches == 0
    assert report.sla.on_time_percentage == 0.0
    assert report.drill_down[0].deadline_state == "late"

    event.recorded_at = datetime.fromisoformat(
        "2026-11-23T10:01:00+05:30"
    )
    p01_db_session.commit()

    late_recorded_report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=cutoff,
        generated_at=datetime.fromisoformat(
            "2026-11-23T10:05:00+05:30"
        ),
    )

    assert late_recorded_report.sla.denominator == 1
    assert late_recorded_report.sla.late == 0
    assert late_recorded_report.sla.open_breaches == 1
    assert late_recorded_report.coverage.late_recorded_response_events == 1


def test_p06_correction_linked_response_is_excluded_from_confirmed_metrics(
    p06_client,
    p01_db_session,
):
    from sqlalchemy import select

    from app.db.models.actions import ActionEvent
    from app.db.models.audits import AuditEvent
    from app.db.models.leads import ScopedLead
    from app.db.models.obligations import Obligation
    from app.services.p06_reporting_service import P06ReportingService

    organization, team = create_scope(p01_db_session)
    rep, rep_token = create_user(
        p01_db_session, organization, team, "correction-rep", "rep"
    )
    manager, _ = create_user(
        p01_db_session, organization, team, "correction-manager", "manager"
    )
    p01_db_session.commit()

    received_at = "2026-11-20T17:50:00+05:30"
    batch = p06_client.post(
        "/api/v1/intake-batches",
        headers=auth(rep_token),
        json={
            "intake_type": "manual",
            "idempotency_key": "p06-correction-batch",
            "source": "manual",
            "rows": [{
                "source": "manual",
                "external_record_id": "P06-CORRECTION-EXT-001",
                "source_revision": "1",
                "values": {
                    "lead_id": "P06-CORRECTION-001",
                    "contact_name": "Fixture Contact",
                    "contact_email": "fixture@example.com",
                    "source": "manual",
                    "stage": "new",
                    "contact_available": True,
                    "synthetic_outreach_status": "eligible",
                    "pending_follow_up": False,
                    "engagement_events": [],
                    "received_at": received_at,
                },
            }],
        },
    )
    assert batch.status_code == 201, batch.text

    processed = p06_client.post(
        f"/api/v1/intake-batches/{batch.json()['batch_id']}/process",
        headers=auth(rep_token),
    )
    assert processed.status_code == 200, processed.text

    lead = p01_db_session.scalar(
        select(ScopedLead).where(
            ScopedLead.organization_id == organization.id,
            ScopedLead.team_id == team.id,
        )
    )
    assert lead is not None

    lead_audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "lead.created",
            AuditEvent.entity_id == str(lead.id),
        )
    )
    assert lead_audit is not None
    lead_audit.occurred_at = datetime.fromisoformat(received_at)

    obligation = p01_db_session.scalar(
        select(Obligation).where(
            Obligation.lead_id == lead.id,
            Obligation.kind == "initial",
        )
    )
    assert obligation is not None
    obligation.assigned_user_id = rep.id
    p01_db_session.commit()

    response = p06_client.post(
        f"/api/v1/rep/obligations/{obligation.id}/actions",
        headers=auth(rep_token),
        json={
            "action_type": "response",
            "outcome": "qualified_response",
            "channel": "phone",
            "occurred_at": "2026-11-23T09:18:00+05:30",
            "expected_row_version": obligation.row_version,
            "idempotency_key": "p06-correction-original-response",
            "qualifies_as_response": True,
        },
    )
    assert response.status_code == 200, response.text

    original = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.obligation_id == obligation.id,
            ActionEvent.action_type == "response",
        )
    )
    assert original is not None
    original.recorded_at = datetime.fromisoformat(
        "2026-11-23T09:19:00+05:30"
    )
    p01_db_session.flush()

    correction = ActionEvent(
        organization_id=organization.id,
        team_id=team.id,
        actor_id=rep.id,
        obligation_id=obligation.id,
        action_type="response",
        outcome="corrected_response",
        channel="phone",
        evidence={"qualifies_as_response": True},
        idempotency_key="p06-correction-linked-response",
        corrects_event_id=original.id,
        occurred_at=datetime.fromisoformat(
            "2026-11-23T09:18:30+05:30"
        ),
        recorded_at=datetime.fromisoformat(
            "2026-11-23T09:19:30+05:30"
        ),
    )
    p01_db_session.add(correction)
    p01_db_session.commit()

    cutoff = datetime.fromisoformat("2026-11-23T10:00:00+05:30")
    report = P06ReportingService.build_report(
        db=p01_db_session,
        user=manager,
        cutoff=cutoff,
        generated_at=cutoff,
    )

    assert report.sla.denominator == 1
    assert report.sla.on_time == 0
    assert report.sla.late == 0
    assert report.sla.open_breaches == 0
    assert report.sla.confirmed_outcome_basis == 0
    assert report.sla.on_time_percentage is None
    assert report.sla.confirmed_response_count == 0
    assert report.drill_down[0].deadline_state == "evidence_ambiguous"
    assert report.drill_down[0].resolved_at is None
    assert any(
        "Correction-linked response evidence exists" in item
        for item in report.evidence_limitations
    )


def test_p06_manager_report_isolated_from_other_team(
    p06_client,
    p01_db_session,
):
    from uuid import uuid4

    from app.db.models.audits import AuditEvent
    from app.db.models.leads import ScopedLead
    from app.db.models.obligations import Obligation

    organization, team_a = create_scope(p01_db_session)
    team_b = Team(
        organization_id=organization.id,
        name="P06 Reporting Other Team",
    )
    p01_db_session.add(team_b)
    p01_db_session.flush()

    manager_a, token_a = create_user(
        p01_db_session, organization, team_a,
        "p06-isolation-manager-a", "manager",
    )
    manager_b, token_b = create_user(
        p01_db_session, organization, team_b,
        "p06-isolation-manager-b", "manager",
    )
    actor_a, _ = create_user(
        p01_db_session, organization, team_a,
        "p06-isolation-actor-a", "rep",
    )
    actor_b, _ = create_user(
        p01_db_session, organization, team_b,
        "p06-isolation-actor-b", "rep",
    )

    cutoff = datetime.fromisoformat("2026-11-23T10:00:00+05:30")
    received_at = datetime.fromisoformat("2026-11-23T09:00:00+05:30")
    due_at = datetime.fromisoformat("2026-11-23T09:30:00+05:30")

    obligation_ids = []

    for team, actor, suffix in (
        (team_a, actor_a, "A"),
        (team_b, actor_b, "B"),
    ):
        lead = ScopedLead(
            organization_id=organization.id,
            team_id=team.id,
            lead_id=f"P06-ISOLATION-LEAD-{suffix}",
            source="manual",
            source_record_key=f"p06-isolation-source-{suffix}",
            identity_status="accepted",
            stage="new",
            contact_available=True,
            pending_follow_up=False,
            received_at=received_at,
        )
        p01_db_session.add(lead)
        p01_db_session.flush()

        obligation = Obligation(
            organization_id=organization.id,
            team_id=team.id,
            lead_id=lead.id,
            kind="initial",
            logical_sequence=1,
            status="pending",
            due_at=due_at,
            calendar_id="SYNTHETIC-APEX-WEEKDAY",
            calendar_version="1.0.0",
            policy_id="SYNTHETIC-APEX-RESPONSE",
            policy_version="1.0.0",
        )
        p01_db_session.add(obligation)
        p01_db_session.flush()
        obligation_ids.append(obligation.id)

        p01_db_session.add(
            AuditEvent(
                organization_id=organization.id,
                team_id=team.id,
                actor_id=actor.id,
                action="lead.created",
                entity_type="scoped_lead",
                entity_id=str(lead.id),
                before_snapshot=None,
                after_snapshot={
                    "eligible": True,
                    "initial_obligation_id": str(obligation.id),
                },
                evidence={
                    "eligibility": {
                        "eligible": True,
                        "reason_codes": [],
                    },
                    "initial_obligation": {
                        "obligation_id": str(obligation.id),
                        "kind": "initial",
                        "due_at": due_at.isoformat(),
                    },
                },
                correlation_id=str(uuid4()),
                idempotency_key=None,
                occurred_at=received_at,
            )
        )

    p01_db_session.commit()

    response_a = p06_client.get(
        "/api/v1/reports/team",
        headers=auth(token_a),
        params={"cutoff": cutoff.isoformat()},
    )
    response_b = p06_client.get(
        "/api/v1/reports/team",
        headers=auth(token_b),
        params={"cutoff": cutoff.isoformat()},
    )

    assert response_a.status_code == 200, response_a.text
    assert response_b.status_code == 200, response_b.text

    report_a = response_a.json()
    report_b = response_b.json()

    ids_a = {row["obligation_id"] for row in report_a["drill_down"]}
    ids_b = {row["obligation_id"] for row in report_b["drill_down"]}

    assert report_a["team_scope"] == str(team_a.id)
    assert report_b["team_scope"] == str(team_b.id)
    assert ids_a == {str(obligation_ids[0])}
    assert ids_b == {str(obligation_ids[1])}
    assert ids_a.isdisjoint(ids_b)
    assert report_a["sla"]["denominator"] == 1
    assert report_b["sla"]["denominator"] == 1

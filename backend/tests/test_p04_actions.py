from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.db.models.actions import ActionEvent
from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.models.p04_api import P04ActionCreateRequest
from app.security.authentication import hash_access_token
from app.services.obligation_service import ObligationService
from app.services.p04_action_service import P04ActionService
from app.services.persistence_service import PersistenceService


def create_user(db, organization, team, username):
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username=username,
        role="rep",
        token_hash=hash_access_token(f"token-{username}"),
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def create_scope(db, name, slug):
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


def create_assigned_obligation(db, user, suffix):
    lead_request = P01LeadCreateRequest(
        lead_id=f"P04-LEAD-{suffix}",
        source="p04_test",
        declared_need="P04 test lead",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key=f"p04-lead-{suffix}",
    )
    lead = PersistenceService.create_lead(
        db=db,
        user=user,
        request=lead_request,
    )

    obligation_request = P01ObligationCreateRequest(
        lead_id=lead.lead_id,
        kind="initial",
        logical_sequence=1,
        due_at=datetime.now(timezone.utc) + timedelta(hours=2),
        calendar_id="P04-TEST-CALENDAR",
        policy_version="P04-TEST-POLICY-1",
        idempotency_key=f"p04-obligation-{suffix}",
    )
    created = ObligationService.create(
        db,
        user,
        obligation_request,
    )

    obligation = db.scalar(
        select(Obligation).where(Obligation.id == created.obligation_id)
    )
    obligation.assigned_user_id = user.id
    db.commit()
    return lead, obligation


def action_request(
    *,
    action_type="attempt",
    idempotency_key="p04-action-1",
    expected_row_version=1,
    callback_at=None,
    qualifies_as_response=None,
    disposition=None,
):
    return P04ActionCreateRequest(
        action_type=action_type,
        outcome="connected",
        channel="phone",
        occurred_at=datetime.now(timezone.utc),
        expected_row_version=expected_row_version,
        idempotency_key=idempotency_key,
        callback_at=callback_at,
        qualifies_as_response=qualifies_as_response,
        disposition=disposition,
    )


def test_attempt_records_event_and_increments_version(p01_db_session):
    organization, team = create_scope(
        p01_db_session, "P04 Attempt Org", "p04-attempt-org"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-attempt-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "ATTEMPT"
    )

    result = P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        action_request(),
    )

    assert result.action_type == "attempt"
    assert result.row_version == 2

    saved = p01_db_session.get(Obligation, obligation.id)
    assert saved.status == "in_progress"
    assert saved.row_version == 2

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-action-1"
        )
    )
    assert event is not None
    assert event.actor_id == user.id
    assert event.obligation_id == obligation.id
    assert event.evidence["row_version_before"] == 1
    assert event.evidence["row_version_after"] == 2


def test_stale_action_is_rejected_without_event(p01_db_session):
    organization, team = create_scope(
        p01_db_session, "P04 Stale Org", "p04-stale-org"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-stale-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "STALE"
    )

    P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        action_request(idempotency_key="p04-first-action"),
    )

    with pytest.raises(HTTPException) as error:
        P04ActionService.record(
            p01_db_session,
            user,
            obligation.id,
            action_request(
                idempotency_key="p04-stale-action",
                expected_row_version=1,
            ),
        )

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "STALE_UPDATE"

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-stale-action"
        )
    )
    assert event is None


def test_callback_creates_distinct_obligation_and_linked_event(
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Callback Org", "p04-callback-org"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-callback-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "CALLBACK"
    )
    callback_at = datetime.now(timezone.utc) + timedelta(hours=3)

    result = P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        action_request(
            action_type="callback",
            idempotency_key="p04-callback-action",
            callback_at=callback_at,
        ),
    )

    assert result.callback_obligation_id is not None

    callback = p01_db_session.get(
        Obligation,
        result.callback_obligation_id,
    )
    assert callback is not None
    assert callback.id != obligation.id
    assert callback.kind == "callback"
    assert callback.due_at == callback_at
    assert callback.assigned_user_id == user.id

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-callback-action"
        )
    )
    assert event is not None
    assert event.obligation_id == obligation.id
    assert event.evidence["callback_obligation_id"] == str(callback.id)


def test_identical_action_retry_returns_original_event(p01_db_session):
    organization, team = create_scope(
        p01_db_session, "P04 Retry Org", "p04-retry-org"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-retry-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "RETRY"
    )
    request = action_request(idempotency_key="p04-retry-action")

    first = P04ActionService.record(
        p01_db_session, user, obligation.id, request
    )
    second = P04ActionService.record(
        p01_db_session, user, obligation.id, request
    )

    assert second.action_event_id == first.action_event_id
    assert second.row_version == first.row_version

    events = p01_db_session.scalars(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-retry-action"
        )
    ).all()
    assert len(events) == 1


def test_same_team_but_unassigned_rep_cannot_record_action(
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Assignment Org", "p04-assignment-org"
    )
    assigned_rep = create_user(
        p01_db_session, organization, team, "p04-assigned-rep"
    )
    other_rep = create_user(
        p01_db_session, organization, team, "p04-other-rep"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, assigned_rep, "ASSIGNMENT"
    )

    with pytest.raises(HTTPException) as error:
        P04ActionService.record(
            p01_db_session,
            other_rep,
            obligation.id,
            action_request(idempotency_key="p04-forbidden-action"),
        )

    assert error.value.status_code == 404

    saved = p01_db_session.get(Obligation, obligation.id)
    assert saved.row_version == 1

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-forbidden-action"
        )
    )
    assert event is None



def test_qualified_response_resolves_obligation_and_audits_atomically(
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Qualified Response Org", "p04-qualified-response"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-qualified-response-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "QUALIFIED-RESPONSE"
    )

    result = P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        action_request(
            action_type="response",
            idempotency_key="p04-qualified-response-action",
            qualifies_as_response=True,
        ),
    )

    saved = p01_db_session.get(Obligation, obligation.id)
    assert saved.status == "resolved"
    assert saved.resolved_at is not None
    assert saved.row_version == 2

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-qualified-response-action"
        )
    )
    assert event is not None
    assert event.evidence["qualifies_as_response"] is True
    assert event.evidence["deadline_state"] == "on_time"

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(obligation.id),
            AuditEvent.action == "obligation.resolved",
        )
    )
    assert audit is not None
    assert audit.evidence["operation"] == "p04_qualified_response"
    assert audit.evidence["action_event_id"] == str(event.id)
    assert result.row_version == 2


def test_non_qualified_response_records_event_without_resolution(
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Nonqualified Response Org", "p04-nonqualified"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-nonqualified-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "NONQUALIFIED-RESPONSE"
    )

    P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        action_request(
            action_type="response",
            idempotency_key="p04-nonqualified-response-action",
            qualifies_as_response=False,
        ),
    )

    saved = p01_db_session.get(Obligation, obligation.id)
    assert saved.status == "pending"
    assert saved.resolved_at is None
    assert saved.row_version == 2

    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-nonqualified-response-action"
        )
    )
    assert event is not None
    assert event.evidence["qualifies_as_response"] is False
    assert event.evidence["deadline_state"] is None

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(obligation.id),
            AuditEvent.action == "obligation.resolved",
        )
    )
    assert audit is None


def test_qualified_response_can_schedule_separate_callback_atomically(
    p01_db_session,
):
    organization, team = create_scope(
        p01_db_session, "P04 Response Callback Org", "p04-response-callback"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-response-callback-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "RESPONSE-CALLBACK"
    )
    response_at = datetime(2026, 11, 23, 9, 18, tzinfo=timezone.utc)
    callback_at = datetime(2026, 11, 23, 11, 30, tzinfo=timezone.utc)

    request = P04ActionCreateRequest(
        action_type="response",
        outcome="connected",
        channel="phone",
        occurred_at=response_at,
        expected_row_version=1,
        idempotency_key="p04-response-with-callback",
        qualifies_as_response=True,
        callback_at=callback_at,
    )

    result = P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        request,
    )

    original = p01_db_session.get(Obligation, obligation.id)
    callback = p01_db_session.get(
        Obligation,
        result.callback_obligation_id,
    )
    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-response-with-callback"
        )
    )
    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.entity_id == str(obligation.id),
            AuditEvent.action == "obligation.resolved",
        )
    )

    assert original.status == "resolved"
    assert original.row_version == 2
    assert callback is not None
    assert callback.id != original.id
    assert callback.kind == "callback"
    assert callback.assigned_user_id == user.id
    assert callback.due_at == callback_at
    assert result.callback_obligation_id == str(callback.id)
    assert event is not None
    assert event.action_type == "response"
    assert event.evidence["qualifies_as_response"] is True
    assert event.evidence["callback_obligation_id"] == str(callback.id)
    assert event.evidence["callback_due_at"] == callback_at.isoformat()
    assert audit is not None
    assert audit.evidence["action_event_id"] == str(event.id)


def test_handoff_records_event_without_reassigning_obligation(p01_db_session):
    organization, team = create_scope(
        p01_db_session, "P04 Handoff Org", "p04-handoff"
    )
    user = create_user(
        p01_db_session, organization, team, "p04-handoff-user"
    )
    _, obligation = create_assigned_obligation(
        p01_db_session, user, "HANDOFF"
    )

    request = action_request(
        action_type="handoff",
        idempotency_key="p04-handoff-record",
    )
    result = P04ActionService.record(
        p01_db_session,
        user,
        obligation.id,
        request,
    )

    p01_db_session.refresh(obligation)
    event = p01_db_session.scalar(
        select(ActionEvent).where(
            ActionEvent.idempotency_key == "p04-handoff-record"
        )
    )

    assert result.action_type == "handoff"
    assert event is not None
    assert event.action_type == "handoff"
    assert obligation.assigned_user_id == user.id
    assert obligation.status == "pending"
    assert obligation.row_version == 2
    assert result.callback_obligation_id is None

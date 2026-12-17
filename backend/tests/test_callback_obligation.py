from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.models.p01_api import P01LeadCreateRequest
from app.models.p03_api import P03CallbackCreateRequest
from app.security.authentication import hash_access_token
from app.services.callback_obligation_service import (
    CallbackObligationService,
)
from app.services.persistence_service import PersistenceService


def create_user(db, organization, team, username, role="rep"):
    user = AppUser(
        organization_id=organization.id,
        team_id=team.id,
        username=username,
        role=role,
        token_hash=hash_access_token(f"token-{username}"),
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def create_organization_and_team(db, name, slug):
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


def create_lead(db, user, lead_id, idempotency_key):
    request = P01LeadCreateRequest(
        lead_id=lead_id,
        source="callback_test",
        declared_need="Test declared need",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key=idempotency_key,
    )
    return PersistenceService.create_lead(
        db=db,
        user=user,
        request=request,
    )


def create_callback(
    db,
    user,
    lead,
    committed_at,
    idempotency_key,
    logical_sequence=1,
):
    request = P03CallbackCreateRequest(
        lead_id=lead.lead_id,
        committed_callback_at=committed_at,
        logical_sequence=logical_sequence,
        idempotency_key=idempotency_key,
    )
    return CallbackObligationService.create(
        db=db,
        user=user,
        request=request,
    )


def test_callback_uses_explicit_committed_timestamp(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Timestamp Organization",
        "callback-timestamp-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-timestamp-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-TIMESTAMP-LEAD",
        "callback-timestamp-lead-create",
    )

    committed_at = datetime(
        2026, 11, 23, 11, 30, tzinfo=timezone.utc
    )

    result = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-timestamp-create",
    )

    assert result.kind == "callback"
    assert result.status == "pending"
    assert result.due_at == committed_at
    assert result.logical_sequence == 1


def test_callback_is_separate_from_initial_response_clock(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Separation Organization",
        "callback-separation-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-separation-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-SEPARATION-LEAD",
        "callback-separation-lead-create",
    )

    committed_at = datetime(
        2026, 11, 23, 11, 30, tzinfo=timezone.utc
    )

    callback = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-separation-create",
    )

    obligations = p01_db_session.scalars(
        select(Obligation).where(
            Obligation.organization_id == organization.id,
            Obligation.lead_id == lead.lead_id,
        )
    ).all()

    assert callback.kind == "callback"
    assert callback.due_at == committed_at
    assert all(item.kind != "initial" for item in obligations)


def test_callback_records_versioned_policy_evidence(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Version Organization",
        "callback-version-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-version-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-VERSION-LEAD",
        "callback-version-lead-create",
    )

    committed_at = datetime.now(timezone.utc) + timedelta(hours=3)

    result = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-version-create",
    )

    assert result.calendar_id == "APEX-WEEKDAY"
    assert result.calendar_version == "1.0.0"
    assert result.policy_id == "APEX-RESPONSE"
    assert result.policy_version == "1.0.0"


def test_callback_creation_creates_audit_event(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Audit Organization",
        "callback-audit-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-audit-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-AUDIT-LEAD",
        "callback-audit-lead-create",
    )

    committed_at = datetime.now(timezone.utc) + timedelta(hours=2)

    result = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-audit-create",
    )

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(result.obligation_id),
            AuditEvent.action == "obligation.callback_created",
        )
    )

    assert audit is not None
    assert audit.actor_id == user.id
    assert audit.team_id == team.id
    assert audit.after_snapshot["kind"] == "callback"
    assert audit.after_snapshot["due_at"] == committed_at.isoformat()
    assert audit.evidence["operation"] == "callback_obligation_creation"
    assert audit.evidence["deadline_source"] == (
        "explicit_callback_commitment"
    )


def test_same_idempotency_key_returns_existing_callback(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Idempotency Organization",
        "callback-idempotency-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-idempotency-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-IDEMPOTENCY-LEAD",
        "callback-idempotency-lead-create",
    )

    committed_at = datetime.now(timezone.utc) + timedelta(hours=2)

    first = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-idempotency-key",
    )
    second = create_callback(
        p01_db_session,
        user,
        lead,
        committed_at,
        "callback-idempotency-key",
    )

    assert first.obligation_id == second.obligation_id
    assert first.due_at == second.due_at

    audits = p01_db_session.scalars(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(first.obligation_id),
            AuditEvent.action == "obligation.callback_created",
        )
    ).all()

    assert len(audits) == 1


def test_callback_rejects_unauthorized_team_user(p01_db_session):
    organization, team_a = create_organization_and_team(
        p01_db_session,
        "Callback Scope Organization",
        "callback-scope-org",
    )
    team_b = Team(
        organization_id=organization.id,
        name="Callback Scope Team B",
    )
    p01_db_session.add(team_b)
    p01_db_session.flush()

    user_a = create_user(
        p01_db_session,
        organization,
        team_a,
        "callback-scope-user-a",
    )
    user_b = create_user(
        p01_db_session,
        organization,
        team_b,
        "callback-scope-user-b",
    )
    lead = create_lead(
        p01_db_session,
        user_b,
        "CALLBACK-SCOPE-LEAD",
        "callback-scope-lead-create",
    )

    committed_at = datetime.now(timezone.utc) + timedelta(hours=2)

    with pytest.raises(HTTPException) as error:
        create_callback(
            p01_db_session,
            user_a,
            lead,
            committed_at,
            "callback-scope-create",
        )

    assert error.value.status_code == 404


def test_callback_rejects_naive_committed_timestamp(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Timezone Organization",
        "callback-timezone-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-timezone-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-TIMEZONE-LEAD",
        "callback-timezone-lead-create",
    )

    request = P03CallbackCreateRequest(
        lead_id=lead.lead_id,
        committed_callback_at=datetime(2026, 11, 23, 11, 30),
        logical_sequence=1,
        idempotency_key="callback-timezone-create",
    )

    with pytest.raises(HTTPException) as error:
        CallbackObligationService.create(
            p01_db_session,
            user,
            request,
        )

    assert error.value.status_code == 422
    assert "timezone" in error.value.detail


def test_duplicate_callback_sequence_is_rejected(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Sequence Organization",
        "callback-sequence-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-sequence-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-SEQUENCE-LEAD",
        "callback-sequence-lead-create",
    )

    first_time = datetime.now(timezone.utc) + timedelta(hours=2)
    second_time = first_time + timedelta(hours=1)

    create_callback(
        p01_db_session,
        user,
        lead,
        first_time,
        "callback-sequence-first",
        logical_sequence=1,
    )

    with pytest.raises(HTTPException) as error:
        create_callback(
            p01_db_session,
            user,
            lead,
            second_time,
            "callback-sequence-second",
            logical_sequence=1,
        )

    assert error.value.status_code == 409

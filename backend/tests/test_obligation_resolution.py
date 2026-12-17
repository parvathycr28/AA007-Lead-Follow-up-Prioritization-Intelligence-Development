from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.security.authentication import hash_access_token
from app.services.obligation_resolution_service import (
    ObligationResolutionService,
)
from app.services.obligation_service import ObligationService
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
        source="resolution_test",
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


def create_obligation(db, user, lead, due_at):
    request = P01ObligationCreateRequest(
        lead_id=lead.lead_id,
        kind="initial",
        logical_sequence=1,
        due_at=due_at,
        calendar_id="P03-TEST-CALENDAR",
        policy_version="P03-TEST-POLICY-1",
        idempotency_key=f"resolution-{lead.lead_id}",
    )
    return ObligationService.create(db, user, request)


def test_resolution_exactly_at_due_time_is_on_time(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Exact Resolution Organization",
        "exact-resolution-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "exact-resolution-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "EXACT-RESOLUTION-LEAD",
        "exact-resolution-lead-create",
    )

    due_at = datetime(2026, 11, 23, 9, 20, tzinfo=timezone.utc)
    created = create_obligation(
        p01_db_session,
        user,
        lead,
        due_at,
    )

    result = ObligationResolutionService.resolve(
        p01_db_session,
        user,
        created.obligation_id,
        due_at,
    )

    assert result.status == "resolved"
    assert result.deadline_state == "on_time"
    assert result.resolved_at == due_at
    assert result.due_at == due_at
    assert result.row_version == 2


def test_resolution_after_due_time_is_late(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Late Resolution Organization",
        "late-resolution-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "late-resolution-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "LATE-RESOLUTION-LEAD",
        "late-resolution-lead-create",
    )

    due_at = datetime(2026, 11, 23, 9, 20, tzinfo=timezone.utc)
    created = create_obligation(
        p01_db_session,
        user,
        lead,
        due_at,
    )
    resolved_at = due_at + timedelta(minutes=1)

    result = ObligationResolutionService.resolve(
        p01_db_session,
        user,
        created.obligation_id,
        resolved_at,
    )

    assert result.deadline_state == "late"
    assert result.status == "resolved"
    assert result.due_at == due_at
    assert result.resolved_at == resolved_at


def test_resolution_preserves_versioned_deadline_evidence(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Version Preservation Organization",
        "version-preservation-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "version-preservation-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "VERSION-PRESERVATION-LEAD",
        "version-preservation-lead-create",
    )

    due_at = datetime(2026, 11, 23, 9, 20, tzinfo=timezone.utc)
    created = create_obligation(
        p01_db_session,
        user,
        lead,
        due_at,
    )

    obligation = p01_db_session.get(
        Obligation,
        created.obligation_id,
    )
    obligation.calendar_version = "1.0.0"
    obligation.policy_id = "APEX-RESPONSE"
    obligation.policy_version = "1.0.0"
    p01_db_session.commit()

    result = ObligationResolutionService.resolve(
        p01_db_session,
        user,
        created.obligation_id,
        due_at,
    )

    assert result.due_at == due_at
    assert result.calendar_id == "P03-TEST-CALENDAR"
    assert result.calendar_version == "1.0.0"
    assert result.policy_id == "APEX-RESPONSE"
    assert result.policy_version == "1.0.0"


def test_resolution_creates_audit_event(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Resolution Audit Organization",
        "resolution-audit-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "resolution-audit-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "RESOLUTION-AUDIT-LEAD",
        "resolution-audit-lead-create",
    )

    due_at = datetime.now(timezone.utc) + timedelta(hours=2)
    created = create_obligation(
        p01_db_session,
        user,
        lead,
        due_at,
    )
    resolved_at = due_at - timedelta(minutes=5)

    ObligationResolutionService.resolve(
        p01_db_session,
        user,
        created.obligation_id,
        resolved_at,
    )

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(created.obligation_id),
            AuditEvent.action == "obligation.resolved",
        )
    )

    assert audit is not None
    assert audit.actor_id == user.id
    assert audit.team_id == team.id
    assert audit.before_snapshot["status"] == "pending"
    assert audit.after_snapshot["status"] == "resolved"
    assert audit.after_snapshot["deadline_state"] == "on_time"
    assert audit.evidence["operation"] == "obligation_resolution"


def test_resolution_rejects_unauthorized_team_user(p01_db_session):
    organization, team_a = create_organization_and_team(
        p01_db_session,
        "Resolution Scope Organization",
        "resolution-scope-org",
    )
    team_b = Team(
        organization_id=organization.id,
        name="Resolution Scope Team B",
    )
    p01_db_session.add(team_b)
    p01_db_session.flush()

    user_a = create_user(
        p01_db_session,
        organization,
        team_a,
        "resolution-scope-user-a",
    )
    user_b = create_user(
        p01_db_session,
        organization,
        team_b,
        "resolution-scope-user-b",
    )
    lead = create_lead(
        p01_db_session,
        user_b,
        "RESOLUTION-SCOPE-LEAD",
        "resolution-scope-lead-create",
    )

    due_at = datetime.now(timezone.utc) + timedelta(hours=2)
    created = create_obligation(
        p01_db_session,
        user_b,
        lead,
        due_at,
    )

    with pytest.raises(HTTPException) as error:
        ObligationResolutionService.resolve(
            p01_db_session,
            user_a,
            created.obligation_id,
            due_at - timedelta(minutes=1),
        )

    assert error.value.status_code == 404

    obligation = p01_db_session.get(
        Obligation,
        created.obligation_id,
    )
    assert obligation.status == "pending"
    assert obligation.resolved_at is None


def test_repeated_resolution_is_rejected_without_duplicate_audit(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Repeated Resolution Organization",
        "repeated-resolution-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "repeated-resolution-user",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "REPEATED-RESOLUTION-LEAD",
        "repeated-resolution-lead-create",
    )

    due_at = datetime.now(timezone.utc) + timedelta(hours=2)
    created = create_obligation(
        p01_db_session,
        user,
        lead,
        due_at,
    )
    resolved_at = due_at - timedelta(minutes=1)

    ObligationResolutionService.resolve(
        p01_db_session,
        user,
        created.obligation_id,
        resolved_at,
    )

    with pytest.raises(HTTPException) as error:
        ObligationResolutionService.resolve(
            p01_db_session,
            user,
            created.obligation_id,
            resolved_at,
        )

    assert error.value.status_code == 409

    audits = p01_db_session.scalars(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(created.obligation_id),
            AuditEvent.action == "obligation.resolved",
        )
    ).all()

    assert len(audits) == 1

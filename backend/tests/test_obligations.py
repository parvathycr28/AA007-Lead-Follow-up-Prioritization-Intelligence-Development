from datetime import datetime, timezone, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.security.authentication import hash_access_token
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
        source="integration_test",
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


def obligation_request(
    lead_id,
    idempotency_key="obligation-test-001",
    logical_sequence=1,
    kind="initial",
    due_at=None,
):
    return P01ObligationCreateRequest(
        lead_id=lead_id,
        kind=kind,
        logical_sequence=logical_sequence,
        due_at=due_at or (
            datetime.now(timezone.utc) + timedelta(hours=2)
        ),
        calendar_id="P01-TEST-CALENDAR",
        policy_version="P01-TEST-POLICY-1",
        idempotency_key=idempotency_key,
    )


def test_create_obligation_persists_record_and_audit(
    p01_db_session,
):
    engine = p01_db_session.get_bind()

    organization, team = create_organization_and_team(
        p01_db_session,
        "Obligation Test Organization",
        "obligation-test-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "obligation-test-rep",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "OBL-LEAD-001",
        "obligation-lead-create-001",
    )

    request = obligation_request(lead.lead_id)

    created = ObligationService.create(
        p01_db_session,
        user,
        request,
    )

    assert created.organization_id == organization.id
    assert created.team_id == team.id
    assert created.lead_id == lead.lead_id
    assert created.kind == "initial"
    assert created.logical_sequence == 1
    assert created.status == "pending"
    assert created.row_version == 1
    assert created.calendar_id == "P01-TEST-CALENDAR"
    assert created.policy_version == "P01-TEST-POLICY-1"

    saved_obligation_id = created.obligation_id

    audit = p01_db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.entity_id == str(saved_obligation_id),
            AuditEvent.action == "obligation.created",
        )
    )

    assert audit is not None
    assert audit.actor_id == user.id
    assert audit.team_id == team.id
    assert audit.after_snapshot["kind"] == "initial"
    assert audit.evidence["operation"] == (
        "durable_obligation_creation"
    )

    # Verify persistence using a separate database session.
    with Session(
        bind=engine,
        expire_on_commit=False,
    ) as restarted_db:
        persisted = restarted_db.get(
            Obligation,
            saved_obligation_id,
        )

        assert persisted is not None
        assert persisted.organization_id == organization.id
        assert persisted.team_id == team.id
        assert persisted.status == "pending"
        assert persisted.due_at.tzinfo is not None

        persisted_audit = restarted_db.scalar(
            select(AuditEvent).where(
                AuditEvent.organization_id == organization.id,
                AuditEvent.entity_id == str(saved_obligation_id),
                AuditEvent.action == "obligation.created",
            )
        )

        assert persisted_audit is not None


def test_callback_obligation_can_be_created(p01_db_session):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Callback Test Organization",
        "callback-test-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "callback-test-rep",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "CALLBACK-LEAD-001",
        "callback-lead-create-001",
    )

    created = ObligationService.create(
        p01_db_session,
        user,
        obligation_request(
            lead.lead_id,
            idempotency_key="callback-obligation-001",
            logical_sequence=1,
            kind="callback",
        ),
    )

    assert created.kind == "callback"
    assert created.logical_sequence == 1
    assert created.status == "pending"


def test_obligation_idempotent_replay_returns_original(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Idempotency Test Organization",
        "obligation-idempotency-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "idempotency-test-rep",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "IDEMPOTENCY-LEAD-001",
        "idempotency-lead-create-001",
    )

    request = obligation_request(
        lead.lead_id,
        idempotency_key="obligation-idempotency-001",
    )

    first = ObligationService.create(
        p01_db_session,
        user,
        request,
    )
    second = ObligationService.create(
        p01_db_session,
        user,
        request,
    )

    assert first.obligation_id == second.obligation_id

    obligations = p01_db_session.scalars(
        select(Obligation).where(
            Obligation.organization_id == organization.id,
            Obligation.lead_id == lead.lead_id,
        )
    ).all()

    assert len(obligations) == 1


def test_reused_idempotency_key_with_different_request_is_rejected(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Idempotency Conflict Organization",
        "obligation-idempotency-conflict-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "idempotency-conflict-rep",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "IDEMPOTENCY-CONFLICT-LEAD",
        "idempotency-conflict-lead-create",
    )

    first_request = obligation_request(
        lead.lead_id,
        idempotency_key="obligation-reused-key",
        logical_sequence=1,
    )
    second_request = obligation_request(
        lead.lead_id,
        idempotency_key="obligation-reused-key",
        logical_sequence=2,
    )

    ObligationService.create(
        p01_db_session,
        user,
        first_request,
    )

    with pytest.raises(HTTPException) as error:
        ObligationService.create(
            p01_db_session,
            user,
            second_request,
        )

    assert error.value.status_code == 409


def test_duplicate_logical_sequence_is_rejected(
    p01_db_session,
):
    organization, team = create_organization_and_team(
        p01_db_session,
        "Logical Sequence Organization",
        "obligation-sequence-org",
    )
    user = create_user(
        p01_db_session,
        organization,
        team,
        "sequence-test-rep",
    )
    lead = create_lead(
        p01_db_session,
        user,
        "SEQUENCE-LEAD-001",
        "sequence-lead-create-001",
    )

    ObligationService.create(
        p01_db_session,
        user,
        obligation_request(
            lead.lead_id,
            idempotency_key="sequence-first-key",
            logical_sequence=1,
        ),
    )

    with pytest.raises(HTTPException) as error:
        ObligationService.create(
            p01_db_session,
            user,
            obligation_request(
                lead.lead_id,
                idempotency_key="sequence-second-key",
                logical_sequence=1,
            ),
        )

    assert error.value.status_code == 409


def test_obligation_access_is_limited_to_user_team_and_org(
    p01_db_session,
):
    organization_a, team_a = create_organization_and_team(
        p01_db_session,
        "Scope Organization A",
        "obligation-scope-org-a",
    )
    organization_b, team_b = create_organization_and_team(
        p01_db_session,
        "Scope Organization B",
        "obligation-scope-org-b",
    )

    user_a = create_user(
        p01_db_session,
        organization_a,
        team_a,
        "scope-user-a",
    )
    user_b = create_user(
        p01_db_session,
        organization_b,
        team_b,
        "scope-user-b",
    )

    lead_a = create_lead(
        p01_db_session,
        user_a,
        "DUPLICATE-LEAD-ID",
        "scope-lead-a-create",
    )
    lead_b = create_lead(
        p01_db_session,
        user_b,
        "DUPLICATE-LEAD-ID",
        "scope-lead-b-create",
    )

    assert lead_a.external_lead_id == lead_b.external_lead_id
    assert lead_a.lead_id != lead_b.lead_id

    obligation_b = ObligationService.create(
        p01_db_session,
        user_b,
        obligation_request(
            lead_b.lead_id,
            idempotency_key="scope-obligation-b",
        ),
    )

    with pytest.raises(HTTPException) as read_error:
        ObligationService.get(
            p01_db_session,
            user_a,
            obligation_b.obligation_id,
        )

    assert read_error.value.status_code == 404

    with pytest.raises(HTTPException) as create_error:
        ObligationService.create(
            p01_db_session,
            user_a,
            obligation_request(
                lead_b.lead_id,
                idempotency_key="scope-obligation-unauthorized",
            ),
        )

    assert create_error.value.status_code == 404

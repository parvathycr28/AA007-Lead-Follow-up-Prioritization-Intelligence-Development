from datetime import datetime, timezone

from app.db.models.identity import AppUser
from app.db.models.obligations import Obligation
from app.db.models.tenancy import Organization, Team
from app.models.p01_api import (
    P01LeadCreateRequest,
    P01ObligationCreateRequest,
)
from app.security.authentication import hash_access_token
from app.services.obligation_service import ObligationService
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


def test_changing_assignee_preserves_original_deadline_and_versions(
    p01_db_session,
):
    organization = Organization(
        name="Assignment Invariance Organization",
        slug="assignment-invariance-org",
    )
    p01_db_session.add(organization)
    p01_db_session.flush()

    team = Team(
        organization_id=organization.id,
        name="Assignment Invariance Team",
    )
    p01_db_session.add(team)
    p01_db_session.flush()

    first_user = create_user(
        p01_db_session,
        organization,
        team,
        "assignment-first-user",
    )
    second_user = create_user(
        p01_db_session,
        organization,
        team,
        "assignment-second-user",
    )

    lead_request = P01LeadCreateRequest(
        lead_id="ASSIGNMENT-INVARIANCE-LEAD",
        source="assignment_test",
        declared_need="Test declared need",
        stage="new",
        contact_available=True,
        pending_follow_up=False,
        idempotency_key="assignment-invariance-lead-create",
    )
    lead = PersistenceService.create_lead(
        db=p01_db_session,
        user=first_user,
        request=lead_request,
    )

    original_due_at = datetime(
        2026, 11, 23, 9, 20, tzinfo=timezone.utc
    )

    obligation_request = P01ObligationCreateRequest(
        lead_id=lead.lead_id,
        kind="initial",
        logical_sequence=1,
        due_at=original_due_at,
        calendar_id="APEX-WEEKDAY",
        policy_version="1.0.0",
        idempotency_key="assignment-invariance-obligation",
    )
    created = ObligationService.create(
        p01_db_session,
        first_user,
        obligation_request,
    )

    obligation = p01_db_session.get(
        Obligation,
        created.obligation_id,
    )
    obligation.assigned_user_id = first_user.id
    obligation.status = "assigned"
    obligation.calendar_version = "1.0.0"
    obligation.policy_id = "APEX-RESPONSE"
    p01_db_session.commit()

    original_evidence = {
        "due_at": obligation.due_at,
        "calendar_id": obligation.calendar_id,
        "calendar_version": obligation.calendar_version,
        "policy_id": obligation.policy_id,
        "policy_version": obligation.policy_version,
    }

    obligation.assigned_user_id = second_user.id
    p01_db_session.commit()
    p01_db_session.refresh(obligation)

    assert obligation.assigned_user_id == second_user.id
    assert obligation.due_at == original_evidence["due_at"]
    assert obligation.calendar_id == original_evidence["calendar_id"]
    assert obligation.calendar_version == original_evidence["calendar_version"]
    assert obligation.policy_id == original_evidence["policy_id"]
    assert obligation.policy_version == original_evidence["policy_version"]

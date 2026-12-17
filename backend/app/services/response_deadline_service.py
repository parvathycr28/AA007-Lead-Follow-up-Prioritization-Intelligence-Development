from datetime import datetime
from uuid import UUID

from app.db.models.obligations import Obligation
from app.rules.response_policy import SYNTHETIC_APEX_RESPONSE_POLICY
from app.rules.working_calendar import SYNTHETIC_APEX_WEEKDAY_CALENDAR
from app.services.deadline_calculator import add_business_minutes


def build_initial_response_obligation(
    organization_id: UUID,
    team_id: UUID,
    lead_id: UUID,
    received_at: datetime,
) -> Obligation:
    """Build the initial-response obligation from the original intake time."""

    policy = SYNTHETIC_APEX_RESPONSE_POLICY
    calendar = SYNTHETIC_APEX_WEEKDAY_CALENDAR

    if (
        policy.calendar_id != calendar.calendar_id
        or policy.calendar_version != calendar.version
    ):
        raise ValueError("Response policy and working calendar do not match.")

    due_at = add_business_minutes(
        start_at=received_at,
        business_minutes=policy.first_response_minutes,
        calendar=calendar,
    )

    return Obligation(
        organization_id=organization_id,
        team_id=team_id,
        lead_id=lead_id,
        kind="initial",
        logical_sequence=1,
        status="pending",
        due_at=due_at,
        calendar_id=calendar.calendar_id,
        calendar_version=calendar.version,
        policy_id=policy.policy_id,
        policy_version=policy.version,
        row_version=1,
    )


def build_callback_obligation(
    organization_id: UUID,
    team_id: UUID,
    lead_id: UUID,
    committed_callback_at: datetime,
    logical_sequence: int = 1,
) -> Obligation:
    """Build a callback obligation from an explicitly committed callback time.

    Callback deadlines are not calculated using the initial-response target.
    The committed callback timestamp is the deadline.
    """

    if (
        committed_callback_at.tzinfo is None
        or committed_callback_at.utcoffset() is None
    ):
        raise ValueError(
            "committed_callback_at must include a timezone."
        )

    if (
        not isinstance(logical_sequence, int)
        or isinstance(logical_sequence, bool)
        or logical_sequence < 1
    ):
        raise ValueError("logical_sequence must be a positive integer.")

    policy = SYNTHETIC_APEX_RESPONSE_POLICY
    calendar = SYNTHETIC_APEX_WEEKDAY_CALENDAR

    if (
        policy.calendar_id != calendar.calendar_id
        or policy.calendar_version != calendar.version
    ):
        raise ValueError("Response policy and working calendar do not match.")

    return Obligation(
        organization_id=organization_id,
        team_id=team_id,
        lead_id=lead_id,
        kind="callback",
        logical_sequence=logical_sequence,
        status="pending",
        due_at=committed_callback_at,
        calendar_id=calendar.calendar_id,
        calendar_version=calendar.version,
        policy_id=policy.policy_id,
        policy_version=policy.version,
        row_version=1,
    )

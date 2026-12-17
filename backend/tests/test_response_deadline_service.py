from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services.response_deadline_service import (
    build_callback_obligation,
    build_initial_response_obligation,
)


IST = ZoneInfo("Asia/Kolkata")


def test_callback_uses_explicit_committed_time():
    committed_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    obligation = build_callback_obligation(
        organization_id=uuid4(),
        team_id=uuid4(),
        lead_id=uuid4(),
        committed_callback_at=committed_at,
    )

    assert obligation.kind == "callback"
    assert obligation.logical_sequence == 1
    assert obligation.due_at == committed_at
    assert obligation.status == "pending"


def test_callback_uses_separate_logical_sequence():
    committed_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    obligation = build_callback_obligation(
        organization_id=uuid4(),
        team_id=uuid4(),
        lead_id=uuid4(),
        committed_callback_at=committed_at,
        logical_sequence=2,
    )

    assert obligation.kind == "callback"
    assert obligation.logical_sequence == 2


def test_callback_records_calendar_and_policy_versions():
    committed_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    obligation = build_callback_obligation(
        organization_id=uuid4(),
        team_id=uuid4(),
        lead_id=uuid4(),
        committed_callback_at=committed_at,
    )

    assert obligation.calendar_id == "APEX-WEEKDAY"
    assert obligation.calendar_version == "1.0.0"
    assert obligation.policy_id == "APEX-RESPONSE"
    assert obligation.policy_version == "1.0.0"


def test_callback_rejects_timezone_naive_timestamp():
    with pytest.raises(ValueError, match="must include a timezone"):
        build_callback_obligation(
            organization_id=uuid4(),
            team_id=uuid4(),
            lead_id=uuid4(),
            committed_callback_at=datetime(2026, 11, 23, 11, 30),
        )


@pytest.mark.parametrize("sequence", [0, -1, True, 1.5])
def test_callback_rejects_invalid_logical_sequence(sequence):
    with pytest.raises(ValueError, match="positive integer"):
        build_callback_obligation(
            organization_id=uuid4(),
            team_id=uuid4(),
            lead_id=uuid4(),
            committed_callback_at=datetime(2026, 11, 23, 11, 30, tzinfo=IST),
            logical_sequence=sequence,
        )


def test_initial_response_clock_remains_separate_from_callback():
    received_at = datetime(2026, 11, 20, 17, 50, tzinfo=IST)
    callback_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    organization_id = uuid4()
    team_id = uuid4()
    lead_id = uuid4()

    initial = build_initial_response_obligation(
        organization_id=organization_id,
        team_id=team_id,
        lead_id=lead_id,
        received_at=received_at,
    )

    callback = build_callback_obligation(
        organization_id=organization_id,
        team_id=team_id,
        lead_id=lead_id,
        committed_callback_at=callback_at,
    )

    assert initial.kind == "initial"
    assert callback.kind == "callback"
    assert initial.due_at == datetime(2026, 11, 23, 9, 20, tzinfo=IST)
    assert callback.due_at == callback_at
    assert initial.logical_sequence == 1
    assert callback.logical_sequence == 1

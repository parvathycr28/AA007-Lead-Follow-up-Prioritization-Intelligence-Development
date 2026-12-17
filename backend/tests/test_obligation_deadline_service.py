from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.services.obligation_deadline_service import get_deadline_state


IST = ZoneInfo("Asia/Kolkata")


def make_obligation(due_at, resolved_at=None):
    return SimpleNamespace(
        due_at=due_at,
        resolved_at=resolved_at,
    )


def test_unresolved_callback_before_due_time_is_due():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)
    evaluated_at = datetime(2026, 11, 23, 11, 20, tzinfo=IST)

    assert get_deadline_state(make_obligation(due_at), evaluated_at) == "due"


def test_unresolved_callback_at_exact_due_time_is_due():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    assert get_deadline_state(make_obligation(due_at), due_at) == "due"


def test_unresolved_callback_after_due_time_is_overdue():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)
    evaluated_at = datetime(2026, 11, 23, 11, 31, tzinfo=IST)

    assert get_deadline_state(make_obligation(due_at), evaluated_at) == "overdue"


def test_callback_resolved_exactly_at_due_time_is_on_time():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)

    obligation = make_obligation(due_at, resolved_at=due_at)

    assert get_deadline_state(obligation, due_at) == "on_time"


def test_callback_resolved_before_due_time_is_on_time():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)
    resolved_at = datetime(2026, 11, 23, 11, 25, tzinfo=IST)

    obligation = make_obligation(due_at, resolved_at=resolved_at)

    assert get_deadline_state(obligation, due_at) == "on_time"


def test_callback_resolved_after_due_time_is_late():
    due_at = datetime(2026, 11, 23, 11, 30, tzinfo=IST)
    resolved_at = datetime(2026, 11, 23, 11, 31, tzinfo=IST)

    obligation = make_obligation(due_at, resolved_at=resolved_at)

    assert get_deadline_state(obligation, resolved_at) == "late"


def test_naive_evaluation_timestamp_is_rejected():
    obligation = make_obligation(
        datetime(2026, 11, 23, 11, 30, tzinfo=IST)
    )

    with pytest.raises(ValueError, match="as_of must include a timezone"):
        get_deadline_state(obligation, datetime(2026, 11, 23, 11, 30))


def test_naive_due_timestamp_is_rejected():
    obligation = make_obligation(datetime(2026, 11, 23, 11, 30))

    with pytest.raises(ValueError, match="obligation.due_at must include a timezone"):
        get_deadline_state(
            obligation,
            datetime(2026, 11, 23, 11, 30, tzinfo=IST),
        )


def test_naive_resolution_timestamp_is_rejected():
    obligation = make_obligation(
        datetime(2026, 11, 23, 11, 30, tzinfo=IST),
        resolved_at=datetime(2026, 11, 23, 11, 30),
    )

    with pytest.raises(ValueError, match="obligation.resolved_at must include a timezone"):
        get_deadline_state(
            obligation,
            datetime(2026, 11, 23, 11, 30, tzinfo=IST),
        )

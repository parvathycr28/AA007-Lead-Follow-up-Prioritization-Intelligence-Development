from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.rules.working_calendar import (
    SYNTHETIC_APEX_WEEKDAY_CALENDAR,
)
from app.services.deadline_calculator import add_business_minutes


CALENDAR = SYNTHETIC_APEX_WEEKDAY_CALENDAR
IST = ZoneInfo("Asia/Kolkata")


@pytest.mark.parametrize(
    ("start_at", "minutes", "expected"),
    [
        (
            datetime(2026, 11, 20, 17, 50, tzinfo=IST),
            30,
            datetime(2026, 11, 23, 9, 20, tzinfo=IST),
        ),
        (
            datetime(2026, 11, 23, 8, 0, tzinfo=IST),
            30,
            datetime(2026, 11, 23, 9, 30, tzinfo=IST),
        ),
        (
            datetime(2026, 11, 23, 18, 0, tzinfo=IST),
            30,
            datetime(2026, 11, 24, 9, 30, tzinfo=IST),
        ),
        (
            datetime(2026, 11, 21, 12, 0, tzinfo=IST),
            30,
            datetime(2026, 11, 23, 9, 30, tzinfo=IST),
        ),
        (
            datetime(2026, 11, 20, 17, 30, tzinfo=IST),
            30,
            datetime(2026, 11, 20, 18, 0, tzinfo=IST),
        ),
    ],
)
def test_business_deadline_boundaries(start_at, minutes, expected):
    assert add_business_minutes(start_at, minutes, CALENDAR) == expected


def test_business_deadline_skips_configured_holiday():
    holiday_calendar = replace(
        CALENDAR,
        holidays=frozenset({"2026-11-23"}),
    )
    start_at = datetime(2026, 11, 20, 17, 50, tzinfo=IST)

    result = add_business_minutes(start_at, 30, holiday_calendar)

    assert result == datetime(2026, 11, 24, 9, 20, tzinfo=IST)


def test_business_deadline_rejects_naive_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        add_business_minutes(
            datetime(2026, 11, 23, 10, 0),
            30,
            CALENDAR,
        )


@pytest.mark.parametrize("minutes", [0, -5, 1.5, True])
def test_business_deadline_rejects_invalid_duration(minutes):
    start_at = datetime(2026, 11, 23, 10, 0, tzinfo=IST)

    with pytest.raises(ValueError):
        add_business_minutes(start_at, minutes, CALENDAR)

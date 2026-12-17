from dataclasses import dataclass
from datetime import time
from typing import FrozenSet
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class WorkingCalendar:
    """Immutable, versioned working-calendar definition."""

    calendar_id: str
    version: str
    timezone: str
    working_days: FrozenSet[int]
    start_time: time
    end_time: time
    holidays: FrozenSet[str]

    def get_timezone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


SYNTHETIC_APEX_WEEKDAY_CALENDAR = WorkingCalendar(
    calendar_id="APEX-WEEKDAY",
    version="1.0.0",
    timezone="Asia/Kolkata",
    working_days=frozenset({0, 1, 2, 3, 4}),
    start_time=time(9, 0),
    end_time=time(18, 0),
    holidays=frozenset(),
)

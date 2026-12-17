from datetime import datetime, timedelta

from app.rules.working_calendar import WorkingCalendar


def _is_working_day(
    current: datetime,
    calendar: WorkingCalendar,
) -> bool:
    return (
        current.weekday() in calendar.working_days
        and current.date().isoformat() not in calendar.holidays
    )


def _next_working_day_start(
    current: datetime,
    calendar: WorkingCalendar,
) -> datetime:
    next_day = current.date() + timedelta(days=1)
    timezone = calendar.get_timezone()

    while True:
        candidate = datetime.combine(
            next_day,
            calendar.start_time,
            tzinfo=timezone,
        )

        if _is_working_day(candidate, calendar):
            return candidate

        next_day += timedelta(days=1)


def add_business_minutes(
    start_at: datetime,
    business_minutes: int,
    calendar: WorkingCalendar,
) -> datetime:
    """Add working minutes using an immutable working calendar."""

    if start_at.tzinfo is None or start_at.utcoffset() is None:
        raise ValueError("start_at must be timezone-aware.")

    if not isinstance(business_minutes, int) or isinstance(
        business_minutes, bool
    ):
        raise ValueError("business_minutes must be an integer.")

    if business_minutes <= 0:
        raise ValueError("business_minutes must be positive.")

    if not calendar.working_days:
        raise ValueError("Calendar must define working days.")

    if calendar.start_time >= calendar.end_time:
        raise ValueError("Calendar start_time must be before end_time.")

    current = start_at.astimezone(calendar.get_timezone())
    remaining = timedelta(minutes=business_minutes)

    while remaining > timedelta(0):
        if not _is_working_day(current, calendar):
            current = _next_working_day_start(
                current - timedelta(days=1),
                calendar,
            )
            continue

        day_start = datetime.combine(
            current.date(),
            calendar.start_time,
            tzinfo=calendar.get_timezone(),
        )
        day_end = datetime.combine(
            current.date(),
            calendar.end_time,
            tzinfo=calendar.get_timezone(),
        )

        if current < day_start:
            current = day_start

        if current >= day_end:
            current = _next_working_day_start(current, calendar)
            continue

        available = day_end - current

        if remaining <= available:
            return current + remaining

        remaining -= available
        current = _next_working_day_start(current, calendar)

    return current


from datetime import datetime, timezone

from app.db.models.obligations import Obligation


def get_deadline_state(
    obligation: Obligation,
    as_of: datetime,
) -> str:
    """Derive deadline state without changing operational status."""

    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must include a timezone.")

    if (
        obligation.due_at.tzinfo is None
        or obligation.due_at.utcoffset() is None
    ):
        raise ValueError("obligation.due_at must include a timezone.")

    due_at = obligation.due_at.astimezone(timezone.utc)
    evaluated_at = as_of.astimezone(timezone.utc)

    if obligation.resolved_at is not None:
        if (
            obligation.resolved_at.tzinfo is None
            or obligation.resolved_at.utcoffset() is None
        ):
            raise ValueError("obligation.resolved_at must include a timezone.")

        resolved_at = obligation.resolved_at.astimezone(timezone.utc)

        if resolved_at <= due_at:
            return "on_time"

        return "late"

    if evaluated_at <= due_at:
        return "due"

    return "overdue"
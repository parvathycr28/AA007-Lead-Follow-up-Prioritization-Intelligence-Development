from dataclasses import replace
from uuid import uuid4

from app.rules import response_policy, working_calendar
from app.worker import response_clock_snapshot


def test_replay_preserves_original_clock_when_current_policy_changes(
    monkeypatch,
):
    obligation_id = str(uuid4())

    original_snapshot = {
        "obligation_id": obligation_id,
        "kind": "initial",
        "due_at": "2026-11-23T09:20:00+05:30",
        "calendar_id": "APEX-WEEKDAY",
        "calendar_version": "1.0.0",
        "policy_id": "APEX-RESPONSE",
        "policy_version": "1.0.0",
    }

    persisted_job_payload = {
        "initial_obligation_id": obligation_id,
        "initial_response_clock": original_snapshot.copy(),
    }

    # Simulate newer definitions becoming current after the job was created.
    monkeypatch.setattr(
        response_policy,
        "SYNTHETIC_APEX_RESPONSE_POLICY",
        replace(
            response_policy.SYNTHETIC_APEX_RESPONSE_POLICY,
            version="2.0.0",
            first_response_minutes=45,
        ),
    )
    monkeypatch.setattr(
        working_calendar,
        "SYNTHETIC_APEX_WEEKDAY_CALENDAR",
        replace(
            working_calendar.SYNTHETIC_APEX_WEEKDAY_CALENDAR,
            version="2.0.0",
        ),
    )

    replayed_snapshot = response_clock_snapshot(
        persisted_job_payload
    )

    assert replayed_snapshot == original_snapshot
    assert replayed_snapshot["due_at"] == "2026-11-23T09:20:00+05:30"
    assert replayed_snapshot["calendar_version"] == "1.0.0"
    assert replayed_snapshot["policy_version"] == "1.0.0"

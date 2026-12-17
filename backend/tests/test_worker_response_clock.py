
from uuid import uuid4

import pytest

from app.worker import response_clock_snapshot


def make_clock_payload():
    obligation_id = str(uuid4())

    return {
        "initial_obligation_id": obligation_id,
        "initial_response_clock": {
            "obligation_id": obligation_id,
            "kind": "initial",
            "due_at": "2026-11-23T09:20:00+05:30",
            "calendar_id": "APEX-WEEKDAY",
            "calendar_version": "1.0.0",
            "policy_id": "APEX-RESPONSE",
            "policy_version": "1.0.0",
        },
    }


def test_original_clock_snapshot_is_preserved():
    payload = make_clock_payload()

    result = response_clock_snapshot(payload)

    assert result == payload["initial_response_clock"]
    assert result["due_at"] == "2026-11-23T09:20:00+05:30"
    assert result["calendar_version"] == "1.0.0"
    assert result["policy_version"] == "1.0.0"


def test_job_without_initial_clock_returns_none():
    assert response_clock_snapshot({}) is None


def test_obligation_id_without_snapshot_is_rejected():
    payload = {
        "initial_obligation_id": str(uuid4()),
    }

    with pytest.raises(RuntimeError, match="missing or inconsistent"):
        response_clock_snapshot(payload)


def test_mismatched_obligation_ids_are_rejected():
    payload = make_clock_payload()
    payload["initial_response_clock"]["obligation_id"] = str(uuid4())

    with pytest.raises(RuntimeError, match="IDs do not match"):
        response_clock_snapshot(payload)


def test_timezone_naive_due_date_is_rejected():
    payload = make_clock_payload()
    payload["initial_response_clock"]["due_at"] = "2026-11-23T09:20:00"

    with pytest.raises(RuntimeError, match="must include a timezone"):
        response_clock_snapshot(payload)


def test_incomplete_clock_snapshot_is_rejected():
    payload = make_clock_payload()
    del payload["initial_response_clock"]["policy_version"]

    with pytest.raises(RuntimeError, match="incomplete"):
        response_clock_snapshot(payload)


def test_unsupported_obligation_kind_is_rejected():
    payload = make_clock_payload()
    payload["initial_response_clock"]["kind"] = "callback"

    with pytest.raises(RuntimeError, match="unsupported obligation kind"):
        response_clock_snapshot(payload)
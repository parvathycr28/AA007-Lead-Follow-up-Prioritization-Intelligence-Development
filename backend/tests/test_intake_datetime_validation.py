import pytest

from app.services.intake_service import validate_lead_values


TIMESTAMP_FIELDS = (
    "last_contact_at",
    "follow_up_due_at",
    "received_at",
    "source_occurred_at",
)


def valid_values():
    return {
        "lead_id": "DATETIME-TEST-001",
        "contact_name": "Test Contact",
        "contact_email": "test@example.com",
        "source": "website",
        "stage": "Warm",
    }


@pytest.mark.parametrize("field", TIMESTAMP_FIELDS)
def test_naive_datetime_is_rejected(field):
    values = valid_values()
    values[field] = "2026-11-23T09:20:00"

    errors = validate_lead_values(values)

    assert any(
        error["field"] == field
        and error["code"] == "TIMEZONE_REQUIRED"
        for error in errors
    )


@pytest.mark.parametrize("field", TIMESTAMP_FIELDS)
def test_timezone_aware_datetime_is_accepted(field):
    values = valid_values()
    values[field] = "2026-11-23T09:20:00+05:30"

    errors = validate_lead_values(values)

    assert not any(error["field"] == field for error in errors)


@pytest.mark.parametrize("field", TIMESTAMP_FIELDS)
def test_utc_z_datetime_is_accepted(field):
    values = valid_values()
    values[field] = "2026-11-23T03:50:00Z"

    errors = validate_lead_values(values)

    assert not any(error["field"] == field for error in errors)


@pytest.mark.parametrize("field", TIMESTAMP_FIELDS)
def test_invalid_datetime_string_is_rejected(field):
    values = valid_values()
    values[field] = "not-a-datetime"

    errors = validate_lead_values(values)

    assert any(
        error["field"] == field
        and error["code"] == "INVALID_DATETIME"
        for error in errors
    )

import pytest

from app.services.eligibility_service import evaluate_eligibility


def test_eligible_contact_passes_all_hard_gates():
    result = evaluate_eligibility(True, "eligible")

    assert result.eligible is True
    assert result.reason_codes == ()


def test_suppressed_contact_is_excluded():
    result = evaluate_eligibility(True, "suppressed")

    assert result.eligible is False
    assert result.reason_codes == ("OUTREACH_SUPPRESSED",)


@pytest.mark.parametrize("status", [None, "unknown", "unrecognized"])
def test_unknown_outreach_status_fails_closed(status):
    result = evaluate_eligibility(True, status)

    assert result.eligible is False
    assert result.reason_codes == ("OUTREACH_STATUS_UNKNOWN",)


def test_missing_contact_data_fails_hard_gate():
    result = evaluate_eligibility(False, "eligible")

    assert result.eligible is False
    assert result.reason_codes == ("MISSING_CONTACT_DATA",)


def test_multiple_hard_gates_are_recorded():
    result = evaluate_eligibility(False, "suppressed")

    assert result.eligible is False
    assert result.reason_codes == (
        "MISSING_CONTACT_DATA",
        "OUTREACH_SUPPRESSED",
    )

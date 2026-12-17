from dataclasses import dataclass


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    reason_codes: tuple[str, ...]


def evaluate_eligibility(
    contact_available: bool,
    synthetic_outreach_status: str | None,
) -> EligibilityResult:
    """Apply explicit hard gates using synthetic fixture vocabulary."""

    reasons = []

    if not contact_available:
        reasons.append("MISSING_CONTACT_DATA")

    if synthetic_outreach_status == "suppressed":
        reasons.append("OUTREACH_SUPPRESSED")
    elif synthetic_outreach_status != "eligible":
        reasons.append("OUTREACH_STATUS_UNKNOWN")

    return EligibilityResult(
        eligible=not reasons,
        reason_codes=tuple(reasons),
    )

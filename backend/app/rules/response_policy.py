from dataclasses import dataclass


@dataclass(frozen=True)
class ResponsePolicy:
    """Immutable, versioned response policy definition."""

    policy_id: str
    version: str
    calendar_id: str
    calendar_version: str
    first_response_minutes: int


SYNTHETIC_APEX_RESPONSE_POLICY = ResponsePolicy(
    policy_id="APEX-RESPONSE",
    version="1.0.0",
    calendar_id="APEX-WEEKDAY",
    calendar_version="1.0.0",
    first_response_minutes=30,
)

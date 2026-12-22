from datetime import datetime
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class P04ActionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: Literal[
        "attempt",
        "response",
        "callback",
        "disposition",
        "handoff",
    ]
    outcome: str = Field(min_length=1, max_length=100)
    channel: str = Field(min_length=1, max_length=50)
    occurred_at: datetime
    expected_row_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=1, max_length=150)
    evidence: dict[str, Any] = Field(default_factory=dict)
    callback_at: datetime | None = None
    disposition: str | None = Field(default=None, max_length=100)
    qualifies_as_response: bool | None = None

    @field_validator("occurred_at", "callback_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("Timestamp must include a timezone.")
        return value

    @field_validator("outcome", "channel", "idempotency_key")
    @classmethod
    def values_must_not_be_blank(cls, value):
        if not value.strip():
            raise ValueError("Value must not be blank.")
        return value

    @field_validator("disposition")
    @classmethod
    def disposition_must_not_be_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("Disposition must not be blank.")
        return value

    @model_validator(mode="after")
    def validate_action_fields(self):
        if self.action_type == "callback" and self.callback_at is None:
            raise ValueError("callback_at is required for callback actions.")

        if (
            self.action_type not in ("callback", "response")
            and self.callback_at is not None
        ):
            raise ValueError(
                "callback_at is only valid for callback or response actions."
            )

        if (
            self.action_type == "response"
            and self.callback_at is not None
            and self.qualifies_as_response is not True
        ):
            raise ValueError(
                "A callback may only be scheduled with a qualifying response."
            )

        if self.action_type == "disposition" and self.disposition is None:
            raise ValueError("disposition is required for disposition actions.")

        if self.action_type != "disposition" and self.disposition is not None:
            raise ValueError("disposition is only valid for disposition actions.")

        if self.action_type == "response" and self.qualifies_as_response is None:
            raise ValueError(
                "qualifies_as_response must be explicitly supplied for response actions."
            )

        if self.action_type != "response" and self.qualifies_as_response is not None:
            raise ValueError(
                "qualifies_as_response is only valid for response actions."
            )

        return self


class P04ActionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_event_id: str
    obligation_id: str
    callback_obligation_id: str | None = None
    action_type: str
    outcome: str
    channel: str | None
    occurred_at: datetime
    recorded_at: datetime
    row_version: int


class P04QueueItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    obligation_id: str
    lead_id: str
    external_lead_id: str
    kind: str
    status: str
    due_at: datetime
    due_state: str
    row_version: int


class P04LeadContextResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_lead_id: str
    source: str
    stage: str
    declared_need: str | None
    last_contact_at: datetime | None
    contact_available: bool
    pending_follow_up: bool
    follow_up_due_at: datetime | None
    received_at: datetime
    source_occurred_at: datetime | None


class P04LeadDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_id: str
    external_lead_id: str
    organization_id: str
    team_id: str
    lead_context: P04LeadContextResponse
    eligibility: dict[str, Any]
    recommendation: dict[str, Any]
    obligation: P04QueueItemResponse
    action_history: list[P04ActionResponse]

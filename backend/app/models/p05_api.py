from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class P05ManagerQueueItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    obligation_id: str
    lead_id: str
    external_lead_id: str
    kind: str
    status: str
    assigned_user_id: str | None
    assigned_username: str | None
    due_at: datetime
    due_state: str
    row_version: int


class P05ReassignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_user_id: UUID
    expected_row_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=1, max_length=150)

    @field_validator("idempotency_key")
    @classmethod
    def idempotency_key_must_not_be_blank(cls, value):
        if not value.strip():
            raise ValueError("Idempotency key must not be blank.")
        return value


class P05ReassignmentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    obligation_id: str
    previous_assigned_user_id: str | None
    assigned_user_id: str
    assigned_username: str
    due_at: datetime
    row_version: int


class P05TeamRepresentativeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    username: str


class P05EscalationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: str = Field(min_length=1, max_length=50)
    recipient_user_id: UUID
    payload: dict = Field(default_factory=dict)

    @field_validator("level")
    @classmethod
    def level_must_not_be_blank(cls, value):
        if not value.strip():
            raise ValueError("Escalation level must not be blank.")
        return value


class P05EscalationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    obligation_id: str
    obligation_revision: int
    level: str
    status: str
    recipient_user_id: str
    created_at: datetime
    delivered_at: datetime | None



class P05DeferralRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deferred_until: datetime
    reason: str = Field(min_length=1, max_length=500)
    expected_row_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=1, max_length=150)

    @field_validator("deferred_until")
    @classmethod
    def deferred_until_must_be_timezone_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Deferred time must include a timezone.")
        return value

    @field_validator("reason", "idempotency_key")
    @classmethod
    def values_must_not_be_blank(cls, value):
        if not value.strip():
            raise ValueError("Value must not be blank.")
        return value

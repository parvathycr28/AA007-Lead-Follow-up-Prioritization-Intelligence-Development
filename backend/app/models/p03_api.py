from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class P03CallbackCreateRequest(BaseModel):
    """Create a callback obligation from an explicit commitment."""

    model_config = ConfigDict(extra="forbid")

    lead_id: UUID
    committed_callback_at: datetime
    logical_sequence: int = Field(ge=1)
    idempotency_key: str = Field(min_length=1, max_length=150)


class P03CallbackCreateResponse(BaseModel):
    """Callback obligation with its versioned deadline evidence."""

    obligation_id: UUID
    organization_id: UUID
    team_id: UUID
    lead_id: UUID
    kind: Literal["callback"]
    logical_sequence: int
    status: str
    due_at: datetime
    calendar_id: str
    calendar_version: str
    policy_id: str
    policy_version: str
    row_version: int
    created_at: datetime
    updated_at: datetime


class P03ObligationResolutionRequest(BaseModel):
    """Record an explicitly timestamped obligation resolution."""

    model_config = ConfigDict(extra="forbid")

    resolved_at: datetime


class P03ObligationResolutionResponse(BaseModel):
    """Obligation state and immutable deadline evidence after resolution."""

    obligation_id: UUID
    organization_id: UUID
    team_id: UUID
    lead_id: UUID
    kind: Literal["initial", "callback"]
    logical_sequence: int
    status: str
    due_at: datetime
    resolved_at: datetime
    deadline_state: Literal["on_time", "late"]
    calendar_id: str
    calendar_version: str | None
    policy_id: str | None
    policy_version: str
    row_version: int


from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.lead import EngagementEvent


class P01LeadCreateRequest(BaseModel):
    """Request to create a lead within the authenticated user's scope."""

    model_config = ConfigDict(extra="forbid")

    lead_id: str = Field(min_length=1, max_length=150)
    source: str = Field(min_length=1, max_length=100)
    source_record_key: str | None = Field(
        default=None,
        max_length=200,
    )
    declared_need: str | None = None
    stage: str = Field(min_length=1, max_length=100)
    team_id: UUID | None = None
    last_contact_at: datetime | None = None
    contact_available: bool = True
    pending_follow_up: bool = False
    follow_up_due_at: datetime | None = None
    received_at: datetime | None = None
    source_occurred_at: datetime | None = None
    engagement_events: list[EngagementEvent] = Field(
        default_factory=list
    )
    idempotency_key: str = Field(
        min_length=1,
        max_length=150,
    )


class P01LeadCreateResponse(BaseModel):
    """Result of accepting a lead for durable workflow processing."""

    lead_id: UUID
    external_lead_id: str
    organization_id: UUID
    team_id: UUID
    job_id: UUID
    job_status: str
    row_version: int


class P01LeadDetailResponse(BaseModel):
    """Organization/team-scoped lead and latest decision details."""

    lead_id: UUID
    external_lead_id: str
    organization_id: UUID
    team_id: UUID
    source: str
    stage: str
    identity_status: str
    row_version: int
    received_at: datetime
    created_at: datetime
    updated_at: datetime
    latest_decision: dict[str, Any] | None = None
    latest_job: dict[str, Any] | None = None


class P01ExportResponse(BaseModel):
    """Scoped export response."""

    organization_id: UUID
    team_id: UUID | None = None
    exported_at: datetime
    count: int
    leads: list[dict[str, Any]]


class P01ObligationCreateRequest(BaseModel):
    """Explicitly create an obligation for a scoped lead."""

    model_config = ConfigDict(extra="forbid")

    lead_id: UUID
    kind: Literal["initial", "callback"]
    logical_sequence: int = Field(ge=1)
    due_at: datetime
    calendar_id: str = Field(min_length=1, max_length=100)
    policy_version: str = Field(min_length=1, max_length=100)
    idempotency_key: str = Field(min_length=1, max_length=150)


class P01ObligationResponse(BaseModel):
    """Durable obligation details within an authorized scope."""

    obligation_id: UUID
    organization_id: UUID
    team_id: UUID
    lead_id: UUID
    kind: Literal["initial", "callback"]
    logical_sequence: int
    status: str
    assigned_user_id: UUID | None = None
    due_at: datetime
    calendar_id: str
    policy_version: str
    row_version: int
    created_at: datetime
    updated_at: datetime
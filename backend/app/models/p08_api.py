from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class P08ConnectionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: UUID
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Connection name must not be blank.")
        return value


class P08ConnectionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    organization_id: UUID
    team_id: UUID
    name: str
    provider_key: str
    status: str
    created_at: datetime
    updated_at: datetime


class P08ConnectionListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int
    connections: list[P08ConnectionResponse]



class P08CheckpointFreshnessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stream_key: str
    checkpoint_status: str
    cursor_version: int
    last_successful_sync_at: datetime | None
    freshness_state: Literal["not_configured", "never_succeeded", "fresh", "stale"]


class P08ConnectionStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: UUID
    connection_status: str
    source_steward_user_id: UUID | None
    freshness_sla_seconds: int | None
    checkpoints: list[P08CheckpointFreshnessResponse]


P08_MAPPING_REQUIRED_TARGETS = {
    "lead_id",
    "contact_name",
    "contact_email",
    "stage",
}

P08_MAPPING_ALLOWED_TARGETS = P08_MAPPING_REQUIRED_TARGETS | {
    "declared_need",
}


class P08FieldMappingCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mapping_definition: dict[str, str] = Field(min_length=4, max_length=8)

    @field_validator("mapping_definition")
    @classmethod
    def validate_mapping_definition(cls, value: dict[str, str]) -> dict[str, str]:
        normalized: dict[str, str] = {}

        for target, source_field in value.items():
            target = target.strip()
            source_field = source_field.strip()

            if target in normalized:
                raise ValueError("A CRM mapping target may only be specified once.")
            if target not in P08_MAPPING_ALLOWED_TARGETS:
                raise ValueError(f"Unsupported CRM mapping target: {target}")
            if not source_field or len(source_field) > 200:
                raise ValueError("CRM source field names must contain 1 to 200 characters.")
            if source_field in normalized.values():
                raise ValueError("A CRM source field may only be mapped once.")

            normalized[target] = source_field

        missing = P08_MAPPING_REQUIRED_TARGETS - normalized.keys()
        if missing:
            raise ValueError(
                "Missing required CRM mapping targets: " + ", ".join(sorted(missing))
            )

        return normalized


class P08FieldMappingResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    connection_id: UUID
    organization_id: UUID
    team_id: UUID
    version: int
    status: str
    mapping_definition: dict[str, str]
    mapping_hash: str
    review_decision: Literal["accept", "reject"] | None
    reviewed_by_user_id: UUID | None
    reviewed_at: datetime | None
    review_notes: str | None
    created_at: datetime


class P08FieldMappingListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int
    mappings: list[P08FieldMappingResponse]


class P08FieldMappingReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accept", "reject"]
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class P08FieldMappingReviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mapping_id: UUID
    decision: Literal["accept", "reject"]
    mapping_status: str
    provider_qualification: str
    reviewed_at: datetime


class P08CRMPageRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_record_id: str = Field(min_length=1, max_length=255)
    source_revision: str = Field(min_length=1, max_length=200)
    source_occurred_at: datetime | None = None
    payload: dict[str, object]

    @field_validator("external_record_id", "source_revision")
    @classmethod
    def normalize_identity_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("CRM record identity and revision values must not be blank.")
        return value

    @field_validator("source_occurred_at")
    @classmethod
    def require_timezone_for_source_time(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("CRM source occurrence timestamps must include a timezone.")
        return value


class P08CRMPageIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mapping_id: UUID
    stream_key: str = Field(min_length=1, max_length=150)
    idempotency_key: str = Field(min_length=1, max_length=150)
    page_key: str = Field(min_length=1, max_length=500)
    expected_cursor_version: int = Field(ge=0)
    next_cursor_reference: str | None = Field(default=None, max_length=500)
    records: list[P08CRMPageRecord] = Field(max_length=500)

    @field_validator("stream_key", "idempotency_key", "page_key")
    @classmethod
    def normalize_page_identity(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("CRM page identity values must not be blank.")
        return value

    @field_validator("next_cursor_reference")
    @classmethod
    def validate_cursor_reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Cursor references must not be blank.")
        return value


class P08CRMPageIngestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    import_run_id: UUID
    checkpoint_id: UUID
    page_receipt_id: UUID
    status: str
    replayed: bool
    cursor_version: int
    records_received: int
    records_inserted: int
    records_duplicates: int
    records_conflicts: int

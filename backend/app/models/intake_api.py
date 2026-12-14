from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class IntakeRowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=100)
    external_record_id: str = Field(min_length=1, max_length=200)
    source_revision: str = Field(min_length=1, max_length=150)
    values: dict[str, Any]


class IntakeBatchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intake_type: Literal["manual", "csv"]
    idempotency_key: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=100)
    team_id: UUID | None = None
    filename: str | None = Field(default=None, max_length=255)
    rows: list[IntakeRowInput] = Field(min_length=1)


class IntakeCorrectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=1, max_length=200)
    expected_row_version: int = Field(ge=1)
    corrected_values: dict[str, Any]

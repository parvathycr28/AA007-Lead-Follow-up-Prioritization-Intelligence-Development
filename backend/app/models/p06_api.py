from datetime import datetime

from pydantic import BaseModel, ConfigDict


class P06SlaSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    denominator: int
    confirmed_outcome_basis: int
    on_time: int
    late: int
    open_breaches: int
    on_time_percentage: float | None
    confirmed_response_count: int
    median_response_minutes: float | None
    p90_response_minutes: float | None


class P06CallbackSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    pending: int
    overdue: int
    resolved: int


class P06BacklogSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_at: datetime
    total_open: int
    unassigned: int
    overdue: int
    at_risk: int | None
    historical_reconstruction: str


class P06CoverageSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    eligible_records: int
    excluded_records: int
    unknown_eligibility_records: int
    missing_clock_records: int
    late_recorded_response_events: int
    exclusion_reason_counts: dict[str, int]


class P06DrillDownRecord(BaseModel):
    """PII-minimized obligation-level report evidence."""

    model_config = ConfigDict(extra="forbid")

    obligation_id: str
    obligation_kind: str
    status: str
    due_at: datetime
    resolved_at: datetime | None
    deadline_state: str
    response_minutes: float | None
    policy_version: str | None
    calendar_version: str | None


class P06TeamReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_scope: str
    team_scope: str
    cutoff: datetime
    generated_at: datetime
    policy_versions: list[str]
    calendar_versions: list[str]
    sla: P06SlaSummary
    callbacks: P06CallbackSummary
    backlog: P06BacklogSummary
    coverage: P06CoverageSummary
    drill_down: list[P06DrillDownRecord]
    evidence_limitations: list[str]


class P06ExportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_scope: str
    team_scope: str
    cutoff: datetime
    exported_at: datetime
    count: int
    records: list[P06DrillDownRecord]

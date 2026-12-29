import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CRMConnection(Base):
    __tablename__ = "crm_connections"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_crm_connections_id_org_team",
        ),
        UniqueConstraint(
            "organization_id",
            "team_id",
            "name",
            name="uq_crm_connections_org_team_name",
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_crm_connections_team_organization",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_crm_connections_creator_organization",
        ),
        ForeignKeyConstraint(
            ["source_steward_user_id", "organization_id", "team_id"],
            ["app_users.id", "app_users.organization_id", "app_users.team_id"],
            name="fk_crm_connections_steward_scope",
        ),
        CheckConstraint(
            "freshness_sla_seconds IS NULL OR freshness_sla_seconds > 0",
            name="ck_crm_connections_positive_freshness_sla",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'paused', 'revoked', 'error')",
            name="ck_crm_connections_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    source_steward_user_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
        index=True,
    )
    freshness_sla_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    provider_key: Mapped[str] = mapped_column(String(100), nullable=False)
    credential_reference: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        nullable=False,
        index=True,
    )
    configuration: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class CRMFieldMapping(Base):
    __tablename__ = "crm_field_mappings"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "connection_id",
            "organization_id",
            "team_id",
            name="uq_crm_field_mappings_id_scope",
        ),
        UniqueConstraint(
            "connection_id",
            "version",
            name="uq_crm_field_mappings_connection_version",
        ),
        ForeignKeyConstraint(
            ["connection_id", "organization_id", "team_id"],
            [
                "crm_connections.id",
                "crm_connections.organization_id",
                "crm_connections.team_id",
            ],
            name="fk_crm_field_mappings_connection_scope",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_crm_field_mappings_creator_organization",
        ),
        ForeignKeyConstraint(
            ["reviewed_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_crm_field_mappings_reviewer_organization",
        ),
        CheckConstraint(
            "(review_decision IS NULL AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL AND review_notes IS NULL) "
            "OR (review_decision IS NOT NULL AND review_decision IN ('accept', 'reject') "
            "AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_crm_field_mappings_review_state",
        ),
        CheckConstraint(
            "version > 0",
            name="ck_crm_field_mappings_positive_version",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'retired')",
            name="ck_crm_field_mappings_status",
        ),
        CheckConstraint(
            "status != 'active' OR (review_decision = 'accept' "
            "AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_crm_field_mappings_active_requires_acceptance",
        ),
        Index(
            "uq_crm_field_mappings_one_active_per_connection",
            "connection_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        nullable=False,
        index=True,
    )
    mapping_definition: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )
    mapping_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    review_decision: Mapped[str | None] = mapped_column(String(10), nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    review_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class CRMImportRun(Base):
    __tablename__ = "crm_import_runs"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "connection_id",
            "organization_id",
            "team_id",
            name="uq_crm_import_runs_id_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "idempotency_key",
            name="uq_crm_import_runs_org_idempotency",
        ),
        ForeignKeyConstraint(
            ["connection_id", "organization_id", "team_id"],
            [
                "crm_connections.id",
                "crm_connections.organization_id",
                "crm_connections.team_id",
            ],
            name="fk_crm_import_runs_connection_scope",
        ),
        ForeignKeyConstraint(
            ["mapping_id", "connection_id", "organization_id", "team_id"],
            [
                "crm_field_mappings.id",
                "crm_field_mappings.connection_id",
                "crm_field_mappings.organization_id",
                "crm_field_mappings.team_id",
            ],
            name="fk_crm_import_runs_mapping_scope",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_crm_import_runs_initiator_organization",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', "
            "'completed_with_errors', 'interrupted', 'unknown', "
            "'revoked', 'failed')",
            name="ck_crm_import_runs_status",
        ),
        CheckConstraint(
            "records_received >= 0 AND records_processed >= 0 "
            "AND records_rejected >= 0 AND records_conflicts >= 0",
            name="ck_crm_import_runs_nonnegative_counts",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    mapping_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(150), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30),
        default="queued",
        nullable=False,
        index=True,
    )
    records_received: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    records_processed: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    records_rejected: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    records_conflicts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    error_summary: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class CRMSourceEvent(Base):
    __tablename__ = "crm_source_events"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "connection_id",
            "external_record_id",
            "source_revision",
            "payload_hash",
            name="uq_crm_source_events_exact_replay",
        ),
        ForeignKeyConstraint(
            ["import_run_id", "connection_id", "organization_id", "team_id"],
            [
                "crm_import_runs.id",
                "crm_import_runs.connection_id",
                "crm_import_runs.organization_id",
                "crm_import_runs.team_id",
            ],
            name="fk_crm_source_events_import_scope",
        ),
        CheckConstraint(
            "processing_status IN ('pending', 'accepted', 'needs_review', "
            "'ignored', 'failed')",
            name="ck_crm_source_events_processing_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    import_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    external_record_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    source_revision: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    source_occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )
    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
        index=True,
    )
    review_reason: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class CRMCheckpoint(Base):
    __tablename__ = "crm_checkpoints"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "connection_id",
            "organization_id",
            "team_id",
            name="uq_crm_checkpoints_id_scope",
        ),
        UniqueConstraint(
            "connection_id",
            "stream_key",
            name="uq_crm_checkpoints_connection_stream",
        ),
        ForeignKeyConstraint(
            ["connection_id", "organization_id", "team_id"],
            [
                "crm_connections.id",
                "crm_connections.organization_id",
                "crm_connections.team_id",
            ],
            name="fk_crm_checkpoints_connection_scope",
        ),
        CheckConstraint(
            "cursor_version >= 0",
            name="ck_crm_checkpoints_nonnegative_version",
        ),
        CheckConstraint(
            "status IN ('uninitialized', 'ready', 'stale', 'blocked')",
            name="ck_crm_checkpoints_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    stream_key: Mapped[str] = mapped_column(String(150), nullable=False)
    cursor_reference: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    cursor_version: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="uninitialized",
        nullable=False,
    )
    last_event_received_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_successful_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class CRMPageReceipt(Base):
    __tablename__ = "crm_page_receipts"

    __table_args__ = (
        UniqueConstraint(
            "checkpoint_id",
            "page_key_hash",
            name="uq_crm_page_receipts_checkpoint_page",
        ),
        ForeignKeyConstraint(
            ["checkpoint_id", "connection_id", "organization_id", "team_id"],
            [
                "crm_checkpoints.id",
                "crm_checkpoints.connection_id",
                "crm_checkpoints.organization_id",
                "crm_checkpoints.team_id",
            ],
            name="fk_crm_page_receipts_checkpoint_scope",
        ),
        ForeignKeyConstraint(
            ["connection_id", "organization_id", "team_id"],
            [
                "crm_connections.id",
                "crm_connections.organization_id",
                "crm_connections.team_id",
            ],
            name="fk_crm_page_receipts_connection_scope",
        ),
        ForeignKeyConstraint(
            ["import_run_id", "connection_id", "organization_id", "team_id"],
            [
                "crm_import_runs.id",
                "crm_import_runs.connection_id",
                "crm_import_runs.organization_id",
                "crm_import_runs.team_id",
            ],
            name="fk_crm_page_receipts_import_run_scope",
        ),
        CheckConstraint(
            "cursor_version_after >= 0",
            name="ck_crm_page_receipts_nonnegative_cursor_version",
        ),
        CheckConstraint(
            "records_received >= 0 AND records_inserted >= 0 "
            "AND records_duplicates >= 0 AND records_conflicts >= 0",
            name="ck_crm_page_receipts_nonnegative_counts",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    import_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    checkpoint_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    page_key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    page_payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    next_cursor_reference: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    cursor_version_after: Mapped[int] = mapped_column(Integer, nullable=False)
    records_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_duplicates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_conflicts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    committed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

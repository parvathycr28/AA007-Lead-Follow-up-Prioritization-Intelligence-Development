import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class IntakeBatch(Base):
    __tablename__ = "intake_batches"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "idempotency_key",
            name="uq_intake_batches_org_idempotency",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_intake_batches_id_org_team",
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_intake_batches_team_org",
        ),
        CheckConstraint(
            "status IN ('staged', 'processing', 'completed', "
            "'completed_with_errors', 'needs_review')",
            name="ck_intake_batches_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    intake_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="staged"
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class IntakeRow(Base):
    __tablename__ = "intake_rows"

    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "row_number",
            name="uq_intake_rows_batch_row_number",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            name="uq_intake_rows_id_org",
        ),
        ForeignKeyConstraint(
            ["batch_id", "organization_id", "team_id"],
            [
                "intake_batches.id",
                "intake_batches.organization_id",
                "intake_batches.team_id",
            ],
            name="fk_intake_rows_batch_scope",
        ),
        ForeignKeyConstraint(
            ["lead_id", "organization_id", "team_id"],
            ["scoped_leads.id", "scoped_leads.organization_id", "scoped_leads.team_id"],
            name="fk_intake_rows_lead_scope",
        ),
        CheckConstraint(
            "status IN ('staged', 'accepted', 'needs_review', 'invalid')",
            name="ck_intake_rows_status",
        ),
        CheckConstraint("row_number > 0", name="ck_intake_rows_positive_number"),
        CheckConstraint("row_version > 0", name="ck_intake_rows_positive_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    external_record_id: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    source_revision: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_values: Mapped[dict] = mapped_column(
        JSON_TYPE, nullable=False
    )
    accepted_values: Mapped[dict | None] = mapped_column(
        JSON_TYPE, nullable=True
    )
    validation_errors: Mapped[list] = mapped_column(
        JSON_TYPE, nullable=False, default=list
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="staged"
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    source_observation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("source_observations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    row_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class IntakeCorrection(Base):
    __tablename__ = "intake_corrections"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "idempotency_key",
            name="uq_intake_corrections_org_idempotency",
        ),
        ForeignKeyConstraint(
            ["original_row_id", "organization_id"],
            ["intake_rows.id", "intake_rows.organization_id"],
            name="fk_intake_corrections_original_row",
        ),
        ForeignKeyConstraint(
            ["corrected_row_id", "organization_id"],
            ["intake_rows.id", "intake_rows.organization_id"],
            name="fk_intake_corrections_corrected_row",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    original_row_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    corrected_row_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    changed_fields: Mapped[dict] = mapped_column(
        JSON_TYPE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

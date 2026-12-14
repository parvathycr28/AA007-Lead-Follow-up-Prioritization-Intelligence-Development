
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ScopedLead(Base):
    __tablename__ = "scoped_leads"

    __table_args__ = (
        Index(
            "uq_scoped_leads_org_source_record_key",
            "organization_id",
            "source_record_key",
            unique=True,
            postgresql_where=__import__("sqlalchemy").text("source_record_key IS NOT NULL"),
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_scoped_leads_team_organization",
        ),
        UniqueConstraint(
            "organization_id",
            "team_id",
            "lead_id",
            name="uq_scoped_leads_org_team_lead",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_scoped_leads_id_org_team",
        ),
        CheckConstraint(
            "identity_status IN ('accepted', 'staged')",
            name="ck_scoped_leads_identity_status",
        ),
        CheckConstraint(
            "row_version >= 1",
            name="ck_scoped_leads_positive_row_version",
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
    lead_id: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    source_record_key: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )
    identity_status: Mapped[str] = mapped_column(
        String(20),
        default="accepted",
        nullable=False,
    )
    declared_need: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    stage: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # P00 operational lead fields required by deterministic agents.
    last_contact_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    contact_available: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    pending_follow_up: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    follow_up_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    row_version: Mapped[int] = mapped_column(
        default=1,
        nullable=False,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    source_occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
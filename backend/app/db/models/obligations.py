
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Obligation(Base):
    __tablename__ = "obligations"

    __table_args__ = (
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_obligations_team_organization",
        ),
        ForeignKeyConstraint(
            ["assigned_user_id", "organization_id", "team_id"],
            [
                "app_users.id",
                "app_users.organization_id",
                "app_users.team_id",
            ],
            name="fk_obligations_assigned_user_scope",
        ),
        ForeignKeyConstraint(
            ["lead_id", "organization_id", "team_id"],
            [
                "scoped_leads.id",
                "scoped_leads.organization_id",
                "scoped_leads.team_id",
            ],
            name="fk_obligations_lead_scope",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_obligations_id_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "lead_id",
            "kind",
            "logical_sequence",
            name="uq_obligations_logical_sequence",
        ),
        CheckConstraint(
            "kind IN ('initial', 'callback')",
            name="ck_obligations_kind",
        ),
        CheckConstraint(
            "status IN ('pending', 'assigned', 'in_progress', "
            "'resolved', 'held', 'snoozed', 'cancelled', 'replaced')",
            name="ck_obligations_status",
        ),
        CheckConstraint(
            "logical_sequence >= 1 AND row_version >= 1",
            name="ck_obligations_positive_versions",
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
    lead_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    logical_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
        index=True,
    )
    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    calendar_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    policy_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    calendar_version: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    policy_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    row_version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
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
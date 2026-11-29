import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ActionEvent(Base):
    __tablename__ = "action_events"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_action_events_id_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "actor_id",
            "idempotency_key",
            name="uq_action_events_actor_idempotency",
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_action_events_team_organization",
        ),
        ForeignKeyConstraint(
            ["actor_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_action_events_actor_organization",
        ),
        ForeignKeyConstraint(
            ["obligation_id", "organization_id", "team_id"],
            [
                "obligations.id",
                "obligations.organization_id",
                "obligations.team_id",
            ],
            name="fk_action_events_obligation_scope",
        ),
        ForeignKeyConstraint(
            ["corrects_event_id", "organization_id", "team_id"],
            [
                "action_events.id",
                "action_events.organization_id",
                "action_events.team_id",
            ],
            name="fk_action_events_correction_scope",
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
    actor_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        index=True,
    )
    action_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    outcome: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    channel: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    evidence: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    corrects_event_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

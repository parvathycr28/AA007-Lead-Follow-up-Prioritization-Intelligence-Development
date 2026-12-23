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
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EscalationTask(Base):
    """Durable, retryable work item for one logical escalation alert."""

    __tablename__ = "escalation_tasks"

    __table_args__ = (
        ForeignKeyConstraint(
            ["obligation_id", "organization_id", "team_id"],
            [
                "obligations.id",
                "obligations.organization_id",
                "obligations.team_id",
            ],
            name="fk_escalation_tasks_obligation_scope",
        ),
        ForeignKeyConstraint(
            ["triggered_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_escalation_tasks_actor_scope",
        ),
        ForeignKeyConstraint(
            ["recipient_user_id", "organization_id", "team_id"],
            ["app_users.id", "app_users.organization_id", "app_users.team_id"],
            name="fk_escalation_tasks_recipient_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "obligation_id",
            "obligation_revision",
            "level",
            name="uq_escalation_tasks_revision_level",
        ),
        UniqueConstraint(
            "organization_id",
            "idempotency_key",
            name="uq_escalation_tasks_org_idempotency",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="ck_escalation_tasks_status",
        ),
        CheckConstraint(
            "obligation_revision > 0",
            name="ck_escalation_tasks_positive_revision",
        ),
        CheckConstraint(
            "attempts >= 0 AND max_attempts > 0 AND attempts <= max_attempts",
            name="ck_escalation_tasks_attempt_limits",
        ),
        CheckConstraint(
            "length(trim(level)) > 0",
            name="ck_escalation_tasks_nonempty_level",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    obligation_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    obligation_revision: Mapped[int] = mapped_column(Integer, nullable=False)

    level: Mapped[str] = mapped_column(String(50), nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)

    idempotency_key: Mapped[str] = mapped_column(String(150), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30),
        default="queued",
        nullable=False,
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    locked_by: Mapped[str | None] = mapped_column(String(200), nullable=True)

    last_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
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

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


class ObligationDeferral(Base):
    __tablename__ = "obligation_deferrals"

    __table_args__ = (
        ForeignKeyConstraint(
            ["obligation_id", "organization_id", "team_id"],
            ["obligations.id", "obligations.organization_id", "obligations.team_id"],
            name="fk_obligation_deferrals_obligation_scope",
        ),
        ForeignKeyConstraint(
            ["actor_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_obligation_deferrals_actor_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "idempotency_key",
            name="uq_obligation_deferrals_org_idempotency",
        ),
        CheckConstraint(
            "deferred_until > previous_due_at",
            name="ck_obligation_deferrals_later_due_at",
        ),
        CheckConstraint("row_version > 0", name="ck_obligation_deferrals_positive_version"),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_obligation_deferrals_nonempty_reason",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    obligation_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    previous_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deferred_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class EscalationAlert(Base):
    __tablename__ = "escalation_alerts"

    __table_args__ = (
        ForeignKeyConstraint(
            ["obligation_id", "organization_id", "team_id"],
            ["obligations.id", "obligations.organization_id", "obligations.team_id"],
            name="fk_escalation_alerts_obligation_scope",
        ),
        ForeignKeyConstraint(
            ["triggered_by_user_id", "organization_id"],
            ["app_users.id", "app_users.organization_id"],
            name="fk_escalation_alerts_actor_scope",
        ),
        ForeignKeyConstraint(
            ["recipient_user_id", "organization_id", "team_id"],
            ["app_users.id", "app_users.organization_id", "app_users.team_id"],
            name="fk_escalation_alerts_recipient_scope",
        ),
        UniqueConstraint(
            "organization_id",
            "obligation_id",
            "obligation_revision",
            "level",
            name="uq_escalation_alerts_revision_level",
        ),
        CheckConstraint(
            "obligation_revision > 0",
            name="ck_escalation_alerts_positive_revision",
        ),
        CheckConstraint(
            "status IN ('pending', 'acknowledged', 'resolved')",
            name="ck_escalation_alerts_status",
        ),
        CheckConstraint(
            "length(trim(level)) > 0",
            name="ck_escalation_alerts_nonempty_level",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    team_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    obligation_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    obligation_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

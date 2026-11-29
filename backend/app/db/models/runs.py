import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Numeric,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    __table_args__ = (
        CheckConstraint(
            "score >= 0 AND score <= 100",
            name="ck_workflow_runs_score_range",
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_workflow_runs_team_organization",
        ),
        ForeignKeyConstraint(
            ["lead_id", "organization_id", "team_id"],
            [
                "scoped_leads.id",
                "scoped_leads.organization_id",
                "scoped_leads.team_id",
            ],
            name="fk_workflow_runs_lead_scope",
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
    as_of: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    engine_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    policy_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    eligible: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )
    recommendation: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    score: Mapped[float] = mapped_column(
        Numeric(6, 2),
        nullable=False,
    )
    reason_codes: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
    )
    input_snapshot: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )
    decision_snapshot: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

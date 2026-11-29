import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AppUser(Base):
    __tablename__ = "app_users"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "username",
            name="uq_app_users_organization_username",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            "team_id",
            name="uq_app_users_id_org_team",
        ),
        UniqueConstraint(
            "id",
            "organization_id",
            name="uq_app_users_id_organization",
        ),
        ForeignKeyConstraint(
            ["team_id", "organization_id"],
            ["teams.id", "teams.organization_id"],
            name="fk_app_users_team_organization",
        ),
        CheckConstraint(
            "role IN ('rep', 'manager', 'admin')",
            name="ck_app_users_valid_role",
        ),
        CheckConstraint(
            "role = 'admin' OR team_id IS NOT NULL",
            name="ck_app_users_team_required",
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
    team_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
        index=True,
    )
    username: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

from uuid import UUID

from fastapi import Depends

from app.db.models.identity import AppUser
from app.security.authentication import get_current_user
from app.security.authorization import require_scope_access


def authorize_scope(
    organization_id: UUID,
    team_id: UUID,
    user: AppUser = Depends(get_current_user),
) -> AppUser:
    """Authorize access to a route's organization/team scope."""

    require_scope_access(
        user=user,
        organization_id=organization_id,
        team_id=team_id,
    )

    return user

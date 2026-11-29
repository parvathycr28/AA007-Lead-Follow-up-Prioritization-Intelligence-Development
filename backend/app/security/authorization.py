from uuid import UUID

from fastapi import Depends, HTTPException, status

from app.db.models.identity import AppUser
from app.security.authentication import get_current_user


def require_roles(*allowed_roles: str):
    """Create a dependency that permits only the specified roles."""

    def role_checker(
        user: AppUser = Depends(get_current_user),
    ) -> AppUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this operation.",
            )

        return user

    return role_checker


def user_can_access_scope(
    user: AppUser,
    organization_id: UUID,
    team_id: UUID,
) -> bool:
    """Check whether a user may access a particular organization/team."""

    if user.organization_id != organization_id:
        return False

    if user.role == "admin":
        return True

    return user.team_id == team_id


def require_scope_access(
    user: AppUser,
    organization_id: UUID,
    team_id: UUID,
) -> None:
    """Reject access outside the authenticated user's permitted scope."""

    if not user_can_access_scope(
        user,
        organization_id,
        team_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )

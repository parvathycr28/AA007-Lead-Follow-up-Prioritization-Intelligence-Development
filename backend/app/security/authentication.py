import hashlib

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.identity import AppUser
from app.db.session import get_db


bearer_scheme = HTTPBearer(auto_error=False)


def hash_access_token(token: str) -> str:
    """Return the SHA-256 hash of an access token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> AppUser:
    """Authenticate a user using the hash of their Bearer token."""

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_hash = hash_access_token(credentials.credentials)

    user = db.scalar(
        select(AppUser).where(
            AppUser.token_hash == token_hash,
            AppUser.is_active.is_(True),
        )
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user

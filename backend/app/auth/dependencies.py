"""Reusable authentication and authorization FastAPI dependencies."""

from typing import Any
import uuid

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.config import Settings, get_settings
from app.database.models import RevokedToken, User
from app.database.session import get_db
from app.exceptions import AppError

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_with_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> tuple[User, dict[str, Any]]:
    """Validate Bearer JWT, check revocation list, and return (User, token_payload)."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            "Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="not_authenticated",
        )

    payload = decode_access_token(credentials.credentials, settings)
    jti = str(payload["jti"])
    revoked = db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
    if revoked is not None:
        raise AppError(
            "Authentication token has been revoked.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="token_revoked",
        )

    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise AppError(
            "Invalid authentication token subject.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_token",
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(
            "Authenticated user account was not found or is inactive.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
        )

    return user, payload


def get_current_user(
    auth_context: tuple[User, dict[str, Any]] = Depends(get_current_user_with_token),
) -> User:
    """Return the currently authenticated active User."""
    return auth_context[0]


def require_record_owner(resource_user_id: uuid.UUID, current_user: User) -> None:
    """Enforce that a record belongs to the authenticated user."""
    if resource_user_id != current_user.id:
        raise AppError(
            "You do not have permission to access this resource.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="forbidden",
        )


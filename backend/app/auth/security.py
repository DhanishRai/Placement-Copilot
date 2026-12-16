"""Password hashing and JWT token utilities."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import bcrypt
from fastapi import status
import jwt
from jwt import InvalidTokenError

from app.config import Settings
from app.exceptions import AppError


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(
    user_id: uuid.UUID,
    settings: Settings,
    *,
    remember: bool = False,
) -> tuple[str, str, datetime]:
    """Create a signed expiring JWT access token and return (token, jti, expires_at)."""
    now = datetime.now(timezone.utc)
    delta = (
        timedelta(days=settings.remember_token_expire_days)
        if remember
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    expires_at = now + delta
    jti = str(uuid.uuid4())

    payload = {
        "sub": str(user_id),
        "jti": jti,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "jti", "exp", "type"]},
        )
    except InvalidTokenError as exc:
        raise AppError(
            "Invalid or expired authentication credentials.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_token",
        ) from exc

    if payload.get("type") != "access":
        raise AppError(
            "Invalid authentication token type.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_token",
        )
    return payload


"""Authentication business logic backed by SQLAlchemy."""

from datetime import datetime
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.schemas import LoginRequest, SignupRequest
from app.auth.security import hash_password, verify_password
from app.database.models import RevokedToken, User
from app.exceptions import AppError


def register_user(db: Session, payload: SignupRequest) -> User:
    """Create a new user account, rejecting duplicate emails."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            "An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
        ) from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> User:
    """Verify email and password and return the active user."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(
            "Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
        )
    if not user.is_active:
        raise AppError(
            "This account is inactive.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="inactive_account",
        )
    return user


def revoke_token(
    db: Session,
    *,
    jti: str,
    user_id: uuid.UUID,
    expires_at: datetime,
) -> None:
    """Persist a revoked JWT identifier so it cannot be reused before expiry."""
    existing = db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
    if existing is not None:
        return

    revoked = RevokedToken(
        jti=jti,
        user_id=user_id,
        expires_at=expires_at,
    )
    db.add(revoked)
    db.commit()


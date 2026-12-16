"""Authentication API routes."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, get_current_user_with_token
from app.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    LogoutResponse,
    SignupRequest,
    UserResponse,
)
from app.auth.security import create_access_token
from app.auth.service import authenticate_user, register_user, revoke_token
from app.config import Settings, get_settings
from app.database.models import User
from app.database.session import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def signup(
    payload: SignupRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Create a user account and return a signed JWT access token."""
    user = register_user(db, payload)
    token, _jti, expires_at = create_access_token(user.id, settings)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT token",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Validate credentials and return a signed JWT access token."""
    user = authenticate_user(db, payload)
    token, _jti, expires_at = create_access_token(
        user.id,
        settings,
        remember=payload.remember,
    )
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Invalidate current access token",
)
def logout(
    auth_context: tuple[User, dict[str, Any]] = Depends(get_current_user_with_token),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke the caller's current JWT access token."""
    user, payload = auth_context
    expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    revoke_token(
        db,
        jti=str(payload["jti"]),
        user_id=user.id,
        expires_at=expires_at,
    )
    return LogoutResponse(message="Successfully logged out.")


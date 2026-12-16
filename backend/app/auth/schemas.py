"""Pydantic request and response schemas for authentication."""

from datetime import datetime
import uuid

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    """User registration request payload (accepts camelCase fullName or snake_case full_name)."""

    model_config = ConfigDict(populate_by_name=True)

    full_name: str = Field(
        validation_alias=AliasChoices("fullName", "full_name"),
        min_length=1,
        max_length=120,
    )
    email: EmailStr
    password: str = Field(min_length=8, max_length=128, repr=False)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name must not be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """User login request payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128, repr=False)
    remember: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """Publicly safe user profile returned by authentication endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime


class AuthTokenResponse(BaseModel):
    """JWT access token response paired with authenticated user info."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserResponse


class LogoutResponse(BaseModel):
    """Confirmation payload for logout."""

    message: str


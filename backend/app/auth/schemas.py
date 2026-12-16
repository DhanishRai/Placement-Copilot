from typing import Annotated, Literal
from unicodedata import category
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.database.models import normalize_email


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]

    @field_validator("email")
    @classmethod
    def canonical_email(cls, value: str) -> str:
        return normalize_email(value)


class SignupRequest(LoginRequest):
    full_name: str = Field(max_length=200)
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        name = value.strip()
        if not name or any(category(char) == "Cc" for char in name):
            raise ValueError("Enter a valid name")
        return name


class PublicUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    is_active: bool


class AuthenticationResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int

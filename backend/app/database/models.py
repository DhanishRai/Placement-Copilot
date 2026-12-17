from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


def normalize_email(value: str) -> str:
    return value.strip().lower()


class User(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")
    id: UUID = Field(alias="_id")
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    email: EmailStr
    password_hash: str = Field(min_length=1, repr=False)
    is_active: bool = Field(strict=True)
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @field_validator("email")
    @classmethod
    def canonical_email(cls, value):
        return normalize_email(value)

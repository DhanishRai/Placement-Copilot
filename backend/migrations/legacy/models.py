from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, String, Text, func, text, true
from sqlalchemy.orm import Mapped, mapped_column, validates

from .session import Base


def normalize_email(value: str) -> str:
    return value.strip().lower()


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email <> '' AND email = lower(btrim(email))", name="ck_users_email"),
        CheckConstraint("btrim(full_name) <> ''", name="ck_users_full_name"),
        CheckConstraint("btrim(password_hash) <> ''", name="ck_users_password_hash"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())

    @validates("email")
    def canonical_email(self, key, value):
        return normalize_email(value)

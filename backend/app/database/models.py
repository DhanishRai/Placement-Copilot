"""SQLAlchemy ORM models for users, token revocation, career analyses, and reports."""

import enum
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class AnalysisStatus(str, enum.Enum):
    """Execution lifecycle status for a career analysis record."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class User(Base, TimestampMixin):
    """Registered student/user account."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    analyses: Mapped[list["CareerAnalysis"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["CareerReport"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class RevokedToken(Base, TimestampMixin):
    """Revoked JWT token identifiers (jti) for explicit logout invalidation."""

    __tablename__ = "revoked_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    expires_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )


class CareerAnalysis(Base, TimestampMixin):
    """Tracks a user's career analysis execution without storing raw resume files."""

    __tablename__ = "career_analyses"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    target_role: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[AnalysisStatus] = mapped_column(
        Enum(AnalysisStatus, native_enum=False, length=32),
        default=AnalysisStatus.PENDING,
        index=True,
        nullable=False,
    )
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="analyses")
    report: Mapped["CareerReport | None"] = relationship(
        back_populates="analysis",
        uselist=False,
        cascade="all, delete-orphan",
    )


class CareerReport(Base, TimestampMixin):
    """Validated career report owned by a user and linked 1:1 to a career analysis."""

    __tablename__ = "career_reports"
    __table_args__ = (
        CheckConstraint(
            "readiness_score IS NULL OR (readiness_score >= 0.0 AND readiness_score <= 100.0)",
            name="readiness_score_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("career_analyses.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    readiness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    report_payload: Mapped[dict] = mapped_column(JSON, nullable=False)

    analysis: Mapped["CareerAnalysis"] = relationship(back_populates="report")
    user: Mapped["User"] = relationship(back_populates="reports")


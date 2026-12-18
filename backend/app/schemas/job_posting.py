"""Provisional JobPosting v0.1 contract, pending team integration."""

from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, field_validator


class JobPosting(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    source_id: str
    source: str
    source_url: str | None
    title: str
    company: str | None
    location: str | None
    posted_at: str | None
    description: str

    @field_validator("source_id", "source", "title", "description")
    @classmethod
    def required_text_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("source_url")
    @classmethod
    def valid_http_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            raise ValueError("source_url must be an HTTP(S) URL without credentials")
        return value

    @field_validator("company", "location")
    @classmethod
    def nullable_metadata_nonblank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("optional metadata must be null or non-blank")
        return value

    @field_validator("posted_at")
    @classmethod
    def normalize_timestamp(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise ValueError("posted_at must be an ISO 8601 timestamp") from exc
        if parsed.tzinfo is None:
            raise ValueError("posted_at must include a timezone")
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class JobCollectionResult(BaseModel):
    """Internal Phase 5 handoff; does not replace MarketResearchResult."""
    model_config = ConfigDict(extra="forbid", strict=True)

    target_role: str
    location: str | None
    retrieved_at: str
    data_mode: Literal["live", "cached", "synthetic"]
    postings: list[JobPosting]
    warnings: list[str]

    @property
    def collected_count(self) -> int:
        return len(self.postings)

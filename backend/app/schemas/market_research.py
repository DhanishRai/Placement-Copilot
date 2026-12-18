"""Provisional shared market research contracts, schema version 0.1."""

from __future__ import annotations

from datetime import datetime, timezone
import math
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.job_posting import JobPosting


def _label_key(value: str) -> str:
    return unicodedata.normalize("NFC", value).strip().casefold()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MarketSkill(StrictModel):
    name: str
    category: Literal["technical", "soft", "mixed", "unknown"] = "unknown"
    posting_count: int = Field(ge=1)
    demand_frequency: float
    evidence_posting_ids: list[str]

    @field_validator("name")
    @classmethod
    def nonblank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("skill name must not be blank")
        return unicodedata.normalize("NFC", value.strip())

    @field_validator("demand_frequency")
    @classmethod
    def finite_frequency(cls, value: float) -> float:
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("demand_frequency must be finite and between 0 and 1")
        return value

    @field_validator("evidence_posting_ids")
    @classmethod
    def unique_evidence_ids(cls, value: list[str]) -> list[str]:
        if any(not item.strip() for item in value) or len(set(value)) != len(value):
            raise ValueError("evidence_posting_ids must be nonblank and unique")
        return value

    @model_validator(mode="after")
    def count_matches_evidence(self):
        if self.posting_count != len(self.evidence_posting_ids):
            raise ValueError("posting_count must equal the number of evidence IDs")
        return self


class MarketResearchResult(StrictModel):
    schema_version: str
    target_role: str
    location: str | None
    retrieved_at: str
    data_mode: Literal["live", "cached", "synthetic"]
    postings: list[JobPosting]
    sample_size: int = Field(ge=0)
    skills: list[MarketSkill]
    warnings: list[str]

    @field_validator("schema_version")
    @classmethod
    def version_01(cls, value: str) -> str:
        if value not in {"0.1", "0.2"}:
            raise ValueError("schema_version must be 0.1 or 0.2")
        return value

    @field_validator("target_role")
    @classmethod
    def nonblank_role(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("target_role must not be blank")
        return value

    @field_validator("retrieved_at")
    @classmethod
    def utc_retrieval_time(cls, value: str) -> str:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise ValueError("retrieved_at must be an ISO 8601 UTC timestamp") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
            raise ValueError("retrieved_at must use UTC")
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    @model_validator(mode="after")
    def validate_report_consistency(self):
        if self.sample_size != len(self.postings):
            raise ValueError("sample_size must equal len(postings)")
        ids = [posting.source_id for posting in self.postings]
        if len(set(ids)) != len(ids):
            raise ValueError("posting source IDs must be unique within a report")
        known_ids = set(ids)
        names: set[str] = set()
        tolerance = 1e-9
        for skill in self.skills:
            key = _label_key(skill.name)
            if key in names:
                raise ValueError("duplicate raw skill labels are not allowed")
            names.add(key)
            if skill.posting_count > self.sample_size:
                raise ValueError("posting_count cannot exceed sample_size")
            if any(item not in known_ids for item in skill.evidence_posting_ids):
                raise ValueError("skill evidence must reference report postings")
            expected = skill.posting_count / self.sample_size if self.sample_size else 0.0
            if abs(skill.demand_frequency - expected) > tolerance:
                raise ValueError("demand_frequency must equal posting_count / sample_size")
        if self.sample_size == 0:
            if self.skills:
                raise ValueError("zero-sample reports cannot contain skills")
            if not any("no usable" in warning.casefold() or "zero sample" in warning.casefold()
                       or "no postings" in warning.casefold() for warning in self.warnings):
                raise ValueError("zero-sample reports require an explanatory warning")
        if self.data_mode == "synthetic":
            if not any("synthetic" in warning.casefold() for warning in self.warnings):
                raise ValueError("synthetic reports must be identified in warnings")
        elif any("synthetic" in warning.casefold() for warning in self.warnings):
            raise ValueError("synthetic warnings conflict with non-synthetic provenance")
        return self


class JobSkillEvidence(StrictModel):
    posting_id: str
    name: str
    evidence: str
    requirement: Literal["required", "preferred", "unspecified"]

    @field_validator("posting_id", "name", "evidence")
    @classmethod
    def nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text fields must not be blank")
        return value.strip()


class JobRequirementEvidence(StrictModel):
    name: str
    evidence: str
    classification: Literal["required", "preferred", "unspecified"]

    @field_validator("name", "evidence")
    @classmethod
    def nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text fields must not be blank")
        return value.strip()


class PostingAnalysis(StrictModel):
    posting_id: str
    technical_skills: list[JobSkillEvidence]
    soft_skills: list[JobSkillEvidence]
    qualifications: list[JobRequirementEvidence]
    experience_requirements: list[JobRequirementEvidence]

    @field_validator("posting_id")
    @classmethod
    def nonblank_posting_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("posting_id must not be blank")
        return value


class PostingAnalysisBatch(StrictModel):
    analyses: list[PostingAnalysis]

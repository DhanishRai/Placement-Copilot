"""Provisional StudentProfile v0.1 contracts; pending team approval."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SkillEvidence(StrictModel):
    name: str
    evidence: str | None
    origin: Literal["explicit", "inferred"]

    @field_validator("name")
    @classmethod
    def nonblank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("skill name must not be blank")
        return value

    @field_validator("evidence")
    @classmethod
    def nonblank_evidence_when_present(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("evidence must be null or non-blank")
        return value


class Education(StrictModel):
    degree: str | None
    institution: str | None
    graduation_year: int | None
    cgpa: float | None
    cgpa_scale: float | None

    @field_validator("cgpa", "cgpa_scale")
    @classmethod
    def finite_nonnegative(cls, value: float | None) -> float | None:
        if value is not None and (value < 0 or value == float("inf") or value != value):
            raise ValueError("CGPA values must be finite and non-negative")
        return value

    @model_validator(mode="after")
    def validate_scale(self):
        if self.cgpa_scale is not None and self.cgpa_scale <= 0:
            raise ValueError("CGPA scale must be positive")
        if self.cgpa is not None and self.cgpa_scale is not None and self.cgpa > self.cgpa_scale:
            raise ValueError("CGPA must not exceed its known scale")
        return self


class StudentProfile(StrictModel):
    schema_version: str
    education: list[Education]
    technical_skills: list[SkillEvidence]
    soft_skills: list[SkillEvidence]
    projects: list[str]
    certifications: list[str]
    internships: list[str]
    work_experience: list[str]
    warnings: list[str]

    @field_validator("schema_version")
    @classmethod
    def supported_version(cls, value: str) -> str:
        if value != "0.1":
            raise ValueError("unsupported schema version")
        return value

    @field_validator("projects", "certifications", "internships", "work_experience", "warnings")
    @classmethod
    def nonblank_list_entries(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("entries must not be blank")
        return values

"""Internal workflow state and CareerReport contract for Member 3 orchestration.

Keeps internal LangGraph execution state strictly separate from public API
response schemas.
"""

from __future__ import annotations

import operator
from dataclasses import asdict, dataclass, field
from typing import Annotated, Any, TypedDict

from app.agents.gap_agent import SkillGapReport
from app.agents.mentor_agent import LearningRoadmap


@dataclass(frozen=True)
class WorkflowError:
    """Typed execution error recorded when a workflow node or boundary fails."""

    node: str
    error_type: str
    message: str
    recoverable: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CareerReport:
    """Final assembled CareerReport contract."""

    student_id: str
    target_role: str
    target_location: str | None
    readiness_score: float | None
    scoring_method: str
    student_profile: dict[str, Any]
    market_research: dict[str, Any]
    gap_report: SkillGapReport
    roadmap: LearningRoadmap
    warnings: list[str] = field(default_factory=list)
    data_mode: str = "unknown"
    generated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["gap_report"] = self.gap_report.to_dict()
        data["roadmap"] = self.roadmap.to_dict()
        return data


class CareerWorkflowState(TypedDict, total=False):
    """Typed internal LangGraph state for the end-to-end placement pipeline."""

    # Inputs
    resume_input: dict[str, Any] | None
    resume_text: str | None
    target_role: str
    target_location: str | None
    available_hours_per_week: float | int | None
    use_llm: bool

    # Upstream & Member 3 intermediate artifacts
    resume_result: dict[str, Any] | None
    student_profile: dict[str, Any] | None
    market_research: dict[str, Any] | None
    gap_report: SkillGapReport | None
    roadmap: LearningRoadmap | None

    # Execution tracking (parallel-safe list reducers)
    status: str  # "pending" | "running" | "completed" | "failed"
    errors: Annotated[list[WorkflowError], operator.add]
    warnings: Annotated[list[str], operator.add]
    execution_trace: Annotated[list[str], operator.add]

    # Final output (None on failure)
    career_report: CareerReport | None


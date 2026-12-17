"""Typed workflow exceptions for Member 3 orchestration."""

from __future__ import annotations

from typing import Any


class CareerWorkflowError(RuntimeError):
    """Base typed exception for Placement Copilot workflow failures."""

    code: str = "workflow_execution_failed"

    def __init__(
        self,
        message: str,
        *,
        node: str = "workflow",
        code: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.node = node
        if code is not None:
            self.code = code
        self.details = details


class ResumeExtractionFailureError(CareerWorkflowError):
    code = "resume_extraction_failed"


class InvalidStudentProfileError(CareerWorkflowError):
    code = "invalid_student_profile"


class MarketProviderFailureError(CareerWorkflowError):
    code = "market_provider_failed"


class InsufficientMarketDataError(CareerWorkflowError):
    code = "insufficient_market_data"


class SemanticModelUnavailabilityError(CareerWorkflowError):
    code = "semantic_model_unavailable"


class MentorGenerationFailureError(CareerWorkflowError):
    code = "mentor_generation_failed"


class InvalidAgentOutputError(CareerWorkflowError):
    code = "invalid_agent_output"


class WorkflowExecutionFailureError(CareerWorkflowError):
    code = "workflow_execution_failed"


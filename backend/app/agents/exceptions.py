"""Typed exceptions for LLM providers and the Profiler Agent."""

from fastapi import status

from app.exceptions import AppError


class LLMProviderError(AppError):
    """Raised when an external LLM provider fails, times out, or returns invalid output."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        code: str = "llm_provider_error",
        details: object = None,
    ) -> None:
        super().__init__(message, status_code=status_code, code=code, details=details)


class SchemaContractNotApprovedError(AppError):
    """Raised when a required shared Pydantic contract is not yet defined in app.schemas."""

    def __init__(self, schema_name: str) -> None:
        super().__init__(
            f"Shared schema '{schema_name}' is not approved in app.schemas yet (DATA_CONTRACTS.md missing).",
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            code="schema_contract_not_approved",
        )


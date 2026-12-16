"""Typed exceptions for resume validation and text extraction."""

from fastapi import status

from app.exceptions import AppError


class ResumeValidationError(AppError):
    """Raised when an uploaded resume fails format, size, or extraction checks."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_422_UNPROCESSABLE_CONTENT,
        code: str = "invalid_resume",
    ) -> None:
        super().__init__(message, status_code=status_code, code=code)

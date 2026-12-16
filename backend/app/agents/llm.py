"""Gemini API client with timeouts, bounded retries, and strict JSON parsing."""

import json
import logging
import time
from typing import Any

from fastapi import status
import httpx

from app.agents.exceptions import LLMProviderError
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def _strip_markdown_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


class GeminiClient:
    """HTTP client for Google Gemini generateContent with retries and validation."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        http_client: httpx.Client | None = None,
        retry_backoff_seconds: float = 0.5,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client
        self._retry_backoff_seconds = retry_backoff_seconds

    def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Call Gemini and return a parsed JSON object, or raise LLMProviderError."""
        api_key = self._settings.gemini_api_key.strip()
        if not api_key or api_key == "your-gemini-api-key":
            raise LLMProviderError(
                "Gemini API key is not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="llm_not_configured",
            )

        url = f"{_GEMINI_BASE_URL}/{self._settings.gemini_model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        max_attempts = self._settings.llm_max_retries + 1
        last_error: LLMProviderError | None = None

        owns_client = self._http_client is None
        client = self._http_client or httpx.Client(timeout=self._settings.llm_timeout_seconds)
        try:
            for attempt in range(1, max_attempts + 1):
                try:
                    response = client.post(url, headers=headers, json=body)
                except httpx.TimeoutException as exc:
                    last_error = LLMProviderError(
                        "Gemini API request timed out.",
                        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                        code="llm_timeout",
                    )
                    logger.warning("Gemini request timed out (attempt %d/%d)", attempt, max_attempts)
                    if attempt < max_attempts:
                        time.sleep(self._retry_backoff_seconds * attempt)
                        continue
                    raise last_error from exc
                except httpx.TransportError as exc:
                    last_error = LLMProviderError(
                        "Unable to reach Gemini API.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        code="llm_provider_error",
                    )
                    logger.warning("Gemini transport error (attempt %d/%d)", attempt, max_attempts)
                    if attempt < max_attempts:
                        time.sleep(self._retry_backoff_seconds * attempt)
                        continue
                    raise last_error from exc

                if response.status_code in _RETRYABLE_STATUS_CODES:
                    last_error = LLMProviderError(
                        f"Gemini API returned transient status {response.status_code}.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        code="llm_provider_error",
                    )
                    logger.warning(
                        "Gemini transient HTTP %d (attempt %d/%d)",
                        response.status_code,
                        attempt,
                        max_attempts,
                    )
                    if attempt < max_attempts:
                        time.sleep(self._retry_backoff_seconds * attempt)
                        continue
                    raise last_error

                if response.status_code >= 400:
                    raise LLMProviderError(
                        f"Gemini API request failed with status {response.status_code}.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        code="llm_provider_error",
                    )

                return self._parse_response_json(response)
        finally:
            if owns_client:
                client.close()

        raise last_error or LLMProviderError("Gemini API request failed.")

    @staticmethod
    def _parse_response_json(response: httpx.Response) -> dict[str, Any]:
        try:
            envelope = response.json()
        except ValueError as exc:
            raise LLMProviderError(
                "Gemini API returned non-JSON HTTP response.",
                code="invalid_llm_response",
            ) from exc

        try:
            text = envelope["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                "Gemini API response did not contain candidate text.",
                code="invalid_llm_response",
            ) from exc

        if not isinstance(text, str) or not text.strip():
            raise LLMProviderError(
                "Gemini API returned empty candidate text.",
                code="invalid_llm_response",
            )

        cleaned = _strip_markdown_fences(text)
        try:
            parsed = json.loads(cleaned)
        except ValueError as exc:
            raise LLMProviderError(
                "Gemini API returned invalid JSON payload.",
                code="invalid_llm_response",
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMProviderError(
                "Gemini API JSON payload must be an object.",
                code="invalid_llm_response",
            )
        return parsed


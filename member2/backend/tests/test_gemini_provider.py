import importlib.util
import asyncio

import pytest

from app.agents.errors import ProfilerConfigurationError, ProfilerProviderError


def test_provider_module_import_does_not_require_credentials():
    # Importing the provider class does not instantiate a client or read credentials.
    from app.agents.gemini_provider import GeminiProvider
    assert callable(GeminiProvider)


def test_missing_credentials_raises_typed_configuration_error(monkeypatch):
    from app.agents import gemini_provider
    monkeypatch.setattr(gemini_provider, "load_local_environment", lambda: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "synthetic-model")
    with pytest.raises(ProfilerConfigurationError):
        gemini_provider.GeminiProvider()


def test_profiler_generate_json_keeps_legacy_signature_with_generic_extension(monkeypatch):
    from app.agents import gemini_provider
    monkeypatch.setattr(gemini_provider, "load_local_environment", lambda: None)
    instance = gemini_provider.GeminiProvider(api_key="synthetic-test-key", model="synthetic-model")
    captured = {}

    async def fake_structured(**kwargs):
        captured.update(kwargs)
        return '{"ok":true}'

    monkeypatch.setattr(instance, "generate_structured_json", fake_structured)

    async def call():
        return await instance.generate_json(system_instruction="instructions", resume_text="fictional resume",
                                            response_schema={"type": "object"}, timeout=7)

    assert asyncio.run(call()) == '{"ok":true}'
    assert captured["system_instruction"] == "instructions"
    assert captured["input_text"].endswith("fictional resume")
    assert captured["timeout"] == 7 and captured["max_output_tokens"] == 4096


def test_provider_failure_classifier_uses_status_and_sdk_shape_without_rendering_body():
    from app.agents.gemini_provider import _failure_category, _http_status

    class SyntheticQuotaError(Exception):
        status_code = 429
        message = "private body containing synthetic secret canary"

    class UnsupportedSchemaError(Exception):
        status_code = 400
        message = "response_json_schema is unsupported; synthetic body canary"

    quota = SyntheticQuotaError()
    schema = UnsupportedSchemaError()
    assert _http_status(quota) == 429
    assert _failure_category(quota, 429) == "quota"
    assert _http_status(schema) == 400
    assert _failure_category(schema, 400) == "unsupported_schema"
    assert _failure_category(TypeError("private sdk message"), None) == "sdk_compatibility"


def test_mocked_gemini_auth_failure_keeps_safe_metadata_and_chaining(monkeypatch):
    from app.agents import gemini_provider

    class SyntheticAuthError(Exception):
        status_code = 403
        def __str__(self):
            return "Authorization header synthetic-key-canary; body synthetic-response-canary"

    failure = SyntheticAuthError()

    class Models:
        calls = 0
        async def generate_content(self, **kwargs):
            self.calls += 1
            raise failure
    class Aio:
        models = Models()
        async def aclose(self): pass
    class Client:
        aio = Aio()

    monkeypatch.setattr(gemini_provider, "load_local_environment", lambda: None)
    monkeypatch.setattr(gemini_provider.genai, "Client", lambda **kwargs: Client())
    monkeypatch.setattr(gemini_provider.types, "GenerateContentConfig", lambda **kwargs: kwargs)
    provider = gemini_provider.GeminiProvider(api_key="synthetic-key-canary", model="gemini-test")

    async def call():
        await provider.generate_structured_json(system_instruction="safe system", input_text="fictional input",
            response_schema={"type": "object"}, timeout=1)

    with pytest.raises(ProfilerProviderError) as raised:
        asyncio.run(call())
    error = raised.value
    assert error.original_exception_type == "SyntheticAuthError"
    assert error.http_status == 403 and error.category == "authentication"
    assert error.__cause__ is failure
    assert Client.aio.models.calls == 1  # Authentication failures are not retried.
    assert "synthetic-key-canary" not in str(error)
    assert "synthetic-response-canary" not in str(error)

import asyncio
import json
from pathlib import Path

import pytest

from app.agents.errors import InvalidProfileResponseError
from app.agents.profiler_agent import ProfilerAgent, validate_profile_response
from app.schemas.student_profile import StudentProfile

FIXTURES = Path(__file__).parent / "fixtures"


class FakeProvider:
    def __init__(self, response):
        self.response = response
        self.calls = []
    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def sample():
    return (FIXTURES / "synthetic_resume.txt").read_text(encoding="utf-8")


def output():
    return (FIXTURES / "synthetic_student_profile.json").read_text(encoding="utf-8")


def test_success_returns_validated_profile_and_separates_instruction():
    provider = FakeProvider(output())
    result = asyncio.run(ProfilerAgent(provider).profile(sample()))
    assert isinstance(result, StudentProfile)
    assert "untrusted" in provider.calls[0]["system_instruction"].lower()
    assert provider.calls[0]["resume_text"] == sample()


@pytest.mark.parametrize("value", ["", "  ", None, 42])
def test_invalid_input_rejected(value):
    with pytest.raises(InvalidProfileResponseError):
        asyncio.run(ProfilerAgent(FakeProvider(output())).profile(value))


def test_bad_json_and_missing_fields_rejected():
    for value in ("", "{bad", json.dumps({"schema_version": "0.1"})):
        with pytest.raises(InvalidProfileResponseError):
            validate_profile_response(value, sample())


def test_fabricated_explicit_skill_rejected():
    data = json.loads(output())
    data["technical_skills"].append({"name": "TensorFlow", "evidence": None, "origin": "explicit"})
    with pytest.raises(InvalidProfileResponseError):
        validate_profile_response(json.dumps(data), sample())


def test_inferred_skill_requires_evidence():
    data = json.loads(output())
    data["soft_skills"][0]["evidence"] = None
    with pytest.raises(InvalidProfileResponseError):
        validate_profile_response(json.dumps(data), sample())


def test_fake_provider_failure_does_not_return_profile():
    class ProviderFailure(Exception):
        pass
    with pytest.raises(ProviderFailure):
        asyncio.run(ProfilerAgent(FakeProvider(ProviderFailure())).profile(sample()))

"""Offline structured-response contract tests for four-posting C5 batches."""

import asyncio
import json

import pytest
from pydantic import ValidationError

from app.agents.market_agent import MarketAnalysisConfig, MarketResearchAgent
from app.market.errors import InvalidMarketAnalysisResponseError, UnsupportedMarketEvidenceError
from app.market.market_analyzer import validate_analysis_batch
from app.schemas.job_posting import JobCollectionResult, JobPosting
from app.schemas.market_research import JobRequirementEvidence, PostingAnalysisBatch
from app.workflow.exceptions import MarketProviderFailureError
from scripts.run_c5_live_workflow import _failure_details, _safe_validation_summary
from scripts import diagnose_market_analysis as isolated_diagnostic
from scripts import diagnose_gemini_market_json as fictional_gemini_diagnostic
from google.genai import types


def _posting(index: int) -> JobPosting:
    return JobPosting(
        source_id=f"synthetic-contract-{index}", source="JSearch", source_url=None,
        title="Data Analyst", company=f"Fictional Co {index}", location="Pune, India",
        posted_at=None, description="Python is required. Communication is valued.",
    )


def _collection(count: int = 4) -> JobCollectionResult:
    return JobCollectionResult(
        target_role="Data Analyst", location="India", retrieved_at="2026-12-18T00:00:00Z",
        data_mode="synthetic", postings=[_posting(index) for index in range(count)],
        warnings=["Synthetic offline fixture; not live or cached market data."],
    )


def _analysis(posting_id: str) -> dict:
    return {
        "posting_id": posting_id,
        "technical_skills": [{
            "posting_id": posting_id, "name": "Python", "evidence": "Python is required.",
            "requirement": "required",
        }],
        "soft_skills": [{
            "posting_id": posting_id, "name": "Communication", "evidence": "Communication is valued.",
            "requirement": "unspecified",
        }],
        "qualifications": [], "experience_requirements": [],
    }


class _FixedProvider:
    def __init__(self, response, metadata=None):
        self.response = response
        self.calls = []
        self.last_response_metadata = metadata

    async def generate_structured_json(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def _agent(provider, count=4):
    config = MarketAnalysisConfig(
        batch_size=4, max_postings=4, min_sample_size=10, allow_synthetic_llm=True,
    )
    return MarketResearchAgent(provider=provider, config=config), _collection(count)


def test_valid_four_posting_response_is_one_batch_and_aggregates():
    response = json.dumps({"analyses": [_analysis(f"synthetic-contract-{i}") for i in range(4)]})
    provider = _FixedProvider(response)
    agent, source = _agent(provider)

    result = asyncio.run(agent.analyze_collection(source))

    assert len(provider.calls) == 1
    assert len(json.loads(provider.calls[0]["input_text"])["postings"]) == 4
    assert provider.calls[0]["response_schema"] == PostingAnalysisBatch.model_json_schema()
    assert result.sample_size == 4
    skills = {item.name: item for item in result.skills}
    assert skills["Python"].posting_count == 4
    assert skills["Python"].category == "technical"
    assert skills["Communication"].posting_count == 4
    assert skills["Communication"].category == "soft"


@pytest.mark.parametrize("mutation,expected_code", [
    ("missing_fields", "missing"),
    ("extra_untrusted", "extra_forbidden"),
    ("wrong_type", "list_type"),
    ("invalid_requirement_enum", "literal_error"),
    ("invalid_category_field", "extra_forbidden"),
])
def test_pydantic_rejections_return_only_sanitized_paths_and_codes(mutation, expected_code):
    secret_marker = "PRIVATE_DESCRIPTION_AND_UNKNOWN_FIELD"
    analyses = [_analysis(f"synthetic-contract-{i}") for i in range(4)]
    if mutation == "missing_fields":
        del analyses[0]["technical_skills"]
    elif mutation == "extra_untrusted":
        analyses[0][f"untrusted_{secret_marker}"] = secret_marker
    elif mutation == "wrong_type":
        analyses[0]["technical_skills"] = None
    elif mutation == "invalid_requirement_enum":
        analyses[0]["technical_skills"][0]["requirement"] = "mandatory-ish"
    elif mutation == "invalid_category_field":
        analyses[0]["technical_skills"][0]["category"] = "technical"

    provider = _FixedProvider(json.dumps({"analyses": analyses}))
    agent, source = _agent(provider)
    with pytest.raises(InvalidMarketAnalysisResponseError) as caught:
        asyncio.run(agent.analyze_collection(source))

    assert isinstance(caught.value.__cause__, ValidationError)
    summary = _safe_validation_summary(caught.value.__cause__)
    assert summary is not None
    assert summary["total_error_count"] >= 1
    assert any(item["error_code"] == expected_code for item in summary["issues"])
    assert secret_marker not in json.dumps(summary)
    assert f"untrusted_{secret_marker}" not in json.dumps(summary)

    failure = MarketProviderFailureError("safe", node="market_research")
    failure.__cause__ = caught.value
    diagnostic = _failure_details(failure, {
        "jsearch_http_attempts": 1, "jsearch_http_status": 200,
        "parsed_posting_count": 10, "collected_posting_count": 5,
        "analyzed_posting_count": 4, "gemini_profiler_attempts": 1,
        "gemini_market_analysis_attempts": 1,
    })
    assert diagnostic["safe_error_category"] == "invalid_structured_gemini_response"
    assert diagnostic["validation"]["total_error_count"] >= 1
    assert secret_marker not in json.dumps(diagnostic)


@pytest.mark.parametrize(("ids", "reason"), [
    (["synthetic-contract-0", "synthetic-contract-1", "synthetic-contract-2"], "missing_posting_analysis"),
    (["synthetic-contract-0", "synthetic-contract-1", "synthetic-contract-1", "synthetic-contract-3"], "duplicate_posting_analysis"),
    (["synthetic-contract-0", "synthetic-contract-1", "synthetic-contract-2", "unknown-id"], "unknown_posting_id"),
])
def test_batch_posting_id_and_size_mismatches_fail_closed(ids, reason):
    provider = _FixedProvider(json.dumps({"analyses": [_analysis(item) for item in ids]}))
    agent, source = _agent(provider)

    with pytest.raises(InvalidMarketAnalysisResponseError) as caught:
        asyncio.run(agent.analyze_collection(source))

    assert caught.value.reason_code == reason
    assert len(provider.calls) == 1


def test_malformed_structured_json_is_rejected_without_echoing_response():
    canary = "PRIVATE_RAW_RESPONSE_CANARY"
    provider = _FixedProvider("{" + canary)
    agent, source = _agent(provider)

    with pytest.raises(InvalidMarketAnalysisResponseError) as caught:
        asyncio.run(agent.analyze_collection(source))

    diagnostic = _failure_details(caught.value, {
        "jsearch_http_attempts": 1, "jsearch_http_status": 200,
        "parsed_posting_count": 4, "collected_posting_count": 4,
        "analyzed_posting_count": 4, "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 1,
    })
    assert diagnostic["safe_error_category"] == "invalid_structured_gemini_response"
    assert canary not in json.dumps(diagnostic)


@pytest.mark.parametrize(("response_text", "finish_reason", "output_tokens", "parse_success", "ends_closer"), [
    ('{"analyses":[]}', "STOP", 120, True, True),
    ('{"analyses":[', "MAX_TOKENS", 8192, False, False),
    ('```json\n{"analyses":[]}\n```', "STOP", 80, False, False),
    ('{"analyses": broken}', None, None, False, True),
    ("", None, None, False, False),
])
def test_market_parse_diagnostics_cover_completion_and_malformed_responses(
    response_text, finish_reason, output_tokens, parse_success, ends_closer
):
    secret_marker = "PRIVATE_RESPONSE_BODY_CANARY"
    if response_text == '{"analyses": broken}':
        response_text = response_text.replace("broken", secret_marker)
    metadata = {
        "finish_reason": finish_reason,
        "input_token_count": 2400,
        "output_token_count": output_tokens,
        "thinking_token_count": 0,
        "total_token_count": (2400 + output_tokens) if output_tokens is not None else None,
        "configured_max_output_tokens": 8192,
        "response_character_count": len(response_text),
        "response_text_empty": not response_text.strip(),
        "response_ends_with_json_closer": response_text.rstrip().endswith(("}", "]")),
        "json_parse_succeeded": None,
        "json_parse_error_position": None,
    }
    provider = _FixedProvider(response_text, metadata)
    agent, source = _agent(provider)

    with pytest.raises(InvalidMarketAnalysisResponseError) as caught:
        asyncio.run(agent.analyze_collection(source))

    diagnostic = _failure_details(caught.value, {
        "jsearch_http_attempts": 0, "jsearch_http_status": None,
        "parsed_posting_count": None, "collected_posting_count": 4,
        "analyzed_posting_count": 4, "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 1,
    })
    response = diagnostic["gemini_response"]
    assert response["configured_max_output_tokens"] == 8192
    assert response["response_character_count"] == len(response_text)
    assert response["response_text_empty"] is (not response_text.strip())
    assert response["json_parse_succeeded"] is parse_success
    assert response["response_ends_with_json_closer"] is ends_closer
    assert response["finish_reason"] == finish_reason
    assert response["output_token_count"] == output_tokens
    assert secret_marker not in json.dumps(diagnostic)
    if finish_reason == "MAX_TOKENS":
        assert response["output_token_count"] == response["configured_max_output_tokens"]
        assert response["json_parse_succeeded"] is False
        assert response["json_parse_error_position"] is not None


def test_market_parse_diagnostics_mark_unavailable_sdk_metadata_as_null():
    provider = _FixedProvider('{"analyses": [')
    agent, source = _agent(provider)

    with pytest.raises(InvalidMarketAnalysisResponseError) as caught:
        asyncio.run(agent.analyze_collection(source))

    summary = caught.value.response_diagnostics
    assert summary["finish_reason"] is None
    assert summary["input_token_count"] is None
    assert summary["output_token_count"] is None
    assert summary["thinking_token_count"] is None
    assert summary["configured_max_output_tokens"] == 8192
    assert summary["json_parse_succeeded"] is False
    assert summary["json_parse_error_position"] is not None


@pytest.mark.parametrize("response_text", [
    '{"analyses": []}',
    '{"analyses": [',
    "",
    '```json\n{"analyses": []}\n```',
    '{"analyses": broken}',
])
def test_gemini_provider_extracts_sdk_text_and_records_only_safe_response_metadata(
    monkeypatch, response_text
):
    """Exercise the real SDK response.text property without network access."""
    from app.agents import gemini_provider as gemini_module
    from app.agents.gemini_provider import GeminiProvider

    response = types.GenerateContentResponse(
        candidates=[types.Candidate(
            content=types.Content(parts=[types.Part(text=response_text)], role="model"),
            finish_reason=types.FinishReason.MAX_TOKENS,
        )],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=321,
            candidates_token_count=8192,
            thoughts_token_count=17,
            total_token_count=8530,
        ),
    )
    captured = {}

    class FakeModels:
        async def generate_content(self, **kwargs):
            captured.update(kwargs)
            return response

    class FakeAio:
        models = FakeModels()

        async def aclose(self):
            pass

    class FakeClient:
        def __init__(self, **kwargs):
            captured["client_options"] = kwargs
            self.aio = FakeAio()

    monkeypatch.setattr(gemini_module, "load_local_environment", lambda: None)
    monkeypatch.setattr(gemini_module.genai, "Client", FakeClient)
    provider = GeminiProvider(api_key="offline-test-key", model="offline-test-model")

    if response_text.strip():
        extracted = asyncio.run(provider.generate_structured_json(
            system_instruction="offline test", input_text="fictional input",
            response_schema={"type": "object"}, max_output_tokens=8192,
        ))
        assert extracted == response_text
    else:
        from app.agents.errors import ProfilerProviderError
        with pytest.raises(ProfilerProviderError):
            asyncio.run(provider.generate_structured_json(
                system_instruction="offline test", input_text="fictional input",
                response_schema={"type": "object"}, max_output_tokens=8192,
            ))

    assert captured["config"].response_mime_type == "application/json"
    assert captured["config"].max_output_tokens == 8192
    metadata = provider.last_response_metadata
    assert metadata["finish_reason"] == "MAX_TOKENS"
    assert metadata["input_token_count"] == 321
    assert metadata["output_token_count"] == 8192
    assert metadata["thinking_token_count"] == 17
    assert metadata["configured_max_output_tokens"] == 8192
    assert metadata["response_character_count"] == len(response_text)
    assert metadata["response_text_empty"] is (not response_text.strip())
    assert "response_text" not in metadata


def test_gemini_provider_marks_missing_finish_reason_and_usage_as_unavailable(monkeypatch):
    from app.agents import gemini_provider as gemini_module
    from app.agents.gemini_provider import GeminiProvider

    response = types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(parts=[types.Part(text="{}")], role="model"))]
    )

    class FakeModels:
        async def generate_content(self, **_kwargs):
            return response

    class FakeAio:
        models = FakeModels()

        async def aclose(self):
            pass

    class FakeClient:
        def __init__(self, **_kwargs):
            self.aio = FakeAio()

    monkeypatch.setattr(gemini_module, "load_local_environment", lambda: None)
    monkeypatch.setattr(gemini_module.genai, "Client", FakeClient)
    provider = GeminiProvider(api_key="offline-test-key", model="offline-test-model")
    assert asyncio.run(provider.generate_structured_json(
        system_instruction="offline test", input_text="fictional input",
        response_schema={"type": "object"}, max_output_tokens=8192,
    )) == "{}"

    assert provider.last_response_metadata["finish_reason"] is None
    assert provider.last_response_metadata["input_token_count"] is None
    assert provider.last_response_metadata["output_token_count"] is None
    assert provider.last_response_metadata["thinking_token_count"] is None


def test_gemini_provider_reports_safe_metadata_when_sdk_text_extraction_raises(monkeypatch):
    from app.agents import gemini_provider as gemini_module
    from app.agents.errors import ProfilerProviderError
    from app.agents.gemini_provider import GeminiProvider

    class ResponseWithoutText:
        candidates = [types.Candidate(finish_reason=types.FinishReason.MAX_TOKENS)]
        usage_metadata = types.GenerateContentResponseUsageMetadata(
            prompt_token_count=50, candidates_token_count=8192, thoughts_token_count=0,
        )

        @property
        def text(self):
            raise ValueError("PRIVATE_RESPONSE_TEXT_CANARY")

    class FakeModels:
        async def generate_content(self, **_kwargs):
            return ResponseWithoutText()

    class FakeAio:
        models = FakeModels()

        async def aclose(self):
            pass

    class FakeClient:
        def __init__(self, **_kwargs):
            self.aio = FakeAio()

    monkeypatch.setattr(gemini_module, "load_local_environment", lambda: None)
    monkeypatch.setattr(gemini_module.genai, "Client", FakeClient)
    provider = GeminiProvider(api_key="offline-test-key", model="offline-test-model")

    with pytest.raises(ProfilerProviderError) as caught:
        asyncio.run(provider.generate_structured_json(
            system_instruction="offline test", input_text="fictional input",
            response_schema={"type": "object"}, max_output_tokens=8192,
        ))

    assert caught.value.category == "invalid_response"
    assert "PRIVATE_RESPONSE_TEXT_CANARY" not in str(caught.value)
    assert provider.last_response_metadata["finish_reason"] == "MAX_TOKENS"
    assert provider.last_response_metadata["response_text_empty"] is True
    assert provider.last_response_metadata["response_character_count"] == 0


def test_isolated_diagnostic_calls_market_agent_only(monkeypatch):
    calls = []

    class MockMarketAgent:
        async def research_market(self, role, location):
            calls.append((role, location))
            return type("MockResult", (), {
                "target_role": role, "location": location, "data_mode": "live",
                "sample_size": 4, "skills": [], "warnings": [],
            })()

    monkeypatch.setattr("app.agents.market_agent.MarketResearchAgent", MockMarketAgent)
    result = asyncio.run(isolated_diagnostic._run())

    assert calls == [("Data Analyst", "India")]
    assert result["collected_and_analyzed_posting_count"] == 4
    assert result["market_data_mode"] == "live"


def test_isolated_diagnostic_requires_approval_before_configuration_or_provider_setup(monkeypatch, capsys):
    monkeypatch.delenv("C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI", raising=False)
    monkeypatch.setattr(isolated_diagnostic, "_prepare_request_caps",
                        lambda: pytest.fail("provider limits must not initialize before approval"))

    assert isolated_diagnostic.main() == 2
    assert "Blocked" in capsys.readouterr().out


def test_fictional_gemini_diagnostic_is_gated_before_loading_credentials(monkeypatch, capsys):
    monkeypatch.delenv("C5_APPROVE_FICTIONAL_GEMINI_MARKET_DIAGNOSTIC", raising=False)
    monkeypatch.setattr(
        "app.agents.gemini_provider.load_local_environment",
        lambda: pytest.fail("credentials must not load before the approval gate"),
    )

    assert fictional_gemini_diagnostic.main() == 2
    assert "Blocked" in capsys.readouterr().out


def test_fictional_gemini_diagnostic_uses_only_four_in_memory_market_postings(monkeypatch):
    from app.agents import market_agent as market_agent_module
    from app.schemas.market_research import MarketResearchResult

    provider = type("FakeProvider", (), {
        "__init__": lambda self: setattr(self, "last_response_metadata", {
            "finish_reason": "STOP", "input_token_count": 100,
            "output_token_count": 200, "thinking_token_count": 0,
            "total_token_count": 300, "configured_max_output_tokens": 8192,
            "response_character_count": 120, "response_text_empty": False,
            "json_parse_succeeded": True, "json_parse_error_position": None,
            "response_ends_with_json_closer": True,
        }),
    })
    captured = {}

    class FakeAgent:
        def __init__(self, *, provider, config):
            captured["provider"] = provider
            captured["config"] = config

        async def analyze_collection(self, collection):
            captured["collection"] = collection
            return type("FakeResult", (), {"sample_size": 4, "skills": []})()

    monkeypatch.setattr("app.agents.gemini_provider.GeminiProvider", provider)
    monkeypatch.setattr(market_agent_module, "MarketResearchAgent", FakeAgent)
    result = asyncio.run(fictional_gemini_diagnostic._run({
        "jsearch_http_attempts": 0, "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 1,
    }))

    assert len(captured["collection"].postings) == 4
    assert captured["collection"].data_mode == "synthetic"
    assert captured["config"].batch_size == 4
    assert captured["config"].max_postings == 4
    assert captured["config"].allow_synthetic_llm is True
    assert result["provider_attempts"] == {
        "jsearch_http": 0, "gemini_profiler": 0, "gemini_market_analysis": 1,
    }
    assert result["response"]["json_parse_succeeded"] is True


@pytest.mark.parametrize(("mutation", "reason"), [
    ("unknown_posting_id", "unknown_posting_id"),
    ("duplicate_posting_analysis", "duplicate_posting_analysis"),
    ("cross_posting_evidence", "cross_posting_evidence"),
    ("evidence_excerpt_not_in_description", "evidence_excerpt_not_in_description"),
    ("skill_label_not_in_evidence", "skill_label_not_in_evidence"),
    ("requirement_excerpt_not_in_description", "requirement_excerpt_not_in_description"),
    ("requirement_label_not_in_evidence", "requirement_label_not_in_evidence"),
    ("classification_lacks_required_evidence", "classification_lacks_required_evidence"),
    ("classification_lacks_preferred_evidence", "classification_lacks_preferred_evidence"),
    ("classification_conflicts_with_explicit_wording", "classification_conflicts_with_explicit_wording"),
    ("negated_requirement", "negated_requirement"),
    ("missing_posting_analysis", "missing_posting_analysis"),
])
def test_every_semantic_evidence_rejection_has_a_specific_internal_reason(mutation, reason):
    source = _collection()
    analyses = [_analysis(f"synthetic-contract-{index}") for index in range(4)]
    first = analyses[0]
    if mutation == "unknown_posting_id":
        first["posting_id"] = "untrusted-unknown-id"
    elif mutation == "duplicate_posting_analysis":
        analyses[1] = json.loads(json.dumps(first))
    elif mutation == "cross_posting_evidence":
        first["technical_skills"][0]["posting_id"] = "synthetic-contract-1"
    elif mutation == "evidence_excerpt_not_in_description":
        first["technical_skills"][0]["evidence"] = "Python expertise"
    elif mutation == "skill_label_not_in_evidence":
        first["technical_skills"][0]["name"] = "SQL"
    elif mutation in {
        "requirement_excerpt_not_in_description", "requirement_label_not_in_evidence",
        "classification_lacks_required_evidence", "classification_lacks_preferred_evidence",
        "classification_conflicts_with_explicit_wording", "negated_requirement",
    }:
        evidence = "Python is required."
        name = "Python"
        classification = "unspecified"
        if mutation == "requirement_excerpt_not_in_description":
            evidence, name = "Tableau is required.", "Tableau"
        elif mutation == "requirement_label_not_in_evidence":
            name = "Tableau"
        elif mutation == "classification_lacks_required_evidence":
            source = source.model_copy(update={"postings": [
                source.postings[0].model_copy(update={
                    "description": "Python is useful. Communication is valued.",
                }), *source.postings[1:],
            ]})
            first["technical_skills"][0]["evidence"] = "Python is useful."
            evidence, classification = "Python is useful.", "required"
        elif mutation == "classification_lacks_preferred_evidence":
            evidence, classification = "Python is required.", "preferred"
        elif mutation == "classification_conflicts_with_explicit_wording":
            evidence, classification = "Python is required.", "unspecified"
        elif mutation == "negated_requirement":
            evidence = "Python is not required."
            source.postings[0].description += " Python is not required."
        first["qualifications"] = [JobRequirementEvidence(
            name=name, evidence=evidence, classification=classification,
        ).model_dump()]
    if mutation == "missing_posting_analysis":
        analyses.pop()

    batch = PostingAnalysisBatch.model_validate({"analyses": analyses}, strict=True)
    with pytest.raises(UnsupportedMarketEvidenceError) as caught:
        validate_analysis_batch(source, batch)
    assert caught.value.reason_code == reason


def test_whitespace_normalization_is_accepted_but_punctuation_changes_are_not():
    source = _collection(count=1)
    posting = source.postings[0].model_copy(update={
        "description": "Python is required.\nCommunication is valued.",
    })
    source = source.model_copy(update={"postings": [posting]})
    analysis = _analysis(posting.source_id)
    analysis["technical_skills"][0]["evidence"] = "Python  is\nrequired."
    analysis["soft_skills"] = []
    valid = PostingAnalysisBatch.model_validate({"analyses": [analysis]}, strict=True)
    assert len(validate_analysis_batch(source, valid).analyses) == 1

    analysis["technical_skills"][0]["evidence"] = "Python, is required."
    invalid = PostingAnalysisBatch.model_validate({"analyses": [analysis]}, strict=True)
    with pytest.raises(UnsupportedMarketEvidenceError) as caught:
        validate_analysis_batch(source, invalid)
    assert caught.value.reason_code == "evidence_excerpt_not_in_description"


def test_partial_result_excludes_invalid_evidence_from_market_aggregation(monkeypatch):
    import app.agents.market_agent as market_agent_module

    response_analyses = [_analysis(f"synthetic-contract-{index}") for index in range(4)]
    response_analyses[2]["technical_skills"][0]["evidence"] = "Python expertise"
    provider = _FixedProvider(json.dumps({"analyses": response_analyses}))
    agent, source = _agent(provider)
    aggregate_calls = []
    monkeypatch.setattr(market_agent_module, "aggregate_market_research",
                        lambda *args, **kwargs: aggregate_calls.append((args, kwargs)))

    asyncio.run(agent.analyze_collection(source))

    assert len(aggregate_calls) == 1
    retained_collection = aggregate_calls[0][0][0]
    assert len(retained_collection.postings) == 3
    assert "synthetic-contract-2" not in {item.source_id for item in retained_collection.postings}
    assert "synthetic-contract-2" not in aggregate_calls[0][1]["_validated_analyses"]
    assert any("Incomplete market analysis" in item for item in retained_collection.warnings)


def test_partial_market_result_recalculates_sample_and_skill_frequency():
    analyses = [_analysis(f"synthetic-contract-{index}") for index in range(4)]
    analyses[2]["technical_skills"][0]["evidence"] = "Unsupported Python claim"
    provider = _FixedProvider(json.dumps({"analyses": analyses}))
    agent, source = _agent(provider)

    result = asyncio.run(agent.analyze_collection(source))

    assert result.sample_size == 3
    assert len(result.postings) == 3
    assert "synthetic-contract-2" not in {item.source_id for item in result.postings}
    python_skill = next(item for item in result.skills if item.name == "Python")
    assert python_skill.posting_count == 3
    assert python_skill.demand_frequency == 1.0
    assert "synthetic-contract-2" not in python_skill.evidence_posting_ids
    assert any("Incomplete market analysis" in item for item in result.warnings)
    assert any("minimum 10" in item for item in result.warnings)


@pytest.mark.parametrize(("reason", "safe_code"), [
    ("unknown_posting_id", "POSTING_ID_MISMATCH"),
    ("cross_posting_evidence", "POSTING_ID_MISMATCH"),
    ("evidence_excerpt_not_in_description", "EVIDENCE_NOT_FOUND"),
    ("requirement_excerpt_not_in_description", "EVIDENCE_NOT_FOUND"),
    ("skill_label_not_in_evidence", "UNSUPPORTED_SKILL"),
    ("requirement_label_not_in_evidence", "UNSUPPORTED_REQUIREMENT"),
    ("classification_lacks_required_evidence", "INVALID_CLASSIFICATION"),
    ("classification_lacks_preferred_evidence", "INVALID_CLASSIFICATION"),
    ("classification_conflicts_with_explicit_wording", "INVALID_CLASSIFICATION"),
    ("negated_requirement", "INVALID_CLASSIFICATION"),
    ("missing_posting_analysis", "MISSING_POSTING_ANALYSIS"),
    ("duplicate_posting_analysis", "DUPLICATE_POSTING_ANALYSIS"),
])
def test_evidence_diagnostic_maps_only_allowlisted_reason_and_safe_batch_index(reason, safe_code):
    from app.market.errors import UnsupportedMarketEvidenceError

    rejection = UnsupportedMarketEvidenceError(
        "contains no user-visible detail", reason_code=reason, posting_id="synthetic-contract-2")
    diagnostic = _failure_details(rejection, {
        "jsearch_http_attempts": 1, "jsearch_http_status": 200,
        "parsed_posting_count": 10, "collected_posting_count": 7,
        "analyzed_posting_count": 4, "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 1,
        "_posting_index_by_id": {f"synthetic-contract-{index}": index for index in range(4)},
    })

    assert diagnostic["evidence_validation"] == {
        "reason_code": safe_code, "reported_rejection_count": 1, "posting_index": 2,
    }
    assert "synthetic-contract-2" not in json.dumps(diagnostic)

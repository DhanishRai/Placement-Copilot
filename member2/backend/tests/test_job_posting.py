"""Schema contract tests; not executed during this source-only phase."""
import pytest
from pydantic import ValidationError
from app.schemas.job_posting import JobPosting


def valid(**changes):
    data = dict(source_id="x1", source="JSearch", source_url=None, title="Data Analyst",
                company=None, location=None, posted_at="2026-01-01T01:00:00+01:00", description="Résumé text")
    data.update(changes)
    return data


def test_valid_nullable_and_utc_unicode():
    job = JobPosting(**valid())
    assert job.company is None and job.location is None and job.posted_at == "2026-01-01T00:00:00Z"
    assert JobPosting.model_validate_json(job.model_dump_json()).description == "Résumé text"


@pytest.mark.parametrize("changes", [{"source_id":""}, {"title":" "}, {"description":""},
    {"source_url":"javascript:alert(1)"}, {"source_url":"https://user:pass@example.com"},
    {"posted_at":"yesterday"}, {"posted_at":"2026-01-01"}, {"unexpected":1}, {"title":3}])
def test_invalid_contract_values(changes):
    with pytest.raises(ValidationError): JobPosting(**valid(**changes))


def test_missing_required_fields_rejected():
    with pytest.raises(ValidationError): JobPosting(source_id="only")

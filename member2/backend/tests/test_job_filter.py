"""Deterministic filter and duplicate smoke coverage."""
from app.market.job_filter import filter_postings, deduplicate_postings
from app.schemas.job_posting import JobPosting


def posting(identifier, title, description="Fictional listing", location="Pune, India"):
    return JobPosting(source_id=identifier,source="JSearch",source_url=None,title=title,company="Example",location=location,posted_at=None,description=description)


def test_seniority_location_and_duplicate_handling():
    jobs=[posting("1","Junior Data Analyst"),posting("2","Senior Data Analyst"),posting("1","Junior Data Analyst")]
    filtered,rejected=filter_postings(jobs,"Data Analyst","Pune")
    unique,duplicates=deduplicate_postings(filtered)
    assert len(unique)==1 and rejected==1 and duplicates==1

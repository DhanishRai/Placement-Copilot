"""Unit tests for Phase 3 resume extraction, preprocessing, and Profiler Agent."""

import io
import json
from typing import Literal

from docx import Document
import httpx
from pydantic import BaseModel, Field
import pytest

from app.agents import (
    GeminiClient,
    LLMProviderError,
    SchemaContractNotApprovedError,
    profile_resume,
)
from app.config import Settings
from app.resume import ResumeValidationError, extract_resume, preprocess_resume_text


def _build_synthetic_pdf(lines: list[str]) -> bytes:
    """Create a minimal valid single-page PDF containing selectable text lines."""
    stream_ops = ["BT", "/F1 11 Tf", "72 740 Td"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx > 0:
            stream_ops.append("0 -16 Td")
        stream_ops.append(f"({escaped}) Tj")
    stream_ops.append("ET")
    stream_bytes = "\n".join(stream_ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    buffer = io.BytesIO()
    buffer.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buffer.tell())
        buffer.write(obj)

    xref_pos = buffer.tell()
    buffer.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buffer.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buffer.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buffer.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buffer.getvalue()


def _build_synthetic_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    """Create a valid in-memory DOCX document with paragraphs and optional table."""
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell_text in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_text
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# Test-only contract shape used to verify Profiler Agent validation without duplicating app.schemas
class _TestSkillEvidence(BaseModel):
    name: str
    evidence: str
    origin: Literal["explicit", "inferred"]


class _TestEducation(BaseModel):
    institution: str | None = None
    degree: str | None = None
    graduation_year: int | None = None
    cgpa: float | None = None
    cgpa_scale: float | None = None


class _TestStudentProfile(BaseModel):
    education: list[_TestEducation] = Field(default_factory=list)
    technical_skills: list[_TestSkillEvidence] = Field(default_factory=list)
    soft_skills: list[_TestSkillEvidence] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    internships: list[str] = Field(default_factory=list)
    work_experience: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def test_valid_pdf_extraction_and_preprocessing() -> None:
    pdf_bytes = _build_synthetic_pdf(
        [
            "Rohan Sharma",
            "Education",
            "B.Tech Computer Science, CGPA 8.75/10 (2026)",
            "Technical Skills",
            "Python 3.12, FastAPI, PostgreSQL, Docker",
            "Projects",
            "Built REST APIs with FastAPI and SQLAlchemy",
        ]
    )
    text = extract_resume(pdf_bytes, "rohan_resume.pdf")
    assert "Rohan Sharma" in text
    assert "CGPA 8.75/10 (2026)" in text
    assert "FastAPI, PostgreSQL, Docker" in text


def test_valid_docx_extraction_with_tables() -> None:
    docx_bytes = _build_synthetic_docx(
        ["Ananya Verma", "Education", "B.E. Information Technology, 2025"],
        table_rows=[["Python", "FastAPI"], ["PostgreSQL", "Git"]],
    )
    text = extract_resume(docx_bytes, "ananya.docx")
    assert "Ananya Verma" in text
    assert "Python | FastAPI" in text
    assert "PostgreSQL | Git" in text


def test_preprocessor_preserves_evidence_and_cleans_noise() -> None:
    raw = "Page Header\nPage Header\n\n\nSkills:\x00  Python,   C++,  SQL  \r\n\r\nCGPA: 9.1 / 10\n"
    cleaned = preprocess_resume_text(raw)
    assert "\x00" not in cleaned
    assert cleaned.count("Page Header") == 1
    assert "Python, C++, SQL" in cleaned
    assert "CGPA: 9.1 / 10" in cleaned


def test_empty_unsupported_corrupted_and_oversized_resumes() -> None:
    with pytest.raises(ResumeValidationError) as empty_exc:
        extract_resume(b"", "empty.pdf")
    assert empty_exc.value.code == "empty_resume_file"

    with pytest.raises(ResumeValidationError) as ext_exc:
        extract_resume(b"hello world", "resume.txt")
    assert ext_exc.value.code == "unsupported_resume_format"

    with pytest.raises(ResumeValidationError) as magic_exc:
        extract_resume(b"NOT_A_PDF_CONTENT", "fake.pdf")
    assert magic_exc.value.code == "unsupported_resume_format"

    with pytest.raises(ResumeValidationError) as corrupt_pdf:
        extract_resume(b"%PDF-1.4\n%%corrupted-binary-garbage", "broken.pdf")
    assert corrupt_pdf.value.code == "corrupted_resume_file"

    with pytest.raises(ResumeValidationError) as corrupt_docx:
        extract_resume(b"PK\x03\x04not-a-valid-docx-archive", "broken.docx")
    assert corrupt_docx.value.code == "corrupted_resume_file"

    pdf_bytes = _build_synthetic_pdf(["Small text"])
    with pytest.raises(ResumeValidationError) as size_exc:
        extract_resume(pdf_bytes, "large.pdf", max_size_bytes=10)
    assert size_exc.value.code == "resume_too_large"
    assert size_exc.value.status_code == 413


def test_scanned_pdf_and_empty_docx_rejected_gracefully() -> None:
    scanned_pdf = _build_synthetic_pdf([])
    with pytest.raises(ResumeValidationError) as scanned_exc:
        extract_resume(scanned_pdf, "scanned.pdf")
    assert scanned_exc.value.code == "scanned_pdf_not_supported"

    empty_docx = _build_synthetic_docx(["   ", ""])
    with pytest.raises(ResumeValidationError) as empty_docx_exc:
        extract_resume(empty_docx, "blank.docx")
    assert empty_docx_exc.value.code == "empty_resume_file"


def test_profile_resume_requires_approved_schema_contract() -> None:
    with pytest.raises(SchemaContractNotApprovedError) as exc:
        profile_resume("B.Tech CS, Python, FastAPI")
    assert exc.value.code == "schema_contract_not_approved"


def test_profile_resume_success_and_missing_sections_with_mocked_gemini() -> None:
    llm_payload = {
        "education": [
            {
                "institution": "ABC Institute of Technology",
                "degree": "B.Tech Computer Science",
                "graduation_year": 2026,
                "cgpa": 8.6,
                "cgpa_scale": 10.0,
            }
        ],
        "technical_skills": [
            {
                "name": "Python",
                "evidence": "Skills: Python, FastAPI",
                "origin": "explicit",
            },
            {
                "name": "REST API Design",
                "evidence": "Built backend endpoints in FastAPI project",
                "origin": "inferred",
            },
        ],
        "soft_skills": [],
        "projects": ["Placement Copilot API"],
        "certifications": [],
        "internships": [],
        "work_experience": [],
        "warnings": ["No certifications or work experience sections found in resume."],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        body = json.loads(request.content.decode("utf-8"))
        assert "<RESUME_DATA>" in body["contents"][0]["parts"][0]["text"]
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(llm_payload)}]}}]},
        )

    settings = Settings(gemini_api_key="test-gemini-key", llm_max_retries=0)
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    gemini = GeminiClient(settings=settings, http_client=http_client, retry_backoff_seconds=0.0)

    profile = profile_resume(
        "Education: B.Tech CS 2026 CGPA 8.6/10\nSkills: Python, FastAPI",
        settings=settings,
        client=gemini,
        profile_schema=_TestStudentProfile,
    )
    assert isinstance(profile, _TestStudentProfile)
    assert profile.education[0].cgpa == 8.6
    assert profile.technical_skills[0].origin == "explicit"
    assert profile.technical_skills[1].origin == "inferred"
    assert profile.certifications == []
    assert profile.warnings == ["No certifications or work experience sections found in resume."]


def test_invalid_llm_responses_and_gemini_failures() -> None:
    settings_no_key = Settings(gemini_api_key="")
    with pytest.raises(LLMProviderError) as no_key_exc:
        profile_resume(
            "Python developer",
            settings=settings_no_key,
            profile_schema=_TestStudentProfile,
        )
    assert no_key_exc.value.code == "llm_not_configured"

    # Malformed JSON from Gemini
    bad_json_client = GeminiClient(
        settings=Settings(gemini_api_key="key", llm_max_retries=0),
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(
                    200,
                    json={"candidates": [{"content": {"parts": [{"text": "{not-valid-json"}]}}]},
                )
            )
        ),
        retry_backoff_seconds=0.0,
    )
    with pytest.raises(LLMProviderError) as bad_json_exc:
        profile_resume(
            "Python developer",
            client=bad_json_client,
            profile_schema=_TestStudentProfile,
        )
    assert bad_json_exc.value.code == "invalid_llm_response"

    # Schema validation failure (invalid origin value)
    invalid_schema_payload = {
        "technical_skills": [{"name": "Python", "evidence": "resume", "origin": "fabricated"}]
    }
    bad_schema_client = GeminiClient(
        settings=Settings(gemini_api_key="key", llm_max_retries=0),
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(
                    200,
                    json={
                        "candidates": [
                            {"content": {"parts": [{"text": json.dumps(invalid_schema_payload)}]}}
                        ]
                    },
                )
            )
        ),
        retry_backoff_seconds=0.0,
    )
    with pytest.raises(LLMProviderError) as bad_schema_exc:
        profile_resume(
            "Python developer",
            client=bad_schema_client,
            profile_schema=_TestStudentProfile,
        )
    assert bad_schema_exc.value.code == "invalid_llm_response"

    # Transient 503 retries exhausted -> LLMProviderError
    attempts = {"count": 0}

    def always_503(_req: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(503, json={"error": "overloaded"})

    retry_client = GeminiClient(
        settings=Settings(gemini_api_key="key", llm_max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(always_503)),
        retry_backoff_seconds=0.0,
    )
    with pytest.raises(LLMProviderError) as retry_exc:
        profile_resume("Python developer", client=retry_client, profile_schema=_TestStudentProfile)
    assert retry_exc.value.code == "llm_provider_error"
    assert attempts["count"] == 3

    # Timeout -> 504 llm_timeout
    def raise_timeout(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = GeminiClient(
        settings=Settings(gemini_api_key="key", llm_max_retries=1),
        http_client=httpx.Client(transport=httpx.MockTransport(raise_timeout)),
        retry_backoff_seconds=0.0,
    )
    with pytest.raises(LLMProviderError) as timeout_exc:
        profile_resume("Python developer", client=timeout_client, profile_schema=_TestStudentProfile)
    assert timeout_exc.value.code == "llm_timeout"
    assert timeout_exc.value.status_code == 504


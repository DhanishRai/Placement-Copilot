"""In-memory PDF and DOCX text extraction for Member 2's Phase 2 module.

Do not expose this module directly as an unrestricted public upload endpoint.
Upload size, signature, and archive safety validation are outside this phase.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import PurePath

import pdfplumber
from docx import Document
from docx.opc.exceptions import PackageNotFoundError


class ResumeExtractionError(Exception):
    """Base class for safe, user-facing extraction failures."""


class UnsupportedFileTypeError(ResumeExtractionError):
    """The filename extension is not supported."""


class EmptyResumeError(ResumeExtractionError):
    """The upload has no bytes or the parsed document has no content."""


class InvalidResumeError(ResumeExtractionError):
    """The document is corrupt, invalid, or password protected."""


class NoExtractableTextError(ResumeExtractionError):
    """The document has no extractable text; OCR may be required."""


def _check_bytes(file_bytes: bytes) -> None:
    if not isinstance(file_bytes, bytes):
        raise InvalidResumeError("Resume contents must be provided as bytes.")
    if not file_bytes:
        raise EmptyResumeError("The uploaded resume is empty.")


def extract_pdf_text(file_bytes: bytes) -> str:
    """Extract page text in order; scanned documents require a separate OCR step."""
    _check_bytes(file_bytes)
    try:
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:
            if not pdf.pages:
                raise EmptyResumeError("The PDF contains no pages.")
            pages = [(page.extract_text() or "").strip() for page in pdf.pages]
    except ResumeExtractionError:
        raise
    except Exception as exc:
        message = str(exc).lower()
        if "password" in message or "encrypted" in message:
            raise InvalidResumeError("The PDF is password protected and cannot be opened.") from exc
        raise InvalidResumeError("The PDF is corrupted or could not be read.") from exc

    text = "\n".join(pages).strip()
    if not text:
        raise NoExtractableTextError(
            "No text could be extracted from the PDF; it may be scanned and require OCR."
        )
    return text


def extract_docx_text(file_bytes: bytes) -> str:
    """Extract paragraphs and tables in document order where python-docx supports it."""
    _check_bytes(file_bytes)
    try:
        document = Document(BytesIO(file_bytes))
        chunks: list[str] = []
        # iter_inner_content preserves the order of top-level paragraphs and tables.
        for item in document.iter_inner_content():
            if hasattr(item, "rows"):
                for row in item.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    # Repeated merged cells refer to the same underlying cell.
                    unique_cells: list[str] = []
                    seen_cells: set[int] = set()
                    for cell, value in zip(row.cells, cells):
                        if id(cell._tc) not in seen_cells:
                            seen_cells.add(id(cell._tc))
                            if value:
                                unique_cells.append(value)
                    if unique_cells:
                        chunks.append(" | ".join(unique_cells))
            else:
                value = item.text.strip()
                if value:
                    chunks.append(value)
    except (PackageNotFoundError, ValueError, KeyError) as exc:
        raise InvalidResumeError("The DOCX is corrupted or could not be read.") from exc
    except Exception as exc:
        raise InvalidResumeError("The DOCX is corrupted or could not be read.") from exc

    text = "\n".join(chunks).strip()
    if not text:
        raise EmptyResumeError("The DOCX contains no extractable text.")
    return text


def extract_resume(file_bytes: bytes, filename: str) -> str:
    """Validate, extract, and conservatively preprocess an uploaded resume.

    Do not expose as an unrestricted upload endpoint; production request limits,
    parser isolation and timeouts remain integration responsibilities.
    """
    from .preprocessor import preprocess_resume_text
    from .validator import validate_resume

    validate_resume(file_bytes, filename)
    extension = PurePath(filename or "").suffix.lower()
    if extension == ".pdf":
        extracted = extract_pdf_text(file_bytes)
    elif extension == ".docx":
        extracted = extract_docx_text(file_bytes)
    else:
        raise UnsupportedFileTypeError("Only PDF and DOCX resumes are supported.")
    return preprocess_resume_text(extracted)

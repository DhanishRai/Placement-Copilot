"""PDF and DOCX resume validation and text extraction."""

import io
from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from fastapi import status
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdftypes import PDFException
import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException

from app.config import get_settings
from app.resume.exceptions import ResumeValidationError
from app.resume.preprocessor import preprocess_resume_text

_ALLOWED_EXTENSIONS = {".pdf", ".docx"}
_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC_PREFIXES = (b"PK\x03\x04", b"PK\x05\x06")


def _validate_upload_metadata(
    file_bytes: bytes,
    filename: str,
    max_size_bytes: int,
) -> str:
    if not file_bytes:
        raise ResumeValidationError(
            "Uploaded resume file is empty.",
            code="empty_resume_file",
        )

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise ResumeValidationError(
            f"Resume file exceeds the maximum allowed size of {max_mb:.1f} MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="resume_too_large",
        )

    ext = Path(filename or "").suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise ResumeValidationError(
            "Unsupported resume format. Only PDF (.pdf) and DOCX (.docx) files are allowed.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="unsupported_resume_format",
        )

    if ext == ".pdf" and not file_bytes.lstrip().startswith(_PDF_MAGIC):
        raise ResumeValidationError(
            "File content does not match a valid PDF document.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="unsupported_resume_format",
        )

    if ext == ".docx" and not file_bytes.startswith(_ZIP_MAGIC_PREFIXES):
        raise ResumeValidationError(
            "File content does not match a valid DOCX document.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="unsupported_resume_format",
        )

    return ext


def _extract_pdf_text(file_bytes: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            if getattr(pdf.doc, "encryption", None) is not None and len(pdf.pages) == 0:
                raise ResumeValidationError(
                    "Password-protected PDF resumes cannot be processed.",
                    code="password_protected_pdf",
                )
            page_texts: list[str] = []
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    page_texts.append(text)
    except ResumeValidationError:
        raise
    except PDFPasswordIncorrect as exc:
        raise ResumeValidationError(
            "Password-protected PDF resumes cannot be processed.",
            code="password_protected_pdf",
        ) from exc
    except (PdfminerException, PDFException, ValueError, OSError) as exc:
        if exc.args and isinstance(exc.args[0], PDFPasswordIncorrect):
            raise ResumeValidationError(
                "Password-protected PDF resumes cannot be processed.",
                code="password_protected_pdf",
            ) from exc
        message = str(exc).lower()
        if "password" in message or "encrypt" in message:
            raise ResumeValidationError(
                "Password-protected PDF resumes cannot be processed.",
                code="password_protected_pdf",
            ) from exc
        raise ResumeValidationError(
            "Unable to read PDF file. The document may be corrupted.",
            code="corrupted_resume_file",
        ) from exc

    combined = "\n\n".join(page_texts).strip()
    if not combined:
        raise ResumeValidationError(
            "No selectable text could be extracted from this PDF. Scanned or image-only PDFs are not supported without OCR.",
            code="scanned_pdf_not_supported",
        )
    return combined


def _extract_docx_text(file_bytes: bytes) -> str:
    try:
        document = Document(io.BytesIO(file_bytes))
    except (BadZipFile, PackageNotFoundError, KeyError, ValueError, OSError) as exc:
        raise ResumeValidationError(
            "Unable to read DOCX file. The document may be corrupted.",
            code="corrupted_resume_file",
        ) from exc

    chunks: list[str] = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            chunks.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                chunks.append(" | ".join(row_cells))

    combined = "\n".join(chunks).strip()
    if not combined:
        raise ResumeValidationError(
            "The DOCX document contains no readable text.",
            code="empty_resume_file",
        )
    return combined


def extract_resume(
    file_bytes: bytes,
    filename: str,
    *,
    max_size_bytes: int | None = None,
) -> str:
    """Validate and extract preprocessed text from a PDF or DOCX resume."""
    limit = (
        max_size_bytes
        if max_size_bytes is not None
        else get_settings().max_resume_size_mb * 1024 * 1024
    )
    ext = _validate_upload_metadata(file_bytes, filename, limit)

    raw_text = _extract_pdf_text(file_bytes) if ext == ".pdf" else _extract_docx_text(file_bytes)
    cleaned = preprocess_resume_text(raw_text)
    if not cleaned:
        raise ResumeValidationError(
            "The resume contains no readable text after preprocessing.",
            code="empty_resume_file",
        )
    return cleaned

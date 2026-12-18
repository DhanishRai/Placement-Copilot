"""Defensive, in-memory validation for supported resume formats.

Metadata checks reduce common archive risks but are not a malware scanner or a
complete defense against parser and decompression vulnerabilities.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import PurePath, PurePosixPath
import zipfile

from .extractor import (
    EmptyResumeError,
    InvalidResumeError,
    ResumeExtractionError,
    UnsupportedFileTypeError,
)

MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024
"""Initial local development limit (10 MiB); not an approved API policy."""
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_DOCX_ARCHIVE_ENTRIES = 1000
MAX_DOCX_COMPRESSION_RATIO = 200


class ResumeTooLargeError(ResumeExtractionError):
    """The uploaded resume exceeds the local configured size limit."""


class FileTypeMismatchError(InvalidResumeError):
    """The extension does not match the document's basic file structure."""


class UnsafeDocumentError(InvalidResumeError):
    """The document archive violates configured defensive checks."""


def _validate_docx(file_bytes: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(file_bytes)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_DOCX_ARCHIVE_ENTRIES:
                raise UnsafeDocumentError("The DOCX archive contains too many entries.")

            names: set[str] = set()
            total_uncompressed = 0
            for info in infos:
                name = info.filename
                path = PurePosixPath(name)
                windows_path = name.replace("\\", "/")
                if (name in names or "\\" in name or path.is_absolute()
                        or windows_path.startswith("/") or ":" in path.parts[0]
                        or ".." in path.parts):
                    raise UnsafeDocumentError("The DOCX archive contains an unsafe entry path.")
                names.add(name)
                if info.flag_bits & 0x1:
                    raise UnsafeDocumentError("Encrypted DOCX archive entries are not supported.")
                if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise UnsafeDocumentError("The DOCX archive uses an unsupported compression method.")
                if info.file_size < 0 or info.compress_size < 0:
                    raise UnsafeDocumentError("The DOCX archive has invalid size metadata.")
                if info.file_size and not info.compress_size:
                    raise UnsafeDocumentError("The DOCX archive has inconsistent size metadata.")
                if info.compress_size and info.file_size / info.compress_size > MAX_DOCX_COMPRESSION_RATIO:
                    raise UnsafeDocumentError("The DOCX archive compression ratio is excessive.")
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise UnsafeDocumentError("The DOCX archive expands beyond the configured limit.")

            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise FileTypeMismatchError("The ZIP archive is not a valid DOCX document.")
    except ResumeExtractionError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise InvalidResumeError("The DOCX archive is corrupted or unreadable.") from exc


def validate_resume(file_bytes: bytes, filename: str) -> None:
    """Validate input type, size, extension and basic PDF/DOCX structure in memory."""
    if not isinstance(file_bytes, bytes):
        raise InvalidResumeError("Resume contents must be provided as bytes.")
    if not isinstance(filename, str) or not filename.strip():
        raise InvalidResumeError("A non-empty resume filename is required.")
    if not file_bytes:
        raise EmptyResumeError("The uploaded resume is empty.")
    if len(file_bytes) > MAX_RESUME_SIZE_BYTES:
        raise ResumeTooLargeError("The resume exceeds the configured 10 MiB local limit.")

    extension = PurePath(filename).suffix.lower()
    if extension not in (".pdf", ".docx"):
        raise UnsupportedFileTypeError("Only PDF and DOCX resumes are supported.")

    if extension == ".pdf":
        if not file_bytes.startswith(b"%PDF-"):
            raise FileTypeMismatchError("The file content does not match the PDF extension.")
        return
    _validate_docx(file_bytes)

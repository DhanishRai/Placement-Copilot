# Member 2: Resume processing (Phases 2 and 3)

This module validates PDF/DOCX uploads, extracts available text, and applies deterministic conservative text cleanup entirely in memory. It does not normalize skills, call an LLM, implement OCR, or infer missing information.

## Environment setup

From the repository root in Windows PowerShell, Python 3.14 is the environment used for this module:

```powershell
cd backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-member2.txt
```

`requirements-member2.txt` separates the runtime dependencies (`pdfplumber`, `python-docx`) from testing-only dependencies (`pytest`, `reportlab`, `pypdf`, and `Pillow`).

## Public functions

```python
extract_pdf_text(file_bytes: bytes) -> str
extract_docx_text(file_bytes: bytes) -> str
extract_resume(file_bytes: bytes, filename: str) -> str
validate_resume(file_bytes: bytes, filename: str) -> None
preprocess_resume_text(text: str) -> str
```

Use `extract_resume()` as the validated pipeline entry point. It validates input and format, extracts text, then preprocesses it. The lower-level `extract_pdf_text()` and `extract_docx_text()` remain available as extraction helpers, but bypass validation and preprocessing. Filenames are used only for extension routing and never as paths.

`validate_resume()` currently applies a 10 MiB local development limit (`MAX_RESUME_SIZE_BYTES`), checks PDF header or DOCX ZIP structure, and checks DOCX archive metadata. The 10 MiB limit is configurable in the module and is not an approved production API policy. DOCX metadata defaults are `MAX_DOCX_UNCOMPRESSED_BYTES = 50 MiB`, `MAX_DOCX_ARCHIVE_ENTRIES = 1000`, and `MAX_DOCX_COMPRESSION_RATIO = 200`.

`preprocess_resume_text()` normalizes Unicode to NFC, line endings and horizontal whitespace, removes BOM and unwanted control/format characters, trims line edges and collapses multiple blank lines to one. It preserves punctuation, case, non-English characters, bullets, repeated lines, dates and values; it does not normalize skills or truncate content.

Example, run from `backend`:

```python
from app.resume.extractor import extract_resume

with open("synthetic-resume.pdf", "rb") as upload:
    resume_text = extract_resume(upload.read(), "synthetic-resume.pdf")
print(resume_text)
```

## Errors

- `ResumeExtractionError`: base class for module errors.
- `UnsupportedFileTypeError`: extension is not PDF or DOCX.
- `EmptyResumeError`: upload bytes are empty or a DOCX has no extractable content.
- `InvalidResumeError`: corrupt/unreadable DOCX or PDF, or password-protected PDF.
- `NoExtractableTextError`: PDF contains no extractable text. Its message indicates OCR may be needed.
- `ResumeTooLargeError`: upload exceeds the configured local size bound.
- `FileTypeMismatchError`: file extension does not match its basic format structure.
- `UnsafeDocumentError`: DOCX archive violates configured structural/resource checks.

Parser exceptions are chained internally, while public messages avoid parser details and document contents. These local exception types still need mapping to the shared API error contract during integration.

## Synthetic tests

The test suite builds fictitious examples in memory. It includes a single-page and ordered multi-page PDF, an image-only resume rendered as pixels and embedded without selectable text, a blank PDF, a mixed text/image PDF, a DOCX with paragraphs and a table, an empty DOCX, corrupt input, and an encrypted PDF. No real resumes or credentials are used.

Run all Member 2 resume tests from `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_resume_extractor.py -vv --tb=short
```

## Limitations and security boundary

Image-only/scanned PDFs do not have a text layer; extraction raises `NoExtractableTextError`. OCR is not implemented. PDFs with both text and image pages return available selectable text while omitting image text. Complex PDF columns, reading order, and visual layout may not be represented faithfully. DOCX extraction handles paragraphs and top-level tables in document order where supported; text boxes, embedded images, and complex layout are not reliably extracted. Legacy `.doc` files are unsupported. Archive metadata limits may reject unusual but legitimate DOCX files; metadata checks do not guarantee protection against all decompression or parser attacks.

The validator checks a PDF header but the extractor remains responsible for parsing it; a header alone does not establish that a file is valid or safe. ZIP checks do not decompress archive entries to disk, use `extractall()`, or follow external relationships. Do not expose this module directly through an unrestricted public upload endpoint. Production still needs upstream request-size enforcement, parser isolation, timeouts, resource limits, access control, and potentially malware scanning. Member 1 should coordinate the upload boundary and shared error mapping. Future FastAPI integration should call `extract_resume()` after upstream request limits; Member 2's future Profiler Agent can consume its returned text after shared interface agreement. Member 3 owns canonical skill normalization and matching.

Example cleanup: `"Skills:\tC++   Python 3.11\r\n\r\n\r\nCGPA 8.75/10"` becomes `"Skills: C++ Python 3.11\n\nCGPA 8.75/10"`.

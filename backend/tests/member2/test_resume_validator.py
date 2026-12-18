from io import BytesIO
import zipfile
from types import SimpleNamespace

import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.resume.extractor import (
    EmptyResumeError, InvalidResumeError,
    UnsupportedFileTypeError,
)
from app.resume.validator import (
    FileTypeMismatchError as ValidatorFileTypeMismatchError,
    ResumeTooLargeError, UnsafeDocumentError,
    validate_resume,
)


def make_pdf():
    out = BytesIO()
    pdf = canvas.Canvas(out)
    pdf.drawString(50, 700, "Synthetic resume")
    pdf.save()
    return out.getvalue()


def make_docx():
    out = BytesIO()
    doc = Document()
    doc.add_paragraph("Synthetic resume")
    doc.save(out)
    return out.getvalue()


def zip_bytes(entries):
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return out.getvalue()


@pytest.mark.parametrize("name,data", [("x.pdf", make_pdf()), ("x.docx", make_docx()),
                                        ("x.PDF", make_pdf()), ("x.DOCX", make_docx())])
def test_valid_formats_and_case(name, data):
    assert validate_resume(data, name) is None


@pytest.mark.parametrize("name", ["x.txt", "x.doc", "x.exe", "x.zip"])
def test_unsupported_extensions(name):
    with pytest.raises(UnsupportedFileTypeError):
        validate_resume(b"data", name)


@pytest.mark.parametrize("data,name,error", [
    (b"%PDF-x", "", InvalidResumeError),
    ("not bytes", "x.pdf", InvalidResumeError),
    (b"", "x.pdf", EmptyResumeError),
    (b"plain text", "x.pdf", ValidatorFileTypeMismatchError),
    (make_pdf(), "x.docx", InvalidResumeError),
    (make_docx(), "x.pdf", ValidatorFileTypeMismatchError),
    (zip_bytes([("other.txt", b"x")]), "x.docx", ValidatorFileTypeMismatchError),
    (b"broken zip", "x.docx", InvalidResumeError),
])
def test_invalid_inputs(data, name, error):
    with pytest.raises(error):
        validate_resume(data, name)


def test_exact_file_size_limit_can_pass(monkeypatch):
    from app.resume import validator
    pdf = make_pdf()
    monkeypatch.setattr(validator, "MAX_RESUME_SIZE_BYTES", len(pdf))
    validate_resume(pdf, "x.pdf")


def test_file_over_size_limit_rejected(monkeypatch):
    from app.resume import validator
    monkeypatch.setattr(validator, "MAX_RESUME_SIZE_BYTES", 3)
    with pytest.raises(ResumeTooLargeError):
        validate_resume(make_pdf(), "x.pdf")


def test_archive_entry_limit(monkeypatch):
    from app.resume import validator
    monkeypatch.setattr(validator, "MAX_DOCX_ARCHIVE_ENTRIES", 1)
    with pytest.raises(UnsafeDocumentError):
        validate_resume(make_docx(), "x.docx")


def test_archive_declared_size_limit(monkeypatch):
    from app.resume import validator
    monkeypatch.setattr(validator, "MAX_DOCX_UNCOMPRESSED_BYTES", 1)
    with pytest.raises(UnsafeDocumentError):
        validate_resume(make_docx(), "x.docx")


def test_archive_compression_ratio_limit(monkeypatch):
    from app.resume import validator
    monkeypatch.setattr(validator, "MAX_DOCX_COMPRESSION_RATIO", 1)
    with pytest.raises(UnsafeDocumentError):
        validate_resume(make_docx(), "x.docx")


def test_archive_duplicate_and_unsafe_paths():
    duplicate = zip_bytes([("[Content_Types].xml", b"a"), ("[Content_Types].xml", b"b"),
                           ("word/document.xml", b"x")])
    unsafe = zip_bytes([("[Content_Types].xml", b"x"), ("word/document.xml", b"x"),
                        ("../escape", b"x")])
    for blob in (duplicate, unsafe):
        with pytest.raises(UnsafeDocumentError):
            validate_resume(blob, "x.docx")


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_or_whitespace_filename_is_invalid(name):
    with pytest.raises(InvalidResumeError):
        validate_resume(make_pdf(), name)


@pytest.mark.parametrize("name", [None, 123, []])
def test_non_string_filename_is_invalid(name):
    with pytest.raises(InvalidResumeError):
        validate_resume(make_pdf(), name)


def test_filename_without_extension_is_unsupported():
    with pytest.raises(UnsupportedFileTypeError):
        validate_resume(make_pdf(), "resume")


def mock_archive(monkeypatch, entries):
    class Archive:
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def infolist(self):
            return entries
    monkeypatch.setattr("app.resume.validator.zipfile.ZipFile", lambda *_a, **_k: Archive())


def base_entries():
    return [
        SimpleNamespace(filename="[Content_Types].xml", flag_bits=0,
                        compress_type=zipfile.ZIP_STORED, file_size=1, compress_size=1),
        SimpleNamespace(filename="word/document.xml", flag_bits=0,
                        compress_type=zipfile.ZIP_STORED, file_size=1, compress_size=1),
    ]


@pytest.mark.parametrize("changes", [
    {"flag_bits": 1},
    {"compress_type": 99},
    {"file_size": 2, "compress_size": 0},
])
def test_rejects_controlled_unsafe_archive_metadata(monkeypatch, changes):
    entries = base_entries()
    entries[0] = SimpleNamespace(**{**vars(entries[0]), **changes})
    mock_archive(monkeypatch, entries)
    with pytest.raises(UnsafeDocumentError):
        validate_resume(b"synthetic", "resume.docx")


def test_exact_archive_entry_count_boundary(monkeypatch):
    entries = base_entries()
    from app.resume import validator
    monkeypatch.setattr(validator, "MAX_DOCX_ARCHIVE_ENTRIES", len(entries))
    mock_archive(monkeypatch, entries)
    validate_resume(b"synthetic", "resume.docx")


@pytest.mark.parametrize("path", ["../escape", "/absolute", "C:/absolute", "..\\escape"])
def test_rejects_unsafe_path_variants(path):
    archive = zip_bytes([("[Content_Types].xml", b"x"), ("word/document.xml", b"x"),
                         (path, b"x")])
    with pytest.raises(UnsafeDocumentError):
        validate_resume(archive, "resume.docx")

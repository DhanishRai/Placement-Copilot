from io import BytesIO

import pdfplumber
import pytest
from docx import Document
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter

from app.resume.extractor import (
    EmptyResumeError,
    InvalidResumeError,
    NoExtractableTextError,
    UnsupportedFileTypeError,
    extract_docx_text,
    extract_pdf_text,
    extract_resume,
)


def pdf_bytes(*pages):
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    for lines in pages:
        y = 740
        for line in lines:
            pdf.drawString(72, y, line)
            y -= 24
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def image_only_pdf_bytes():
    """Build a scanned-style fictitious resume: all visible text is raster pixels."""
    image = Image.new("RGB", (1200, 1600), "white")
    draw = ImageDraw.Draw(image)
    draw.text((90, 100), "Example Student", fill="black")
    draw.text((90, 190), "Education", fill="black")
    draw.text((90, 250), "Bachelor of Engineering in Artificial Intelligence", fill="black")
    draw.text((90, 350), "Technical Skills", fill="black")
    draw.text((90, 410), "Python, SQL, Machine Learning", fill="black")

    image_stream = BytesIO()
    image.save(image_stream, format="PNG")
    image_stream.seek(0)

    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    pdf.drawImage(ImageReader(image_stream), 0, 0, width=letter[0], height=letter[1])
    pdf.showPage()
    pdf.save()
    return output.getvalue()


def mixed_pdf_bytes():
    """Build a text page followed by an image-only page."""
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    pdf.drawString(72, 740, "Selectable text page")
    pdf.showPage()
    image_stream = BytesIO()
    Image.new("RGB", (300, 400), "white").save(image_stream, format="PNG")
    image_stream.seek(0)
    pdf.drawImage(ImageReader(image_stream), 0, 0, width=letter[0], height=letter[1])
    pdf.showPage()
    pdf.save()
    return output.getvalue()


@pytest.fixture
def single_pdf():
    return pdf_bytes(["Example Student", "Technical Skills", "Python, SQL"])


@pytest.fixture
def multi_pdf():
    return pdf_bytes(["Page One First", "Education"], ["Page Two Second", "Projects"])


@pytest.fixture
def docx_resume():
    doc = Document()
    doc.add_paragraph("Example Student")
    doc.add_paragraph("Education")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Degree"
    table.cell(0, 1).text = "Bachelor of Engineering"
    doc.add_paragraph("Technical Skills")
    doc.add_paragraph("Python, SQL, Machine Learning")
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


@pytest.fixture
def empty_docx():
    out = BytesIO()
    Document().save(out)
    return out.getvalue()


def test_valid_pdf_extraction(single_pdf):
    text = extract_pdf_text(single_pdf)
    assert "Example Student" in text and "Python, SQL" in text


def test_multi_page_pdf_and_page_order(multi_pdf):
    text = extract_pdf_text(multi_pdf)
    assert "Page One First" in text and "Page Two Second" in text
    assert text.index("Page One First") < text.index("Page Two Second")


def test_valid_docx_and_paragraphs(docx_resume):
    text = extract_docx_text(docx_resume)
    assert "Example Student" in text and "Python, SQL, Machine Learning" in text


def test_docx_table_extraction(docx_resume):
    assert "Bachelor of Engineering" in extract_docx_text(docx_resume)


def test_docx_paragraph_table_order(docx_resume):
    text = extract_docx_text(docx_resume)
    assert text.index("Education") < text.index("Degree") < text.index("Technical Skills")


def test_uppercase_extensions(single_pdf, docx_resume):
    assert "Example Student" in extract_resume(single_pdf, "resume.PDF")
    assert "Example Student" in extract_resume(docx_resume, "resume.DOCX")


def test_unsupported_extension(single_pdf):
    with pytest.raises(UnsupportedFileTypeError):
        extract_resume(single_pdf, "resume.doc")


def test_empty_bytes():
    with pytest.raises(EmptyResumeError):
        extract_resume(b"", "resume.pdf")


def test_corrupted_pdf():
    with pytest.raises(InvalidResumeError):
        extract_pdf_text(b"not a PDF")


def test_corrupted_docx():
    with pytest.raises(InvalidResumeError):
        extract_docx_text(b"not a DOCX")


def test_empty_docx(empty_docx):
    with pytest.raises(EmptyResumeError):
        extract_docx_text(empty_docx)


def test_image_only_pdf():
    image_pdf = image_only_pdf_bytes()
    with pdfplumber.open(BytesIO(image_pdf)) as pdf:
        assert len(pdf.pages[0].images) == 1
        assert not (pdf.pages[0].extract_text() or "").strip()
    with pytest.raises(NoExtractableTextError, match="OCR"):
        extract_resume(image_pdf, "synthetic-scan.pdf")


def test_blank_pdf():
    blank_pdf = pdf_bytes([])
    with pytest.raises(NoExtractableTextError, match="OCR"):
        extract_pdf_text(blank_pdf)


def test_mixed_text_and_image_pdf_preserves_available_text():
    text = extract_pdf_text(mixed_pdf_bytes())
    assert text == "Selectable text page"


def test_password_protected_pdf(single_pdf):
    writer = PdfWriter()
    reader = PdfReader(BytesIO(single_pdf))
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("synthetic-test-password")
    protected = BytesIO()
    writer.write(protected)
    with pytest.raises(InvalidResumeError, match="password protected"):
        extract_pdf_text(protected.getvalue())


def test_common_dispatch(single_pdf, docx_resume):
    assert extract_resume(single_pdf, "sample.pdf") == extract_pdf_text(single_pdf)
    assert extract_resume(docx_resume, "sample.docx") == extract_docx_text(docx_resume)


def test_pipeline_preprocesses_pdf_whitespace():
    data = pdf_bytes(["Example   Student", "Skills:   C++"])
    text = extract_resume(data, "resume.pdf")
    assert "Example Student" in text
    assert "Skills: C++" in text


def test_pipeline_preprocesses_docx_and_preserves_table():
    doc = Document()
    doc.add_heading("Education", level=1)
    doc.add_paragraph("Bachelor   of Engineering")
    table = doc.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "CGPA 8.75/10"
    data = BytesIO()
    doc.save(data)
    text = extract_resume(data.getvalue(), "resume.docx")
    assert "Education" in text
    assert "Bachelor of Engineering" in text
    assert "CGPA 8.75/10" in text


def test_invalid_pdf_rejected_before_parser(monkeypatch):
    from app.resume import extractor
    def fail_if_called(_):
        raise AssertionError("PDF parser must not run for an invalid signature")
    monkeypatch.setattr(extractor, "extract_pdf_text", fail_if_called)
    with pytest.raises(InvalidResumeError):
        extractor.extract_resume(b"not a pdf", "resume.pdf")


def test_oversized_pdf_rejected_before_parser(monkeypatch):
    from app.resume import extractor, validator
    monkeypatch.setattr(validator, "MAX_RESUME_SIZE_BYTES", 4)
    monkeypatch.setattr(extractor, "extract_pdf_text", lambda _: pytest.fail("parser called"))
    from app.resume.validator import ResumeTooLargeError
    with pytest.raises(ResumeTooLargeError):
        extractor.extract_resume(b"%PDF-oversized", "resume.pdf")


def test_public_extraction_imports_remain_available():
    from app.resume.extractor import extract_docx_text as public_docx
    from app.resume.extractor import extract_pdf_text as public_pdf
    from app.resume.extractor import extract_resume as public_resume
    assert callable(public_docx) and callable(public_pdf) and callable(public_resume)

import unicodedata

import pytest

from app.resume.extractor import EmptyResumeError, InvalidResumeError
from app.resume.preprocessor import preprocess_resume_text


@pytest.mark.parametrize("source", [
    "Name\nEducation\nB.E. in AIML",
    "A   B\tC",
    "A\n\n\n\nB",
    "A\r\nB\rC",
    "A\u00a0B",
    "A\x00B\x01C",
    "Cafe\u0301",
    "\u674e\u96f7\n\u0939\u093f\u0928\u094d\u0926\u0940\n\u0c95\u0ca8\u0ccd\u0ca8\u0ca1",
    "C++ C# .NET Node.js React.js CI/CD HTML5 Python 3.11",
    "CGPA 8.75/10, years 2024\u20132028",
    "https://example.test a@example.test",
    "\u2022 Project\n- Work experience",
])
def test_conservative_resume_text_preservation(source):
    result = preprocess_resume_text(source)
    assert result
    assert preprocess_resume_text(result) == result


@pytest.mark.parametrize("value", [
    "C++", "C#", ".NET", "Node.js", "React.js", "CI/CD", "HTML5",
    "Python 3.11", "8.75/10", "B.E. in AIML", "2024\u20132028",
    "https://example.com/project", "student@example.com",
])
def test_exact_resume_tokens_are_preserved(value):
    assert preprocess_resume_text(value) == value


@pytest.mark.parametrize(("source", "expected"), [
    ("Jose\u0301", "Jos\u00e9"),
    ("\ufeffName\x00\n\u2022 Project", "Name\n\u2022 Project"),
    ("2024\u20132028", "2024\u20132028"),
    ("\u0915\u094d\u200d\u0937", "\u0915\u094d\u200d\u0937"),
    ("\u0915\u094d\u200c\u0937", "\u0915\u094d\u200c\u0937"),
])
def test_unicode_expected_values(source, expected):
    result = preprocess_resume_text(source)
    assert result == expected
    assert result == unicodedata.normalize("NFC", expected)


def test_repeated_lines_and_long_text_are_not_removed_or_truncated():
    text = "Evidence\n" * 20000
    result = preprocess_resume_text(text)
    assert result.count("Evidence") == 20000


@pytest.mark.parametrize("value", ["", " \t\r\n ", "\x00\x01"])
def test_empty_or_control_only_text_raises(value):
    with pytest.raises(EmptyResumeError):
        preprocess_resume_text(value)


def test_invalid_input_type_raises():
    with pytest.raises(InvalidResumeError):
        preprocess_resume_text(None)


def test_section_heading_and_repeated_meaningful_lines_are_preserved():
    assert preprocess_resume_text("Skills:\nSkills:") == "Skills:\nSkills:"

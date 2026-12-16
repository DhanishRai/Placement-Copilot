"""Resume text preprocessing that preserves technical evidence."""

import re
import unicodedata

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

_COMMON_HEADINGS = frozenset(
    {
        "summary",
        "objective",
        "education",
        "academic background",
        "skills",
        "technical skills",
        "soft skills",
        "experience",
        "work experience",
        "professional experience",
        "internships",
        "projects",
        "personal projects",
        "academic projects",
        "certifications",
        "certificates",
        "achievements",
        "publications",
    }
)


def _is_section_heading(line: str) -> bool:
    normalized = line.strip().rstrip(":").lower()
    return normalized in _COMMON_HEADINGS


def preprocess_resume_text(raw_text: str) -> str:
    """Clean extracted resume text while preserving skills, numbers, and evidence."""
    if not raw_text:
        return ""

    text = unicodedata.normalize("NFKC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS_RE.sub("", text)

    cleaned_lines: list[str] = []
    previous_line: str | None = None

    for raw_line in text.split("\n"):
        line = _MULTI_SPACE_RE.sub(" ", raw_line).strip()
        if not line:
            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            previous_line = None
            continue

        # Collapse consecutive identical lines (e.g., repeated page headers/footers)
        if line == previous_line:
            continue

        if _is_section_heading(line) and cleaned_lines and cleaned_lines[-1] != "":
            cleaned_lines.append("")

        cleaned_lines.append(line)
        previous_line = line

    joined = "\n".join(cleaned_lines).strip()
    return _MULTI_NEWLINE_RE.sub("\n\n", joined)


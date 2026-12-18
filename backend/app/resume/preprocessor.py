"""Conservative deterministic cleanup of extracted resume text."""

from __future__ import annotations

import unicodedata

from .extractor import EmptyResumeError, InvalidResumeError


def preprocess_resume_text(text: str) -> str:
    """Normalize Unicode and whitespace without rewriting resume content."""
    if not isinstance(text, str):
        raise InvalidResumeError("Resume text must be provided as a string.")

    text = unicodedata.normalize("NFC", text).replace("\ufeff", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        line = "".join(
            " " if char in ("\t", "\u00a0") else char
            for char in line
            if char in "\t\u00a0" or char in ("\u200c", "\u200d")
            or unicodedata.category(char) not in ("Cc", "Cf")
        )
        line = " ".join(line.split())
        cleaned_lines.append(line)

    # Keep one blank line at most between content lines, preserving section breaks.
    output: list[str] = []
    blank_pending = False
    for line in cleaned_lines:
        if line:
            if blank_pending and output:
                output.append("")
            output.append(line)
            blank_pending = False
        elif output:
            blank_pending = True

    result = "\n".join(output).strip()
    if not result:
        raise EmptyResumeError("No meaningful text was found in the resume.")
    return result

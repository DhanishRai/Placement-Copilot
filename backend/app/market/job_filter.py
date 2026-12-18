"""Deterministic, intentionally conservative relevance and duplicate heuristics."""

from __future__ import annotations
import hashlib
import re
import unicodedata

from app.schemas.job_posting import JobPosting
from .country_normalization import canonical_country_name, location_country_components

JUNIOR = re.compile(r"\b(fresher|fresh graduate|entry[- ]level|junior|trainee|graduate engineer|intern(ship)?)\b", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?|lead|principal|director|head of|manager|staff)\b", re.I)
YEARS_EXPERIENCE = re.compile(r"\b(?:[3-9]|\d{2,})\+?\s+years?\b.{0,35}\bexperience\b|\bexperience\b.{0,35}\b(?:[3-9]|\d{2,})\+?\s+years?\b", re.I)
REQUIRED = re.compile(r"\b(requires?|minimum|at least|must have|mandatory|required)\b", re.I)
PREFERRED = re.compile(r"\b(preferred|desirable|nice to have|bonus)\b", re.I)


def _norm(value: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", value or "").casefold().split())


def _mandatory_substantial_experience(description: str) -> bool:
    # Keep requirement and experience evidence in the same sentence/clause so unrelated
    # project/company durations and preferred qualifications are not treated as mandatory.
    for clause in re.split(r"[.!?;\n]+", description):
        if YEARS_EXPERIENCE.search(clause) and REQUIRED.search(clause) and not PREFERRED.search(clause):
            return True
    return False


def filter_postings(postings: list[JobPosting], target_role: str,
                    location: str | None = None) -> tuple[list[JobPosting], int]:
    role_words = [w for w in re.findall(r"[\w+#.]+", _norm(target_role)) if len(w) > 1]
    kept = []
    rejected = 0
    for job in postings:
        title = _norm(job.title)
        if role_words and not all(word in title for word in role_words):
            rejected += 1; continue
        if SENIOR.search(job.title) or _mandatory_substantial_experience(job.description):
            rejected += 1; continue
        if location:
            loc = _norm(job.location)
            expected_country = canonical_country_name(location)
            observed_countries = location_country_components(job.location)
            if expected_country and any(country != expected_country for country in observed_countries):
                rejected += 1; continue
            if re.search(r"\b(remote|work from anywhere)\b", loc):
                if not re.search(rf"\b{re.escape(_norm(location))}\b", job.description, re.I):
                    rejected += 1; continue
            elif loc and expected_country:
                components = [part.strip() for part in loc.split(",")]
                terminal_country = canonical_country_name(components[-1]) if components else None
                if terminal_country != expected_country:
                    rejected += 1; continue
            elif loc and _norm(location) not in loc:
                rejected += 1; continue
        kept.append(job)
    return kept, rejected


def deduplicate_postings(postings: list[JobPosting]) -> tuple[list[JobPosting], int]:
    result: list[JobPosting] = []
    source_keys: set[tuple[str, str]] = set()
    fingerprints: set[str] = set()
    duplicates = 0
    for job in postings:
        source_key = (_norm(job.source), _norm(job.source_id))
        fingerprint_text = "|".join((_norm(job.title), _norm(job.company), _norm(job.location), _norm(job.description)))
        fingerprint = hashlib.sha256(fingerprint_text.encode("utf-8")).hexdigest()
        if source_key in source_keys or fingerprint in fingerprints:
            duplicates += 1; continue
        source_keys.add(source_key); fingerprints.add(fingerprint); result.append(job)
    return result, duplicates

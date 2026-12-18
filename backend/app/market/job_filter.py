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

# Explicit equivalences only; unrelated engineering titles remain ineligible.
AI_ENGINEER_TITLES = re.compile(
    r"\b(?:aiml|ai[/ -]?ml|ai|ml|machine learning|artificial intelligence) engineer\b", re.I
)
AI_ENGINEER_REQUESTS = {
    "aiml engineer", "ai/ml engineer", "ai engineer", "ml engineer",
    "machine learning engineer", "artificial intelligence engineer",
}
BENGALURU_ALIASES = {"banglore", "bangalore", "bengaluru"}


def search_role(role: str) -> str:
    return "Machine Learning Engineer" if _norm(role) in AI_ENGINEER_REQUESTS else role


def search_location(location: str) -> str:
    return "Bengaluru" if _norm(location) in BENGALURU_ALIASES else location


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
    ai_engineer_request = _norm(target_role) in AI_ENGINEER_REQUESTS
    kept = []
    rejected = 0
    for job in postings:
        title = _norm(job.title)
        role_matches = bool(AI_ENGINEER_TITLES.search(title)) if ai_engineer_request else (
            not role_words or all(word in title for word in role_words)
        )
        if not role_matches:
            rejected += 1; continue
        if SENIOR.search(job.title) or _mandatory_substantial_experience(job.description):
            rejected += 1; continue
        if location:
            loc = _norm(job.location)
            city_request = _norm(location) in BENGALURU_ALIASES
            expected_country = canonical_country_name(location)
            observed_countries = location_country_components(job.location)
            if city_request and any(country != "India" for country in observed_countries):
                rejected += 1; continue
            if expected_country and any(country != expected_country for country in observed_countries):
                rejected += 1; continue
            if re.search(r"\b(remote|work from anywhere)\b", loc):
                expected_location = search_location(location)
                if not any(re.search(rf"\b{re.escape(alias)}\b", _norm(job.description)) for alias in
                           (BENGALURU_ALIASES if city_request else {_norm(expected_location)})):
                    rejected += 1; continue
            elif city_request and not any(re.search(rf"\b{re.escape(alias)}\b", loc) for alias in BENGALURU_ALIASES):
                rejected += 1; continue
            elif loc and expected_country:
                components = [part.strip() for part in loc.split(",")]
                terminal_country = canonical_country_name(components[-1]) if components else None
                if terminal_country != expected_country:
                    rejected += 1; continue
            elif loc and not city_request and _norm(location) not in loc:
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

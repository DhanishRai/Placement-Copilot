"""Deterministic skill normalization and exact canonical matching (Member 3).

Provides:
- Whitespace and capitalization normalization while preserving meaningful
  punctuation (e.g. ``C++``, ``C#``, ``.NET``).
- Documented alias mapping (``JS`` -> ``JavaScript``, ``Py`` -> ``Python``, etc.)
  while keeping distinct technologies separate (``Java`` != ``JavaScript``,
  ``C`` != ``C++`` != ``C#``, ``SQL`` != ``MySQL``, ``React`` != ``React Native``).
- Deduplication of equivalent skills without losing original names or evidence.
- Canonical exact matching between student skills and market skills.

NOTE: Shared Pydantic schemas in ``backend/app/schemas/`` and ``DATA_CONTRACTS.md``
are not yet approved/present, so this module uses lightweight dataclasses and
accepts plain dictionaries or objects with matching attributes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Sequence

_WHITESPACE_RE = re.compile(r"\s+")

# Documented skill alias mapping.
# Keys MUST be lowercased, single-space-separated strings.
# Distinct technologies (Java vs JavaScript, C vs C++ vs C#, SQL vs MySQL,
# React vs React Native) map to distinct canonical names.
SKILL_ALIASES: dict[str, str] = {
    # Programming languages
    "py": "Python",
    "python": "Python",
    "python3": "Python",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ecmascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "java": "Java",
    "c": "C",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "c sharp": "C#",
    ".net": ".NET",
    "dotnet": ".NET",
    "asp.net": "ASP.NET",
    "golang": "Go",
    "go": "Go",
    "r": "R",
    # Web & frameworks
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "react native": "React Native",
    "react-native": "React Native",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "node js": "Node.js",
    "express": "Express.js",
    "expressjs": "Express.js",
    "express.js": "Express.js",
    "next": "Next.js",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    # Databases & query languages
    "sql": "SQL",
    "mysql": "MySQL",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "psql": "PostgreSQL",
    "sqlite": "SQLite",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "redis": "Redis",
    # Data science, BI & ML
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scikit learn": "scikit-learn",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "excel": "Excel",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "power bi": "Power BI",
    "powerbi": "Power BI",
    "tableau": "Tableau",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "dl": "Deep Learning",
    "deep learning": "Deep Learning",
    "nlp": "Natural Language Processing",
    # DevOps & cloud
    "git": "Git",
    "github": "GitHub",
    "docker": "Docker",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "rest api": "REST API",
    "restful api": "REST API",
}


@dataclass(frozen=True)
class NormalizedSkill:
    """A deduplicated canonical skill with preserved original names and evidence."""

    canonical_name: str
    canonical_key: str
    original_names: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class SkillMatchResult:
    """Canonical exact match outcome for a single market skill."""

    canonical_name: str
    canonical_key: str
    matched: bool
    match_type: str  # "exact" | "missing"
    student_original_names: list[str] = field(default_factory=list)
    market_original_names: list[str] = field(default_factory=list)
    student_evidence: list[dict[str, Any]] = field(default_factory=list)
    demand_frequency: float = 0.0
    posting_count: int = 0
    evidence_posting_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SkillMatchSummary:
    """Aggregated exact matching result between student skills and market demand."""

    matched_skills: list[SkillMatchResult] = field(default_factory=list)
    missing_skills: list[SkillMatchResult] = field(default_factory=list)
    unmatched_student_skills: list[NormalizedSkill] = field(default_factory=list)
    total_market_skills: int = 0
    matched_count: int = 0
    missing_count: int = 0


def _collapse_whitespace(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_skill(raw_skill: str) -> str:
    """Normalize a raw skill string into its canonical display name.

    - Collapses redundant whitespace and trims leading/trailing spaces.
    - Preserves meaningful punctuation such as ``+``, ``#``, and ``.``.
    - Resolves documented aliases (e.g. ``JS`` -> ``JavaScript``).
    - Returns ``""`` for empty or whitespace-only strings.
    - Raises ``TypeError`` if ``raw_skill`` is not a ``str``.
    """
    if not isinstance(raw_skill, str):
        raise TypeError(f"Expected str for raw_skill, got {type(raw_skill).__name__}")

    cleaned = _collapse_whitespace(raw_skill)
    if not cleaned:
        return ""

    lookup = cleaned.casefold()
    if lookup in SKILL_ALIASES:
        return SKILL_ALIASES[lookup]

    return cleaned


def canonical_skill_key(raw_skill: str) -> str:
    """Return a deterministic case-folded key for canonical exact matching."""
    normalized = normalize_skill(raw_skill)
    return normalized.casefold()


def _to_dict(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if hasattr(item, "__dict__"):
        return dict(item.__dict__)
    raise TypeError(f"Unsupported object type: {type(item).__name__}")


def deduplicate_skills(
    skills: Sequence[str],
    evidence: Sequence[dict[str, Any]] | None = None,
) -> list[NormalizedSkill]:
    """Deduplicate equivalent skills while preserving original names and evidence.

    Empty or whitespace-only skill strings are ignored.
    Evidence items whose ``skill_name`` normalizes to the same canonical key
    are attached to that canonical skill without dropping any records.
    """
    if skills is None:
        return []
    if isinstance(skills, (str, bytes)) or not isinstance(skills, Sequence):
        raise TypeError("skills must be a sequence of strings")

    evidence_by_key: dict[str, list[dict[str, Any]]] = {}
    if evidence is not None:
        if isinstance(evidence, (str, bytes)) or not isinstance(evidence, Sequence):
            raise TypeError("evidence must be a sequence of mappings")
        for ev in evidence:
            ev_dict = _to_dict(ev)
            ev_skill = ev_dict.get("skill_name")
            if isinstance(ev_skill, str):
                ev_key = canonical_skill_key(ev_skill)
                if ev_key:
                    evidence_by_key.setdefault(ev_key, []).append(ev_dict)

    grouped: dict[str, dict[str, Any]] = {}
    for raw in skills:
        canonical_name = normalize_skill(raw)
        if not canonical_name:
            continue
        key = canonical_name.casefold()
        entry = grouped.get(key)
        if entry is None:
            grouped[key] = {
                "canonical_name": canonical_name,
                "canonical_key": key,
                "original_names": [raw],
            }
        elif raw not in entry["original_names"]:
            entry["original_names"].append(raw)

    # Also include skills that only appeared in evidence if not in skills list
    for ev_key, ev_list in evidence_by_key.items():
        if ev_key not in grouped and ev_list:
            first_raw = ev_list[0]["skill_name"]
            grouped[ev_key] = {
                "canonical_name": normalize_skill(first_raw),
                "canonical_key": ev_key,
                "original_names": [],
            }

    return [
        NormalizedSkill(
            canonical_name=entry["canonical_name"],
            canonical_key=entry["canonical_key"],
            original_names=entry["original_names"],
            evidence=list(evidence_by_key.get(key, [])),
        )
        for key, entry in grouped.items()
    ]


def match_skills(
    student_skills: Sequence[str],
    market_skills: Sequence[dict[str, Any] | str],
    student_evidence: Sequence[dict[str, Any]] | None = None,
) -> SkillMatchSummary:
    """Perform deterministic canonical exact matching between student and market skills.

    - Deduplicates equivalent student skills and market skills without losing evidence.
    - Preserves original skill names from both student and market inputs.
    - Aggregates ``evidence_posting_ids`` and ``posting_count`` when equivalent
      market skills (e.g. ``React`` and ``React.js``) appear in ``market_skills``.
    """
    normalized_student = deduplicate_skills(student_skills, student_evidence)
    student_by_key = {item.canonical_key: item for item in normalized_student}

    if market_skills is None:
        market_skills = []
    if isinstance(market_skills, (str, bytes)) or not isinstance(market_skills, Sequence):
        raise TypeError("market_skills must be a sequence")

    market_grouped: dict[str, dict[str, Any]] = {}
    for item in market_skills:
        if isinstance(item, str):
            raw_name = item
            posting_count = 0
            demand_frequency = 0.0
            ev_ids: list[str] = []
        else:
            item_dict = _to_dict(item)
            raw_name = item_dict.get("skill_name", "")
            posting_count = int(item_dict.get("posting_count", 0) or 0)
            demand_frequency = float(item_dict.get("demand_frequency", 0.0) or 0.0)
            ev_ids = list(item_dict.get("evidence_posting_ids", []) or [])

        canonical_name = normalize_skill(raw_name)
        if not canonical_name:
            continue
        key = canonical_name.casefold()

        existing = market_grouped.get(key)
        if existing is None:
            market_grouped[key] = {
                "canonical_name": canonical_name,
                "canonical_key": key,
                "original_names": [raw_name],
                "posting_count": posting_count,
                "demand_frequency": demand_frequency,
                "evidence_posting_ids": list(dict.fromkeys(ev_ids)),
            }
        else:
            if raw_name not in existing["original_names"]:
                existing["original_names"].append(raw_name)
            for pid in ev_ids:
                if pid not in existing["evidence_posting_ids"]:
                    existing["evidence_posting_ids"].append(pid)
            existing["posting_count"] = max(
                existing["posting_count"],
                len(existing["evidence_posting_ids"]),
                posting_count,
            )
            existing["demand_frequency"] = max(existing["demand_frequency"], demand_frequency)

    matched: list[SkillMatchResult] = []
    missing: list[SkillMatchResult] = []
    matched_student_keys: set[str] = set()

    for key, mkt in market_grouped.items():
        stu = student_by_key.get(key)
        if stu is not None:
            matched_student_keys.add(key)
            matched.append(
                SkillMatchResult(
                    canonical_name=mkt["canonical_name"],
                    canonical_key=key,
                    matched=True,
                    match_type="exact",
                    student_original_names=list(stu.original_names),
                    market_original_names=list(mkt["original_names"]),
                    student_evidence=list(stu.evidence),
                    demand_frequency=mkt["demand_frequency"],
                    posting_count=mkt["posting_count"],
                    evidence_posting_ids=list(mkt["evidence_posting_ids"]),
                )
            )
        else:
            missing.append(
                SkillMatchResult(
                    canonical_name=mkt["canonical_name"],
                    canonical_key=key,
                    matched=False,
                    match_type="missing",
                    student_original_names=[],
                    market_original_names=list(mkt["original_names"]),
                    student_evidence=[],
                    demand_frequency=mkt["demand_frequency"],
                    posting_count=mkt["posting_count"],
                    evidence_posting_ids=list(mkt["evidence_posting_ids"]),
                )
            )

    unmatched_student = [
        item for key, item in student_by_key.items() if key not in matched_student_keys
    ]

    return SkillMatchSummary(
        matched_skills=matched,
        missing_skills=missing,
        unmatched_student_skills=unmatched_student,
        total_market_skills=len(market_grouped),
        matched_count=len(matched),
        missing_count=len(missing),
    )


def match_profile_to_market(profile: Any, market: Any) -> SkillMatchSummary:
    """Convenience wrapper accepting StudentProfile and MarketResearchResult dicts/models."""
    profile_dict = _to_dict(profile)
    market_dict = _to_dict(market)
    return match_skills(
        student_skills=profile_dict.get("skills", []),
        market_skills=market_dict.get("market_skills", []),
        student_evidence=profile_dict.get("skill_evidence", []),
    )


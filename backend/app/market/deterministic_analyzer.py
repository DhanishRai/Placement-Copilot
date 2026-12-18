"""Conservative, explicit technical vocabulary extraction from real posting text.

This mode recognizes only named technologies in the description. It cannot infer
requirements or discover skills outside the vocabulary. It never uses job titles
as skill evidence, and the normal strict evidence validator remains authoritative.
"""

from __future__ import annotations

import re

from app.intelligence.skill_matcher import canonical_skill_key
from app.market.market_analyzer import aggregate_market_research, validate_analysis_batch
from app.schemas.job_posting import JobCollectionResult
from app.schemas.market_research import JobSkillEvidence, PostingAnalysis, PostingAnalysisBatch, MarketResearchResult

# Deliberately omit short/ambiguous aliases such as C, R, Go, ML, JS, Node,
# Express and Next. Every entry maps through the established matching taxonomy.
VERIFIED_LABELS = (
    "Python", "Python3", "JavaScript", "TypeScript", "Java", "C++", "C#",
    "React Native", "React.js", "Node.js", "Next.js", "HTML", "CSS", "FastAPI",
    "Django", "Flask", "SQL", "MySQL", "PostgreSQL", "SQLite", "MongoDB",
    "Redis", "Pandas", "NumPy", "scikit-learn", "sklearn", "Excel", "Power BI",
    "Tableau", "Machine Learning", "Deep Learning", "Docker", "Kubernetes",
    "AWS", "GCP", "Azure", "REST API", "GitHub", "TensorFlow", "PyTorch",
)

_PATTERNS = tuple(
    (label, re.compile(r"(?<![\w+#])" + re.escape(label) + r"(?![\w+#])", re.I))
    for label in VERIFIED_LABELS
)
_SENTENCES = re.compile(r"[^\n.!?]+(?:[.!?](?!\w))?", re.M)
_NEGATED = re.compile(r"\b(?:not required|no experience with|no need for|without)\b", re.I)
_REQUIRED = re.compile(r"\b(?:required|requires?|mandatory|must have)\b", re.I)
_PREFERRED = re.compile(r"\b(?:preferred|nice to have|bonus|desirable)\b", re.I)


def _analysis_for_posting(posting) -> PostingAnalysis:
    selected: dict[str, JobSkillEvidence] = {}
    for match in _SENTENCES.finditer(posting.description):
        evidence = match.group(0).strip()
        if not evidence or _NEGATED.search(evidence):
            continue
        required, preferred = bool(_REQUIRED.search(evidence)), bool(_PREFERRED.search(evidence))
        # Ambiguous clauses are omitted rather than given an unsupported status.
        if required and preferred:
            continue
        status = "required" if required else "preferred" if preferred else "unspecified"
        for label, pattern in _PATTERNS:
            found = pattern.search(evidence)
            if not found:
                continue
            raw_name = found.group(0)
            key = canonical_skill_key(raw_name)
            if key not in selected:
                selected[key] = JobSkillEvidence(
                    posting_id=posting.source_id, name=raw_name,
                    evidence=evidence, requirement=status,
                )
    return PostingAnalysis(
        posting_id=posting.source_id, technical_skills=list(selected.values()),
        soft_skills=[], qualifications=[], experience_requirements=[],
    )


def analyze_deterministically(collection: JobCollectionResult, *, max_postings: int = 30,
                              min_sample_size: int = 10) -> MarketResearchResult:
    """Analyze a bounded real collection without Gemini or synthetic fallback."""
    selected = collection.postings[:max_postings]
    warnings = list(collection.warnings)
    if len(collection.postings) > len(selected):
        warnings.append(f"Analysis cap excluded {len(collection.postings) - len(selected)} posting(s).")
    warnings.append(
        "Deterministic technical vocabulary analysis: only explicitly named, recognized skills "
        "are counted; requirements outside this vocabulary may be missed."
    )
    effective = collection.model_copy(update={"postings": selected, "warnings": warnings})
    batch = PostingAnalysisBatch(analyses=[_analysis_for_posting(post) for post in selected])
    validate_analysis_batch(effective, batch)
    return aggregate_market_research(
        effective, batch, min_sample_size=min_sample_size, canonicalize_aliases=True,
    )

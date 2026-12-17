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

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, Sequence

import numpy as np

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


# ---------------------------------------------------------------------------
# Semantic Similarity Extension (Optional Pretrained Sentence Transformer)
# ---------------------------------------------------------------------------

DEFAULT_SEMANTIC_MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_CONFIRMED_THRESHOLD = 0.85
DEFAULT_RELATED_THRESHOLD = 0.60

# Distinct technology pairs that must NEVER be treated as equivalent even if an
# embedding model assigns them a high cosine similarity score.
DISTINCT_TECHNOLOGY_PAIRS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"python", "java"}),
        frozenset({"javascript", "java"}),
        frozenset({"c", "c++"}),
        frozenset({"c++", "c#"}),
        frozenset({"c", "c#"}),
        frozenset({"sql", "mysql"}),
        frozenset({"sql", "postgresql"}),
        frozenset({"mysql", "postgresql"}),
        frozenset({"react", "react native"}),
        frozenset({"react", "angular"}),
        frozenset({"react", "vue"}),
        frozenset({"angular", "vue"}),
        frozenset({"pytorch", "tensorflow"}),
        frozenset({"aws", "gcp"}),
        frozenset({"aws", "azure"}),
        frozenset({"gcp", "azure"}),
        frozenset({"docker", "kubernetes"}),
    }
)


class SemanticModelUnavailableError(RuntimeError):
    """Raised when the Sentence Transformer model cannot be imported or loaded."""


class EmbeddingModelProtocol(Protocol):
    """Minimal protocol satisfied by SentenceTransformer or test doubles."""

    def encode(
        self,
        sentences: list[str],
        *,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> Any:
        ...


@dataclass(frozen=True)
class SemanticSkillMatchResult:
    """Match outcome for a market skill after exact + optional semantic matching."""

    canonical_name: str
    canonical_key: str
    status: str  # "confirmed" | "related" | "missing"
    match_type: str  # "exact" | "semantic_confirmed" | "related" | "missing"
    matched: bool
    similarity_score: float
    matched_student_skill: str | None = None
    student_original_names: list[str] = field(default_factory=list)
    market_original_names: list[str] = field(default_factory=list)
    student_evidence: list[dict[str, Any]] = field(default_factory=list)
    demand_frequency: float = 0.0
    posting_count: int = 0
    evidence_posting_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SemanticSkillMatchSummary:
    """Aggregated result distinguishing confirmed, related, and missing skills."""

    confirmed_skills: list[SemanticSkillMatchResult] = field(default_factory=list)
    related_skills: list[SemanticSkillMatchResult] = field(default_factory=list)
    missing_skills: list[SemanticSkillMatchResult] = field(default_factory=list)
    unmatched_student_skills: list[NormalizedSkill] = field(default_factory=list)
    total_market_skills: int = 0
    confirmed_count: int = 0
    related_count: int = 0
    missing_count: int = 0
    semantic_available: bool = True
    semantic_unavailable_reason: str | None = None


@dataclass(frozen=True)
class EvaluationMetrics:
    """Precision, recall, F1, and error examples for skill pair matching."""

    precision: float
    recall: float
    f1_score: float
    true_positives: int
    false_positives: list[tuple[str, str, float]] = field(default_factory=list)
    false_negatives: list[tuple[str, str, float]] = field(default_factory=list)


def cosine_similarity(vec_a: Sequence[float] | np.ndarray, vec_b: Sequence[float] | np.ndarray) -> float:
    """Compute cosine similarity in [-1.0, 1.0] between two numeric vectors."""
    arr_a = np.asarray(vec_a, dtype=np.float64)
    arr_b = np.asarray(vec_b, dtype=np.float64)
    if arr_a.ndim != 1 or arr_b.ndim != 1 or arr_a.shape[0] != arr_b.shape[0]:
        raise ValueError("Vectors must be 1D with equal length")
    norm_a = float(np.linalg.norm(arr_a))
    norm_b = float(np.linalg.norm(arr_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    score = float(np.dot(arr_a, arr_b) / (norm_a * norm_b))
    return max(-1.0, min(1.0, score))


def are_distinct_technologies(skill_a: str, skill_b: str) -> bool:
    """Return True if two skills belong to a known distinct-technology pair."""
    key_a = canonical_skill_key(skill_a)
    key_b = canonical_skill_key(skill_b)
    if not key_a or not key_b or key_a == key_b:
        return False
    return frozenset({key_a, key_b}) in DISTINCT_TECHNOLOGY_PAIRS


def _default_model_loader(model_name: str) -> EmbeddingModelProtocol:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise SemanticModelUnavailableError(
            "sentence-transformers is not installed; falling back to exact matching baseline."
        ) from exc

    try:
        return SentenceTransformer(model_name, device="cpu")
    except Exception as exc:  # pragma: no cover - depends on external runtime/cache
        raise SemanticModelUnavailableError(
            f"Failed to load SentenceTransformer '{model_name}': {exc}"
        ) from exc


class SemanticSkillMatcher:
    """Lazy-loading, cached semantic skill matcher using cosine similarity.

    - Exact matching always runs first.
    - Embedding model is loaded lazily only when needed and reused across calls.
    - Embeddings are generated in batches and cached by canonical skill key.
    - Distinct technologies are blocked from being marked equivalent.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_SEMANTIC_MODEL_NAME,
        *,
        confirmed_threshold: float = DEFAULT_CONFIRMED_THRESHOLD,
        related_threshold: float = DEFAULT_RELATED_THRESHOLD,
        model_loader: Callable[[str], EmbeddingModelProtocol] | None = None,
    ) -> None:
        if not (0.0 <= related_threshold <= confirmed_threshold <= 1.0):
            raise ValueError(
                "Thresholds must satisfy 0.0 <= related_threshold <= confirmed_threshold <= 1.0"
            )
        self.model_name = model_name
        self.confirmed_threshold = confirmed_threshold
        self.related_threshold = related_threshold
        self._model_loader = model_loader or _default_model_loader
        self._model: EmbeddingModelProtocol | None = None
        self._embedding_cache: dict[str, np.ndarray] = {}

    def _get_model(self) -> EmbeddingModelProtocol:
        if self._model is None:
            self._model = self._model_loader(self.model_name)
        return self._model

    def get_embeddings(self, skills: Sequence[str]) -> dict[str, np.ndarray]:
        """Batch-encode uncached normalized skills and return embeddings by canonical key."""
        normalized_items: list[tuple[str, str]] = []
        seen_keys: set[str] = set()
        for raw in skills:
            name = normalize_skill(raw)
            if not name:
                continue
            key = name.casefold()
            if key not in seen_keys:
                seen_keys.add(key)
                normalized_items.append((key, name))

        uncached = [(key, name) for key, name in normalized_items if key not in self._embedding_cache]
        if uncached:
            model = self._get_model()
            texts = [name for _, name in uncached]
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            for (key, _), vec in zip(uncached, vectors):
                self._embedding_cache[key] = np.asarray(vec, dtype=np.float64)

        return {key: self._embedding_cache[key] for key, _ in normalized_items}

    def similarity(self, skill_a: str, skill_b: str) -> float:
        """Return 1.0 for canonical exact matches, otherwise cosine similarity."""
        key_a = canonical_skill_key(skill_a)
        key_b = canonical_skill_key(skill_b)
        if not key_a or not key_b:
            return 0.0
        if key_a == key_b:
            return 1.0
        embeddings = self.get_embeddings([skill_a, skill_b])
        return cosine_similarity(embeddings[key_a], embeddings[key_b])

    def classify_pair(self, student_skill: str, market_skill: str) -> tuple[str, float]:
        """Classify a pair as ('confirmed' | 'related' | 'missing', similarity_score)."""
        key_a = canonical_skill_key(student_skill)
        key_b = canonical_skill_key(market_skill)
        if not key_a or not key_b:
            return "missing", 0.0
        if key_a == key_b:
            return "confirmed", 1.0

        score = self.similarity(student_skill, market_skill)
        if score >= self.confirmed_threshold and not are_distinct_technologies(student_skill, market_skill):
            return "confirmed", score
        if score >= self.related_threshold:
            return "related", score
        return "missing", score


def match_skills_semantic(
    student_skills: Sequence[str],
    market_skills: Sequence[dict[str, Any] | str],
    student_evidence: Sequence[dict[str, Any]] | None = None,
    *,
    matcher: SemanticSkillMatcher | None = None,
    fallback_to_exact: bool = True,
) -> SemanticSkillMatchSummary:
    """Match student and market skills using exact baseline first, then semantic similarity.

    If the semantic model is unavailable and ``fallback_to_exact=True``, retains the
    exact matching baseline and sets ``semantic_available=False`` with the reason.
    """
    exact_summary = match_skills(student_skills, market_skills, student_evidence)

    confirmed: list[SemanticSkillMatchResult] = [
        SemanticSkillMatchResult(
            canonical_name=m.canonical_name,
            canonical_key=m.canonical_key,
            status="confirmed",
            match_type="exact",
            matched=True,
            similarity_score=1.0,
            matched_student_skill=m.canonical_name,
            student_original_names=list(m.student_original_names),
            market_original_names=list(m.market_original_names),
            student_evidence=list(m.student_evidence),
            demand_frequency=m.demand_frequency,
            posting_count=m.posting_count,
            evidence_posting_ids=list(m.evidence_posting_ids),
        )
        for m in exact_summary.matched_skills
    ]

    # Short-circuit without loading the semantic model when everything matched exactly
    # or when there are no missing market skills or no student skills to compare.
    if not exact_summary.missing_skills or not exact_summary.unmatched_student_skills:
        missing_only = [
            SemanticSkillMatchResult(
                canonical_name=m.canonical_name,
                canonical_key=m.canonical_key,
                status="missing",
                match_type="missing",
                matched=False,
                similarity_score=0.0,
                student_original_names=[],
                market_original_names=list(m.market_original_names),
                student_evidence=[],
                demand_frequency=m.demand_frequency,
                posting_count=m.posting_count,
                evidence_posting_ids=list(m.evidence_posting_ids),
            )
            for m in exact_summary.missing_skills
        ]
        return SemanticSkillMatchSummary(
            confirmed_skills=confirmed,
            related_skills=[],
            missing_skills=missing_only,
            unmatched_student_skills=list(exact_summary.unmatched_student_skills),
            total_market_skills=exact_summary.total_market_skills,
            confirmed_count=len(confirmed),
            related_count=0,
            missing_count=len(missing_only),
            semantic_available=True,
        )

    active_matcher = matcher or SemanticSkillMatcher()
    candidate_students = deduplicate_skills(student_skills, student_evidence)
    all_texts = [s.canonical_name for s in candidate_students] + [
        m.canonical_name for m in exact_summary.missing_skills
    ]

    try:
        embeddings = active_matcher.get_embeddings(all_texts)
    except SemanticModelUnavailableError as exc:
        if not fallback_to_exact:
            raise
        missing_only = [
            SemanticSkillMatchResult(
                canonical_name=m.canonical_name,
                canonical_key=m.canonical_key,
                status="missing",
                match_type="missing",
                matched=False,
                similarity_score=0.0,
                student_original_names=[],
                market_original_names=list(m.market_original_names),
                student_evidence=[],
                demand_frequency=m.demand_frequency,
                posting_count=m.posting_count,
                evidence_posting_ids=list(m.evidence_posting_ids),
            )
            for m in exact_summary.missing_skills
        ]
        return SemanticSkillMatchSummary(
            confirmed_skills=confirmed,
            related_skills=[],
            missing_skills=missing_only,
            unmatched_student_skills=list(exact_summary.unmatched_student_skills),
            total_market_skills=exact_summary.total_market_skills,
            confirmed_count=len(confirmed),
            related_count=0,
            missing_count=len(missing_only),
            semantic_available=False,
            semantic_unavailable_reason=str(exc),
        )

    related: list[SemanticSkillMatchResult] = []
    missing: list[SemanticSkillMatchResult] = []
    confirmed_student_keys = {m.canonical_key for m in exact_summary.matched_skills}

    for mkt in exact_summary.missing_skills:
        mkt_vec = embeddings[mkt.canonical_key]
        best_student: NormalizedSkill | None = None
        best_score = -1.0

        for stu in candidate_students:
            score = cosine_similarity(embeddings[stu.canonical_key], mkt_vec)
            if score > best_score:
                best_score = score
                best_student = stu

        best_score = max(0.0, best_score) if best_student is not None else 0.0

        if (
            best_student is not None
            and best_score >= active_matcher.confirmed_threshold
            and not are_distinct_technologies(best_student.canonical_name, mkt.canonical_name)
        ):
            confirmed_student_keys.add(best_student.canonical_key)
            confirmed.append(
                SemanticSkillMatchResult(
                    canonical_name=mkt.canonical_name,
                    canonical_key=mkt.canonical_key,
                    status="confirmed",
                    match_type="semantic_confirmed",
                    matched=True,
                    similarity_score=best_score,
                    matched_student_skill=best_student.canonical_name,
                    student_original_names=list(best_student.original_names),
                    market_original_names=list(mkt.market_original_names),
                    student_evidence=list(best_student.evidence),
                    demand_frequency=mkt.demand_frequency,
                    posting_count=mkt.posting_count,
                    evidence_posting_ids=list(mkt.evidence_posting_ids),
                )
            )
        elif best_student is not None and best_score >= active_matcher.related_threshold:
            related.append(
                SemanticSkillMatchResult(
                    canonical_name=mkt.canonical_name,
                    canonical_key=mkt.canonical_key,
                    status="related",
                    match_type="related",
                    matched=False,
                    similarity_score=best_score,
                    matched_student_skill=best_student.canonical_name,
                    student_original_names=list(best_student.original_names),
                    market_original_names=list(mkt.market_original_names),
                    student_evidence=list(best_student.evidence),
                    demand_frequency=mkt.demand_frequency,
                    posting_count=mkt.posting_count,
                    evidence_posting_ids=list(mkt.evidence_posting_ids),
                )
            )
        else:
            missing.append(
                SemanticSkillMatchResult(
                    canonical_name=mkt.canonical_name,
                    canonical_key=mkt.canonical_key,
                    status="missing",
                    match_type="missing",
                    matched=False,
                    similarity_score=best_score,
                    matched_student_skill=best_student.canonical_name if best_student else None,
                    student_original_names=[],
                    market_original_names=list(mkt.market_original_names),
                    student_evidence=[],
                    demand_frequency=mkt.demand_frequency,
                    posting_count=mkt.posting_count,
                    evidence_posting_ids=list(mkt.evidence_posting_ids),
                )
            )

    unmatched_student = [
        s for s in candidate_students if s.canonical_key not in confirmed_student_keys
    ]

    return SemanticSkillMatchSummary(
        confirmed_skills=confirmed,
        related_skills=related,
        missing_skills=missing,
        unmatched_student_skills=unmatched_student,
        total_market_skills=exact_summary.total_market_skills,
        confirmed_count=len(confirmed),
        related_count=len(related),
        missing_count=len(missing),
        semantic_available=True,
    )


def match_profile_to_market_semantic(
    profile: Any,
    market: Any,
    *,
    matcher: SemanticSkillMatcher | None = None,
    fallback_to_exact: bool = True,
) -> SemanticSkillMatchSummary:
    """Convenience wrapper accepting StudentProfile and MarketResearchResult dicts/models."""
    profile_dict = _to_dict(profile)
    market_dict = _to_dict(market)
    return match_skills_semantic(
        student_skills=profile_dict.get("skills", []),
        market_skills=market_dict.get("market_skills", []),
        student_evidence=profile_dict.get("skill_evidence", []),
        matcher=matcher,
        fallback_to_exact=fallback_to_exact,
    )


def evaluate_skill_pair_matcher(
    labelled_pairs: Sequence[tuple[str, str, bool]],
    *,
    matcher: SemanticSkillMatcher | None = None,
) -> dict[str, EvaluationMetrics]:
    """Evaluate exact vs semantic equivalence matching on manually labelled pairs.

    Each tuple in ``labelled_pairs`` is ``(skill_a, skill_b, is_equivalent)``.
    Returns ``{"exact": EvaluationMetrics, "semantic": EvaluationMetrics}``.
    """
    exact_tp = 0
    exact_fp: list[tuple[str, str, float]] = []
    exact_fn: list[tuple[str, str, float]] = []

    sem_tp = 0
    sem_fp: list[tuple[str, str, float]] = []
    sem_fn: list[tuple[str, str, float]] = []

    for skill_a, skill_b, expected in labelled_pairs:
        exact_pred = canonical_skill_key(skill_a) == canonical_skill_key(skill_b)
        exact_score = 1.0 if exact_pred else 0.0
        if exact_pred and expected:
            exact_tp += 1
        elif exact_pred and not expected:
            exact_fp.append((skill_a, skill_b, exact_score))
        elif not exact_pred and expected:
            exact_fn.append((skill_a, skill_b, exact_score))

        if matcher is not None:
            status, sem_score = matcher.classify_pair(skill_a, skill_b)
            sem_pred = status == "confirmed"
            if sem_pred and expected:
                sem_tp += 1
            elif sem_pred and not expected:
                sem_fp.append((skill_a, skill_b, sem_score))
            elif not sem_pred and expected:
                sem_fn.append((skill_a, skill_b, sem_score))

    def _build_metrics(
        tp: int, fp: list[tuple[str, str, float]], fn: list[tuple[str, str, float]]
    ) -> EvaluationMetrics:
        precision = tp / (tp + len(fp)) if (tp + len(fp)) > 0 else 0.0
        recall = tp / (tp + len(fn)) if (tp + len(fn)) > 0 else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall) > 0
            else 0.0
        )
        return EvaluationMetrics(
            precision=precision,
            recall=recall,
            f1_score=f1,
            true_positives=tp,
            false_positives=fp,
            false_negatives=fn,
        )

    results = {"exact": _build_metrics(exact_tp, exact_fp, exact_fn)}
    if matcher is not None:
        results["semantic"] = _build_metrics(sem_tp, sem_fp, sem_fn)
    return results


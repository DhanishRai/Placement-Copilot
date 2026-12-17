"""Mocked unit tests and optional real-model evaluation for semantic skill matching."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.skill_matcher import (  # noqa: E402
    SemanticModelUnavailableError,
    SemanticSkillMatcher,
    are_distinct_technologies,
    cosine_similarity,
    evaluate_skill_pair_matcher,
    match_skills_semantic,
)

_HAS_SENTENCE_TRANSFORMERS = importlib.util.find_spec("sentence_transformers") is not None

# Manually labelled representative skill pairs for threshold & metric evaluation.
# Format: (skill_a, skill_b, is_equivalent)
EVALUATION_PAIRS: list[tuple[str, str, bool]] = [
    ("Natural Language Processing", "NLP", True),
    ("Machine Learning", "ML", True),
    ("Data Visualization", "Data Visualisation", True),
    ("Database Management", "Database Administration", True),
    ("Python", "Java", False),
    ("PyTorch", "TensorFlow", False),
    ("React", "Angular", False),
    ("SQL", "PostgreSQL", False),
]


class _FakeSentenceTransformer:
    """Deterministic local test double returning unit-normalized vectors."""

    def __init__(self, vectors_by_text: dict[str, list[float]]) -> None:
        self._vectors = {k.casefold(): np.asarray(v, dtype=np.float64) for k, v in vectors_by_text.items()}
        self.encode_calls: list[list[str]] = []

    def encode(
        self,
        sentences: list[str],
        *,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        self.encode_calls.append(list(sentences))
        dim = len(next(iter(self._vectors.values()))) if self._vectors else 4
        rows = []
        for s in sentences:
            key = s.casefold()
            if key in self._vectors:
                vec = self._vectors[key]
            else:
                # Deterministic per-string signed vector so unrelated unknown skills stay distinct
                seed = sum((i + 1) * ord(ch) for i, ch in enumerate(key))
                vec = np.asarray(
                    [math.sin(seed * (d + 1) * 1.7) for d in range(dim)],
                    dtype=np.float64,
                )
            if normalize_embeddings:
                norm = np.linalg.norm(vec)
                if norm > 0:
                    vec = vec / norm
            rows.append(vec)
        return np.vstack(rows) if rows else np.empty((0, dim), dtype=np.float64)


def _build_eval_fake_model() -> _FakeSentenceTransformer:
    # 5D basis:
    # dim 0: Data Visualization / Visualisation (cos = 0.99)
    # dim 1: Database Management / Administration (cos = 0.92)
    # dim 2: Deep Learning frameworks (PyTorch / TensorFlow, cos = 0.91 -> blocked by guardrail!)
    # dim 3: Frontend / Languages / DB engines
    # dim 4: Machine Learning (orthogonal to PyTorch)
    return _FakeSentenceTransformer(
        {
            "natural language processing": [0.0, 0.0, 0.0, 1.0, 0.0],
            "machine learning": [0.0, 0.0, 0.0, 0.0, 1.0],
            "data visualization": [1.0, 0.0, 0.0, 0.0, 0.0],
            "data visualisation": [0.99, 0.14, 0.0, 0.0, 0.0],
            "database management": [0.0, 1.0, 0.0, 0.0, 0.0],
            "database administration": [0.0, 0.92, 0.39, 0.0, 0.0],
            "python": [0.0, 0.0, 0.2, 0.98, 0.0],
            "java": [0.0, 0.0, 0.1, 0.99, 0.0],
            "pytorch": [0.0, 0.0, 1.0, 0.0, 0.0],
            "tensorflow": [0.0, 0.0, 0.91, 0.41, 0.0],
            "react": [0.2, 0.0, 0.0, 0.98, 0.0],
            "angular": [0.3, 0.0, 0.0, 0.95, 0.0],
            "sql": [0.0, 0.7, 0.0, 0.71, 0.0],
            "postgresql": [0.0, 0.65, 0.0, 0.76, 0.0],
            "pandas": [0.0, 0.0, 0.0, 0.0, 1.0],
            "excel": [0.0, -1.0, 0.0, 0.0, 0.0],
            "power bi": [-1.0, 0.0, 0.0, 0.0, 0.0],
            "kubernetes": [0.0, 0.0, -1.0, 0.0, 0.0],
        }
    )


def test_cosine_similarity_properties() -> None:
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0
    with pytest.raises(ValueError):
        cosine_similarity([1.0, 0.0], [1.0])


def test_exact_match_short_circuits_without_loading_model() -> None:
    load_calls = 0

    def failing_loader(model_name: str) -> Any:
        nonlocal load_calls
        load_calls += 1
        raise AssertionError("Model loader should not be called when all skills match exactly")

    matcher = SemanticSkillMatcher(model_loader=failing_loader)
    summary = match_skills_semantic(
        student_skills=["Py", "SQL"],
        market_skills=[
            {"skill_name": "Python", "posting_count": 1, "demand_frequency": 1.0, "evidence_posting_ids": ["p1"]},
            {"skill_name": "SQL", "posting_count": 1, "demand_frequency": 1.0, "evidence_posting_ids": ["p1"]},
        ],
        matcher=matcher,
    )

    assert load_calls == 0
    assert summary.confirmed_count == 2
    assert summary.related_count == 0
    assert summary.missing_count == 0
    assert all(m.match_type == "exact" and m.similarity_score == 1.0 for m in summary.confirmed_skills)


def test_lazy_model_loading_reuse_batching_and_caching() -> None:
    fake_model = _build_eval_fake_model()
    load_calls = 0

    def loader(model_name: str) -> _FakeSentenceTransformer:
        nonlocal load_calls
        load_calls += 1
        return fake_model

    matcher = SemanticSkillMatcher(
        confirmed_threshold=0.85,
        related_threshold=0.60,
        model_loader=loader,
    )

    # Model is not loaded on instantiation
    assert load_calls == 0

    # First comparison batch-encodes uncached normalized skills
    s1 = matcher.similarity("Data Visualization", "Data Visualisation")
    assert load_calls == 1
    assert len(fake_model.encode_calls) == 1
    assert fake_model.encode_calls[0] == ["Data Visualization", "Data Visualisation"]
    assert s1 > 0.95

    # Repeated comparison reuses both model and cached embeddings (no new encode call)
    s2 = matcher.similarity("Data Visualization", "Data Visualisation")
    assert load_calls == 1
    assert len(fake_model.encode_calls) == 1
    assert s2 == pytest.approx(s1)


def test_confirmed_related_missing_and_distinct_tech_guardrail() -> None:
    fake_model = _build_eval_fake_model()
    matcher = SemanticSkillMatcher(
        confirmed_threshold=0.85,
        related_threshold=0.60,
        model_loader=lambda _: fake_model,
    )

    # PyTorch vs TensorFlow has cos=0.91 (> 0.85), but guardrail blocks equivalence -> "related"
    assert are_distinct_technologies("PyTorch", "TensorFlow")
    status, score = matcher.classify_pair("PyTorch", "TensorFlow")
    assert score > 0.85
    assert status == "related"

    summary = match_skills_semantic(
        student_skills=["Data Visualization", "PyTorch", "SQL"],
        market_skills=[
            {"skill_name": "SQL", "posting_count": 2, "demand_frequency": 1.0, "evidence_posting_ids": ["p1", "p2"]},
            {"skill_name": "Data Visualisation", "posting_count": 1, "demand_frequency": 0.5, "evidence_posting_ids": ["p1"]},
            {"skill_name": "TensorFlow", "posting_count": 1, "demand_frequency": 0.5, "evidence_posting_ids": ["p2"]},
            {"skill_name": "Machine Learning", "posting_count": 1, "demand_frequency": 0.5, "evidence_posting_ids": ["p2"]},
        ],
        matcher=matcher,
    )

    confirmed = {m.canonical_name: m for m in summary.confirmed_skills}
    related = {m.canonical_name: m for m in summary.related_skills}
    missing = {m.canonical_name: m for m in summary.missing_skills}

    assert set(confirmed.keys()) == {"SQL", "Data Visualisation"}
    assert confirmed["SQL"].match_type == "exact"
    assert confirmed["Data Visualisation"].match_type == "semantic_confirmed"
    assert confirmed["Data Visualisation"].similarity_score >= 0.85

    assert set(related.keys()) == {"TensorFlow"}
    assert related["TensorFlow"].matched is False
    assert related["TensorFlow"].similarity_score >= 0.85

    assert set(missing.keys()) == {"Machine Learning"}
    assert missing["Machine Learning"].matched is False


def test_model_unavailability_falls_back_to_exact_baseline() -> None:
    def unavailable_loader(model_name: str) -> Any:
        raise SemanticModelUnavailableError("No local model available")

    matcher = SemanticSkillMatcher(model_loader=unavailable_loader)

    summary = match_skills_semantic(
        student_skills=["Python", "Data Visualization"],
        market_skills=[
            {"skill_name": "Python", "posting_count": 1, "demand_frequency": 1.0, "evidence_posting_ids": ["p1"]},
            {"skill_name": "Data Visualisation", "posting_count": 1, "demand_frequency": 1.0, "evidence_posting_ids": ["p1"]},
        ],
        matcher=matcher,
        fallback_to_exact=True,
    )

    assert summary.semantic_available is False
    assert "No local model available" in (summary.semantic_unavailable_reason or "")
    assert [m.canonical_name for m in summary.confirmed_skills] == ["Python"]
    assert [m.canonical_name for m in summary.missing_skills] == ["Data Visualisation"]

    with pytest.raises(SemanticModelUnavailableError):
        match_skills_semantic(
            student_skills=["Python"],
            market_skills=[{"skill_name": "Data Visualisation", "posting_count": 1, "demand_frequency": 1.0}],
            matcher=matcher,
            fallback_to_exact=False,
        )


def test_evaluation_exact_vs_semantic_mocked() -> None:
    fake_model = _build_eval_fake_model()
    matcher = SemanticSkillMatcher(
        confirmed_threshold=0.85,
        related_threshold=0.60,
        model_loader=lambda _: fake_model,
    )

    metrics = evaluate_skill_pair_matcher(EVALUATION_PAIRS, matcher=matcher)
    exact = metrics["exact"]
    semantic = metrics["semantic"]

    # Exact baseline catches NLP/Natural Language Processing and ML/Machine Learning (2/4)
    assert exact.true_positives == 2
    assert exact.precision == pytest.approx(1.0)
    assert exact.recall == pytest.approx(0.5)
    assert exact.f1_score == pytest.approx(2 / 3)
    assert len(exact.false_positives) == 0
    assert len(exact.false_negatives) == 2

    # Semantic + guardrail catches all 4 positive pairs and avoids FPs on distinct tech pairs
    assert semantic.true_positives == 4
    assert semantic.precision == pytest.approx(1.0)
    assert semantic.recall == pytest.approx(1.0)
    assert semantic.f1_score == pytest.approx(1.0)
    assert len(semantic.false_positives) == 0
    assert len(semantic.false_negatives) == 0


@pytest.mark.skipif(
    not _HAS_SENTENCE_TRANSFORMERS,
    reason="sentence-transformers is not installed; skipping optional real-model evaluation",
)
def test_optional_real_model_evaluation() -> None:
    matcher = SemanticSkillMatcher(confirmed_threshold=0.85, related_threshold=0.60)
    metrics = evaluate_skill_pair_matcher(EVALUATION_PAIRS, matcher=matcher)
    assert "exact" in metrics and "semantic" in metrics
    assert metrics["semantic"].recall >= metrics["exact"].recall


if __name__ == "__main__":
    real_matcher = SemanticSkillMatcher(confirmed_threshold=0.85, related_threshold=0.60)
    report = evaluate_skill_pair_matcher(EVALUATION_PAIRS, matcher=real_matcher)
    for mode, m in report.items():
        print(
            f"[{mode}] P={m.precision:.3f} R={m.recall:.3f} F1={m.f1_score:.3f} "
            f"TP={m.true_positives} FP={m.false_positives} FN={m.false_negatives}"
        )

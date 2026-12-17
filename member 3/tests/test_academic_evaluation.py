"""Academic evaluation tests across all 4 target roles and matching metrics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.skill_matcher import (  # noqa: E402
    SemanticSkillMatcher,
    evaluate_skill_pair_matcher,
)
from app.workflow.graph import WorkflowDependencies, run_career_workflow  # noqa: E402
from tests.test_skill_matcher_semantic import (  # noqa: E402
    EVALUATION_PAIRS,
    _build_eval_fake_model,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_eval_dataset() -> list[dict]:
    raw = json.loads((FIXTURES_DIR / "synthetic_evaluation_dataset.json").read_text(encoding="utf-8"))
    assert raw["data_mode"] == "synthetic"
    return raw["scenarios"]


def test_academic_confusion_matrix_exact_vs_semantic() -> None:
    matcher = SemanticSkillMatcher(
        confirmed_threshold=0.85,
        related_threshold=0.60,
        model_loader=lambda _: _build_eval_fake_model(),
    )
    metrics = evaluate_skill_pair_matcher(EVALUATION_PAIRS, matcher=matcher)

    total_neg = sum(1 for _, _, label in EVALUATION_PAIRS if not label)

    exact = metrics["exact"]
    exact_tn = total_neg - len(exact.false_positives)
    assert (exact.true_positives, exact_tn, len(exact.false_positives), len(exact.false_negatives)) == (2, 4, 0, 2)
    assert exact.precision == pytest.approx(1.0)
    assert exact.recall == pytest.approx(0.5)
    assert exact.f1_score == pytest.approx(2 / 3)

    semantic = metrics["semantic"]
    sem_tn = total_neg - len(semantic.false_positives)
    assert (semantic.true_positives, sem_tn, len(semantic.false_positives), len(semantic.false_negatives)) == (4, 4, 0, 0)
    assert semantic.precision == pytest.approx(1.0)
    assert semantic.recall == pytest.approx(1.0)
    assert semantic.f1_score == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("scenario_id", "expected_score"),
    [
        ("eval-data-analyst", 50.0),      # SQL (1.0) + Python (0.5) = 1.5 / 3.0 = 50.0 (Data Vis is inferred -> 0.0 baseline)
        ("eval-ml-engineer", 0.0),        # Python missing, ML missing, TensorFlow partial -> 0.0
        ("eval-frontend-dev", 44.44),     # JavaScript (1.0) / (1.0 + 0.75 + 0.5 = 2.25) = 44.44
        ("eval-backend-dev", 58.33),      # Python (1.0) + PostgreSQL (0.75) = 1.75 / 3.0 = 58.33
    ],
)
def test_academic_multi_role_end_to_end_evaluation(scenario_id: str, expected_score: float) -> None:
    scenarios = {s["scenario_id"]: s for s in _load_eval_dataset()}
    sc = scenarios[scenario_id]

    deps = WorkflowDependencies(
        extract_resume=lambda inp: f"Resume for {sc['student_profile']['student_id']}",
        profile_resume=lambda _: sc["student_profile"],
        research_market=lambda r, l: sc["market_research"],
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )

    report = run_career_workflow(
        b"%PDF-1.4",
        f"{scenario_id}.pdf",
        sc["target_role"],
        "Remote",
        sc["available_hours_per_week"],
        allow_synthetic_data=True,
        dependencies=deps,
    )

    assert report.readiness_score == pytest.approx(expected_score, abs=0.01)
    assert report.data_mode == "synthetic"
    assert len(report.roadmap.weeks) == 8
    assert [w.week_number for w in report.roadmap.weeks] == list(range(1, 9))
    for w in report.roadmap.weeks:
        assert w.estimated_hours <= sc["available_hours_per_week"]
        assert w.learning_objectives and w.practical_exercises and w.measurable_milestones

    # Verify prerequisite ordering for ML Engineer (Python before Machine Learning)
    if scenario_id == "eval-ml-engineer":
        week_by_skill = {}
        for w in report.roadmap.weeks[:6]:
            for s in w.skills_to_learn:
                week_by_skill.setdefault(s, w.week_number)
        assert week_by_skill["Python"] < week_by_skill["Machine Learning"]


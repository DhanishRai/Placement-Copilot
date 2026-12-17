"""Member 3 Mentor Agent (deterministic 8-week learning roadmap baseline).

Generates a structured 8-week learning roadmap from a ``SkillGapReport`` and
the student's ``available_hours_per_week`` without requiring an external LLM.

Design rules:
- Week numbers are strictly sequential from 1 to 8.
- Prerequisites are scheduled before dependent/advanced topics.
- Higher-priority gaps receive earlier and deeper weekly allocation.
- Weekly ``estimated_hours`` never exceeds ``available_hours_per_week``.
- Never silently invents study-time preferences when ``available_hours_per_week``
  is ``None``.
- Never fabricates learning resource URLs or placement guarantees.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

from app.intelligence.skill_matcher import _to_dict, canonical_skill_key

TOTAL_ROADMAP_WEEKS = 8
VERY_LIMITED_HOURS_THRESHOLD = 3.0


@dataclass(frozen=True)
class RoadmapWeek:
    """One week of the 8-week personalized learning roadmap."""

    week_number: int
    learning_objectives: list[str] = field(default_factory=list)
    skills_to_learn: list[str] = field(default_factory=list)
    practical_exercises: list[str] = field(default_factory=list)
    measurable_milestones: list[str] = field(default_factory=list)
    estimated_hours: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LearningRoadmap:
    """Structured 8-week learning roadmap produced by the Mentor Agent."""

    student_id: str
    target_role: str
    total_weeks: int
    available_hours_per_week: float | None
    weeks: list[RoadmapWeek] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    generation_method: str = "deterministic_baseline_v1"
    data_mode: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _validate_hours(hours: float | int | None) -> float | None:
    if hours is None:
        return None
    if isinstance(hours, bool) or not isinstance(hours, (int, float)):
        raise ValueError("available_hours_per_week must be a non-negative number or None.")
    val = float(hours)
    if math.isnan(val) or math.isinf(val) or val < 0.0:
        raise ValueError("available_hours_per_week must be >= 0.0.")
    return val


def _order_skills_with_prerequisites(
    missing_skills: list[dict[str, Any]],
    partial_skills: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Order gap items so unmet prerequisites appear before dependent skills."""
    priority_rank = {"high": 0, "medium": 1, "low": 2}
    combined = sorted(
        list(missing_skills) + list(partial_skills),
        key=lambda m: (
            priority_rank.get(str(m.get("priority", "low")), 2),
            0 if m.get("status") == "missing" else 1,
            -float(m.get("demand_frequency", 0.0) or 0.0),
            str(m.get("normalized_market_skill") or m.get("market_skill") or "").casefold(),
        ),
    )

    by_key: dict[str, dict[str, Any]] = {}
    for item in combined:
        name = str(item.get("normalized_market_skill") or item.get("market_skill") or "")
        key = canonical_skill_key(name)
        if key and key not in by_key:
            by_key[key] = item

    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()

    def _visit(item: dict[str, Any]) -> None:
        name = str(item.get("normalized_market_skill") or item.get("market_skill") or "")
        key = canonical_skill_key(name)
        if not key or key in visited:
            return
        visited.add(key)

        for prereq in item.get("unmet_prerequisites", []) or []:
            p_key = canonical_skill_key(str(prereq))
            if p_key in by_key and p_key not in visited:
                _visit(by_key[p_key])
            elif p_key and p_key not in visited:
                visited.add(p_key)
                ordered.append(
                    {
                        "normalized_market_skill": str(prereq),
                        "market_skill": str(prereq),
                        "status": "missing",
                        "priority": item.get("priority", "medium"),
                        "student_skill": None,
                        "is_prerequisite_step": True,
                    }
                )
        ordered.append(item)

    for item in combined:
        _visit(item)

    return ordered


def _allocate_week_hours(
    available_hours: float | None,
    *,
    is_active_gap_week: bool,
    priority: str = "medium",
) -> float:
    if available_hours is None:
        return 0.0
    if available_hours == 0.0:
        return 0.0
    if is_active_gap_week and priority == "high":
        return round(available_hours, 2)
    if is_active_gap_week:
        return round(min(available_hours, max(1.0, available_hours * 0.9)), 2)
    return round(min(available_hours, max(0.5, available_hours * 0.85)), 2)


def build_roadmap(
    gap_report: Any,
    available_hours_per_week: float | int | None,
) -> LearningRoadmap:
    """Build a deterministic 8-week learning roadmap from a SkillGapReport."""
    if gap_report is None:
        raise ValueError("gap_report must not be None.")

    hours = _validate_hours(available_hours_per_week)
    report_dict = _to_dict(gap_report)

    student_id = str(report_dict.get("student_id", ""))
    target_role = str(report_dict.get("target_role") or "Target Role")
    data_mode = str(report_dict.get("data_mode") or "unknown")
    sample_size = int(report_dict.get("sample_size", 0) or 0)
    readiness_score = report_dict.get("readiness_score")

    matched_skills = [_to_dict(m) for m in (report_dict.get("matched_skills") or [])]
    partial_skills = [_to_dict(m) for m in (report_dict.get("partial_skills") or [])]
    missing_skills = [_to_dict(m) for m in (report_dict.get("missing_skills") or [])]

    warnings: list[str] = []
    for w in report_dict.get("warnings", []) or []:
        if isinstance(w, str) and w and w not in warnings:
            warnings.append(w)

    limitations: list[str] = [
        "Deterministic roadmap baseline without external LLM; weekly plan is structured "
        "around documented prerequisites and observed market skill gaps without placement guarantees."
    ]

    if hours is None:
        warnings.append(
            "Available study hours per week not provided; weekly estimated_hours set to 0.0 "
            "without assuming a study budget."
        )
    elif hours == 0.0:
        warnings.append(
            "Available study hours per week is 0.0; roadmap tasks are listed with 0.0 estimated hours."
        )
    elif hours <= VERY_LIMITED_HOURS_THRESHOLD:
        warnings.append(
            f"Very limited study time ({hours:.1f} hrs/week); scope narrowed to highest-priority "
            "foundational skills and compact exercises."
        )

    insufficient_market = sample_size == 0 or readiness_score is None
    if insufficient_market:
        warnings.append(
            "Upstream market evidence is insufficient; roadmap emphasizes general role "
            "consolidation and core practice rather than verified market gaps."
        )

    ordered_gaps = _order_skills_with_prerequisites(missing_skills, partial_skills)
    has_gaps = len(ordered_gaps) > 0

    if not has_gaps and not insufficient_market:
        warnings.append(
            "No missing or partial skill gaps identified against current market data; "
            "roadmap focuses on applied portfolio projects and reinforcement."
        )

    weeks: list[RoadmapWeek] = []

    if not has_gaps:
        matched_names = [
            str(m.get("normalized_market_skill") or m.get("market_skill"))
            for m in matched_skills
            if m.get("normalized_market_skill") or m.get("market_skill")
        ]
        focus_pool = matched_names if matched_names else [f"{target_role} core fundamentals"]

        for week_num in range(1, TOTAL_ROADMAP_WEEKS + 1):
            skill_focus = focus_pool[(week_num - 1) % len(focus_pool)]
            est_hours = _allocate_week_hours(hours, is_active_gap_week=False)
            if week_num <= 4:
                objective = (
                    f"Consolidate applied {skill_focus} workflows relevant to {target_role}."
                )
                exercise = (
                    f"Practical mini-project: build a small, documented {skill_focus} task "
                    f"mirroring {target_role} responsibilities using official documentation."
                )
                milestone = (
                    f"Complete and self-review one reproducible {skill_focus} exercise with clear README notes."
                )
            elif week_num <= 7:
                objective = (
                    f"Integrate {skill_focus} into an end-to-end {target_role} portfolio project."
                )
                exercise = (
                    f"Project milestone: implement and test a {target_role} module showcasing {skill_focus}."
                )
                milestone = (
                    f"Pass self-written verification checks for the Week {week_num} {skill_focus} project module."
                )
            else:
                objective = (
                    f"Finalize {target_role} portfolio documentation and conduct structured self-review."
                )
                exercise = (
                    f"Capstone review: refine project documentation, edge-case tests, and walkthrough notes for {target_role}."
                )
                milestone = (
                    f"Deliver a completed {target_role} portfolio repository with documented test results."
                )

            weeks.append(
                RoadmapWeek(
                    week_number=week_num,
                    learning_objectives=[objective],
                    skills_to_learn=[skill_focus],
                    practical_exercises=[exercise],
                    measurable_milestones=[milestone],
                    estimated_hours=est_hours,
                )
            )

        return LearningRoadmap(
            student_id=student_id,
            target_role=target_role,
            total_weeks=TOTAL_ROADMAP_WEEKS,
            available_hours_per_week=hours,
            weeks=weeks,
            warnings=warnings,
            limitations=limitations,
            data_mode=data_mode,
        )

    # Distribute prioritized gaps across Weeks 1..6, reserving Weeks 7..8 for
    # integrated practical projects & consolidation.
    learning_weeks_count = 6
    buckets: list[list[dict[str, Any]]] = [[] for _ in range(learning_weeks_count)]

    # If study time is very limited, focus on top-priority items first (at most 1 per week).
    items_to_schedule = (
        ordered_gaps[:learning_weeks_count]
        if (hours is not None and hours <= VERY_LIMITED_HOURS_THRESHOLD)
        else ordered_gaps
    )

    for idx, item in enumerate(items_to_schedule):
        if len(items_to_schedule) <= learning_weeks_count:
            # Spread across early weeks sequentially so prerequisites come first
            bucket_idx = idx
        else:
            bucket_idx = min(
                learning_weeks_count - 1,
                (idx * learning_weeks_count) // len(items_to_schedule),
            )
        buckets[bucket_idx].append(item)

    scheduled_skill_names: list[str] = []
    for week_num in range(1, learning_weeks_count + 1):
        bucket = buckets[week_num - 1]
        if bucket:
            skills_this_week = [
                str(it.get("normalized_market_skill") or it.get("market_skill"))
                for it in bucket
            ]
            for s in skills_this_week:
                if s not in scheduled_skill_names:
                    scheduled_skill_names.append(s)

            top_priority = str(bucket[0].get("priority", "medium"))
            objectives: list[str] = []
            exercises: list[str] = []
            milestones: list[str] = []

            for it in bucket:
                s_name = str(it.get("normalized_market_skill") or it.get("market_skill"))
                status = it.get("status", "missing")
                if it.get("is_prerequisite_step"):
                    objectives.append(
                        f"Build foundational {s_name} proficiency required before dependent {target_role} topics."
                    )
                elif status == "partial":
                    related_stu = it.get("student_skill") or "existing related skill"
                    objectives.append(
                        f"Bridge from {related_stu} to {s_name} for {target_role} workflows."
                    )
                else:
                    objectives.append(
                        f"Learn core {s_name} concepts and apply them to {target_role} tasks."
                    )

                exercises.append(
                    f"Practical exercise: complete a focused {s_name} lab using official documentation "
                    "and a small practice dataset/problem."
                )
                milestones.append(
                    f"Milestone: produce a working {s_name} script or artifact with at least 3 verified test cases."
                )

            est_hours = _allocate_week_hours(
                hours, is_active_gap_week=True, priority=top_priority
            )
        else:
            # Consolidation week when fewer than 6 gap items exist
            review_target = (
                scheduled_skill_names[(week_num - 1) % len(scheduled_skill_names)]
                if scheduled_skill_names
                else target_role
            )
            skills_this_week = [review_target]
            objectives = [
                f"Reinforce {review_target} through applied {target_role} practice."
            ]
            exercises = [
                f"Mini-project: combine {review_target} with prior matched skills in a small {target_role} task."
            ]
            milestones = [
                f"Complete a documented {review_target} mini-project with reproducible output."
            ]
            est_hours = _allocate_week_hours(hours, is_active_gap_week=False)

        weeks.append(
            RoadmapWeek(
                week_number=week_num,
                learning_objectives=objectives,
                skills_to_learn=skills_this_week,
                practical_exercises=exercises,
                measurable_milestones=milestones,
                estimated_hours=est_hours,
            )
        )

    # Weeks 7 & 8: Integrated practical project & readiness review
    capstone_skills = scheduled_skill_names[:4] if scheduled_skill_names else [target_role]
    skills_str = ", ".join(capstone_skills)

    weeks.append(
        RoadmapWeek(
            week_number=7,
            learning_objectives=[
                f"Integrate {skills_str} into an end-to-end {target_role} practical project."
            ],
            skills_to_learn=list(capstone_skills),
            practical_exercises=[
                f"Capstone project (Part 1): design and implement a {target_role} project combining {skills_str}."
            ],
            measurable_milestones=[
                f"Complete core implementation of the {target_role} capstone project with automated checks."
            ],
            estimated_hours=_allocate_week_hours(hours, is_active_gap_week=True, priority="high"),
        )
    )
    weeks.append(
        RoadmapWeek(
            week_number=8,
            learning_objectives=[
                f"Validate, document, and present the {target_role} capstone project."
            ],
            skills_to_learn=list(capstone_skills),
            practical_exercises=[
                f"Capstone project (Part 2): write unit tests, README documentation, and a technical walkthrough for {skills_str}."
            ],
            measurable_milestones=[
                f"Deliver a tested, documented {target_role} capstone project demonstrating {skills_str}."
            ],
            estimated_hours=_allocate_week_hours(hours, is_active_gap_week=False),
        )
    )

    return LearningRoadmap(
        student_id=student_id,
        target_role=target_role,
        total_weeks=TOTAL_ROADMAP_WEEKS,
        available_hours_per_week=hours,
        weeks=weeks,
        warnings=warnings,
        limitations=limitations,
        data_mode=data_mode,
    )


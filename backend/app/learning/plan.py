"""Build and validate an additive learning plan from a saved CareerReport.

No provider is called here. The Mentor Agent's prerequisite-ordered roadmap is
the authoritative sequence; plans are generated once and persisted by the
analysis repository.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote_plus

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LearningConcept(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    guidance: str
    assessment_prompt: str
    assessment_options: list[str] = Field(min_length=4, max_length=4)
    assessment_answer: int = Field(ge=0, le=3)
    assessment_explanation: str


class LearningModule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    objective: str
    concepts: list[LearningConcept] = Field(min_length=3, max_length=5)
    resources: list[dict[str, str]]
    practical_exercise: str
    estimated_hours: float | None


class AssessmentQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    concept_id: str
    prompt: str
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str
    difficulty: str

    @model_validator(mode="after")
    def unique_options(self):
        if len(set(self.options)) != 4:
            raise ValueError("Assessment options must be distinct")
        return self


class LearningWeek(BaseModel):
    model_config = ConfigDict(extra="forbid")
    week_number: int = Field(ge=1, le=8)
    objective: str
    modules: list[LearningModule] = Field(min_length=2, max_length=4)
    assessment: list[AssessmentQuestion] = Field(min_length=10, max_length=10)


class LearningPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "learning-plan-v1"
    plan_version: str = "learning-plan-v1"
    target_role: str
    available_hours_per_week: float | None
    generated_at: str
    weeks: list[LearningWeek] = Field(max_length=8)


def _safe_text(value, fallback: str) -> str:
    return " ".join(str(value or fallback).split())[:600]


_CHOICE_DISTRACTORS = [
    "Start before checking what information the task needs.",
    "Accept the first result without checking whether it answers the question.",
    "Change several steps at once, then guess which change affected the result.",
]

_TOPIC_FACTS = {
    "sql": [
        ("Filter rows with WHERE", "WHERE keeps rows that satisfy a condition; SELECT chooses which columns appear.", "Which SQL clause filters rows using a condition?", "WHERE filters rows before the result is returned."),
        ("Join tables with matching keys", "A JOIN combines related rows; its ON condition identifies the relationship between table keys.", "What does an ON condition do in a relational join?", "It states how rows in the joined tables relate, commonly through matching keys."),
        ("Aggregate records with GROUP BY", "GROUP BY forms groups so aggregate functions such as COUNT or AVG can summarize each group.", "How do you calculate an aggregate separately for each category?", "Group rows by the category, then apply an aggregate function to each group."),
        ("Check nulls and duplicate rows", "Null values and duplicate records can change counts and summaries; inspect them before interpreting results.", "Why inspect nulls and duplicates before reporting a SQL summary?", "They can distort row counts and aggregate results."),
    ],
    "python": [
        ("Choose suitable data structures", "Lists preserve ordered items, dictionaries map keys to values, and sets hold unique items.", "Which Python structure maps unique keys to associated values?", "A dictionary maps keys to values."),
        ("Use functions for reusable steps", "A function groups a named operation; inputs are parameters and a returned value makes its output explicit.", "What makes a function useful for a repeated transformation?", "It names the operation and accepts inputs so the same logic can be reused."),
        ("Control flow and iteration", "Conditions select a path, while loops repeat work over a sequence or until a condition changes.", "When is a loop appropriate in a data task?", "When the same operation must be applied across multiple items."),
        ("Handle errors and test cases", "Validate assumptions and handle expected exceptions; test normal, boundary, and invalid inputs.", "Which test set gives a more reliable check of a small function?", "Normal, boundary, and invalid input cases."),
    ],
    "excel": [
        ("Build formulas from cell references", "Cell references let formulas recalculate when source values change; check ranges and absolute references.", "What is a key check when copying a formula across rows?", "Confirm that relative and absolute references point to the intended cells."),
        ("Summarize with pivot tables", "A pivot table groups records by selected fields and summarizes a measure such as count or sum.", "What is a pivot table suited to?", "Grouping records and summarizing a measure across categories."),
        ("Look up related values", "Lookup formulas match a key in a reference range and return the associated value; keys should be consistent.", "What must be reliable for a lookup to return the intended record?", "The lookup key and reference values must match consistently."),
        ("Validate and clean tabular data", "Consistent types, headers, blanks, and duplicate checks make a spreadsheet easier to analyze reliably.", "Why standardize types and remove unintended duplicates before analysis?", "Inconsistent values and duplicates can produce misleading summaries."),
    ],
    "power bi": [
        ("Relate tables in a data model", "A model's relationships connect tables through keys and determine how filters propagate.", "What does a relationship between model tables define?", "How rows connect through keys and how filters flow."),
        ("Create measures for calculations", "Measures calculate values in the current filter context and are suited to reusable aggregations.", "Why use a measure for a report total?", "It recalculates the total for the current filter context."),
        ("Choose visuals for the question", "Use a visual that matches the comparison or trend being examined and label its units clearly.", "What should guide choosing a report visual?", "The analytical question and the comparison or trend the data supports."),
        ("Validate filters and totals", "Check filter interactions and compare key totals with a known source before sharing a report.", "How can you check that a filtered report is trustworthy?", "Verify filter behavior and reconcile important totals to the source."),
    ],
    "pandas": [
        ("Inspect DataFrame columns and types", "A DataFrame is a labeled table; inspect columns, dtypes, and missing values before transforming it.", "What should you inspect before a DataFrame transformation?", "Columns, data types, and missing values."),
        ("Select and filter rows", "Column selection chooses fields; boolean conditions filter records that meet a criterion.", "How do you retain rows matching a condition in pandas?", "Apply a boolean condition as a row filter."),
        ("Group and aggregate data", "groupby partitions rows by key so aggregations summarize each group.", "What does groupby enable?", "Applying an aggregation separately to each key group."),
        ("Merge and validate tables", "Merge combines tables using key columns; inspect unmatched keys and row counts after joining.", "What should be checked after merging two DataFrames?", "Row counts and unmatched or duplicated keys."),
    ],
    "statistics": [
        ("Describe distributions", "Compare center and spread; outliers can make the mean differ from the median.", "When can the median better represent a typical value than the mean?", "When extreme values skew the distribution."),
        ("Understand samples and populations", "A sample is observed data used to estimate a population; sampling method affects how representative it is.", "Why does sampling method matter when generalizing results?", "A biased sample may not represent the target population."),
        ("Interpret uncertainty", "Intervals and uncertainty summaries describe a range of plausible values rather than certainty about one value.", "What does an uncertainty interval communicate?", "A range of plausible values under the stated method and assumptions."),
        ("Separate association from causation", "An observed association alone does not establish that one variable caused another; confounding may explain the pattern.", "What can be concluded from correlation alone?", "That variables move together in the observed data, not that one caused the other."),
    ],
    "machine learning": [
        ("Separate training and evaluation data", "Keep evaluation examples separate from model fitting so performance reflects unseen data.", "Why keep evaluation data out of model fitting?", "To estimate performance on examples the model did not learn from."),
        ("Prevent data leakage", "Leakage occurs when training uses information unavailable at prediction time or information from evaluation data.", "Which practice helps prevent leakage?", "Fit transformations only on training data, then apply them to held-out data."),
        ("Choose metrics for the task", "Select metrics that reflect the task and error costs; accuracy can hide poor minority-class performance.", "Why may accuracy be misleading on an imbalanced classification task?", "A model can score highly by mostly predicting the majority class."),
        ("Compare against a baseline", "A simple baseline provides a reference point before deciding that a more complex model is useful.", "What is the purpose of a baseline model?", "To provide a simple comparison for judging whether added complexity helps."),
    ],
}


def _facts_for(skill: str):
    label = skill.casefold().strip()
    if label in _TOPIC_FACTS:
        return _TOPIC_FACTS[label]
    return next((facts for key, facts in _TOPIC_FACTS.items() if key in label), None)


def _assessment_fields(skill: str, concept_key: str, title: str, guidance: str):
    rows = _facts_for(skill)
    if rows and concept_key.isdigit():
        _, _, prompt, explanation = rows[int(concept_key) - 1]
        answer = explanation
        distractors = [row[3] for index, row in enumerate(rows) if index != int(concept_key) - 1][:3]
    else:
        prompt = f"When you work with {skill}, what is a good way to {title.casefold()}?"
        key = concept_key.casefold()
        if key in {"foundation", "plan"}:
            answer = "Identify the task, its inputs, and the expected output before practicing."
        elif key in {"workflow", "build"}:
            answer = "Follow the actual exercise in order, then inspect the result."
        elif key in {"verification", "review"}:
            answer = "Compare a representative result with the stated milestone."
        else:
            answer = "Repeat the workflow on a role-relevant example and explain the result."
        distractors = _CHOICE_DISTRACTORS
    return {"assessment_prompt": prompt, "assessment_options": [answer, *distractors],
            "assessment_answer": 0,
            "assessment_explanation": f"This is a useful approach because it connects your steps to the goal: {guidance}"}


def _concepts(skill: str, objective: str, exercise: str, milestone: str, applied: bool = False):
    rows = _facts_for(skill) if not applied else None
    if rows:
        concepts = []
        for index, (title, guidance, _, _) in enumerate(rows, 1):
            concepts.append({"id": f"topic-{index}", "title": title, "guidance": guidance,
                             **_assessment_fields(skill, str(index), title, guidance)})
        return concepts
    # For skills without a curated question bank, use the student's actual
    # Mentor objective/exercise/milestone and assess the stated practice.
    rows = [
        ("foundation", f"Start with the goal for {skill}",
         f"Before you begin, identify the question, the information you need, and what a useful result should look like. Your goal: {objective}"),
        ("workflow", f"Practice {skill} step by step",
         f"Follow the steps in this exercise, then check the result: {exercise}"),
        ("verification", f"Check your {skill} result",
         f"Compare your result with this week's goal and note anything that needs another look: {milestone}"),
        ("transfer", f"Use {skill} on another example",
         f"Try the exercise with a second, role-relevant example. Explain the input, your steps, and what the result tells you: {exercise}"),
    ]
    if applied:
        rows = [
            ("plan", f"Plan your {skill} exercise", f"Write down the question, inputs, and result you expect before starting: {exercise}"),
            ("build", f"Complete the {skill} exercise", f"Work through the exercise one step at a time: {exercise}"),
            ("review", f"Check your {skill} result", f"Compare your result with the goal for this week: {milestone}"),
            ("communicate", f"Explain what you learned about {skill}", f"Write a few sentences about what the result shows and what it cannot show: {objective}"),
        ]
    return [{"id": key, "title": title, "guidance": guidance,
             **_assessment_fields(skill, key, title, guidance)} for key, title, guidance in rows]


def _assessment(week_number: int, modules: list[dict]):
    concepts = [concept for module in modules for concept in module["concepts"]]
    questions = []
    for index in range(10):
        concept = concepts[index % len(concepts)]
        module = next(module for module in modules if concept in module["concepts"])
        correct_index = concept["assessment_answer"]
        options = list(concept["assessment_options"])
        # Rotate correct answer position deterministically and keep options distinct.
        answer_index = (index * 3 + week_number) % 4
        options[correct_index], options[answer_index] = options[answer_index], options[correct_index]
        question = {
            "id": f"w{week_number}-q{index + 1}",
            "concept_id": f"{module['id']}:{concept['id']}",
            "prompt": concept["assessment_prompt"],
            "options": options,
            "answer_index": answer_index,
            "explanation": concept["assessment_explanation"],
            "difficulty": "beginner" if index < 4 else "intermediate",
        }
        questions.append(AssessmentQuestion.model_validate(question).model_dump())
    return questions


def build_learning_plan(report: dict) -> dict:
    """Create a reproducible additive plan without external calls or fake media."""
    roadmap = report.get("roadmap") or {}
    gap_report = report.get("gap_report") or {}
    profile = report.get("student_profile") or {}
    if not isinstance(profile, dict):
        profile = {}
    profile = profile.get("source_profile", profile)
    known = {str(item.get("name", "")).casefold() for item in (profile.get("technical_skills") or []) if isinstance(item, dict)}
    gaps = {str(item.get("market_skill", "")).casefold(): item
            for group in ("missing_skills", "partial_skills")
            for item in gap_report.get(group, []) if isinstance(item, dict)}
    role = _safe_text(report.get("target_role"), "your target role")
    raw_weeks = roadmap.get("weeks") or []
    weeks = []
    for week_index, source_week in enumerate(raw_weeks[:8]):
        week_number = int(source_week.get("week_number", week_index + 1))
        objectives = source_week.get("learning_objectives") or []
        exercises = source_week.get("practical_exercises") or []
        milestones = source_week.get("measurable_milestones") or []
        skills = source_week.get("skills_to_learn") or []
        objective = _safe_text("; ".join(objectives), f"Build and apply skills for {role}.")
        fallback = _safe_text(skills[0] if skills else role, role)
        anchors = []
        for skill in skills:
            label = _safe_text(skill, fallback)
            if label.casefold() not in [item.casefold() for item in anchors]:
                anchors.append(label)
        # Preserve Mentor's ordered skill buckets. Multiple skills in a week
        # get distinct modules; a single-skill week receives a second applied
        # module based on that week's exercise and milestone.
        focus_skills = (anchors or [fallback])[:4]
        module_specs = []
        for skill_index, topic in enumerate(focus_skills):
            skill_objective = _safe_text(objectives[skill_index] if skill_index < len(objectives) else objective, objective)
            exercise = _safe_text(exercises[skill_index] if skill_index < len(exercises) else exercises[0] if exercises else objective, objective)
            milestone = _safe_text(milestones[skill_index] if skill_index < len(milestones) else milestones[0] if milestones else exercise, exercise)
            module_specs.append((topic, topic, skill_objective, exercise, milestone, False))
        if len(module_specs) == 1:
            topic = focus_skills[0]
            base_exercise = module_specs[0][3]
            milestone = module_specs[0][4]
            applied_exercise = _safe_text(f"Try {topic} on a second example related to your target role. Use the same steps, then compare the results. Start from this exercise: {base_exercise}", base_exercise)
            module_specs.append((f"{topic} applied practice", topic,
                                 f"Apply {topic} in the weekly milestone: {milestone}",
                                 applied_exercise, milestone, True))
        module_hours = source_week.get("estimated_hours")
        module_rows = []
        for module_index, (module_title, topic, module_objective, exercise, milestone, is_applied) in enumerate(module_specs, 1):
            existing = next((name for name in known if name == topic.casefold()), None)
            related_gaps = [name for name, entry in gaps.items() if name == topic.casefold() or name in topic.casefold()]
            if related_gaps:
                prerequisite = (gaps[related_gaps[0]].get("unmet_prerequisites") or [])
                prereq_note = f" Address prerequisites first: {', '.join(prerequisite)}." if prerequisite else ""
            else:
                prereq_note = ""
            if existing:
                base_objective = f"You listed {topic} on your resume. Build on that experience by applying it to a task for {role}."
            else:
                base_objective = _safe_text(module_objective, objective)
            module_id = f"w{week_number}-m{module_index}"
            concepts = _concepts(topic, _safe_text(base_objective + prereq_note, objective), exercise,
                                 milestone, applied=is_applied)
            query = quote_plus(f"{topic} beginner tutorial official educational channel")
            hours = source_week.get("estimated_hours")
            module_rows.append({
                "id": module_id,
                "title": _safe_text(module_title, f"{role} learning module"),
                "objective": _safe_text(base_objective + prereq_note, objective),
                "concepts": concepts,
                "resources": [{"kind": "youtube_search", "label": f"Find {topic} tutorials on YouTube · look for official or educational channels",
                               "url": f"https://www.youtube.com/results?search_query={query}"}],
                "practical_exercise": exercise,
                "estimated_hours": round(float(module_hours) / len(module_specs), 2)
                    if roadmap.get("available_hours_per_week") is not None and isinstance(module_hours, (int, float)) and module_hours >= 0 else None,
            })
        modules = [LearningModule.model_validate(row).model_dump() for row in module_rows]
        weeks.append({"week_number": week_number, "objective": objective,
                      "modules": modules, "assessment": _assessment(week_number, modules)})
    if not weeks:
        return LearningPlan(target_role=role, available_hours_per_week=roadmap.get("available_hours_per_week"),
                            generated_at=datetime.now(timezone.utc).isoformat(), weeks=[]).model_dump()
    return LearningPlan(target_role=role,
                        available_hours_per_week=roadmap.get("available_hours_per_week"),
                        generated_at=datetime.now(timezone.utc).isoformat(), weeks=weeks).model_dump()


def plan_task_keys(plan: dict) -> set[str]:
    allowed = set()
    for week in plan.get("weeks", []):
        number = int(week["week_number"])
        for module in week.get("modules", []):
            module_id = module["id"]
            allowed.add(f"{module_id}:module")
            allowed.add(f"{module_id}:exercise")
            allowed.update(f"{module_id}:concept:{concept['id']}" for concept in module.get("concepts", []))
        allowed.add(f"w{number}:week")
    return allowed

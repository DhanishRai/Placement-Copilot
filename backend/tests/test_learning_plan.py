from app.learning.plan import LearningPlan, build_learning_plan


def _report():
    return {
        "target_role": "Data Analyst",
        "student_profile": {"technical_skills": [{"name": "SQL", "origin": "explicit"}],
                            "soft_skills": [{"name": "Communication", "origin": "explicit"}]},
        "gap_report": {"missing_skills": [
            {"market_skill": "SQL", "unmet_prerequisites": ["Relational table basics"]},
            {"market_skill": "Power BI", "unmet_prerequisites": ["Data modeling"]},
        ], "partial_skills": []},
        "roadmap": {"available_hours_per_week": 6, "weeks": [
            {"week_number": 1, "learning_objectives": ["Query related records for reporting."],
             "skills_to_learn": ["SQL"], "practical_exercises": ["Join two tables and summarize results."],
             "measurable_milestones": ["Check row counts and explain the summary."], "estimated_hours": 4},
            {"week_number": 2, "learning_objectives": ["Build a report from a clean model."],
             "skills_to_learn": ["Power BI"], "practical_exercises": ["Create a filtered report page."],
             "measurable_milestones": ["Reconcile displayed totals to the source."], "estimated_hours": 2},
        ]},
    }


def test_plan_personalizes_modules_from_mentor_gaps_prerequisites_and_existing_skills():
    plan = LearningPlan.model_validate(build_learning_plan(_report()))
    assert [week["week_number"] for week in plan.model_dump()["weeks"]] == [1, 2]
    first, second = plan.weeks
    assert len(first.modules) == len(second.modules) == 2
    assert first.modules[0].title == "SQL"
    assert "You listed SQL on your resume" in first.modules[0].objective
    assert "Relational table basics" in first.modules[0].objective
    assert "Power BI" in second.modules[0].title
    assert first.modules[0].estimated_hours == 2
    assert second.modules[0].estimated_hours == 1
    assert first.modules[1].title != second.modules[1].title
    assert first.modules[0].concepts[0].title == "Filter rows with WHERE"
    assert second.modules[0].concepts[0].title == "Relate tables in a data model"
    for week in plan.weeks:
        assert 2 <= len(week.modules) <= 4
        assert len(week.assessment) == 10
        concept_ids = {f"{module.id}:{concept.id}" for module in week.modules for concept in module.concepts}
        assert all(question.concept_id in concept_ids for question in week.assessment)
        assert len({question.id for question in week.assessment}) == 10
        assert all(len(question.options) == 4 and question.options.count(question.options[question.answer_index]) == 1
                   for question in week.assessment)
        assert all(resource["url"].startswith("https://www.youtube.com/results?search_query=")
                   for module in week.modules for resource in module.resources)
        assert all("youtube.com/watch" not in resource["url"] for module in week.modules for resource in module.resources)
        assert all(module.id.startswith(f"w{week.week_number}-m") for module in week.modules)
        assert all(question.id == f"w{week.week_number}-q{index + 1}"
                   for index, question in enumerate(week.assessment))
        assert all(0 <= question.answer_index < 4 for question in week.assessment)


def test_learning_plan_uses_clear_student_facing_instructions_and_specific_exercises():
    plan = build_learning_plan(_report())
    sql = plan["weeks"][0]["modules"][0]
    assert sql["practical_exercise"] == "Join two tables and summarize results."
    assert sql["concepts"][0]["title"] == "Filter rows with WHERE"
    assert "Which SQL clause filters rows" in sql["concepts"][0]["assessment_prompt"]
    assert "WHERE keeps rows" in sql["concepts"][0]["assessment_explanation"]
    assert "Find SQL tutorials" in sql["resources"][0]["label"]


def test_unknown_topic_uses_mentor_content_without_inventing_verified_videos_or_skills():
    report = _report()
    report["roadmap"]["weeks"] = [report["roadmap"]["weeks"][0] | {"skills_to_learn": ["Specialized tool X"]}]
    report["gap_report"]["missing_skills"] = [{"market_skill": "Specialized tool X", "unmet_prerequisites": []}]
    plan = build_learning_plan(report)
    module = plan["weeks"][0]["modules"][0]
    assert "Join two tables" in module["practical_exercise"]
    assert all(resource["kind"] == "youtube_search" for resource in module["resources"])
    assert all("assessment_answer" in concept for concept in module["concepts"])
    assert "Communication" not in str(plan)


def test_multiple_ordered_skill_gaps_get_distinct_modules_within_week_budget():
    report = _report()
    week = report["roadmap"]["weeks"][0]
    week["skills_to_learn"] = ["SQL", "Power BI"]
    week["learning_objectives"] = ["Practice SQL queries.", "Model tables before reporting."]
    week["practical_exercises"] = ["Join tables and summarize.", "Create measures and a report."]
    week["measurable_milestones"] = ["Verify grouped results.", "Reconcile report totals."]
    plan = build_learning_plan(report)
    modules = plan["weeks"][0]["modules"]
    assert [module["title"] for module in modules] == ["SQL", "Power BI"]
    assert [module["estimated_hours"] for module in modules] == [2, 2]
    assert "Join tables" in modules[0]["practical_exercise"]
    assert "measures" in modules[1]["practical_exercise"]

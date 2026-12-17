import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.student_profile import StudentProfile

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_data():
    return json.loads((FIXTURES / "synthetic_student_profile.json").read_text(encoding="utf-8"))


def test_valid_fixture_and_json_roundtrip():
    profile = StudentProfile.model_validate(fixture_data())
    assert StudentProfile.model_validate_json(profile.model_dump_json()) == profile
    assert profile.model_dump(mode="json")["schema_version"] == "0.1"


def test_nullable_values_and_empty_lists():
    data = fixture_data()
    data["education"][0]["institution"] = None
    data["internships"] = []
    profile = StudentProfile.model_validate(data)
    assert profile.education[0].institution is None and profile.internships == []


@pytest.mark.parametrize("change", [
    lambda d: d.pop("warnings"),
    lambda d: d.update(extra_field="x"),
    lambda d: d["education"][0].update(extra_field="x"),
    lambda d: d["technical_skills"][0].update(extra_field="x"),
    lambda d: d["technical_skills"][0].update(origin="maybe"),
    lambda d: d["technical_skills"][0].update(name=" "),
    lambda d: d["education"][0].update(cgpa=-1),
    lambda d: d["education"][0].update(cgpa=11),
    lambda d: d["education"][0].update(cgpa_scale=0),
    lambda d: d.update(schema_version="9"),
    lambda d: d.update(projects=[3]),
])
def test_rejects_invalid_contract(change):
    data = fixture_data()
    change(data)
    with pytest.raises(ValidationError):
        StudentProfile.model_validate(data)


def test_missing_scale_remains_null_and_future_year_is_allowed():
    data = fixture_data()
    data["education"][0]["cgpa_scale"] = None
    data["education"][0]["graduation_year"] = 2099
    profile = StudentProfile.model_validate(data)
    assert profile.education[0].cgpa_scale is None

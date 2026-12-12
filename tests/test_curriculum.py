"""Verify teaching policy and dependency validation."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from medsim.curriculum.models import DemoCourse


def fixture() -> dict:
    root = Path(__file__).resolve().parents[1]
    return json.loads((root / "data/demo/courses/device_orientation.json").read_text())


def test_demo_course():
    course = DemoCourse.model_validate(fixture())
    assert course.simulation_only is True
    assert course.steps[1].requires == ["A"]


@pytest.mark.parametrize("case", ["cycle", "duplicate", "hints", "clinical", "positive"])
def test_invalid_course(case):
    raw = fixture()
    if case == "cycle":
        raw["steps"][0]["requires"] = ["B"]
    elif case == "duplicate":
        raw["steps"][1]["id"] = "A"
    elif case == "hints":
        raw["policy"]["assessment"]["hints"] = True
    elif case == "clinical":
        raw["simulation_only"] = False
    else:
        raw["rules"][0]["score_delta"] = 5
    with pytest.raises(ValidationError):
        DemoCourse.model_validate(raw)

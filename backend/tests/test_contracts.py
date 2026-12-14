"""Every contract example must validate against its model and round-trip to identical JSON."""

import json

import pytest

from orbitshield.api.main import EXAMPLES_DIR
from orbitshield.models import Catalog, ConjunctionList, ManeuverPlan, ScenarioList

EXAMPLES = {
    "catalog": Catalog,
    "conjunctions": ConjunctionList,
    "maneuver": ManeuverPlan,
    "scenarios": ScenarioList,
}


def test_every_example_file_has_a_model():
    assert {p.stem for p in EXAMPLES_DIR.glob("*.json")} == set(EXAMPLES)


@pytest.mark.parametrize("name", EXAMPLES)
def test_example_round_trips(name):
    raw = json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    model = EXAMPLES[name].model_validate(raw)
    assert json.loads(model.model_dump_json()) == raw


def test_times_serialise_with_z():
    raw = (EXAMPLES_DIR / "catalog.json").read_text(encoding="utf-8")
    assert '"generated_at":"2019-12-10T00:00:00Z"' in Catalog.model_validate_json(raw).model_dump_json()


def test_unknown_field_is_rejected():
    raw = json.loads((EXAMPLES_DIR / "scenarios.json").read_text(encoding="utf-8"))
    raw["scenarios"][0]["extra_field"] = 1
    with pytest.raises(ValueError):
        ScenarioList.model_validate(raw)

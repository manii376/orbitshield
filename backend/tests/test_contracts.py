"""Every contract example must validate against its model and round-trip to identical JSON."""

import json

import pytest
from conftest import ms_times

from orbitshield.api.main import EXAMPLES_DIR
from orbitshield.models import Catalog, ConjunctionList, ManeuverPlan, ScenarioList, Window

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
    assert json.loads(model.model_dump_json()) == ms_times(raw)


def test_times_serialise_with_z():
    raw = (EXAMPLES_DIR / "catalog.json").read_text(encoding="utf-8")
    assert '"generated_at":"2019-12-10T00:00:00.000Z"' in Catalog.model_validate_json(raw).model_dump_json()


@pytest.mark.parametrize("given,out", [
    ("2026-12-15T15:30:52Z", "2026-12-15T15:30:52.000Z"),
    ("2026-12-15T15:30:52.456Z", "2026-12-15T15:30:52.456Z"),
    ("2026-12-15T15:30:52.456789Z", "2026-12-15T15:30:52.456Z"),
    ("2026-12-15T20:30:52.456+05:00", "2026-12-15T15:30:52.456Z"),
])
def test_times_have_exactly_three_decimals(given, out):
    w = Window.model_validate({"start_utc": given, "days": 7})
    assert json.loads(w.model_dump_json())["start_utc"] == out


def test_unknown_field_is_rejected():
    raw = json.loads((EXAMPLES_DIR / "scenarios.json").read_text(encoding="utf-8"))
    raw["scenarios"][0]["extra_field"] = 1
    with pytest.raises(ValueError):
        ScenarioList.model_validate(raw)


def test_v2_example_rules():
    """v2: miss_z_km is 0; Δv is signed and the return burn opposes the first; totals are sums of magnitudes."""
    conj = json.loads((EXAMPLES_DIR / "conjunctions.json").read_text(encoding="utf-8"))
    for c in conj["conjunctions"]:
        if c["encounter_plane"]:
            assert c["encounter_plane"]["miss_z_km"] == 0.0
            assert c["encounter_plane"]["miss_x_km"] == c["miss_distance_km"]
    plan = json.loads((EXAMPLES_DIR / "maneuver.json").read_text(encoding="utf-8"))
    first, back = plan["recommended"]["delta_v_ms"], plan["return_burn"]["delta_v_ms"]
    assert first * back < 0
    assert plan["total_delta_v_ms"] == pytest.approx(abs(first) + abs(back))


def test_api_error_codes_are_in_the_contract():
    import re

    from orbitshield.api import main
    from orbitshield.models import ErrorCode

    src = open(main.__file__, encoding="utf-8").read()
    used = set(re.findall(r'error\(\d{3}, "([A-Z_]+)"', src)) | set(re.findall(r'\d{3}: "([A-Z_]+)"', src))
    assert used and used <= set(ErrorCode)

"""Endpoint tests (M0.3 stubs serve the contract examples)."""

import json
from datetime import datetime, timezone

import pytest
from conftest import ms_times
from fastapi.testclient import TestClient

from orbitshield import engine
from orbitshield.api.main import EXAMPLES_DIR, app
from orbitshield.models import ErrorBody, ScenarioDetail

client = TestClient(app)


def example(name):
    return ms_times(json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8")))


@pytest.fixture(autouse=True)
def no_scenario_files(tmp_path, monkeypatch):
    """Tests see an empty scenarios/output/ unless they write files there (teammate's real files don't leak in)."""
    from orbitshield.api import main as api_main
    monkeypatch.setattr(api_main, "SCENARIOS_DIR", tmp_path / "scenarios_output")
    return api_main.SCENARIOS_DIR


def assert_error(resp, status, code):
    assert resp.status_code == status
    body = ErrorBody.model_validate(resp.json())
    assert body.error.code == code


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "version": "0.1.0"}


@pytest.mark.parametrize("path,name", [
    ("/api/catalog?asset_id=25544&mock=true", "catalog"),
    ("/api/conjunctions?asset_id=25544&days=7&report_km=5&age_offset_days=0&noise_km=0&drop_fraction=0&mock=true",
     "conjunctions"),
    ("/api/conjunctions?mock=true", "conjunctions"),
    ("/api/conjunctions/25544-90001-20261216T043512Z/maneuver?pc_target=1e-6&mock=true", "maneuver"),
    ("/api/scenarios", "scenarios"),
])
def test_endpoint_returns_contract_example(path, name):
    resp = client.get(path)
    assert resp.status_code == 200
    assert resp.json() == example(name)
    assert resp.json()["source"] == "mock"


def test_cors_allows_any_origin():
    resp = client.get("/api/health", headers={"Origin": "http://localhost:5500"})
    assert resp.headers["access-control-allow-origin"] == "*"


def test_scenario_detail():
    resp = client.get("/api/scenarios/deceptive-miss")
    assert resp.status_code == 200
    detail = ScenarioDetail.model_validate(resp.json())
    assert detail.scenario.name == "deceptive-miss"
    assert resp.json()["conjunctions"] == example("conjunctions")
    assert resp.json()["maneuvers"] == {"25544-90001-20261216T043512Z": example("maneuver")}


def test_unknown_conjunction_is_404():
    assert_error(client.get("/api/conjunctions/1-2-20260101T000000Z/maneuver"), 404, "CONJUNCTION_NOT_FOUND")


def test_unknown_scenario_is_404():
    assert_error(client.get("/api/scenarios/no-such-scenario"), 404, "SCENARIO_NOT_FOUND")


def test_unknown_route_uses_error_body():
    assert_error(client.get("/api/nope"), 404, "NOT_FOUND")


@pytest.mark.parametrize("path", [
    "/api/conjunctions?drop_fraction=2",
    "/api/conjunctions?asset_id=25544&days=0",
    "/api/catalog?asset_id=abc",
    "/api/conjunctions/x/maneuver?pc_target=0",
])
def test_bad_query_uses_error_body(path):
    assert_error(client.get(path), 422, "INVALID_REQUEST")


# --- live /api/catalog (M1.3), with the engine mocked ---

from pathlib import Path

from orbitshield.api import main
from orbitshield.data.tle import load_file
from orbitshield.models import Catalog, Source

FIXTURE = Path(__file__).parent / "fixtures" / "sample.tle"


@pytest.fixture
def live(monkeypatch):
    """Fake engine.load_catalog returning the fixture catalog as "live"; counts calls; fake clock."""
    calls, now = [], [1000.0]
    cat = load_file(FIXTURE, as_of=datetime(2019, 12, 10, tzinfo=timezone.utc))
    cat = cat.model_copy(update={"source": Source.LIVE})
    monkeypatch.setattr(main.engine, "load_catalog", lambda: calls.append(1) or cat)
    monkeypatch.setattr(main, "live_catalog", main._LiveCatalog())
    monkeypatch.setattr(main, "_clock", lambda: now[0])
    return calls, now


def test_live_catalog_shape_and_asset(live):
    resp = client.get("/api/catalog?asset_id=25544")
    assert resp.status_code == 200
    cat = Catalog.model_validate(resp.json())
    assert cat.source == Source.LIVE and cat.count == len(cat.objects) == 5
    assert [o.norad_id for o in cat.objects if o.is_asset] == [25544]
    assert resp.json()["generated_at"].endswith("Z")


def test_live_catalog_other_asset_is_flagged(live):
    objs = client.get("/api/catalog?asset_id=90001").json()["objects"]
    assert [o["norad_id"] for o in objs if o["is_asset"]] == [90001]


def test_unknown_asset_is_404(live):
    assert_error(client.get("/api/catalog?asset_id=12345"), 404, "ASSET_NOT_FOUND")


def test_mock_flag_returns_example(live):
    assert client.get("/api/catalog?mock=true").json() == example("catalog")
    assert live[0] == []  # the engine is not touched


def test_catalog_cached_until_refresh_interval(live):
    calls, now = live
    client.get("/api/catalog?asset_id=25544")
    client.get("/api/catalog?asset_id=90001")
    assert len(calls) == 1
    now[0] += 2 * 3600
    client.get("/api/catalog?asset_id=25544")
    assert len(calls) == 2


def test_catalog_is_gzipped(live):
    resp = client.get("/api/catalog?asset_id=25544", headers={"Accept-Encoding": "gzip"})
    assert resp.headers["content-encoding"] == "gzip"
    assert Catalog.model_validate(resp.json())  # client decompresses transparently


def test_catalog_unavailable_is_503(monkeypatch):
    def fail():
        raise RuntimeError("No Space-Track data and no cache")
    monkeypatch.setattr(main.engine, "load_catalog", fail)
    monkeypatch.setattr(main, "live_catalog", main._LiveCatalog())
    assert_error(client.get("/api/catalog?asset_id=25544"), 503, "CATALOG_UNAVAILABLE")


# --- live /api/conjunctions (M2.4), with the catalog and the screen mocked ---

import threading

from orbitshield.models import ConjunctionList


@pytest.fixture
def screening(live, monkeypatch):
    """Fake screen that blocks until released, so the in-progress state can be tested."""
    release, calls = threading.Event(), []

    def fake_run(catalog, asset_id, days, report_km, degradation=(0.0, 0.0, 0.0)):
        calls.append((asset_id, days, report_km) if degradation == (0.0, 0.0, 0.0)
                     else (asset_id, days, report_km, degradation))
        release.wait(5)
        return example_list().model_copy(update={"source": Source.LIVE})

    monkeypatch.setattr(main, "run_screen", fake_run)
    monkeypatch.setattr(main, "screens", main._Screens())
    return release, calls


def example_list():
    return ConjunctionList.model_validate(example("conjunctions"))


def finish(release):
    release.set()
    for job in list(main.screens.jobs.values()):
        job.result(timeout=5)


def test_conjunctions_in_progress_then_live(screening):
    release, calls = screening
    resp = client.get("/api/conjunctions?asset_id=25544")
    assert_error(resp, 503, "SCREENING_IN_PROGRESS")
    assert resp.headers["retry-after"] == "10"
    finish(release)
    resp = client.get("/api/conjunctions?asset_id=25544")
    assert resp.status_code == 200
    body = ConjunctionList.model_validate(resp.json())
    assert body.source == Source.LIVE and len(body.conjunctions) == 3
    assert calls == [(25544, 7.0, 5.0)]  # computed once, then served from the cache


def test_conjunctions_degradation_is_its_own_screen(screening):
    release, calls = screening
    client.get("/api/conjunctions?asset_id=25544")
    finish(release)
    path = "/api/conjunctions?asset_id=25544&age_offset_days=2&noise_km=0.5&drop_fraction=0.1"
    assert_error(client.get(path), 503, "SCREENING_IN_PROGRESS")  # degraded data: a new screen
    finish(release)
    assert client.get(path).status_code == 200
    assert calls == [(25544, 7.0, 5.0), (25544, 7.0, 5.0, (2.0, 0.5, 0.1))]
    assert client.get("/api/conjunctions?asset_id=25544").status_code == 200 and len(calls) == 2  # clean one cached


def test_conjunctions_cache_key_includes_params_and_catalog_version(screening, live):
    release, calls = screening
    _, now = live
    finish(release)
    for url in ["/api/conjunctions?asset_id=25544", "/api/conjunctions?asset_id=25544&days=3", "/api/conjunctions?asset_id=25544&report_km=2"]:
        client.get(url)
        finish(release)
    assert calls == [(25544, 7.0, 5.0), (25544, 3.0, 5.0), (25544, 7.0, 2.0)]
    now[0] += 2 * 3600  # catalog reload -> new version -> one new screen; the old result is served meanwhile
    release.clear()
    assert client.get("/api/conjunctions?asset_id=25544").status_code == 200
    finish(release)
    assert len(calls) == 4


def test_conjunctions_unknown_asset_404(screening):
    assert_error(client.get("/api/conjunctions?asset_id=12345"), 404, "ASSET_NOT_FOUND")


def test_conjunctions_failure_500_then_retry(live, monkeypatch):
    monkeypatch.setattr(main, "screens", main._Screens())
    go = threading.Event()

    def failing(*args):
        go.wait(5)
        raise ValueError("boom")

    monkeypatch.setattr(main, "run_screen", failing)
    assert client.get("/api/conjunctions?asset_id=25544").status_code == 503
    go.set()
    for job in list(main.screens.jobs.values()):
        job.exception(timeout=5)
    assert_error(client.get("/api/conjunctions?asset_id=25544"), 500, "SCREENING_FAILED")
    assert client.get("/api/conjunctions?asset_id=25544").status_code == 503  # retried


def test_conjunctions_mock_flag(screening):
    assert client.get("/api/conjunctions?mock=true").json() == example("conjunctions")
    assert screening[1] == []


# --- live manoeuvre endpoint (M4.4), with the planner faked ---

from orbitshield.maneuver.planner import NoFeasibleManeuver
from orbitshield.models import ManeuverPlan, ScenarioDetail as Detail


@pytest.fixture
def planning(monkeypatch):
    """One known conjunction (Pc 2.4e-4) in the index; a fake planner that blocks until released."""
    conj = example_list().conjunctions[0]
    monkeypatch.setattr(main, "conjunction_index", {conj.id: (conj, "CATALOG")})
    monkeypatch.setattr(main, "plans", main._Plans())
    monkeypatch.setattr(main, "PLAN_WAIT_S", 0.2)
    release, calls, outcome = threading.Event(), [], {"result": None}

    def fake_plan(conjunction, catalog, pc_target):
        calls.append((conjunction.id, catalog, pc_target))
        release.wait(5)
        if isinstance(outcome["result"], Exception):
            raise outcome["result"]
        return ManeuverPlan.model_validate(example("maneuver")).model_copy(update={"source": Source.LIVE})

    monkeypatch.setattr(main, "run_plan", fake_plan)
    return conj, release, calls, outcome


def test_maneuver_in_progress_then_live(planning):
    conj, release, calls, _ = planning
    resp = client.get(f"/api/conjunctions/{conj.id}/maneuver")
    assert_error(resp, 503, "PLANNING_IN_PROGRESS")
    assert resp.headers["retry-after"] == "10"
    release.set()
    body = client.get(f"/api/conjunctions/{conj.id}/maneuver").json()
    ManeuverPlan.model_validate(body)
    assert body["source"] == "live" and calls == [(conj.id, "CATALOG", 1e-6)]  # computed once, then cached
    client.get(f"/api/conjunctions/{conj.id}/maneuver?pc_target=1e-7")
    assert calls[-1][2] == 1e-7  # cache key includes pc_target


def test_maneuver_not_needed_is_422(planning):
    conj, _, calls, _ = planning
    assert_error(client.get(f"/api/conjunctions/{conj.id}/maneuver?pc_target=3e-4"), 422, "NO_MANEUVER_NEEDED")
    assert calls == []


def test_maneuver_infeasible_is_422_and_failure_500(planning):
    conj, release, calls, outcome = planning
    release.set()
    outcome["result"] = NoFeasibleManeuver("nothing works")
    assert_error(client.get(f"/api/conjunctions/{conj.id}/maneuver"), 422, "NO_FEASIBLE_MANEUVER")
    outcome["result"] = RuntimeError("boom")
    assert_error(client.get(f"/api/conjunctions/{conj.id}/maneuver?pc_target=1e-7"), 500, "PLANNING_FAILED")
    outcome["result"] = None
    assert client.get(f"/api/conjunctions/{conj.id}/maneuver?pc_target=1e-7").status_code == 200  # retried


def test_maneuver_unknown_id_and_mock(planning):
    assert_error(client.get("/api/conjunctions/1-2-20260101T000000Z/maneuver"), 404, "CONJUNCTION_NOT_FOUND")
    assert_error(client.get("/api/conjunctions/1-2-20260101T000000Z/maneuver?mock=true"), 404, "CONJUNCTION_NOT_FOUND")
    assert planning[2] == []


def test_run_screen_indexes_conjunctions(monkeypatch):
    lst = example_list()
    monkeypatch.setattr(main, "conjunction_index", {})
    monkeypatch.setattr(main.screen, "conjunction_list", lambda catalog, *a: (lst, None, catalog))
    monkeypatch.setattr(main, "assess_all", lambda result, catalog: result)
    queued = []
    monkeypatch.setattr(main, "preplan", lambda result, catalog: queued.append(result))
    catalog = Catalog.model_validate(example("catalog"))
    main.run_screen(catalog, 25544, 7.0, 5.0)
    assert {k: v[1] for k, v in main.conjunction_index.items()} == {c.id: catalog for c in lst.conjunctions}
    assert queued == [lst]
    main.run_screen(catalog, 25544, 7.0, 5.0, (1.0, 0.0, 0.0))  # degraded: neither indexed nor pre-planned
    assert queued == [lst]


def test_preplan_queues_top_events_above_target(monkeypatch):
    monkeypatch.setattr(main, "plans", main._Plans())
    calls = []
    monkeypatch.setattr(main, "run_plan", lambda c, cat, target: calls.append((c.id, target)))
    base = example_list().conjunctions[0]
    pcs = [3e-4, 5e-7, 2e-5, None, 1e-6, 8e-5, 4e-6]
    lst = example_list().model_copy(update={"conjunctions": [
        base.model_copy(update={"id": f"c{i}", "pc": pc}) for i, pc in enumerate(pcs)]})
    ids = main.preplan(lst, "CATALOG")
    assert ids == ["c0", "c5", "c2"]  # highest Pc first, only Pc > 1e-6
    for job in list(main.plans.jobs.values()):
        job.result(timeout=5)
    assert sorted(calls) == [("c0", 1e-6), ("c2", 1e-6), ("c5", 1e-6)]
    main.preplan(lst, "CATALOG")  # already planned: nothing new
    assert len(calls) == 3


# --- scenarios from scenarios/output/ (M4.4) ---


def scenario_file(folder, name):
    plan = example("maneuver")
    detail = {"scenario": {**example("scenarios")["scenarios"][1], "name": name},
              "conjunctions": example("conjunctions"), "maneuvers": {plan["conjunction_id"]: plan}}
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps(detail), encoding="utf-8")
    return detail


def test_scenarios_read_from_output_folder(no_scenario_files):
    detail = scenario_file(no_scenario_files, "deceptive-miss-live")
    (no_scenario_files / "broken.json").write_text("{not json", encoding="utf-8")
    body = client.get("/api/scenarios").json()
    assert body["source"] == "scenario" and [s["name"] for s in body["scenarios"]] == ["deceptive-miss-live"]
    resp = client.get("/api/scenarios/deceptive-miss-live")
    assert resp.status_code == 200 and resp.json() == ms_times(detail)
    Detail.model_validate(resp.json())
    assert_error(client.get("/api/scenarios/broken"), 500, "SCENARIO_INVALID")
    assert_error(client.get("/api/scenarios/deceptive-miss"), 404, "SCENARIO_NOT_FOUND")  # mock names are gone
    assert_error(client.get("/api/scenarios/deceptive.miss"), 404, "SCENARIO_NOT_FOUND")  # names: letters, digits, - _
    assert client.get("/api/scenarios/..%2F..%2FREADME").status_code == 404


def test_committed_scenario_outputs_match_contract():
    """The demo scenarios in scenarios/output/ (M6.3, scenarios/build_scenarios.py) parse as ScenarioDetail,
    and the synthetic-threat demo keeps its HIGH event with a plan."""
    files = sorted((EXAMPLES_DIR.parents[1] / "scenarios" / "output").glob("*.json"))
    assert files
    details = {f.stem: ScenarioDetail.model_validate_json(f.read_text(encoding="utf-8")) for f in files}
    for name, d in details.items():
        assert d.scenario.name == name
        assert set(d.maneuvers) <= {c.id for c in d.conjunctions.conjunctions}
    if "synthetic-threat-cartosat3" in details:
        d = details["synthetic-threat-cartosat3"]
        high = [c for c in d.conjunctions.conjunctions if c.risk_level == "HIGH"]
        assert high and high[0].id in d.maneuvers
    if "deceptive-miss-cartosat3" in details:  # same 0.2 km geometry, 7-day-older data: lower Pc, low confidence
        c = next(c for c in details["deceptive-miss-cartosat3"].conjunctions.conjunctions if c.secondary.norad_id >= 90000)
        assert c.miss_distance_km < 0.3 and c.risk_level != "HIGH" and c.confidence < 0.4

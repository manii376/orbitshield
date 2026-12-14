"""Endpoint tests (M0.3 stubs serve the contract examples)."""

import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from orbitshield import engine
from orbitshield.api.main import EXAMPLES_DIR, app
from orbitshield.models import ErrorBody, ScenarioDetail

client = TestClient(app)


def example(name):
    return json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))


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
    ("/api/conjunctions?asset_id=25544&days=7&report_km=5&age_offset_days=0&noise_km=0&drop_fraction=0", "conjunctions"),
    ("/api/conjunctions", "conjunctions"),
    ("/api/conjunctions/25544-90001-20261216T043512Z/maneuver?pc_target=1e-6", "maneuver"),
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
    "/api/conjunctions?days=0",
    "/api/catalog?asset_id=abc",
    "/api/conjunctions/x/maneuver?pc_target=0",
])
def test_bad_query_uses_error_body(path):
    assert_error(client.get(path), 422, "INVALID_REQUEST")


@pytest.mark.parametrize("call", [
    lambda: engine.screen_asset(None, 25544, datetime.now(timezone.utc)),
    lambda: engine.assess(None, None),
    lambda: engine.plan_maneuver(None, None),
    lambda: engine.run_pipeline(25544, datetime.now(timezone.utc)),
])
def test_engine_stubs_not_implemented(call):
    with pytest.raises(NotImplementedError):
        call()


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
    resp = client.get("/api/catalog")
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
    client.get("/api/catalog")
    client.get("/api/catalog?asset_id=90001")
    assert len(calls) == 1
    now[0] += 2 * 3600
    client.get("/api/catalog")
    assert len(calls) == 2


def test_catalog_is_gzipped(live):
    resp = client.get("/api/catalog", headers={"Accept-Encoding": "gzip"})
    assert resp.headers["content-encoding"] == "gzip"
    assert Catalog.model_validate(resp.json())  # client decompresses transparently


def test_catalog_unavailable_is_503(monkeypatch):
    def fail():
        raise RuntimeError("No Space-Track data and no cache")
    monkeypatch.setattr(main.engine, "load_catalog", fail)
    monkeypatch.setattr(main, "live_catalog", main._LiveCatalog())
    assert_error(client.get("/api/catalog"), 503, "CATALOG_UNAVAILABLE")

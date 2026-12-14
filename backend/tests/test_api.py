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
    ("/api/catalog?asset_id=25544", "catalog"),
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
    lambda: engine.load_catalog(),
    lambda: engine.screen_asset(None, 25544, datetime.now(timezone.utc)),
    lambda: engine.assess(None, None),
    lambda: engine.plan_maneuver(None, None),
    lambda: engine.run_pipeline(25544, datetime.now(timezone.utc)),
])
def test_engine_stubs_not_implemented(call):
    with pytest.raises(NotImplementedError):
        call()

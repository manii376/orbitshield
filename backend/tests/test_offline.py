"""M6.1 offline mode: snapshot save/load and OFFLINE=1 in the engine and the API. No network."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from orbitshield import config, engine
from orbitshield.api import main
from orbitshield.data import celestrak, snapshot, spacetrack, tle

FIXTURE = Path(__file__).parent / "fixtures" / "sample.tle"


@pytest.fixture
def offline(tmp_path, monkeypatch):
    """OFFLINE=1 with a snapshot of the fixture catalog in tmp_path; any download fails the test."""
    def no_network(*_a, **_k):
        raise AssertionError("downloaded while OFFLINE=1")

    for mod in (spacetrack, celestrak):
        monkeypatch.setattr(mod, "load_catalog", no_network)
    monkeypatch.setattr(spacetrack, "download_gp", no_network)
    monkeypatch.setattr(config, "SNAPSHOT_DIR", tmp_path / "snapshot")
    monkeypatch.setattr(config, "OFFLINE", True)
    cat = tle.load_file(FIXTURE, as_of=datetime(2026, 12, 14, 12, tzinfo=timezone.utc))
    return cat, snapshot.save(cat)


def test_snapshot_round_trip_and_gitignore(offline):
    cat, path = offline
    assert (path.parent / ".gitignore").read_text(encoding="utf-8").splitlines()[-1] == "*"
    loaded = snapshot.load()
    assert loaded.objects == cat.objects and loaded.generated_at == cat.generated_at
    assert "Offline snapshot" in loaded.notes


def test_offline_engine_uses_the_snapshot(offline):
    cat, _ = offline
    assert engine.load_catalog().objects == cat.objects  # "auto" never touches the network


def test_offline_history_uses_the_cache_only(offline, tmp_path, monkeypatch):
    monkeypatch.setattr(spacetrack, "history_path", lambda ids, cache_dir=None: tmp_path / "none.json")
    with pytest.raises(RuntimeError, match="OFFLINE=1"):
        engine.load_catalog("spacetrack_history", norad_ids=[24946],
                            as_of=datetime(2009, 2, 9, tzinfo=timezone.utc))


def test_offline_without_snapshot_is_503(offline, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "SNAPSHOT_DIR", tmp_path / "missing")
    monkeypatch.setattr(main, "live_catalog", main._LiveCatalog())
    resp = TestClient(main.app).get("/api/catalog?asset_id=25544")
    assert resp.status_code == 503 and resp.json()["error"]["code"] == "CATALOG_UNAVAILABLE"
    assert "orbitshield.data.snapshot" in resp.json()["error"]["message"]


def test_offline_api_serves_the_snapshot(offline, monkeypatch):
    cat, _ = offline
    monkeypatch.setattr(main, "live_catalog", main._LiveCatalog())
    body = TestClient(main.app).get("/api/catalog?asset_id=25544").json()
    assert body["count"] == cat.count and "Offline snapshot" in body["notes"]

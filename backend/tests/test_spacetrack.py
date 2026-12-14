"""M1.1b Space-Track source: mocked HTTP and fake credentials only, no network."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from orbitshield import engine
from orbitshield.data import spacetrack
from orbitshield.models import Catalog, ObjectType

FIXTURE = Path(__file__).parent / "fixtures" / "sample.tle"
# Fixture epochs: most on 9 Dec 2019, ISS newest on 16 Dec 2019.
NOW = datetime(2020, 1, 10, tzinfo=timezone.utc)
FAKE_USER, FAKE_PASSWORD = "test-user", "not-a-real-password"
TYPES = {25544: "PAYLOAD", 90001: "DEBRIS", 90003: "ROCKET BODY", 90004: "TBA", 90005: "DEBRIS", 90006: "PAYLOAD"}


def gp_json():
    """The fixture TLEs as Space-Track GP JSON rows (incl. the bad-checksum one and ISS duplicates)."""
    lines = FIXTURE.read_text().splitlines()
    rows, i = [], 0
    while i < len(lines):
        name = None if lines[i].startswith("1 ") else lines[i]
        i += 0 if name is None else 1
        l1, l2 = lines[i], lines[i + 1]
        i += 2
        norad = int(l1[2:7])
        rows.append({"NORAD_CAT_ID": str(norad), "OBJECT_NAME": name, "OBJECT_TYPE": TYPES[norad],
                     "TLE_LINE1": l1, "TLE_LINE2": l2})
    return json.dumps(rows)


def load(tmp_path, fetch):
    return spacetrack.load_catalog(now=NOW, fetch=fetch, cache_dir=tmp_path)


def test_parse_types_dedup_malformed_stale(tmp_path):
    calls = []
    cat = load(tmp_path, lambda url: calls.append(url) or gp_json())
    Catalog.model_validate(cat.model_dump())
    objs = {o.norad_id: o for o in cat.objects}
    assert sorted(objs) == [25544, 90001, 90003, 90004, 90006]  # 90005 malformed
    assert objs[90001].object_type == ObjectType.DEBRIS
    assert objs[90003].object_type == ObjectType.ROCKET_BODY
    assert objs[90004].object_type == ObjectType.UNKNOWN  # "TBA"
    assert objs[25544].is_asset and objs[25544].tle_line1[18:32] == "19350.00000000"  # newest epoch wins
    assert objs[25544].object_type == ObjectType.PAYLOAD
    assert "1 malformed" in cat.notes
    assert "4 stale" in cat.notes  # 9 Dec objects are 32 days old; ISS (16 Dec) is 25 days
    assert len(calls) == 1 and "decay_date/null-val/epoch/%3Enow-10" in calls[0]


def test_fresh_cache_skips_download(tmp_path):
    load(tmp_path, lambda url: gp_json())
    calls = []
    load(tmp_path, lambda url: calls.append(url) or gp_json())
    assert calls == []  # cache file was just written, so it is fresh


def test_stale_cache_after_two_hours(tmp_path):
    load(tmp_path, lambda url: gp_json())
    calls = []
    spacetrack.load_catalog(now=datetime.now(timezone.utc) + timedelta(hours=2.1),
                            fetch=lambda url: calls.append(url) or gp_json(), cache_dir=tmp_path)
    assert len(calls) == 1


def test_failure_falls_back_to_cache_without_leaking_password(tmp_path, monkeypatch):
    monkeypatch.setenv("SPACETRACK_PASSWORD", FAKE_PASSWORD)
    load(tmp_path, lambda url: gp_json())
    os.utime(tmp_path / "spacetrack" / "gp.json", (0, 0))  # make the cache old

    def fail(url):
        raise PermissionError("Space-Track login failed: check SPACETRACK_USER / SPACETRACK_PASSWORD in .env")

    cat = load(tmp_path, fail)
    assert cat.count == 5 and "using cached gp.json" in cat.notes
    assert FAKE_PASSWORD not in cat.notes


def test_no_data_raises(tmp_path):
    with pytest.raises(RuntimeError):
        load(tmp_path, lambda url: '{"Login":"Failed"}')


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, login_text, query_text=""):
        self.login_text, self.query_text, self.posts, self.gets = login_text, query_text, [], []

    def post(self, url, data=None, **kw):
        self.posts.append((url, data))
        return FakeResponse(self.login_text)

    def get(self, url, **kw):
        self.gets.append(url)
        return FakeResponse(self.query_text if url == spacetrack.GP_QUERY else "")


@pytest.fixture
def creds(monkeypatch):
    monkeypatch.setenv("SPACETRACK_USER", FAKE_USER)
    monkeypatch.setenv("SPACETRACK_PASSWORD", FAKE_PASSWORD)


def test_download_logs_in_with_post_body_and_logs_out(creds):
    session = FakeSession("", gp_json())
    assert spacetrack.download_gp(spacetrack.GP_QUERY, session) == gp_json()
    (url, data), = session.posts
    assert url == spacetrack.LOGIN_URL and FAKE_PASSWORD not in url
    assert data == {"identity": FAKE_USER, "password": FAKE_PASSWORD}
    assert session.gets == [spacetrack.GP_QUERY, spacetrack.LOGOUT_URL]
    assert FAKE_PASSWORD not in spacetrack.GP_QUERY


def test_failed_login_raises_and_still_logs_out(creds):
    session = FakeSession('{"Login":"Failed"}')
    with pytest.raises(PermissionError) as exc:
        spacetrack.download_gp(spacetrack.GP_QUERY, session)
    assert FAKE_PASSWORD not in str(exc.value)
    assert session.gets == [spacetrack.LOGOUT_URL]


# --- engine source selection ---


class Source:
    """Fake loader: answers from "download" when up, from "cache" when allowed; records each call."""

    def __init__(self, name, used, up=True, cache=True):
        self.name, self.used, self.up, self.cache = name, used, up, cache

    def __call__(self, as_of=None, fetch_allowed=True, stale_ok=True):
        self.used.append((self.name, fetch_allowed, stale_ok))
        if fetch_allowed and self.up:
            return Catalog(source="live", generated_at=NOW, notes=f"{self.name} live", count=0, objects=[])
        if stale_ok and self.cache:
            return Catalog(source="live", generated_at=NOW, notes=f"{self.name} stale cache", count=0, objects=[])
        raise RuntimeError(f"{self.name} down")


@pytest.fixture
def sources(monkeypatch):
    used = []
    fakes = {"spacetrack": Source("spacetrack", used), "celestrak": Source("celestrak", used)}
    monkeypatch.setattr(engine.spacetrack, "load_catalog", fakes["spacetrack"])
    monkeypatch.setattr(engine.celestrak, "load_catalog", fakes["celestrak"])
    return used, fakes


def test_auto_uses_spacetrack_with_credentials(sources, creds):
    used, _ = sources
    assert engine.load_catalog().notes == "spacetrack live" and used == [("spacetrack", True, False)]


def test_auto_falls_back_to_celestrak_without_credentials(sources, monkeypatch):
    used, _ = sources
    monkeypatch.delenv("SPACETRACK_USER", raising=False)
    monkeypatch.delenv("SPACETRACK_PASSWORD", raising=False)
    assert engine.load_catalog().notes == "celestrak live" and used == [("celestrak", True, True)]


def test_auto_spacetrack_down_uses_celestrak(sources, creds):
    used, fakes = sources
    fakes["spacetrack"].up = False
    cat = engine.load_catalog()
    assert cat.notes.startswith("celestrak live Fallback to CelesTrak: Space-Track unavailable (spacetrack down)")
    assert used == [("spacetrack", True, False), ("celestrak", True, False)]


def test_auto_both_down_uses_spacetrack_cache_then_celestrak_cache(sources, creds):
    used, fakes = sources
    fakes["spacetrack"].up = fakes["celestrak"].up = False
    cat = engine.load_catalog()
    assert cat.notes.startswith("spacetrack stale cache Fallback to Space-Track cache:") and "CelesTrak unavailable" in cat.notes
    assert used == [("spacetrack", True, False), ("celestrak", True, False), ("spacetrack", False, True)]  # 1 download try
    used.clear()
    fakes["spacetrack"].cache = False
    assert engine.load_catalog().notes.startswith("celestrak stale cache Fallback to CelesTrak cache:")
    fakes["celestrak"].cache = False
    with pytest.raises(RuntimeError, match="No catalog from any source"):
        engine.load_catalog()


def test_explicit_sources(sources):
    assert engine.load_catalog("spacetrack").notes == "spacetrack live"
    assert engine.load_catalog("celestrak").notes == "celestrak live"


def test_stale_cache_warning_gives_its_age(tmp_path):
    load(tmp_path, lambda url: gp_json())
    t = (NOW - timedelta(hours=30)).timestamp()
    os.utime(tmp_path / "spacetrack" / "gp.json", (t, t))
    cat = spacetrack.load_catalog(now=NOW, fetch=lambda url: 1 / 0, cache_dir=tmp_path)
    assert "using cached gp.json, 30.0 h old (stale)" in cat.notes
    with pytest.raises(RuntimeError):  # fresh-only: a stale cache is refused
        spacetrack.load_catalog(now=NOW, fetch=lambda url: 1 / 0, cache_dir=tmp_path, stale_ok=False)
    calls = []
    cat = spacetrack.load_catalog(now=NOW, fetch=lambda url: calls.append(url), cache_dir=tmp_path, fetch_allowed=False)
    assert calls == [] and "downloads not attempted; using cached gp.json" in cat.notes


@pytest.mark.parametrize("text", ['[{"TLE_LINE1": ""}]', '[{"NORAD_CAT_ID": "1", "TLE_LINE1": "junk", "TLE_LINE2": "junk"}]'])
def test_spacetrack_without_usable_tles_raises(tmp_path, text):
    with pytest.raises(RuntimeError, match="no usable TLEs"):
        load(tmp_path, lambda url: text)


def test_corrupt_spacetrack_cache_raises(tmp_path):
    (tmp_path / "spacetrack").mkdir()
    (tmp_path / "spacetrack" / "gp.json").write_text('[{"TLE_LINE1": "x"')  # truncated, but fresh
    with pytest.raises(RuntimeError, match="unreadable"):
        load(tmp_path, lambda url: gp_json())


# --- M5.4 gp_history (historical replays) ---


class HistoryFetch:
    def __init__(self):
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        return gp_json()


def test_history_downloads_once_then_only_gaps(tmp_path):
    fetch = HistoryFetch()
    as_of = datetime(2019, 12, 12, tzinfo=timezone.utc)  # fixture epochs: 9 Dec (most), ISS up to 16 Dec 2019
    cat = spacetrack.load_history([90001, 25544], as_of, fetch=fetch, cache_dir=tmp_path)
    assert len(fetch.urls) == 1 and "/NORAD_CAT_ID/25544,90001/EPOCH/2019-12-02--2019-12-13/" in fetch.urls[0]
    assert {o.norad_id for o in cat.objects} == {25544, 90001} and cat.generated_at == as_of
    assert all(o.epoch_utc <= as_of for o in cat.objects) and "Downloaded 1 new epoch range" in cat.notes
    again = spacetrack.load_history([25544, 90001], as_of + timedelta(hours=6), fetch=fetch, cache_dir=tmp_path)
    assert len(fetch.urls) == 1 and "Downloaded" not in again.notes  # covered: no query (1 / lifetime)
    later = spacetrack.load_history([25544, 90001], datetime(2019, 12, 17, tzinfo=timezone.utc), fetch=fetch,
                                    cache_dir=tmp_path)
    assert len(fetch.urls) == 2 and "/EPOCH/2019-12-13--2019-12-18/" in fetch.urls[1]  # only the new days
    iss = next(o for o in later.objects if o.norad_id == 25544)
    assert iss.epoch_utc.day == 16  # the newest ISS set by then
    data = json.loads(spacetrack.history_path([25544, 90001], tmp_path).read_text())
    assert data["start"] == "2019-12-02" and data["end"] == "2019-12-18"
    assert len(data["rows"]) == len({r["TLE_LINE1"] for r in data["rows"]})  # no duplicates after the merge
    earlier = spacetrack.load_history([25544, 90001], datetime(2019, 11, 25, tzinfo=timezone.utc), fetch=fetch,
                                      cache_dir=tmp_path)
    assert "/EPOCH/2019-11-15--2019-12-02/" in fetch.urls[2]
    assert earlier.count == 0 and "No element set at or before as_of for: 25544, 90001" in earlier.notes


def test_history_bad_response_and_engine_arguments(tmp_path):
    with pytest.raises(RuntimeError, match="unexpected gp_history response"):
        spacetrack.load_history([25544], NOW, fetch=lambda url: '{"error": "rate limit"}', cache_dir=tmp_path)
    assert not spacetrack.history_path([25544], tmp_path).exists()  # nothing cached
    with pytest.raises(ValueError):
        engine.load_catalog("spacetrack_history", as_of=NOW)
    with pytest.raises(ValueError):
        engine.load_catalog("spacetrack_history", norad_ids=[25544])

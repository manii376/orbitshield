"""M1.1 data ingestion: TLE parsing, object types, de-dup, cache logic, file source. No network."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sgp4.api import Satrec

from orbitshield import engine
from orbitshield.data import celestrak, tle
from orbitshield.models import Catalog, ObjectType, Source

FIXTURE = Path(__file__).parent / "fixtures" / "sample.tle"
AS_OF = datetime(2019, 12, 10, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
SATCAT_CSV = "OBJECT_NAME,OBJECT_ID,NORAD_CAT_ID,OBJECT_TYPE\nMOCKSAT 1 (MOCK),1998-067X,90004,DEB\n"


def by_id(catalog):
    return {o.norad_id: o for o in catalog.objects}


# --- parsing ---


def test_parse_fixture_counts_malformed():
    records, malformed = tle.parse_tle_text(FIXTURE.read_text())
    assert malformed == 1  # the bad-checksum record
    assert sorted({r.norad_id for r in records}) == [25544, 90001, 90003, 90004, 90006]
    assert len(records) == 7  # three ISS versions


def test_parsed_lines_are_valid_for_sgp4():
    for rec in tle.parse_tle_text(FIXTURE.read_text())[0]:
        assert Satrec.twoline2rv(rec.line1, rec.line2).satnum == rec.norad_id


def test_bare_two_line_record_gets_placeholder_name():
    records, _ = tle.parse_tle_text(FIXTURE.read_text())
    assert next(r for r in records if r.norad_id == 90006).name == "NORAD 90006"


def test_space_track_zero_prefixed_names():
    l1, l2 = FIXTURE.read_text().splitlines()[1:3]
    records, malformed = tle.parse_tle_text(f"0 ISS (ZARYA)\n{l1}\n{l2}\n")
    assert malformed == 0 and records[0].name == "ISS (ZARYA)"


@pytest.mark.parametrize("text", ["", "JUST A NAME\n", "NAME\n1 25544U truncated\n"])
def test_garbage_never_crashes(text):
    records, _ = tle.parse_tle_text(text)
    assert records == []


def test_epoch_parsing():
    # 2019 day 343.69339541 = 9 Dec 2019 16:38:29.36 UTC (matches contracts/examples/catalog.json)
    epoch = tle.parse_epoch("19343.69339541")
    assert epoch.isoformat().startswith("2019-12-09T16:38:29")
    assert tle.parse_epoch("57001.00000000").year == 1957
    assert tle.parse_epoch("56001.00000000").year == 2056


def test_alpha5_catalog_numbers():
    assert tle.parse_norad_id("25544") == 25544
    assert tle.parse_norad_id("A0000") == 100000
    assert tle.parse_norad_id("Z9999") == 339999


# Real Space-Track TLE of BABY BIRD, NORAD 100893 (Alpha-5 "A0893"), epoch 13 Dec 2026.
BABY_BIRD = ("1 A0893U 26227L   26347.69482320  .00003189  00000-0  16273-3 0  9998",
             "2 A0893  97.4386  55.9108 0001874  90.6491 269.4958 15.17436286 11060")


def test_alpha5_tle_parses_and_propagates():
    r = tle.parse_record("BABY BIRD", *BABY_BIRD)
    assert r.norad_id == 100893
    sat = Satrec.twoline2rv(*BABY_BIRD)
    assert sat.satnum == 100893 and sat.satnum_str == "A0893"
    err, pos, _ = sat.sgp4(sat.jdsatepoch, sat.jdsatepochF + 1.0)
    assert err == 0 and 6800 < sum(x * x for x in pos) ** 0.5 < 7000  # ~500 km SSO
    cat = tle.build_catalog([r], Source.LIVE, AS_OF)
    assert '"norad_id":100893' in cat.model_dump_json()  # always the full integer in JSON


# --- object types and de-dup ---


def rec(name, group=None, norad_id=1, epoch=AS_OF):
    return tle.TleRecord(norad_id, name, epoch, "", "", group)


@pytest.mark.parametrize("name,group,expected", [
    ("COSMOS 2251 DEB", "cosmos-2251-debris", ObjectType.DEBRIS),
    ("FENGYUN 1C DEB", "active", ObjectType.DEBRIS),
    ("SL-16 R/B", None, ObjectType.ROCKET_BODY),
    ("STARLINK-1007", "active", ObjectType.PAYLOAD),
    ("IRIDIUM 33", "iridium-33-debris", ObjectType.UNKNOWN),
    ("SOMETHING", None, ObjectType.UNKNOWN),
])
def test_name_rules(name, group, expected):
    assert tle.object_type(rec(name, group), {}) == expected


def test_satcat_type_wins_over_name_rules():
    assert tle.object_type(rec("STARLINK-1007", "active"), {1: ObjectType.DEBRIS}) == ObjectType.DEBRIS


def test_dedup_keeps_newest_epoch_and_respects_as_of():
    a, b, c = (rec("X", epoch=AS_OF + timedelta(days=d)) for d in (-2, -1, 3))
    assert tle.latest_per_object([a, c, b]) == [c]
    assert tle.latest_per_object([a, c, b], as_of=AS_OF) == [b]


# --- file source ---


def test_load_file_catalog():
    cat = engine.load_catalog(source="file", path=str(FIXTURE), as_of=AS_OF)
    Catalog.model_validate(cat.model_dump())
    objs = by_id(cat)
    assert cat.source == Source.SCENARIO and cat.count == 5 == len(cat.objects)
    iss = objs[25544]
    assert iss.is_asset and sum(o.is_asset for o in cat.objects) == 1
    assert iss.tle_line1[18:32] == "19343.69339541"  # the 19350 TLE is after as_of
    assert iss.epoch_utc.isoformat() == "2019-12-09T16:38:29+00:00"
    assert iss.tle_age_days == 0.307  # contract example rounds this to 0.31
    assert '"epoch_utc":"2019-12-09T16:38:29.000Z"' in iss.model_dump_json()
    assert objs[90001].object_type == ObjectType.DEBRIS
    assert objs[90003].object_type == ObjectType.ROCKET_BODY
    assert objs[90004].object_type == ObjectType.UNKNOWN  # no group, no SATCAT
    assert "1 malformed" in cat.notes


def test_load_file_without_as_of_keeps_newest():
    cat = engine.load_catalog(source="file", path=str(FIXTURE))
    assert by_id(cat)[25544].tle_line1[18:32] == "19350.00000000"


def test_engine_rejects_bad_arguments():
    with pytest.raises(ValueError):
        engine.load_catalog(source="file")
    with pytest.raises(ValueError):
        engine.load_catalog(source="no-such-source")


# --- CelesTrak cache (fake clock and downloader) ---


class FakeFetch:
    def __init__(self, fail=False, gp_text=None):
        self.calls, self.fail, self.gp_text = [], fail, gp_text

    def __call__(self, url):
        self.calls.append(url)
        if self.fail:
            raise ConnectionError("network down")
        if "satcat" in url:
            return SATCAT_CSV
        return self.gp_text if self.gp_text is not None else FIXTURE.read_text()


def write_cache(cache_dir, age_hours, text=None):
    d = cache_dir / "celestrak"
    d.mkdir(parents=True, exist_ok=True)
    for name, body in [("gp-active.tle", text or FIXTURE.read_text()), ("satcat-active.csv", SATCAT_CSV)]:
        (d / name).write_text(body)
        t = (NOW - timedelta(hours=age_hours)).timestamp()
        os.utime(d / name, (t, t))
    return d


def load(tmp_path, fetch):
    return celestrak.load_catalog(now=NOW, fetch=fetch, cache_dir=tmp_path, groups=["active"])


def test_download_writes_cache_and_uses_satcat(tmp_path):
    fetch = FakeFetch()
    cat = load(tmp_path, fetch)
    assert len(fetch.calls) == 2
    assert (tmp_path / "celestrak" / "gp-active.tle").exists()
    assert cat.source == Source.LIVE and cat.generated_at == NOW
    objs = by_id(cat)
    assert objs[90004].object_type == ObjectType.DEBRIS  # from SATCAT, not the name rule
    assert objs[25544].object_type == ObjectType.PAYLOAD  # name rule, active group
    assert "active 7" in cat.notes and "Malformed TLEs skipped: 1" in cat.notes
    Catalog.model_validate(cat.model_dump())


def test_fresh_cache_is_not_redownloaded(tmp_path):
    write_cache(tmp_path, age_hours=1.9)
    fetch = FakeFetch()
    assert load(tmp_path, fetch).count == 5
    assert fetch.calls == []


def test_stale_cache_is_redownloaded(tmp_path):
    d = write_cache(tmp_path, age_hours=2.1, text="OLD\n")
    fetch = FakeFetch()
    assert load(tmp_path, fetch).count == 5
    assert len(fetch.calls) == 2
    assert (d / "gp-active.tle").read_text() == FIXTURE.read_text()


def test_failed_download_falls_back_to_stale_cache(tmp_path):
    write_cache(tmp_path, age_hours=48)
    cat = load(tmp_path, FakeFetch(fail=True))
    assert cat.count == 5
    assert "using cached gp-active.tle" in cat.notes


def test_error_page_is_not_cached(tmp_path):
    d = write_cache(tmp_path, age_hours=48)
    cat = load(tmp_path, FakeFetch(gp_text="No GP data found"))
    assert cat.count == 5
    assert (d / "gp-active.tle").read_text() == FIXTURE.read_text()


def test_no_data_at_all_raises(tmp_path):
    with pytest.raises(RuntimeError):
        load(tmp_path, FakeFetch(fail=True))

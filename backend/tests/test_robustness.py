"""M5.1 robustness: degradation parameters and bad inputs. No network."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from orbitshield import engine
from orbitshield.data.degrade import degrade, offset_km
from orbitshield.data.tle import load_file, parse_tle_text
from orbitshield.models import Catalog, RiskLevel, Source
from orbitshield.risk.assess import assess_all, state_at
from orbitshield.screening import screen
from test_screening import PLANTED_ID, _jd_to_dt, mix, planted  # noqa: F401 (fixtures)


def test_no_degradation_is_the_same_catalog(mix):  # noqa: F811
    cat = Catalog(source=Source.SCENARIO, generated_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
                  count=len(mix), objects=list(mix.values()))
    assert degrade(cat, 25544) is cat
    with pytest.raises(ValueError):
        degrade(cat, 25544, drop_fraction=1.5)
    with pytest.raises(ValueError):
        degrade(cat, 25544, noise_km=-1)


def big_catalog(mix, n=400):  # noqa: F811
    """The mix plus n copies of one TLE under made-up IDs 70000.. (only the drop/noise draws matter here)."""
    base = mix[25544]
    extra = [base.model_copy(update={"norad_id": 70000 + i, "is_asset": False}) for i in range(n)]
    objs = list(mix.values()) + extra
    return Catalog(source=Source.SCENARIO, generated_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
                   count=len(objs), objects=objs)


def test_drop_is_seeded_nested_and_spares_the_asset(mix):  # noqa: F811
    cat = big_catalog(mix)
    d1, d3 = degrade(cat, 25544, drop_fraction=0.1), degrade(cat, 25544, drop_fraction=0.3)
    ids1, ids3 = {o.norad_id for o in d1.objects}, {o.norad_id for o in d3.objects}
    assert 25544 in ids1 and 25544 in ids3 and ids3 < ids1  # nested: dropped at 0.1 -> dropped at 0.3
    assert abs((cat.count - d1.count) / cat.count - 0.1) < 0.05 and abs((cat.count - d3.count) / cat.count - 0.3) < 0.07
    assert {o.norad_id for o in degrade(cat, 25544, drop_fraction=0.1).objects} == ids1  # same seed, same drops
    assert d1.count == len(d1.objects) and d1._degradation == (0.0, 0.0, 0.1)
    assert degrade(cat, 70003, drop_fraction=1.0).count == 1  # only the asset is left
    assert "objects dropped (0.1)" in d1.notes


def test_noise_is_seeded_gaussian_and_never_on_the_asset(mix):  # noqa: F811
    cat = big_catalog(mix)
    d = degrade(cat, 25544, noise_km=2.0)
    by = {o.norad_id: o for o in d.objects}
    assert np.all(offset_km(by[25544]) == 0) and by[25544]._noise_km == 0.0
    offs = np.array([offset_km(o) for o in d.objects if o.norad_id != 25544])
    assert abs(offs.std() - 2.0) < 0.15 and abs(offs.mean()) < 0.2  # ~1,200 draws of N(0, 2²)
    assert all(o._noise_km == 2.0 for o in d.objects if o.norad_id != 25544)
    again = {o.norad_id: o for o in degrade(cat, 25544, noise_km=2.0).objects}
    assert all(np.array_equal(offset_km(o), offset_km(again[o.norad_id])) for o in d.objects)
    assert d.model_dump(exclude={"notes"}) == cat.model_dump(exclude={"notes"})  # private: objects JSON unchanged


def test_age_offset_and_noise_reach_the_states(mix):  # noqa: F811
    cat = big_catalog(mix, n=0)
    t = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    d = degrade(cat, 25544, age_offset_days=3.0, noise_km=1.0)
    clean, aged = state_at(mix[25544], t), state_at(next(o for o in d.objects if o.norad_id == 25544), t)
    assert aged.age == pytest.approx(clean.age + 3.0) and np.array_equal(aged.r, clean.r) and aged.noise == 0
    other = next(o for o in d.objects if o.norad_id != 25544)
    s_clean, s_noisy = state_at(mix[other.norad_id], t), state_at(other, t)
    assert np.allclose(s_noisy.r - s_clean.r, offset_km(other)) and s_noisy.noise == 1.0


def test_degradation_changes_pc_and_confidence_the_right_way(planted):  # noqa: F811
    catalog, jd_c, _, _ = planted
    start = _jd_to_dt(jd_c - 0.5 / 24).replace(microsecond=0)
    out = {}
    for age, noise in [(0, 0), (3, 0), (0, 0.5)]:
        res = engine.run_pipeline(25544, start, days=1 / 24, catalog=catalog, age_offset_days=age, noise_km=noise)
        assert res.degradation.age_offset_days == age and res.degradation.noise_km == noise
        out[(age, noise)] = next(c for c in res.conjunctions if c.secondary.norad_id == PLANTED_ID)
    clean, aged, noisy = out[(0, 0)], out[(3, 0)], out[(0, 0.5)]
    assert aged.confidence < clean.confidence and noisy.confidence < clean.confidence
    assert aged.miss_distance_km == clean.miss_distance_km  # ages change the covariance, not the geometry
    assert aged.encounter_plane.sigma_major_km > clean.encounter_plane.sigma_major_km
    assert noisy.miss_distance_km != clean.miss_distance_km  # the secondary moved
    assert noisy.encounter_plane.sigma_minor_km >= 0.5  # inflated by the noise on every axis


def test_dropped_objects_are_not_screened(planted):  # noqa: F811
    catalog, jd_c, _, _ = planted
    start = _jd_to_dt(jd_c - 0.5 / 24).replace(microsecond=0)
    res = engine.run_pipeline(25544, start, days=1 / 24, catalog=catalog, drop_fraction=1.0)
    assert res.conjunctions == [] and res.degradation.drop_fraction == 1.0


# --- bad inputs ---


@pytest.mark.parametrize("text", ["", "\n\n", "garbage\nmore garbage", "1 25544U\n2 25544"])
def test_empty_or_malformed_tle_data(tmp_path, text):
    assert parse_tle_text(text)[0] == []
    f = tmp_path / "bad.tle"
    f.write_text(text, encoding="utf-8")
    cat = load_file(f)
    assert cat.count == 0 and cat.objects == []
    with pytest.raises(ValueError, match="No TLE for NORAD 25544"):  # API: 404 ASSET_NOT_FOUND
        engine.screen_asset(cat, 25544, datetime(2026, 12, 14, tzinfo=timezone.utc), days=0.1)


def test_unknown_asset_raises(mix):  # noqa: F811
    cat = big_catalog(mix, n=0)
    with pytest.raises(ValueError, match="No TLE for NORAD 1"):
        engine.run_pipeline(1, datetime(2026, 12, 14, tzinfo=timezone.utc), days=0.1, catalog=cat)


def test_catalog_with_only_the_asset(mix):  # noqa: F811
    cat = Catalog(source=Source.SCENARIO, generated_at=datetime(2026, 12, 14, tzinfo=timezone.utc), count=1,
                  objects=[mix[25544]])
    res = engine.run_pipeline(25544, datetime(2026, 12, 14, tzinfo=timezone.utc), days=0.1, catalog=cat)
    assert res.conjunctions == [] and "Screened 0 of 1 objects" in res.notes


def test_nan_states_never_form_a_conjunction(mix):  # noqa: F811
    """A decayed TLE (huge drag, SGP4 fails a few hours in) yields NaN samples; screening carries on."""
    iss = mix[25544]
    l1 = iss.tle_line1[:53] + "99999-0" + iss.tle_line1[60:68]
    l1 += str(sum(int(c) if c.isdigit() else (c == "-") for c in l1[:68]) % 10)
    doomed = iss.model_copy(update={"norad_id": 99999, "is_asset": False, "name": "DOOMED",
                                    "tle_line1": l1[:2] + "99999" + l1[7:68] + l1[68],
                                    "tle_line2": iss.tle_line2[:2] + "99999" + iss.tle_line2[7:]})
    cat = Catalog(source=Source.SCENARIO, generated_at=datetime(2026, 12, 14, tzinfo=timezone.utc), count=3,
                  objects=[iss, doomed, mix[next(k for k in mix if k != 25544)]])
    found = engine.screen_asset(cat, 25544, datetime(2026, 12, 14, 12, tzinfo=timezone.utc), days=2)
    assert all(np.isfinite(c.miss_distance_km) for c in found)


def test_assess_all_keeps_unassessable_conjunctions(planted, monkeypatch):  # noqa: F811
    catalog, jd_c, _, _ = planted
    start = _jd_to_dt(jd_c - 0.5 / 24).replace(microsecond=0)
    result = screen.conjunction_list(catalog, 25544, start, days=1 / 24)[0]

    def boom(obj, t):
        raise ValueError("SGP4 error 6 (decayed)")

    monkeypatch.setattr("orbitshield.risk.assess.state_at", boom)
    out = assess_all(result, catalog)
    assert all(c.pc is None and c.risk_level == RiskLevel.UNASSESSED for c in out.conjunctions)
    assert "Not assessed (SGP4 failed at TCA)" in out.notes

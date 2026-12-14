"""M2.1-M2.3 screening: prefilter, core closest-approach maths, planted conjunction end to end. No network."""

from datetime import datetime, timedelta, timezone
from math import pi
from pathlib import Path

import numpy as np
import pytest
from sgp4 import exporter
from sgp4.api import WGS72, Satrec

from orbitshield import engine
from orbitshield.data.tle import load_file
from orbitshield.models import Catalog, CatalogObject, ConjunctionList, ObjectType, RiskLevel, Source
from orbitshield.screening.core import screen_trajectories
from orbitshield.screening.prefilter import altitude_band, prefilter
from orbitshield.screening import screen
from orbitshield.screening.screen import conjunction_list

MIX = Path(__file__).parent / "fixtures" / "celestrak_mix.tle"  # ISS, FLTSATCOM 8 (GEO), MERIDIAN 7, COSMOS 2251


@pytest.fixture(scope="module")
def mix():
    return {o.norad_id: o for o in load_file(MIX, as_of=datetime(2026, 12, 14, 12, tzinfo=timezone.utc)).objects}


# --- M2.1 prefilter ---


def test_altitude_band_iss(mix):
    band = altitude_band(mix[25544])
    assert 400 < band.perigee_km < band.apogee_km < 440


def test_prefilter_keeps_only_overlapping_bands(mix):
    iss, others = mix[25544], list(mix.values())
    kept = {o.norad_id for o in prefilter(others, iss)}
    assert 25544 not in kept  # never the asset itself
    assert 20253 not in kept  # GEO
    assert 22675 not in kept  # COSMOS 2251 at ~780 km
    meridian = altitude_band(mix[40296])  # Molniya: kept only if its perigee dips into ISS band + 50 km
    assert (40296 in kept) == (meridian.perigee_km <= altitude_band(iss).apogee_km + 50)
    assert {o.norad_id for o in prefilter(others, iss, margin_km=1e6)} == set(mix) - {25544}


def test_prefilter_skips_unusable_tles(mix):
    junk = mix[22675].model_copy(update={"norad_id": 90020, "tle_line1": "1 " + "x" * 67, "tle_line2": "2 " + "y" * 67})
    assert prefilter([junk], mix[25544], margin_km=1e6) == []


# --- M2.2/M2.3 core maths on analytic circular orbits ---

R, W = 7000.0, 2 * pi / 5800.0  # km, rad/s (shared angular rate: the two minima repeat every half orbit)
T0 = 1234.567  # s, time both objects reach the x axis


def equatorial(t):
    a = W * (t - T0)
    return np.stack([R * np.cos(a), R * np.sin(a), 0 * a], -1), np.stack([-R * W * np.sin(a), R * W * np.cos(a), 0 * a], -1)


def polar(d):
    """Circular polar orbit of radius R + d that passes the equatorial object at T0 at distance d."""
    def f(t):
        a, rr = W * (t - T0), R + d
        return (np.stack([rr * np.cos(a), 0 * a, rr * np.sin(a)], -1),
                np.stack([-rr * W * np.sin(a), 0 * a, rr * W * np.cos(a)], -1))
    return f


def run(cands, t_end=3000.0, exact=True, report_km=5.0):
    times = np.arange(0.0, t_end + 1, 60.0)
    ra, va = equatorial(times)
    rc = np.stack([c(times)[0] for c in cands])
    vc = np.stack([c(times)[1] for c in cands])

    def state_fn(i, s):
        (r1, v1), (r0, v0) = cands[i](np.array(s)), equatorial(np.array(s))
        return r1 - r0, v1 - v0

    return screen_trajectories(times, (ra, va), (rc, vc), list(range(len(cands))), report_km,
                               state_fn if exact else None)


@pytest.mark.parametrize("exact", [True, False], ids=["exact-state", "hermite"])
def test_known_crossing_found_precisely(exact):
    (e,) = run([polar(0.3)], exact=exact)
    assert abs(e.tca_s - T0) < 0.1
    assert abs(e.miss_km - 0.3) < 1e-3  # 1 m
    assert abs(e.rel_speed_kms - np.sqrt(2) * R * W) < 1e-3


def test_no_minimum_no_event():
    # Same plane, half an orbit apart: constant 2R range, range-rate never changes sign.
    opposite = lambda t: tuple(-x for x in equatorial(t))  # noqa: E731
    assert run([opposite]) == []
    assert run([polar(100.0)]) == []  # a minimum, but 100 km away


def test_two_minima_two_events():
    events = run([polar(0.3)], t_end=6000.0)  # meets at T0 and T0 + half an orbit
    assert [round(e.tca_s, 1) for e in events] == [round(T0, 1), round(T0 + pi / W, 1)]


def test_report_threshold_edge():
    assert run([polar(5.01)]) == []
    assert len(run([polar(4.99)])) == 1


def test_nan_samples_do_not_crash():
    nan = lambda t: tuple(np.full(np.shape(x), np.nan) for x in equatorial(t))  # noqa: E731
    assert [e.norad_id for e in run([nan, polar(0.3)])] == [1]


# --- M2.3 end to end: a planted secondary built with sgp4init ---

PLANTED_ID = 90010  # mock ID, as in the contract examples


def _jd_to_dt(jd: float) -> datetime:
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(days=jd - 2440587.5)


def _planted(asset: Satrec, jd_c: float, offset_km: float):
    """TLE for a 98°-inclined object that passes the asset at jd_c, offset_km radially.

    SGP4 elements are mean elements, so the position at jd_c is matched by Newton iteration on
    (RAAN, mean anomaly, mean motion) through a TLE round trip (the TLE is what gets screened).
    """
    _, r_a, _ = asset.sgp4(jd_c, 0.0)
    r_a = np.array(r_a)
    target = r_a + offset_km * r_a / np.linalg.norm(r_a)
    epoch = asset.jdsatepoch + asset.jdsatepochF
    inc, ecc = np.radians(98.0), 0.0005
    rhat = target / np.linalg.norm(target)
    u = np.arcsin(rhat[2] / np.sin(inc))
    raan = np.arctan2(rhat[1], rhat[0]) - np.arctan2(np.sin(u) * np.cos(inc), np.cos(u))
    p = np.array([raan, u - asset.no_kozai * (jd_c - epoch) * 1440.0, asset.no_kozai])

    def build(p):
        s = Satrec()
        s.sgp4init(WGS72, "i", PLANTED_ID, epoch - 2433281.5, 0.0, 0.0, 0.0, ecc, 0.0, inc,
                   p[1] % (2 * pi), p[2], p[0] % (2 * pi))
        l1, l2 = exporter.export_tle(s)
        return Satrec.twoline2rv(l1, l2), l1, l2

    def miss(p):
        return np.array(build(p)[0].sgp4(jd_c, 0.0)[1]) - target

    for _ in range(10):
        f = miss(p)
        if np.linalg.norm(f) < 0.02:
            break
        steps = np.array([1e-4, 1e-4, 1e-7])
        jac = np.stack([(miss(p + np.eye(3)[k] * steps[k]) - f) / steps[k] for k in range(3)], axis=1)
        p = p + np.linalg.lstsq(jac, -f, rcond=None)[0]
    return build(p)


def _truth(a: Satrec, b: Satrec, jd_c: float) -> tuple[float, float]:
    """Brute force: 0.1 s scan over ±60 s, then a 1 ms scan around the best sample. Returns (jd, miss km)."""
    for half, step in [(60.0, 0.1), (0.1, 0.001)]:
        offs = np.arange(-half, half + step / 2, step)
        fr = offs / 86400.0
        jd = np.full_like(fr, jd_c)
        d = np.linalg.norm(np.array(b.sgp4_array(jd, fr)[1]) - np.array(a.sgp4_array(jd, fr)[1]), axis=1)
        jd_c = jd_c + offs[np.argmin(d)] / 86400.0
    return jd_c, float(d.min())


@pytest.fixture(scope="module")
def planted(mix):
    """Catalog with a secondary planted 1 km from the ISS ~7 h after its TLE epoch; (catalog, jd_c, truth jd, miss)."""
    iss = mix[25544]
    a = Satrec.twoline2rv(iss.tle_line1, iss.tle_line2)
    jd_c = a.jdsatepoch + a.jdsatepochF + 0.3  # ~7 h after the TLE epoch
    b, l1, l2 = _planted(a, jd_c, offset_km=1.0)
    jd_truth, miss_truth = _truth(a, b, jd_c)
    obj = iss.model_copy(update={"norad_id": PLANTED_ID, "name": "PLANTED (MOCK)", "object_type": ObjectType.DEBRIS,
                                 "is_asset": False, "tle_line1": l1, "tle_line2": l2})
    others = [o for o in mix.values() if o.norad_id != 25544]
    catalog = Catalog(source=Source.SCENARIO, generated_at=_jd_to_dt(jd_c), count=len(mix) + 1,
                      objects=[iss, obj, *others])
    return catalog, jd_c, jd_truth, miss_truth


def test_planted_conjunction_end_to_end(planted):
    catalog, jd_c, jd_truth, miss_truth = planted
    assert miss_truth < 5.0
    start = _jd_to_dt(jd_c - 0.5 / 24).replace(microsecond=0)
    found = [c for c in engine.screen_asset(catalog, 25544, start, days=1 / 24) if c.secondary.norad_id == PLANTED_ID]

    assert len(found) == 1
    c = found[0]
    assert abs((c.tca_utc - _jd_to_dt(jd_truth)).total_seconds()) < 1.0
    assert abs(c.miss_distance_km - miss_truth) < 0.010
    assert c.relative_speed_kms > 10  # 51.6° vs 98° planes: a fast crossing
    assert c.id == f"25544-{PLANTED_ID}-{c.tca_utc:%Y%m%dT%H%M%SZ}"
    assert c.pc is None and c.pc_method == "pending" and c.risk_level == RiskLevel.UNASSESSED
    assert c.encounter_plane is None and c.briefing is None and c.confidence is None
    assert c.secondary.object_type == ObjectType.DEBRIS and c.primary.norad_id == 25544
    assert abs(c.hours_to_tca - (c.tca_utc - start).total_seconds() / 3600) < 1e-3

    result, stats, degraded = conjunction_list(catalog, 25544, start, days=1 / 24, noise_km=0.5)
    ConjunctionList.model_validate(result.model_dump())
    assert result.degradation.noise_km == 0.5 and result.asset.norad_id == 25544
    assert degraded._degradation == (0.0, 0.5, 0.0) and "Degraded for the robustness lab" in result.notes
    assert stats.candidates >= 1 and PLANTED_ID in {x.secondary.norad_id for x in result.conjunctions}


@pytest.mark.parametrize("before_s,after_s,found", [
    (3610.0, 10.0, True),  # window 3620 s (60.3 steps): TCA after the last whole step, missed before M-008
    (10.0, 3600.0, True),  # TCA 10 s after the window start
    (-20.0, 3600.0, False),  # TCA 20 s before the window start: bracket found, but outside, not reported
    (3600.0, -20.0, False),  # TCA 20 s after the window end
])
def test_window_edges(planted, before_s, after_s, found):
    catalog, _, jd_truth, _ = planted
    tca = _jd_to_dt(jd_truth)
    start = tca - timedelta(seconds=before_s)
    days = (before_s + after_s) / 86400
    hits = [c for c in engine.screen_asset(catalog, 25544, start, days=days) if c.secondary.norad_id == PLANTED_ID]
    assert len(hits) == int(found)
    if found:
        assert abs((hits[0].tca_utc - tca).total_seconds()) < 1.0
        assert abs(hits[0].hours_to_tca - before_s / 3600) < 1e-3


def test_assess_planted_conjunction(planted):
    catalog, jd_c, _, _ = planted
    start = _jd_to_dt(jd_c - 0.5 / 24).replace(microsecond=0)
    c = next(c for c in engine.screen_asset(catalog, 25544, start, days=1 / 24) if c.secondary.norad_id == PLANTED_ID)
    a = engine.assess(c, catalog)
    assert a.pc_method == "foster2d" and 0 < a.pc < 1
    ep = a.encounter_plane
    assert abs(ep.miss_x_km - c.miss_distance_km) < 1e-3 and abs(ep.miss_z_km) < 1e-3  # CARA frame: miss along x
    assert ep.sigma_major_km >= ep.sigma_minor_km > 0 and -90 <= ep.angle_deg < 90 and ep.hbr_km == 0.02
    assert a.risk_level != RiskLevel.UNASSESSED and 0 <= a.risk_score <= 100
    assert (a.pc_mc is None) == (a.pc < 1e-6)  # MC runs whenever Pc >= 1e-6 (M-009)
    assert 0 < a.confidence <= 1 and a.briefing.startswith(f"{a.risk_level.value} risk: PLANTED")
    assert a.id == c.id and a.miss_distance_km == c.miss_distance_km

    result = engine.run_pipeline(25544, start, days=1 / 24, catalog=catalog)
    ConjunctionList.model_validate(result.model_dump())
    assert all(x.pc_method == "foster2d" for x in result.conjunctions) and "Foster 2D" in result.notes


def test_unknown_asset_raises(mix):
    catalog = Catalog(source=Source.SCENARIO, generated_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
                      count=1, objects=[mix[25544]])
    with pytest.raises(ValueError):
        engine.screen_asset(catalog, 12345, datetime(2026, 12, 14, tzinfo=timezone.utc), days=0.01)


def test_parallel_screen_is_identical_to_serial(planted):
    """M5.3: chunks screened in worker processes give exactly the serial result (events and near cache)."""
    catalog, jd_c, _, _ = planted
    sec = next(o for o in catalog.objects if o.norad_id == PLANTED_ID)
    copies = [sec.model_copy(update={"norad_id": 80000 + i}) for i in range(20)]  # 21 candidates, 3 chunks
    catalog = catalog.model_copy(update={"objects": catalog.objects + copies, "count": catalog.count + 20})
    start = _jd_to_dt(jd_c - 3 / 24).replace(microsecond=0)
    serial, s_stats = screen.screen(catalog, 25544, start, days=0.5, chunk=7, workers=1)
    near_serial = screen.near_cache(25544)
    parallel, p_stats = screen.screen(catalog, 25544, start, days=0.5, chunk=7, workers=3)
    near_parallel = screen.near_cache(25544)
    assert s_stats.workers == 1 and p_stats.workers == 3
    assert [c.model_dump() for c in parallel] == [c.model_dump() for c in serial] and serial
    for k in ("obj_idx", "t_idx", "r", "v"):
        assert np.array_equal(getattr(near_parallel, k), getattr(near_serial, k))
    assert [o.norad_id for o in near_parallel.objects] == [o.norad_id for o in near_serial.objects]


def test_worker_failure_falls_back_to_serial(planted, monkeypatch):
    from orbitshield.screening import workers
    catalog, jd_c, _, _ = planted
    start = _jd_to_dt(jd_c - 3 / 24).replace(microsecond=0)

    def broken(self, tasks):
        raise workers.WorkerError("worker 1: died")

    monkeypatch.setattr(workers._Pool, "map", broken)
    found, stats = screen.screen(catalog, 25544, start, days=0.5, chunk=7, workers=3)
    assert stats.workers == 1 and PLANTED_ID in {c.secondary.norad_id for c in found}

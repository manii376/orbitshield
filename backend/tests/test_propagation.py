"""M1.2 propagation: agreement with Skyfield, error handling, chunking. No network."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
from skyfield.api import EarthSatellite, load
from skyfield.framelib import itrs

from orbitshield.data.tle import load_file
from orbitshield.models import CatalogObject, ObjectType
from orbitshield.propagation.sgp4_batch import propagate, time_grid

# Real CelesTrak TLEs (epochs ~14 Dec 2026): ISS (LEO), FLTSATCOM 8 (near-GEO, deep-space SGP4),
# MERIDIAN 7 (Molniya, e = 0.66), COSMOS 2251 (LEO).
MIX = Path(__file__).parent / "fixtures" / "celestrak_mix.tle"
START = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)

# Last TLE of GOCE before re-entry (Skyfield docs): valid only ~9-12 Nov 2013.
GOCE = ("1 34602U 09013A   13314.96046236  .14220718  20669-5  50412-4 0   930",
        "2 34602 096.5717 344.5256 0009826 296.2811 064.0942 16.58673376272979")


@pytest.fixture(scope="module")
def objects():
    return load_file(MIX, as_of=START).objects


def obj(norad_id, l1, l2):
    return CatalogObject(norad_id=norad_id, name="X", object_type=ObjectType.PAYLOAD, is_asset=False,
                         epoch_utc=START, tle_age_days=0.0, tle_line1=l1, tle_line2=l2)


def test_time_grid_default_is_7_days_at_60_s():
    grid = time_grid(START)
    assert len(grid) == 7 * 1440 + 1
    assert grid[0] == np.datetime64("2026-12-14T12:00:00") and grid[-1] == np.datetime64("2026-12-21T12:00:00")


def test_matches_skyfield_itrs_to_metre_level(objects):
    times = time_grid(START, days=2, step_s=6 * 3600 + 17)  # 9 irregular times over 2 days
    eph = propagate(objects, times)
    ts = load.timescale()
    t = ts.from_datetimes([x.astype(datetime).replace(tzinfo=timezone.utc) for x in times])
    assert eph.ok.all()
    for i, o in enumerate(objects):
        r, v = EarthSatellite(o.tle_line1, o.tle_line2, o.name, ts).at(t).frame_xyz_and_velocity(itrs)
        np.testing.assert_allclose(eph.r_ecef[i], r.km.T, atol=1e-3)  # 1 m
        np.testing.assert_allclose(eph.v_ecef[i], v.km_per_s.T, atol=1e-6)  # 1 mm/s
        # TEME vs Skyfield's raw SGP4 output too
        sat = EarthSatellite(o.tle_line1, o.tle_line2, o.name, ts)
        e, r_teme, _ = sat.model.sgp4_array(*_jd(times))
        np.testing.assert_allclose(eph.r_teme[i], r_teme, atol=1e-9)


def _jd(times):
    days = times.astype("datetime64[D]")
    return 2440587.5 + days.astype(np.int64), (times - days) / np.timedelta64(1, "D")


def test_ecef_distance_from_earth_centre_is_preserved(objects):
    eph = propagate(objects, time_grid(START, days=1, step_s=600))
    np.testing.assert_allclose(np.linalg.norm(eph.r_ecef, axis=2), np.linalg.norm(eph.r_teme, axis=2), rtol=1e-12)


def test_sgp4_errors_become_nan_and_never_crash(objects):
    goce = obj(34602, *GOCE)
    broken = obj(99999, "1 " + "x" * 67, "2 " + "y" * 67)  # sgp4 flags it (error 2) instead of raising
    times = np.array(["2013-11-09T00:00", "2013-11-10T12:00", "2013-11-13T00:00"], dtype="datetime64[ms]")
    eph = propagate([goce, broken], times)
    assert eph.error[0].tolist() == [1, 0, 6]  # eccentricity out of range, ok, decayed
    assert np.isnan(eph.r_ecef[0, 0]).all() and np.isnan(eph.v_teme[0, 2]).all()
    assert np.isfinite(eph.r_ecef[0, 1]).all()
    assert (eph.error[1] == 2).all()
    assert np.isnan(eph.r_ecef[1]).all()
    assert eph.error_counts() == {"mean eccentricity is outside the range 0.0 to 1.0": 1,
                                  "nm is less than zero": 1}


def test_chunked_equals_unchunked(objects):
    times = time_grid(START, days=0.5, step_s=60)
    whole = propagate(objects, times, chunk_objects=10_000, chunk_times=100_000)
    small = propagate(objects, times, chunk_objects=1, chunk_times=37)
    for name in ("r_teme", "v_teme", "error"):  # SGP4 itself: bit-identical
        np.testing.assert_array_equal(getattr(whole, name), getattr(small, name))
    for name in ("r_ecef", "v_ecef"):  # Skyfield's rotation can differ by 1 ulp with array length
        np.testing.assert_allclose(getattr(whole, name), getattr(small, name), rtol=1e-13, atol=1e-11)


def test_subset_propagation(objects):
    times = time_grid(START, days=0.1)
    full = propagate(objects, times)
    sub = propagate([objects[2]], times)
    assert sub.norad_ids.tolist() == [objects[2].norad_id]
    np.testing.assert_array_equal(sub.r_ecef[0], full.r_ecef[2])


def test_empty_subset():
    eph = propagate([], time_grid(START, days=0.01))
    assert eph.r_ecef.shape == (0, len(eph.times), 3)

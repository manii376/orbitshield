"""M3.1-M3.2 uncertainty model and calibration. No network."""

import json

import numpy as np
import pytest

from orbitshield import config
from orbitshield.uncertainty import calibrate, model


def test_sigmas_grow_with_age_and_negative_age_is_zero():
    p0, v0 = model.sigmas(0.0, 500.0)
    assert np.allclose(model.sigmas(-3.0, 500.0)[0], p0) and np.allclose(model.sigmas(-3.0, 500.0)[1], v0)
    ages = [0.0, 1.0, 3.0, 7.0]
    per_age = np.array([model.sigmas(a, 500.0)[0] for a in ages])
    assert (np.diff(per_age, axis=0) > 0).all()
    assert per_age[-1, 1] == per_age[-1].max()  # in-track grows fastest


def test_regimes_split_at_boundary_and_differ():
    params = model.load_params()
    b = params["regime_boundary_perigee_km"]
    assert model.regime(b - 1) == "low" and model.regime(b) == "high"
    assert not np.allclose(model.sigmas(3.0, b - 1)[0], model.sigmas(3.0, b)[0])


def test_calibration_file_is_loaded_with_counts():
    params = model.load_params()
    assert params is not model.PLACEHOLDER_PARAMS
    for reg in params["regimes"].values():
        assert reg["objects"] >= 100 and reg["pairs"] > 1000
        for axis in model.AXES + model.VEL_AXES:
            assert len(reg[axis]) == 3 and min(reg[axis]) >= 0


def test_placeholders_when_calibration_missing(tmp_path):
    assert model.load_params(tmp_path / "missing.json") is model.PLACEHOLDER_PARAMS


def test_covariance_rotates_ric_to_inertial():
    r, v = np.array([7000.0, 0, 0]), np.array([0, 7.5, 0])  # R = x, I = y, C = z
    params = model.PLACEHOLDER_PARAMS
    cov = model.position_covariance(r, v, 2.0, 500.0, params)
    s = model.sigmas(2.0, 500.0, params)[0]
    assert np.allclose(cov, np.diag(s ** 2))
    # Same object rotated by 90° about z: radial is now y, in-track -x.
    rot = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
    cov2 = model.position_covariance(rot @ r, rot @ v, 2.0, 500.0, params)
    assert np.allclose(cov2, rot @ np.diag(s ** 2) @ rot.T)


def test_fit_recovers_known_growth():
    rng = np.random.default_rng(1)
    age = rng.uniform(0, 10, 200_000)
    true = {"radial": (0.05, 0.04, 0.0), "in_track": (0.1, 0.2, 0.3), "cross_track": (0.02, 0.05, 0.001)}
    err = np.zeros((len(age), 7))
    err[:, 0] = age
    for col, axis in enumerate(model.AXES, start=1):
        a, b, c = true[axis]
        err[:, col] = rng.normal(0, a + b * age + c * age ** 2)
    err[:, 4:] = rng.normal(0, 1e-4, (len(age), 3))
    bins = calibrate.bin_rms(err)
    for axis, coeffs in true.items():
        fitted = calibrate.fit(bins, axis)
        for t in (1, 3, 7):
            want = np.polyval(coeffs[::-1], t)
            # the 5-sigma MAD cut and the 0.5-day bin width bias the RMS by a few %
            assert np.polyval(fitted[::-1], t) == pytest.approx(want, rel=0.08)


def test_history_queries_once_then_uses_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_CACHE_DIR", tmp_path)
    urls = []
    row = {"NORAD_CAT_ID": "25544", "EPOCH": "x", "TLE_LINE1": "1", "TLE_LINE2": "2"}

    def fetch(url):
        urls.append(url)
        return json.dumps([row])

    now = calibrate.datetime(2026, 12, 14, tzinfo=calibrate.timezone.utc)
    first = calibrate.history("low", [25544, 100893], now, fetch)
    again = calibrate.history("low", None, now, fetch)
    assert len(urls) == 1 and first == again and first["rows"] == [row]
    assert "/class/gp_history/NORAD_CAT_ID/25544,100893/EPOCH/2026-11-14--2026-12-15/" in urls[0]


def test_pair_errors_zero_for_identical_tles():
    l1 = "1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991"
    l2 = "2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482"
    assert calibrate.pair_errors([{"NORAD_CAT_ID": "25544", "TLE_LINE1": l1, "TLE_LINE2": l2}]).shape == (0, 7)

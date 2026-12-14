"""M3.1 Position and velocity uncertainty of a TLE as a function of its age (PROJECT_CONTEXT.md 5.3).

TLEs carry no covariance, so each object's error at a time t is modelled from the TLE age
(t - epoch, in days; negative ages count as 0) as 1-sigma values on the RIC axes:
radial (along r), in-track (completes the triad, roughly along v) and cross-track (along r × v).
Each axis follows sigma(age) = a + b·age + c·age²: `a` is the TLE fit noise at epoch, `b` the
steady growth, and `c` the along-track drift that comes from small mean-motion and drag errors
(so c is mainly non-zero in-track). Parameters differ per orbit regime, split by perigee altitude.

The axes are treated as independent (diagonal RIC covariance), then rotated to the inertial frame.
Parameters come from calibration.json (M3.2, fitted on Space-Track TLE history); if that file is
missing, the PLACEHOLDER values below are used.
"""

import json
from functools import cache
from pathlib import Path

import numpy as np

CALIBRATION_PATH = Path(__file__).with_name("calibration.json")
AXES = ("radial", "in_track", "cross_track")
VEL_AXES = ("v_radial", "v_in_track", "v_cross_track")

# PLACEHOLDER: rough LEO TLE accuracy guesses (km and km/s, per day of age); replaced by calibration.json.
PLACEHOLDER_PARAMS = {
    "regime_boundary_perigee_km": 600.0,
    "regimes": {
        "low": {
            "radial": [0.1, 0.05, 0.0], "in_track": [0.3, 0.5, 0.1], "cross_track": [0.1, 0.05, 0.0],
            # PLACEHOLDER: velocity sigma = position sigma × 1e-3 /s (about LEO mean motion).
            "v_radial": [3e-4, 5e-4, 1e-4], "v_in_track": [1e-4, 5e-5, 0.0], "v_cross_track": [1e-4, 5e-5, 0.0],
        },
        "high": {
            "radial": [0.05, 0.02, 0.0], "in_track": [0.15, 0.2, 0.03], "cross_track": [0.05, 0.02, 0.0],
            "v_radial": [1.5e-4, 2e-4, 3e-5], "v_in_track": [5e-5, 2e-5, 0.0], "v_cross_track": [5e-5, 2e-5, 0.0],
        },
    },
}


@cache
def load_params(path: Path = CALIBRATION_PATH) -> dict:
    """Calibrated parameters (M3.2) if the file exists, otherwise the placeholders."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return PLACEHOLDER_PARAMS


def regime(perigee_km: float, params: dict | None = None) -> str:
    """"low" below the perigee boundary (600 km: stronger drag, faster error growth), else "high"."""
    params = params or load_params()
    return "low" if perigee_km < params["regime_boundary_perigee_km"] else "high"


def _poly(coeffs, age: float) -> float:
    a, b, c = coeffs
    return a + b * age + c * age * age


def sigmas(age_days: float, perigee_km: float, params: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """1-sigma (radial, in-track, cross-track): position in km and velocity in km/s at this TLE age."""
    params = params or load_params()
    p = params["regimes"][regime(perigee_km, params)]
    age = max(0.0, float(age_days))
    return (np.array([_poly(p[k], age) for k in AXES]), np.array([_poly(p[k], age) for k in VEL_AXES]))


def ric_matrix(r, v) -> np.ndarray:
    """Rows are the R, I, C unit vectors in the frame of r and v (so ric = M @ x, x = M.T @ ric)."""
    r, v = np.asarray(r, float), np.asarray(v, float)
    rh = r / np.linalg.norm(r)
    ch = np.cross(r, v)
    ch /= np.linalg.norm(ch)
    return np.array([rh, np.cross(ch, rh), ch])


def position_covariance(r, v, age_days: float, perigee_km: float, params: dict | None = None) -> np.ndarray:
    """3×3 position covariance (km²) in the frame of r and v (e.g. TEME): M.T · diag(σ²) · M."""
    m = ric_matrix(r, v)
    return m.T @ np.diag(sigmas(age_days, perigee_km, params)[0] ** 2) @ m

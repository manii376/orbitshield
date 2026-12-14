"""M2.2 core: closest approaches from sampled trajectories (pure array maths, no SGP4).

For each candidate, the relative position r_rel(t) = r_cand(t) - r_asset(t) gives the range
|r_rel| and the range-rate (r_rel · v_rel) / |r_rel|. Range-rate going from negative (closing)
to positive (opening) between two samples brackets a local minimum of the range. Only brackets
whose coarse range could still be within the report distance are refined:
gate = report_km + relative speed × step / 2 (how much closer a straight-line pass can get
between samples). Each bracket is refined with bounded Brent minimisation of |r_rel|², either on
an exact state function (SGP4 in production, analytic orbits in tests) or, by default, on a cubic
Hermite interpolation of the sampled relative positions and velocities.

Frames: inputs are inertial (TEME) so v_rel is the true relative velocity; ranges are the same in
any frame.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar

from orbitshield import config

# (candidate index, time in s) -> (relative position km, relative velocity km/s), TEME
StateFn = Callable[[int, float], tuple[np.ndarray, np.ndarray]]

TCA_XATOL_S = 1e-4  # Brent stops when the TCA bracket is narrower than 0.1 ms


@dataclass
class Event:
    norad_id: int
    tca_s: float  # seconds after times[0]
    miss_km: float
    rel_speed_kms: float


def hermite(t0: float, t1: float, p0, v0, p1, v1) -> Callable[[float], tuple[np.ndarray, np.ndarray]]:
    """Cubic Hermite interpolation of position (and its derivative) between two sampled states."""
    h = t1 - t0

    def at(t: float):
        s = (t - t0) / h
        s2, s3 = s * s, s * s * s
        pos = (2 * s3 - 3 * s2 + 1) * p0 + (s3 - 2 * s2 + s) * h * v0 + (-2 * s3 + 3 * s2) * p1 + (s3 - s2) * h * v1
        vel = ((6 * s2 - 6 * s) * p0 + (-6 * s2 + 6 * s) * p1) / h + (3 * s2 - 4 * s + 1) * v0 + (3 * s2 - 2 * s) * v1
        return pos, vel

    return at


def screen_trajectories(times, asset_pos_vel, cand_pos_vel, ids, report_km: float = config.REPORT_THRESHOLD_KM,
                        state_fn: StateFn | None = None) -> list[Event]:
    """Closest approaches within report_km.

    times: (T,) seconds. asset_pos_vel: (r, v), each (T, 3). cand_pos_vel: (r, v), each (N, T, 3).
    ids: (N,) NORAD IDs. NaN samples (SGP4 failures) never form a bracket. Returns events sorted by TCA.
    """
    t = np.asarray(times, dtype=float)
    ra, va = (np.asarray(x, dtype=float) for x in asset_pos_vel)
    rc, vc = (np.asarray(x, dtype=float) for x in cand_pos_vel)
    rel_r, rel_v = rc - ra[None], vc - va[None]
    rng = np.linalg.norm(rel_r, axis=2)
    speed = np.linalg.norm(rel_v, axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        rate = np.einsum("ntk,ntk->nt", rel_r, rel_v) / rng
        gate = report_km + np.maximum(speed[:, :-1], speed[:, 1:]) * np.diff(t) / 2
        brackets = (rate[:, :-1] < 0) & (rate[:, 1:] >= 0) & (np.minimum(rng[:, :-1], rng[:, 1:]) <= gate)

    events = []
    for i, k in zip(*np.nonzero(brackets)):
        if state_fn is None:
            f = hermite(t[k], t[k + 1], rel_r[i, k], rel_v[i, k], rel_r[i, k + 1], rel_v[i, k + 1])
        else:
            f = lambda s, i=i: state_fn(i, s)  # noqa: E731
        def range_sq(s, f=f):
            r = f(s)[0]
            d = float(r @ r)
            return d if np.isfinite(d) else np.inf

        res = minimize_scalar(range_sq, bounds=(t[k], t[k + 1]), method="bounded", options={"xatol": TCA_XATOL_S})
        r, v = f(res.x)
        miss = float(np.linalg.norm(r))
        if miss <= report_km:
            events.append(Event(int(ids[i]), float(res.x), miss, float(np.linalg.norm(v))))
    return sorted(events, key=lambda e: e.tca_s)

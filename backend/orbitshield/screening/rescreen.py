"""M4.3 Re-screen a changed asset trajectory against the cached candidate samples (no re-propagation).

Same rule as the full screen (core.py): a range-rate sign change from - to + between two
consecutive samples, within the gate, refined by Brent minimisation on a cubic Hermite
interpolation of the relative state. Only the asset's positions change, so only the samples kept
in NearCache are needed; they are valid while the asset moves less than radius - report_km from
the trajectory that was screened.

Speed: before Brent, each bracket's straight-line pass from either sample is computed in one
vectorised step; only brackets whose straight-line miss is within report_km + LINE_MARGIN_KM are
refined. For pairs this close (< ~1000 km) the relative acceleration is < 2e-3 km/s², so over half
a 60 s step the straight line is off by < 1 km: the margin never drops a real event.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar

from orbitshield.models import CatalogObject
from orbitshield.screening.core import TCA_XATOL_S, hermite
from orbitshield.screening.screen import NearCache

LINE_MARGIN_KM = 2.0


@dataclass
class NearEvent:
    obj: CatalogObject
    tca_s: float  # seconds after the window start
    miss_km: float
    rel_speed_kms: float


def rescreen(cache: NearCache, asset_r: np.ndarray, asset_v: np.ndarray) -> list[NearEvent]:
    """Close approaches (<= cache.report_km, TCA inside the window) of the asset trajectory given at
    cache.secs (TEME, (T, 3)) with every cached candidate. Sorted by TCA."""
    rel_r = cache.r - asset_r[cache.t_idx]
    rel_v = cache.v - asset_v[cache.t_idx]
    t = cache.secs[cache.t_idx]
    with np.errstate(invalid="ignore", divide="ignore"):
        rng = np.linalg.norm(rel_r, axis=1)
        speed = np.linalg.norm(rel_v, axis=1)
        rate = np.einsum("ij,ij->i", rel_r, rel_v) / rng
        consecutive = (cache.obj_idx[1:] == cache.obj_idx[:-1]) & (cache.t_idx[1:] == cache.t_idx[:-1] + 1)
        gate = cache.report_km + np.maximum(speed[:-1], speed[1:]) * np.diff(t) / 2
        brackets = consecutive & (rate[:-1] < 0) & (rate[1:] >= 0) & (np.minimum(rng[:-1], rng[1:]) <= gate)
    ks = np.nonzero(brackets)[0]
    dt = t[ks + 1] - t[ks]
    with np.errstate(invalid="ignore", divide="ignore"):
        line = []
        for r0, v0, sign in ((rel_r[ks], rel_v[ks], 1.0), (rel_r[ks + 1], rel_v[ks + 1], -1.0)):
            s = np.clip(-sign * np.einsum("ij,ij->i", r0, v0) / np.einsum("ij,ij->i", v0, v0), 0, dt)
            line.append(np.linalg.norm(r0 + sign * v0 * s[:, None], axis=1))
    ks = ks[np.minimum(*line) <= cache.report_km + LINE_MARGIN_KM]
    events = []
    window_s = cache.days * 86400.0
    for k in ks:
        f = hermite(t[k], t[k + 1], rel_r[k], rel_v[k], rel_r[k + 1], rel_v[k + 1])
        res = minimize_scalar(lambda s: float(f(s)[0] @ f(s)[0]), bounds=(t[k], t[k + 1]), method="bounded",
                              options={"xatol": TCA_XATOL_S})
        r, v = f(res.x)
        miss = float(np.linalg.norm(r))
        if miss <= cache.report_km and 0.0 <= res.x <= window_s:
            events.append(NearEvent(cache.objects[cache.obj_idx[k]], float(res.x), miss, float(np.linalg.norm(v))))
    return sorted(events, key=lambda e: e.tca_s)

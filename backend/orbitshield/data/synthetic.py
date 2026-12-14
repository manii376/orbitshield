"""M5.5 Synthetic threat generator: a made-up debris object that meets the asset exactly as asked.

For demos (a HIGH/CRITICAL event on demand). Never presented as real: the object is named
"SYNTHETIC DEBRIS (DEMO)", has a NORAD ID in the 90000-90999 mock range and type DEBRIS.

Geometry at the requested TCA (TEME, from the asset's SGP4 state r_a, v_a):
- The debris velocity is the asset's velocity rotated about the radial direction by
  θ = 2·asin(v_rel / 2|v_a|): same speed (so the same orbital energy and a realistic orbit at the
  asset's altitude), crossing at angle θ.
- "crossing": any 0 < v_rel <= 2|v_a| (up to ~15 km/s in LEO).
- "head-on": the debris flies nearly against the asset: θ >= 150°, i.e. v_rel >= 2|v_a|·sin 75°
  (~14.7 km/s in LEO). A slower "head-on" would need a sub-circular speed and, at LEO altitudes, a
  perigee inside the Earth.
- Position: r_d = r_a + miss·m̂, with m̂ the radial direction made perpendicular to the relative
  velocity, so the TCA is a true minimum of the range.

SGP4 works with mean elements, so the debris TLE is found by Newton iteration on all six elements
(inclination, RAAN, eccentricity, argument of perigee, mean anomaly, mean motion), starting from the
osculating elements of (r_d, v_d), until SGP4 of the exported TLE reproduces r_d (and v_d) at the TCA.
The TLE epoch defaults to the asset's, as if both were tracked at the same time. No drag (B* = 0).
"""

import math
from datetime import datetime, timedelta, timezone

import numpy as np
from sgp4 import exporter
from sgp4.api import WGS72, Satrec, jday

from orbitshield.data.tle import parse_record
from orbitshield.models import Catalog, CatalogObject, ObjectType

NAME = "SYNTHETIC DEBRIS (DEMO)"
ID_RANGE = range(90000, 91000)
MU = 398600.8  # km³/s², WGS-72 (SGP4's)
POS_TOL_KM, VEL_TOL_KMS = 0.005, 0.005


def _elements(r: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Osculating non-singular elements from a TEME state (see _build)."""
    h = np.cross(r, v)
    nvec = np.cross([0.0, 0.0, 1.0], h)
    evec = ((v @ v - MU / np.linalg.norm(r)) * r - (r @ v) * v) / MU
    ecc = np.linalg.norm(evec)
    a = 1.0 / (2.0 / np.linalg.norm(r) - v @ v / MU)
    inc = math.acos(h[2] / np.linalg.norm(h))
    raan = math.atan2(nvec[1], nvec[0])
    if ecc < 1e-6:  # circular: measure from the node
        evec, ecc = nvec / np.linalg.norm(nvec) * 1e-6, 1e-6
    argp = math.acos(np.clip(nvec @ evec / (np.linalg.norm(nvec) * ecc), -1, 1))
    if evec[2] < 0:
        argp = 2 * math.pi - argp
    nu = math.acos(np.clip(evec @ r / (ecc * np.linalg.norm(r)), -1, 1))
    if r @ v < 0:
        nu = 2 * math.pi - nu
    ea = 2 * math.atan2(math.sqrt(1 - ecc) * math.sin(nu / 2), math.sqrt(1 + ecc) * math.cos(nu / 2))
    m = ea - ecc * math.sin(ea)
    return np.array([inc, raan, ecc * math.cos(argp), ecc * math.sin(argp), argp + m, math.sqrt(MU / a ** 3) * 60.0])


def _target(asset: Satrec, jd: float, fr: float, miss_km: float, rel_speed: float, approach: str):
    err, r, v = asset.sgp4(jd, fr)
    if err:
        raise ValueError(f"SGP4 error {err} for the asset at the requested TCA")
    r, v = np.array(r), np.array(v)
    speed = np.linalg.norm(v)
    rhat = r / np.linalg.norm(r)
    if approach not in ("crossing", "head-on"):
        raise ValueError('approach must be "crossing" or "head-on"')
    low = 2 * speed * math.sin(math.radians(75)) if approach == "head-on" else 0.0
    if not low < rel_speed <= 2 * speed:
        raise ValueError(f"{approach} needs {low:.2f} < relative_speed_kms <= {2 * speed:.2f} for this asset")
    th = 2 * math.asin(rel_speed / (2 * speed))
    # rotate v about the radial axis by θ (Rodrigues formula)
    vd = v * math.cos(th) + np.cross(rhat, v) * math.sin(th) + rhat * (rhat @ v) * (1 - math.cos(th))
    u = (vd - v) / np.linalg.norm(vd - v)
    m = rhat - (rhat @ u) * u
    m /= np.linalg.norm(m)
    return r + miss_km * m, vd


def _build(p: np.ndarray, satnum: int, epoch_jd: float) -> tuple[Satrec, str, str]:
    """Satrec from p = (inc, raan, e·cos ω, e·sin ω, λ = ω + M, mean motion rad/min) via a TLE round trip.
    Non-singular elements: near-circular orbits have an ill-defined ω and M, but well-defined e·cos ω,
    e·sin ω and λ, so Newton's Jacobian stays well conditioned."""
    s = Satrec()
    inc, raan, ex, ey, lam, n = p
    ecc, argp = float(np.clip(math.hypot(ex, ey), 1e-7, 0.9)), math.atan2(ey, ex)
    s.sgp4init(WGS72, "i", satnum, epoch_jd - 2433281.5, 0.0, 0.0, 0.0, ecc,
               float(argp % (2 * math.pi)), float(np.clip(inc, 1e-4, math.pi - 1e-4)), float((lam - argp) % (2 * math.pi)),
               float(n), float(raan % (2 * math.pi)))
    l1, l2 = exporter.export_tle(s)
    return Satrec.twoline2rv(l1, l2), l1, l2


def free_id(catalog: Catalog | None) -> int:
    used = {o.norad_id for o in catalog.objects} if catalog else set()
    return next(i for i in ID_RANGE if i not in used)


def make_synthetic_threat(asset: CatalogObject, tca: datetime, miss_km: float, relative_speed_kms: float,
                          approach: str = "crossing", norad_id: int | None = None,
                          catalog: Catalog | None = None, epoch: datetime | None = None) -> CatalogObject:
    """A debris CatalogObject whose TLE meets the asset at tca with this miss and relative speed (see module doc).

    norad_id: in 90000-90999 (default: the lowest one not used in catalog). epoch: TLE epoch (default: the
    asset's). tle_age_days is relative to catalog.generated_at (default: now). Raises ValueError if the
    geometry is impossible or the fit does not converge.
    """
    if miss_km < 0:
        raise ValueError("miss_km must be >= 0")
    norad_id = free_id(catalog) if norad_id is None else norad_id
    if norad_id not in ID_RANGE:
        raise ValueError("norad_id must be in 90000-90999 (mock range)")
    a_sat = Satrec.twoline2rv(asset.tle_line1, asset.tle_line2)
    tca = tca.astimezone(timezone.utc)
    jd, fr = jday(tca.year, tca.month, tca.day, tca.hour, tca.minute, tca.second + tca.microsecond / 1e6)
    r_t, v_t = _target(a_sat, jd, fr, miss_km, relative_speed_kms, approach)
    epoch_jd = a_sat.jdsatepoch + a_sat.jdsatepochF if epoch is None else sum(jday(
        epoch.year, epoch.month, epoch.day, epoch.hour, epoch.minute, epoch.second + epoch.microsecond / 1e6))
    weights = np.array([1.0] * 3 + [100.0] * 3)  # 10 m/s of velocity error weighs like 1 km of position

    def fit(p, ep_jd):
        def resid(p):
            e, r, v = _build(p, norad_id, ep_jd)[0].sgp4(jd, fr)
            return np.full(6, 1e6) if e else np.concatenate([np.array(r) - r_t, np.array(v) - v_t]) * weights

        steps = np.array([1e-5, 1e-5, 1e-6, 1e-6, 1e-5, 1e-8])
        f = resid(p)
        for _ in range(30):
            if np.linalg.norm(f[:3]) < POS_TOL_KM and np.linalg.norm(f[3:]) / 100 < VEL_TOL_KMS:
                break
            jac = np.stack([(resid(p + np.eye(6)[k] * steps[k]) - f) / steps[k] for k in range(6)], axis=1)
            dp = np.linalg.lstsq(jac, -f, rcond=1e-10)[0]
            for scale in (1.0, 0.5, 0.25, 0.1):  # damped: take the first step that reduces the residual
                f_new = resid(p + scale * dp)
                if np.linalg.norm(f_new) < np.linalg.norm(f):
                    p, f = p + scale * dp, f_new
                    break
            else:
                break
        return p, f

    # 1. epoch at the TCA: the osculating elements are within a few km of the answer
    p, f = fit(_elements(r_t, v_t), jd + fr)
    # 2. carry the mean elements back to the wanted epoch with SGP4's own secular rates, then refine
    s1 = _build(p, norad_id, jd + fr)[0]
    dt = (epoch_jd - (jd + fr)) * 1440.0  # minutes (negative: the epoch is before the TCA)
    w = s1.argpo + s1.argpdot * dt
    p = np.array([s1.inclo, s1.nodeo + s1.nodedot * dt, s1.ecco * math.cos(w), s1.ecco * math.sin(w),
                  w + s1.mo + s1.mdot * dt, s1.no_kozai])
    p, f = fit(p, epoch_jd)
    if np.linalg.norm(f[:3]) > 0.05 or np.linalg.norm(f[3:]) / 100 > 0.05:
        raise ValueError(f"synthetic orbit fit did not converge (position error {np.linalg.norm(f[:3]) * 1000:.0f} m)")
    _, l1, l2 = _build(p, norad_id, epoch_jd)
    rec = parse_record(NAME, l1, l2)
    ref = catalog.generated_at if catalog else datetime.now(timezone.utc)
    return CatalogObject(norad_id=norad_id, name=NAME, object_type=ObjectType.DEBRIS, is_asset=False,
                         epoch_utc=rec.epoch.replace(microsecond=0) + timedelta(seconds=round(rec.epoch.microsecond / 1e6)),
                         tle_age_days=round((ref - rec.epoch).total_seconds() / 86400, 3), tle_line1=l1, tle_line2=l2)

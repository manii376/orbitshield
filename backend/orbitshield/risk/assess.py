"""M3.3/M4.1 Assess a screened conjunction: covariances at TCA, encounter plane, Pc, Monte Carlo,
risk score and level, confidence and briefing.

Steps for one conjunction:
1. SGP4 both TLEs at TCA (TEME, inertial).
2. Each object's RIC sigmas from its TLE age at TCA (uncertainty model), rotated to TEME.
3. Sum the covariances, project onto the encounter plane, Foster 2D Pc (HBR from config).
4. Monte Carlo cross-check when Pc >= config.MONTE_CARLO_MIN_PC, with N adapted to Pc (risk/pc.py).
5. Risk score and level per PROJECT_CONTEXT.md Section 5.2; confidence and briefing (M4.1).

Confidence (0-1): how much the tracking data can be trusted (M4.1, re-scaled in M-010):
    confidence = 1 / (1 + σ_in / σ½)
- σ_in: combined 1-sigma in-track uncertainty at TCA, √(σ_in1² + σ_in2²), from the calibrated model
  (calibration.json), so it grows with each object's TLE age at TCA (the largest error axis).
- σ½: σ_in for two low-regime TLEs both config.CONFIDENCE_HALF_AGE_DAYS (3) days old (~9 km), where
  confidence is 0.5. Low regime (perigee < 600 km, e.g. Cartosat-3): both TLEs 1 day old -> ~0.89,
  3 days -> 0.50, 7 days -> ~0.16. Higher orbits keep their TLE accuracy longer, so the same ages give
  higher confidence there.
Strictly decreasing in σ_in, so in either TLE age; always in (0, 1].
"""

import logging
import math
import zlib
from datetime import datetime
from typing import NamedTuple

import numpy as np
from sgp4.api import Satrec, jday

from orbitshield import config
from orbitshield.briefing.templates import conjunction_briefing
from orbitshield.models import Catalog, CatalogObject, Conjunction, ConjunctionList, EncounterPlane, RiskLevel
from orbitshield.risk.pc import ellipse, encounter_plane, foster_pc, mc_samples, pc_monte_carlo
from orbitshield.uncertainty.model import PLACEHOLDER_PARAMS, load_params, position_covariance, sigmas

log = logging.getLogger(__name__)


def _clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def risk_score(pc: float, hours_to_tca: float) -> int:
    """0-100: 70% from log10(Pc) mapped 1e-8 -> 0 to 1e-2 -> 1, 30% from how soon TCA is (now -> 1, 7 days -> 0)."""
    log_pc = math.log10(pc) if pc > 0 else -math.inf
    pc_part = _clamp01((log_pc + config.RISK_SCORE_LOG10_PC_OFFSET) / config.RISK_SCORE_LOG10_PC_SPAN)
    time_part = _clamp01(1 - hours_to_tca / config.RISK_SCORE_HORIZON_HOURS)
    return round(100 * (config.RISK_SCORE_PC_WEIGHT * pc_part + config.RISK_SCORE_TIME_WEIGHT * time_part))


def risk_level(pc: float | None, hours_to_tca: float) -> RiskLevel:
    if pc is None:
        return RiskLevel.UNASSESSED
    if pc >= config.RISK_HIGH_PC:
        return RiskLevel.CRITICAL if hours_to_tca < config.RISK_CRITICAL_HOURS else RiskLevel.HIGH
    return RiskLevel.MEDIUM if pc >= config.RISK_MEDIUM_PC else RiskLevel.LOW


def half_confidence_sigma_km() -> float:
    """σ½: combined in-track sigma of two low-regime TLEs, each CONFIDENCE_HALF_AGE_DAYS old."""
    params = load_params()
    low = params["regime_boundary_perigee_km"] - 1.0
    return math.sqrt(2.0) * float(sigmas(config.CONFIDENCE_HALF_AGE_DAYS, low, params)[0][1])


def confidence(sigma_in_track_km: float) -> float:
    """See the module docstring: 1 / (1 + σ_in / σ½)."""
    return 1.0 / (1.0 + max(0.0, sigma_in_track_km) / half_confidence_sigma_km())


class State(NamedTuple):
    r: np.ndarray  # TEME km
    v: np.ndarray  # TEME km/s
    age: float  # TLE age at t, days (plus any robustness-lab age offset)
    perigee: float  # mean perigee altitude, km
    noise: float = 0.0  # robustness-lab position noise, 1-sigma km per axis


def state_at(obj: CatalogObject, t: datetime) -> State:
    """TEME r, v at t, TLE age at t (days), mean perigee altitude (km) and the robustness-lab noise
    (data/degrade.py: position offset already added, age offset included). Raises ValueError when SGP4
    fails or returns non-finite values."""
    sat = Satrec.twoline2rv(obj.tle_line1, obj.tle_line2)
    jd, fr = jday(t.year, t.month, t.day, t.hour, t.minute, t.second + t.microsecond / 1e6)
    err, r, v = sat.sgp4(jd, fr)
    if err or not np.isfinite(r).all() or not np.isfinite(v).all():
        raise ValueError(f"SGP4 error {err} for NORAD {obj.norad_id} at {t}")
    age = (jd - sat.jdsatepoch) + (fr - sat.jdsatepochF) + obj._age_offset_days
    return State(np.array(r) + np.asarray(obj._offset_km), np.array(v), age, sat.altp * sat.radiusearthkm,
                 obj._noise_km)


def state_covariance(s: State) -> np.ndarray:
    """3×3 position covariance (TEME km²) from the TLE age, inflated by the lab noise on every axis."""
    return position_covariance(s.r, s.v, s.age, s.perigee) + s.noise ** 2 * np.eye(3)


def assess_states(conjunction: Conjunction, s1, s2, monte_carlo: bool = True) -> Conjunction:
    """Assess from given TCA states s = (r, v, age_days, perigee_km) of primary and secondary (TEME).
    Used for the SGP4 states (assess) and for burned asset states (manoeuvre re-screen)."""
    s1, s2 = State(*s1), State(*s2)
    hbr = config.HARD_BODY_RADIUS_KM
    plane = encounter_plane(s1.r, s1.v, state_covariance(s1), s2.r, s2.v, state_covariance(s2))
    pc = foster_pc(plane.miss, plane.cov, hbr)
    pc_mc = None
    if monte_carlo and pc >= config.MONTE_CARLO_MIN_PC:
        mc = pc_monte_carlo(plane.miss, plane.cov, hbr, mc_samples(pc), seed=zlib.crc32(conjunction.id.encode()))
        pc_mc = mc.pc
        inside = mc.ci95[0] <= pc <= mc.ci95[1]
        log.info("MC %s: Foster %.3e, MC %.3e (%d hits / %d), 95%% CI [%.3e, %.3e], ratio %.3f, Foster inside CI: %s",
                 conjunction.id, pc, mc.pc, mc.hits, mc.samples, *mc.ci95, mc.pc / pc, inside)
    major, minor, angle = ellipse(plane.cov)
    sig_in = math.hypot(sigmas(s1.age, s1.perigee)[0][1], sigmas(s2.age, s2.perigee)[0][1], s1.noise, s2.noise)
    conf = round(confidence(sig_in), 3)
    level = risk_level(pc, conjunction.hours_to_tca)
    return conjunction.model_copy(update={
        "pc": pc, "pc_method": "foster2d", "pc_mc": pc_mc,
        "risk_score": risk_score(pc, conjunction.hours_to_tca), "risk_level": level, "confidence": conf,
        "encounter_plane": EncounterPlane(
            miss_x_km=round(float(plane.miss[0]), 4), miss_z_km=round(float(plane.miss[1]), 4),
            sigma_major_km=round(major, 4), sigma_minor_km=round(minor, 4), angle_deg=round(angle, 2), hbr_km=hbr),
        "briefing": conjunction_briefing(level, conjunction.secondary.name, conjunction.primary.name,
                                         conjunction.miss_distance_km, conjunction.tca_utc,
                                         conjunction.hours_to_tca, pc, conf),
    })


def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction:
    """The conjunction with encounter_plane, pc ("foster2d"), pc_mc, risk_score, risk_level, confidence, briefing."""
    by_id = {o.norad_id: o for o in catalog.objects}
    tca = conjunction.tca_utc
    return assess_states(conjunction, state_at(by_id[conjunction.primary.norad_id], tca),
                         state_at(by_id[conjunction.secondary.norad_id], tca))


def _assess_or_keep(conjunction: Conjunction, catalog: Catalog, failed: list[str]) -> Conjunction:
    """Assess; if SGP4 fails at TCA for either object (e.g. a decaying object), keep it UNASSESSED."""
    try:
        return assess(conjunction, catalog)
    except ValueError as exc:
        log.warning("could not assess %s: %s", conjunction.id, exc)
        failed.append(conjunction.id)
        return conjunction


def assess_all(result: ConjunctionList, catalog: Catalog) -> ConjunctionList:
    """Assess every conjunction of a screened list and say in the notes how Pc was computed.
    A conjunction that can't be assessed stays UNASSESSED (pc null) and is named in the notes."""
    source = "calibrated (calibration.json)" if load_params() is not PLACEHOLDER_PARAMS else "PLACEHOLDER"
    notes = (f"{result.notes or ''} Pc: Foster 2D, hard-body radius {config.HARD_BODY_RADIUS_KM * 1000:g} m, "
             f"position uncertainty from TLE age, {source}; Monte Carlo (100 / Pc samples, "
             f"{config.MONTE_CARLO_SAMPLES:,} to {config.MONTE_CARLO_MAX_SAMPLES:,}) when Pc >= "
             f"{config.MONTE_CARLO_MIN_PC:g}.").strip()
    failed: list[str] = []
    assessed = [_assess_or_keep(c, catalog, failed) for c in result.conjunctions]
    if failed:
        notes += f" Not assessed (SGP4 failed at TCA): {', '.join(failed)}."
    return result.model_copy(update={"conjunctions": assessed, "notes": notes})

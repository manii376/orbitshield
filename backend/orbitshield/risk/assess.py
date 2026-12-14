"""M3.3 Assess a screened conjunction: covariances at TCA, encounter plane, Pc, Monte Carlo, score, level.

Steps for one conjunction:
1. SGP4 both TLEs at TCA (TEME, inertial).
2. Each object's RIC sigmas from its TLE age at TCA (uncertainty model), rotated to TEME.
3. Sum the covariances, project onto the encounter plane, Foster 2D Pc (HBR from config).
4. Monte Carlo cross-check when Pc >= config.MONTE_CARLO_MIN_PC (smaller values can't be resolved).
5. Risk score and level per PROJECT_CONTEXT.md Section 5.2. confidence and briefing stay null (M4.1).
"""

import math
from datetime import datetime

import numpy as np
from sgp4.api import Satrec, jday

from orbitshield import config
from orbitshield.models import Catalog, CatalogObject, Conjunction, ConjunctionList, EncounterPlane, RiskLevel
from orbitshield.risk.pc import ellipse, encounter_plane, foster_pc, pc_monte_carlo
from orbitshield.uncertainty.model import PLACEHOLDER_PARAMS, load_params, position_covariance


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


def _state(obj: CatalogObject, tca: datetime):
    """TEME r, v at TCA, TLE age at TCA (days) and mean perigee altitude (km)."""
    sat = Satrec.twoline2rv(obj.tle_line1, obj.tle_line2)
    jd, fr = jday(tca.year, tca.month, tca.day, tca.hour, tca.minute, tca.second + tca.microsecond / 1e6)
    err, r, v = sat.sgp4(jd, fr)
    if err:
        raise ValueError(f"SGP4 error {err} for NORAD {obj.norad_id} at TCA")
    age = (jd - sat.jdsatepoch) + (fr - sat.jdsatepochF)
    return np.array(r), np.array(v), age, sat.altp * sat.radiusearthkm


def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction:
    """The conjunction with encounter_plane, pc ("foster2d"), pc_mc, risk_score and risk_level filled."""
    by_id = {o.norad_id: o for o in catalog.objects}
    tca = conjunction.tca_utc
    r1, v1, age1, perigee1 = _state(by_id[conjunction.primary.norad_id], tca)
    r2, v2, age2, perigee2 = _state(by_id[conjunction.secondary.norad_id], tca)
    cov1 = position_covariance(r1, v1, age1, perigee1)
    cov2 = position_covariance(r2, v2, age2, perigee2)
    hbr = config.HARD_BODY_RADIUS_KM
    plane = encounter_plane(r1, v1, cov1, r2, v2, cov2)
    pc = foster_pc(plane.miss, plane.cov, hbr)
    pc_mc = pc_monte_carlo(r1, v1, cov1, r2, v2, cov2, hbr) if pc >= config.MONTE_CARLO_MIN_PC else None
    major, minor, angle = ellipse(plane.cov)
    return conjunction.model_copy(update={
        "pc": pc, "pc_method": "foster2d", "pc_mc": pc_mc,
        "risk_score": risk_score(pc, conjunction.hours_to_tca),
        "risk_level": risk_level(pc, conjunction.hours_to_tca),
        "encounter_plane": EncounterPlane(
            miss_x_km=round(float(plane.miss[0]), 4), miss_z_km=round(float(plane.miss[1]), 4),
            sigma_major_km=round(major, 4), sigma_minor_km=round(minor, 4), angle_deg=round(angle, 2), hbr_km=hbr),
    })


def assess_all(result: ConjunctionList, catalog: Catalog) -> ConjunctionList:
    """Assess every conjunction of a screened list and say in the notes how Pc was computed."""
    source = "calibrated (calibration.json)" if load_params() is not PLACEHOLDER_PARAMS else "PLACEHOLDER"
    notes = (f"{result.notes or ''} Pc: Foster 2D, hard-body radius {config.HARD_BODY_RADIUS_KM * 1000:g} m, "
             f"position uncertainty from TLE age, {source}; Monte Carlo ({config.MONTE_CARLO_SAMPLES:,} samples) "
             f"when Pc >= {config.MONTE_CARLO_MIN_PC:g}.").strip()
    return result.model_copy(update={"conjunctions": [assess(c, catalog) for c in result.conjunctions],
                                     "notes": notes})

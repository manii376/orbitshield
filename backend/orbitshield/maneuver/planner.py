"""M4.2-M4.3 Manoeuvre planner: the smallest impulsive burn that brings Pc to the target, re-screened.

1. Search (linear, fast): burn times from max(window start, TCA - 48 h) to TCA - 1 orbit every quarter
   orbit × 6 directions (±in-track, ±radial, ±cross-track, asset RIC at burn time) × Δv on a log grid.
   δ at TCA comes from one state-transition matrix (delta.stm). The asset's TCA state moves by δ; the
   new miss and Pc come from the encounter plane with the same covariances (straight-line motion near
   TCA, so the TCA shift is implicit in the projection). Altitude change = largest radial offset
   between the burn and TCA.
2. Order: smallest |Δv| meeting Pc_after <= target, then smaller altitude change, then later burn.
3. Verify each in turn with the full non-linear delta method (delta.delta). Reject it if:
   - Pc_after misses the target;
   - the altitude change exceeds MAX_ALTITUDE_CHANGE_KM;
   - the asset moves further than the re-screen radius allows;
   - the re-screen of the whole window (return burn included) finds a new conjunction <= REPORT_KM with
     Pc >= RESCREEN_REJECT_PC (the manoeuvre trigger: a dodge must not create a new conflict).
4. Return burn: opposite in-track burn half an orbit after TCA that restores the original semi-major axis.

Sign convention: delta_v_ms is signed along `direction` (+ prograde / outward / orbit-normal).
"""

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
from sgp4.api import Satrec, SatrecArray

from orbitshield import config
from orbitshield.briefing.templates import burn_words, fmt_pc, fmt_time
from orbitshield.maneuver.delta import MU, delta, propagate, stm
from orbitshield.models import (Conjunction, ConjunctionObject, Direction, ManeuverConstraints, ManeuverOption,
                                ManeuverPlan, RecommendedBurn, ReturnBurn, Catalog, TrajectoryPoint)
from orbitshield.propagation.sgp4_batch import teme_to_ecef_matrices
from orbitshield.risk.assess import assess, assess_states, state_at, state_covariance
from orbitshield.risk.pc import encounter_plane, foster_pc
from orbitshield.screening import screen
from orbitshield.screening.rescreen import rescreen
from orbitshield.uncertainty.model import ric_matrix

log = logging.getLogger(__name__)

DIRECTIONS = [(Direction.IN_TRACK, 1), (Direction.IN_TRACK, -1), (Direction.RADIAL, 1), (Direction.RADIAL, -1),
              (Direction.CROSS_TRACK, 1), (Direction.CROSS_TRACK, -1)]
_RIC_ROW = {Direction.RADIAL: 0, Direction.IN_TRACK: 1, Direction.CROSS_TRACK: 2}
SAME_EVENT_S = 600.0  # a re-screen event of the same object within 10 min of the original TCA is that event
MAX_PER_LEVEL = 10  # non-linear checks per Δv value before moving to the next one
MAX_VERIFIED = 40  # stop after this many rejected candidates


class NoManeuverNeeded(ValueError):
    """Pc is already at or below the target."""


class NoFeasibleManeuver(ValueError):
    """No burn in the search space meets the target and passes the checks."""


@dataclass
class Candidate:
    dv_ms: float  # signed
    b: int  # burn-time index
    d: int  # direction index
    burn_s: float  # seconds after window start
    pc_after: float
    miss_after: float
    alt_change: float


def _cache_for(conjunction: Conjunction, catalog: Catalog) -> screen.NearCache:
    """The near-asset samples of the screen this conjunction came from; screens again if there are none."""
    start = conjunction.tca_utc - timedelta(hours=conjunction.hours_to_tca)
    c = screen.near_cache(conjunction.primary.norad_id, catalog._degradation)
    if (c is None or abs((c.start - start).total_seconds()) > 10 or c.catalog.generated_at != catalog.generated_at
            or c.catalog.count != catalog.count):
        log.info("no cached screen for %s: screening again for the re-screen", conjunction.id)
        screen.screen(catalog, conjunction.primary.norad_id, start.replace(microsecond=0))
        c = screen.near_cache(conjunction.primary.norad_id, catalog._degradation)
    return c


def _osc_sma(r, v) -> float:
    return 1.0 / (2.0 / np.linalg.norm(r) - float(v @ v) / MU)


def plan(conjunction: Conjunction, catalog: Catalog, pc_target: float = config.PC_MANEUVER_TARGET) -> ManeuverPlan:
    """Smallest verified burn bringing Pc to pc_target or below (see the module docstring)."""
    t_start = time.perf_counter()
    if conjunction.pc is None:
        conjunction = assess(conjunction, catalog)
    if conjunction.pc <= pc_target:
        raise NoManeuverNeeded(f"Pc {conjunction.pc:.2e} is already at or below the target {pc_target:g}")
    cache = _cache_for(conjunction, catalog)
    by_id = {o.norad_id: o for o in catalog.objects}
    asset, sec = by_id[conjunction.primary.norad_id], by_id[conjunction.secondary.norad_id]
    sat = Satrec.twoline2rv(asset.tle_line1, asset.tle_line2)
    period = 2 * np.pi / sat.no_kozai * 60.0  # s
    tca = conjunction.tca_utc
    tca_s = (tca - cache.start).total_seconds()
    s1, s2 = state_at(asset, tca), state_at(sec, tca)
    r1, v1, r2, v2 = s1[0], s1[1], s2[0], s2[1]
    cov1, cov2 = state_covariance(s1), state_covariance(s2)
    hbr = config.HARD_BODY_RADIUS_KM

    def sgp4_states(secs: np.ndarray):
        e, r, v = SatrecArray([sat]).sgp4(np.full(len(secs), cache.jd0), cache.fr0 + np.asarray(secs) / 86400.0)
        if e.any():
            raise ValueError(f"SGP4 error for the asset {asset.norad_id}")
        return r[0], v[0]

    # --- 1. linear search ---
    first = max(0.0, tca_s - config.BURN_SEARCH_START_HOURS_BEFORE_TCA * 3600.0)
    last = tca_s - config.BURN_SEARCH_END_ORBITS_BEFORE_TCA * period
    if last < first:
        raise NoFeasibleManeuver("TCA is less than one orbit after the window start: no time to burn")
    burn_s = np.arange(first, last + 1e-6, config.BURN_SEARCH_STEP_ORBITS * period)
    grid = np.arange(first, tca_s, config.COARSE_STEP_S)
    t_rel = np.unique(np.concatenate([burn_s, grid, [tca_s]])) - first
    r0, v0 = (x[0] for x in sgp4_states([first]))
    nominal, phi = stm(r0, v0, t_rel)
    ib = np.searchsorted(t_rel, burn_s - first)
    it = np.searchsorted(t_rel, tca_s - first)
    rhat = nominal[:, :3] / np.linalg.norm(nominal[:, :3], axis=1)[:, None]
    dv_grid = np.geomspace(config.DELTA_V_MIN_MS, config.DELTA_V_MAX_MS, config.DELTA_V_GRID_POINTS)
    unit_tca = np.zeros((len(burn_s), 6, 6))  # (burn, state, direction) δ at TCA per 1 m/s
    unit_alt = np.zeros((len(burn_s), 6))  # (burn, direction) largest radial offset burn->TCA per 1 m/s
    for b, k in enumerate(ib):
        m = ric_matrix(nominal[k, :3], nominal[k, 3:])
        dirs = np.stack([sign * m[_RIC_ROW[d]] for d, sign in DIRECTIONS], axis=1) * 1e-3  # km/s per m/s
        resp = np.linalg.solve(phi[k], np.vstack([np.zeros((3, 6)), dirs]))  # Φ(t_b,t0)^-1 [0; u]
        d_all = phi[k:it + 1] @ resp  # (t, state, direction)
        unit_tca[b] = d_all[-1]
        unit_alt[b] = np.abs(np.einsum("tk,tkd->td", rhat[k:it + 1], d_all[:, :3])).max(axis=0)

    def evaluate(b: int, d: int, dv: float) -> tuple[float, float]:
        dx = dv * unit_tca[b][:, d]
        p = encounter_plane(r1 + dx[:3], v1 + dx[3:], cov1, r2, v2, cov2)
        return foster_pc(p.miss, p.cov, hbr), float(np.linalg.norm(p.miss))

    # --- 2./3. candidates in order, verified one by one ---
    baseline: list | None = None
    rejected: dict[str, int] = {}
    evaluated = 0
    chosen = None
    for dv in dv_grid:
        level = []
        for b in range(len(burn_s)):
            for d in range(6):
                pc_after, miss_after = evaluate(b, d, dv)
                evaluated += 1
                if pc_after <= pc_target:
                    level.append(Candidate(dv * DIRECTIONS[d][1], b, d, float(burn_s[b]), pc_after, miss_after,
                                           float(dv * unit_alt[b, d])))
        for cand in sorted(level, key=lambda c: (c.alt_change, -c.burn_s))[:MAX_PER_LEVEL]:
            if sum(rejected.values()) >= MAX_VERIFIED:
                break
            if baseline is None:
                baseline = _assessed(rescreen(cache, cache.asset_r, cache.asset_v), cache, conjunction, None, by_id)
            outcome = _verify(cand, cache, conjunction, sgp4_states, period, tca_s, (r2, v2, cov2), pc_target,
                              baseline, by_id)
            if isinstance(outcome, str):
                rejected[outcome] = rejected.get(outcome, 0) + 1
                continue
            chosen = (cand, outcome)
            break
        if chosen or sum(rejected.values()) >= MAX_VERIFIED:
            break
    if chosen is None:
        raise NoFeasibleManeuver(f"no burn up to {config.DELTA_V_MAX_MS:g} m/s meets Pc <= {pc_target:g} "
                                 f"and passes the checks (rejected: {rejected or 'none met the target'})")
    cand, v = chosen

    # --- options: the Δv sweep at the chosen burn time and direction (linear; the chosen row is non-linear) ---
    sign = DIRECTIONS[cand.d][1]
    options = []
    for dv in dv_grid:
        pc_after, miss_after = (v["pc_after"], v["miss_after"]) if np.isclose(dv, abs(cand.dv_ms)) else \
            evaluate(cand.b, cand.d, dv)
        options.append(ManeuverOption(
            burn_time_utc=v["burn_time"], direction=DIRECTIONS[cand.d][0], delta_v_ms=round(sign * float(dv), 4),
            pc_after=pc_after, miss_distance_after_km=round(miss_after, 4), meets_target=pc_after <= pc_target))

    total = abs(cand.dv_ms) + abs(v["return_dv_ms"])
    seconds = time.perf_counter() - t_start
    within = v["alt_change"] <= config.MAX_ALTITUDE_CHANGE_KM
    others = v["secondary"]
    worst = max((c.pc for c in others), default=0.0)
    after_note = (f"No other close approaches in the {cache.days:g}-day window after the burn." if not others else
                  f"{len(others)} other close approach{'es' if len(others) > 1 else ''} within "
                  f"{config.REPORT_THRESHOLD_KM:g} km after the burn, the highest at Pc {fmt_pc(worst)}, below the "
                  f"{fmt_pc(config.RESCREEN_REJECT_PC)} manoeuvre trigger.")
    briefing = (f"Recommended: {burn_words(DIRECTIONS[cand.d][0], cand.dv_ms)} at {fmt_time(v['burn_time'])}, "
                f"{(tca_s - cand.burn_s) / 3600:.1f} h before closest approach. Collision probability falls from "
                f"{fmt_pc(conjunction.pc)} to {fmt_pc(v['pc_after'])} and the miss distance grows to "
                f"{v['miss_after']:.1f} km. {after_note} Altitude changes by up to {v['alt_change']:.2f} km "
                f"({'within' if within else 'outside'} the {config.MAX_ALTITUDE_CHANGE_KM:g} km station-keeping "
                f"limit). Return burn of {abs(v['return_dv_ms']):.3g} m/s at {fmt_time(v['return_time'])}; "
                f"total {total:.3g} m/s.")
    notes = (f"Searched {len(burn_s)} burn times × 6 directions × {len(dv_grid)} Δv values "
             f"({evaluated} linear evaluations); verified {sum(rejected.values()) + 1} with the non-linear delta "
             f"method (rejected: {rejected or 'none'}). Linear vs non-linear Pc_after for the chosen burn: "
             f"{cand.pc_after:.3e} vs {v['pc_after']:.3e}. Re-screened {len(cache.objects)} nearby objects; "
             f"largest displacement {v['max_disp']:.1f} km (re-screen valid to "
             f"{cache.radius_km - cache.report_km:g} km). delta_v_ms is signed along the direction "
             f"(+ prograde / outward / orbit-normal). The re-screen and trajectory_after include the return burn. "
             f"Planned in {seconds:.1f} s.")
    log.info("plan %s: %s", conjunction.id, notes)
    return ManeuverPlan(
        source=catalog.source, generated_at=datetime.now(timezone.utc).replace(microsecond=0), notes=notes,
        conjunction_id=conjunction.id, pc_before=conjunction.pc, pc_target=pc_target,
        recommended=RecommendedBurn(
            burn_time_utc=v["burn_time"], hours_before_tca=round((tca_s - cand.burn_s) / 3600, 3),
            direction=DIRECTIONS[cand.d][0], delta_v_ms=round(cand.dv_ms, 4), pc_after=v["pc_after"],
            miss_distance_after_km=round(v["miss_after"], 4)),
        options=options,
        return_burn=ReturnBurn(burn_time_utc=v["return_time"], delta_v_ms=round(v["return_dv_ms"], 4)),
        total_delta_v_ms=round(total, 4),
        secondary_conjunctions=others,
        constraints=ManeuverConstraints(max_altitude_change_km=config.MAX_ALTITUDE_CHANGE_KM,
                                        altitude_change_km=round(v["alt_change"], 4), within_station_keeping=within),
        trajectory_before=v["before"], trajectory_after=v["after"], briefing=briefing)


def _assessed(events, cache: screen.NearCache, conjunction: Conjunction, shift, by_id,
              monte_carlo: bool = False) -> list[Conjunction]:
    """Re-screen events as assessed Conjunctions; shift(t_s) -> δ (6,) of the asset at t_s, or None."""
    asset = cache.asset
    out = []
    for e in events:
        tca = cache.start + timedelta(milliseconds=round(e.tca_s * 1000))
        s = state_at(asset, tca)
        if shift is not None:
            dx = shift(e.tca_s)
            s = s._replace(r=s.r + dx[:3], v=s.v + dx[3:])
        c = Conjunction(
            id=f"{asset.norad_id}-{e.obj.norad_id}-{tca:%Y%m%dT%H%M%SZ}", primary=conjunction.primary,
            secondary=ConjunctionObject(norad_id=e.obj.norad_id, name=e.obj.name, object_type=e.obj.object_type,
                                        tle_age_days=e.obj.tle_age_days),
            tca_utc=tca, hours_to_tca=round(e.tca_s / 3600, 3), miss_distance_km=round(e.miss_km, 4),
            relative_speed_kms=round(e.rel_speed_kms, 4), pc=None, pc_method="pending", pc_mc=None,
            risk_score=None, risk_level="UNASSESSED", confidence=None, encounter_plane=None, briefing=None)
        out.append(assess_states(c, s, state_at(by_id[e.obj.norad_id], tca), monte_carlo))
    return out


def _verify(cand: Candidate, cache: screen.NearCache, conjunction: Conjunction, sgp4_states, period: float,
            tca_s: float, secondary, pc_target: float, baseline: list[Conjunction], by_id) -> dict | str:
    """Non-linear check of one candidate: the plan's numbers, or the reason it is rejected."""
    r2, v2, cov2 = secondary
    tb = cand.burn_s
    ret_s = tca_s + period / 2
    traj_s = tb + np.arange(0.0, tca_s + period - tb + 1e-6, config.COARSE_STEP_S)
    win = cache.secs >= tb
    t_all = np.unique(np.concatenate([cache.secs[win], traj_s, [tca_s, ret_s]]))
    rb, vb = (x[0] for x in sgp4_states([tb]))
    m = ric_matrix(rb, vb)
    d, sign = DIRECTIONS[cand.d]
    dvec = sign * m[_RIC_ROW[d]] * abs(cand.dv_ms) * 1e-3
    pair = propagate(np.stack([np.concatenate([rb, vb]), np.concatenate([rb, vb + dvec])]), t_all - tb)
    dx = pair[:, 1] - pair[:, 0]  # δ (len(t_all), 6): burned minus nominal, two-body + J2

    def at(ts):
        return dx[np.searchsorted(t_all, ts)]

    # Pc and miss after (same covariances)
    s1 = state_at(cache.asset, conjunction.tca_utc)
    cov1 = state_covariance(s1)
    x_tca = at(tca_s)
    p = encounter_plane(s1[0] + x_tca[:3], s1[1] + x_tca[3:], cov1, r2, v2, cov2)
    pc_after = foster_pc(p.miss, p.cov, config.HARD_BODY_RADIUS_KM)
    if pc_after > pc_target:
        log.debug("burn %+.4f m/s dir %d at %.0f s: linear Pc %.2e, non-linear %.2e", cand.dv_ms, cand.d, tb,
                  cand.pc_after, pc_after)
        return "Pc above target (non-linear check)"

    # altitude change: largest radial offset from the burn to the return burn
    rt, vt = sgp4_states(traj_s)
    dtraj = at(traj_s)
    upto = traj_s <= ret_s
    rhat = rt / np.linalg.norm(rt, axis=1)[:, None]
    alt = float(np.abs(np.einsum("ij,ij->i", rhat[upto], dtraj[upto, :3])).max())
    if alt > config.MAX_ALTITUDE_CHANGE_KM:
        return "altitude change above limit"

    # return burn: remove the burn's semi-major-axis change half an orbit after TCA. Δa is taken exactly at
    # the burn point and removed at the return point, each time comparing osculating values at one position,
    # so J2 short-period terms cancel (comparing the two trajectories, ~40 km apart, left a ~0.1 km bias).
    # From then on the trajectory carries both burns (re-screen and trajectory_after).
    da = _osc_sma(rb, vb + dvec) - _osc_sma(rb, vb)
    k_ret = np.searchsorted(t_all, ret_s)
    r_b, v_b = pair[k_ret, 1, :3], pair[k_ret, 1, 3:]
    ihat = ric_matrix(r_b, v_b)[1]
    v_need = np.sqrt(MU * (2 / np.linalg.norm(r_b) - 1 / (_osc_sma(r_b, v_b) - da)))
    vi = float(v_b @ ihat)
    disc = vi * vi - float(v_b @ v_b) + v_need * v_need
    roots = [-vi + np.sqrt(disc), -vi - np.sqrt(disc)] if disc >= 0 else [v_need - np.linalg.norm(v_b)]
    ret_dv = min(roots, key=abs) * 1000.0
    later = t_all >= ret_s
    dx[later] += delta(r_b, v_b, ihat * ret_dv * 1e-3, t_all[later] - ret_s)
    dtraj = at(traj_s)

    # re-screen the whole window
    full = np.zeros((len(cache.secs), 6))
    full[win] = at(cache.secs[win])
    max_disp = float(np.linalg.norm(full[:, :3], axis=1).max())
    if max_disp > cache.radius_km - cache.report_km:
        return "displacement beyond the re-screen radius"

    def shift(ts):
        return np.array([np.interp(ts, cache.secs, full[:, k]) for k in range(6)])

    after = [e for e in rescreen(cache, cache.asset_r + full[:, :3], cache.asset_v + full[:, 3:]) if e.tca_s >= tb
             and not (e.obj.norad_id == conjunction.secondary.norad_id and abs(e.tca_s - tca_s) < SAME_EVENT_S)]
    after_c = _assessed(after, cache, conjunction, shift, by_id)
    reject_pc = config.RESCREEN_REJECT_PC

    def was_risky(c: Conjunction) -> bool:  # the same pass was already above the limit before the burn
        return any(b.secondary.norad_id == c.secondary.norad_id and b.pc >= reject_pc
                   and abs(b.hours_to_tca - c.hours_to_tca) * 3600 < SAME_EVENT_S for b in baseline)

    new = [c for c in after_c if c.pc >= reject_pc and not was_risky(c)]
    if new:
        log.debug("burn %+.4f m/s dir %d at %.0f s rejected: %s", cand.dv_ms, cand.d, tb,
                  [(c.secondary.name, c.miss_distance_km, f"{c.pc:.1e}") for c in new])
        return "creates a new conjunction above the manoeuvre trigger"

    # trajectories, ECEF
    t0 = np.datetime64(cache.start.replace(tzinfo=None), "ms")
    times = t0 + (traj_s * 1000).astype("timedelta64[ms]")
    rot = teme_to_ecef_matrices(times)
    to_ecef = (lambda r: np.einsum("ijt,tj->ti", rot, r))
    pts = (lambda r: [TrajectoryPoint(t=cache.start + timedelta(milliseconds=round(s * 1000)), x_km=round(float(x), 3),
                                      y_km=round(float(y), 3), z_km=round(float(z), 3))
                      for s, (x, y, z) in zip(traj_s, to_ecef(r))])
    when = (lambda s: cache.start + timedelta(milliseconds=round(s * 1000)))
    return {"pc_after": pc_after, "miss_after": float(np.linalg.norm(p.miss)), "alt_change": alt,
            "max_disp": max_disp, "secondary": after_c,  # Foster only (pc_mc null): MC here cost ~5 s of a 12 s plan (M5.3)
            "return_dv_ms": float(ret_dv), "return_time": when(ret_s), "burn_time": when(tb),
            "before": pts(rt), "after": pts(rt + dtraj[:, :3])}

"""M4.2-M4.3 delta method, re-screen and manoeuvre planner on a planted conjunction. No network."""

from datetime import timedelta

import numpy as np
import pytest
from sgp4.api import Satrec

from orbitshield import config, engine
from orbitshield.maneuver.delta import MU, delta, stm
from orbitshield.maneuver.planner import NoFeasibleManeuver, NoManeuverNeeded
from orbitshield.models import Catalog, Direction, ManeuverPlan, ObjectType, Source
from orbitshield.screening import screen
from orbitshield.screening.rescreen import rescreen
from test_screening import PLANTED_ID, _jd_to_dt, _planted, _truth, mix  # noqa: F401 (mix is a fixture)

R0 = 6878.0
N = np.sqrt(MU / R0 ** 3)  # mean motion, rad/s
PERIOD = 2 * np.pi / N


def circular():
    v = np.sqrt(MU / R0)
    return np.array([R0, 0.0, 0.0]), np.array([0.0, v * np.cos(1.7), v * np.sin(1.7)])  # 97.4° inclination


def test_zero_delta_v_changes_nothing():
    r0, v0 = circular()
    assert np.abs(delta(r0, v0, np.zeros(3), np.linspace(0, 10 * PERIOD, 50))).max() == 0.0


@pytest.mark.parametrize("orbits", [5, 10, 20])
def test_in_track_burn_drifts_three_dv_t(orbits):
    """A small prograde Δv raises the orbit and the asset falls behind by about 3·Δv·t (Clohessy-Wiltshire secular
    term; the 2·Δv/n oscillation is small after several orbits)."""
    r0, v0 = circular()
    dv = 1e-5  # km/s = 1 cm/s
    t = np.array([0.0, orbits * PERIOD])
    d = delta(r0, v0, dv * v0 / np.linalg.norm(v0), t)[-1]
    from orbitshield.maneuver.delta import propagate
    x = propagate(np.concatenate([r0, v0])[None], t)[-1, 0]
    along = d[:3] @ (x[3:] / np.linalg.norm(x[3:]))
    assert along == pytest.approx(-3 * dv * t[-1], rel=0.10)


def test_stm_matches_non_linear_delta():
    r0, v0 = circular()
    t = np.linspace(0, 30 * 3600, 31)
    _, phi = stm(r0, v0, t)
    dv = np.array([0.0, 3e-5, -2e-5])
    lin = phi[-1] @ np.concatenate([np.zeros(3), dv])
    full = delta(r0, v0, dv, t)[-1]
    assert np.linalg.norm(lin[:3] - full[:3]) < 1e-3 * np.linalg.norm(full[:3])


# --- planner on a planted conjunction (0.1 km offset: Pc well above the target) ---


@pytest.fixture(scope="module")
def planted_close(mix):  # noqa: F811
    iss = mix[25544]
    a = Satrec.twoline2rv(iss.tle_line1, iss.tle_line2)
    jd_c = a.jdsatepoch + a.jdsatepochF + 0.3
    b, l1, l2 = _planted(a, jd_c, offset_km=0.1)
    jd_truth, _ = _truth(a, b, jd_c)
    obj = iss.model_copy(update={"norad_id": PLANTED_ID, "name": "PLANTED (MOCK)", "object_type": ObjectType.DEBRIS,
                                 "is_asset": False, "tle_line1": l1, "tle_line2": l2})
    catalog = Catalog(source=Source.SCENARIO, generated_at=_jd_to_dt(jd_c), count=len(mix) + 1,
                      objects=[iss, obj, *[o for o in mix.values() if o.norad_id != 25544]])
    start = (_jd_to_dt(jd_truth) - timedelta(hours=7)).replace(microsecond=0)
    found = engine.screen_asset(catalog, 25544, start, days=8 / 24)
    passes = [c for c in found if c.secondary.norad_id == PLANTED_ID]  # it meets the ISS about once per orbit
    conj = engine.assess(min(passes, key=lambda c: abs((c.tca_utc - _jd_to_dt(jd_truth)).total_seconds())), catalog)
    return catalog, start, conj


def test_near_cache_and_rescreen_reproduce_the_screen(planted_close):
    catalog, start, conj = planted_close
    cache = screen.near_cache(25544)
    assert cache.start == start and PLANTED_ID in {o.norad_id for o in cache.objects}
    events = rescreen(cache, cache.asset_r, cache.asset_v)
    hit = min((e for e in events if e.obj.norad_id == PLANTED_ID), key=lambda e: abs(e.tca_s / 3600 - conj.hours_to_tca))
    assert abs(hit.tca_s / 3600 - conj.hours_to_tca) * 3600 < 1.0 and abs(hit.miss_km - conj.miss_distance_km) < 0.01


def test_plan_end_to_end(planted_close):
    catalog, _, conj = planted_close
    assert conj.pc > 1e-4
    plan = engine.plan_maneuver(conj, catalog, pc_target=1e-6)
    ManeuverPlan.model_validate(plan.model_dump())
    rec = plan.recommended
    assert plan.conjunction_id == conj.id and plan.pc_before == conj.pc and rec.pc_after <= 1e-6
    assert config.DELTA_V_MIN_MS <= abs(rec.delta_v_ms) <= config.DELTA_V_MAX_MS
    assert rec.hours_before_tca * 3600 >= 0.99 * 2 * np.pi / Satrec.twoline2rv(
        catalog.objects[0].tle_line1, catalog.objects[0].tle_line2).no_kozai * 60  # at least 1 orbit before TCA
    assert rec.miss_distance_after_km > conj.miss_distance_km
    # options: the Δv sweep at the chosen time and direction; the chosen row is the first that meets the target
    assert len(plan.options) == config.DELTA_V_GRID_POINTS
    assert all(o.burn_time_utc == rec.burn_time_utc and o.direction == rec.direction for o in plan.options)
    first_ok = next(o for o in plan.options if o.meets_target)
    assert first_ok.delta_v_ms == rec.delta_v_ms and first_ok.pc_after == rec.pc_after
    assert all(o.meets_target == (o.pc_after <= 1e-6) for o in plan.options)
    # return burn: after TCA, total = both magnitudes; an in-track burn is undone by an opposite one of similar size
    assert plan.return_burn.burn_time_utc > conj.tca_utc
    assert plan.total_delta_v_ms == pytest.approx(abs(rec.delta_v_ms) + abs(plan.return_burn.delta_v_ms), abs=2e-4)
    if rec.direction == Direction.IN_TRACK:
        assert np.sign(plan.return_burn.delta_v_ms) == -np.sign(rec.delta_v_ms)
        assert abs(plan.return_burn.delta_v_ms) == pytest.approx(abs(rec.delta_v_ms), rel=0.25)
    c = plan.constraints
    assert c.max_altitude_change_km == 1.0 and 0 < c.altitude_change_km <= 1.0 and c.within_station_keeping
    # trajectories: ECEF, 60 s apart, from the burn to TCA + 1 orbit, same times, diverging after the burn
    before, after = plan.trajectory_before, plan.trajectory_after
    assert len(before) == len(after) > 60 and before[0].t == rec.burn_time_utc
    assert all(b.t == a.t for b, a in zip(before, after))
    assert (before[1].t - before[0].t).total_seconds() == 60
    assert 6600 < np.linalg.norm([before[0].x_km, before[0].y_km, before[0].z_km]) < 6900
    assert before[0].x_km == pytest.approx(after[0].x_km, abs=1e-3)
    assert plan.briefing.startswith("Recommended:") and "Return burn" in plan.briefing
    assert not any(x.secondary.norad_id == PLANTED_ID and abs((x.tca_utc - conj.tca_utc).total_seconds()) < 600
                   for x in plan.secondary_conjunctions)  # the avoided pass itself is not listed (other passes may be)
    assert all(x.tca_utc >= rec.burn_time_utc and x.pc is not None for x in plan.secondary_conjunctions)


def test_no_maneuver_needed(planted_close):
    catalog, _, conj = planted_close
    with pytest.raises(NoManeuverNeeded):
        engine.plan_maneuver(conj, catalog, pc_target=conj.pc)


def test_tca_too_soon_is_infeasible(planted_close):
    catalog, _, conj = planted_close
    soon = conj.model_copy(update={"hours_to_tca": 0.5})  # window starts 30 min before TCA: < 1 orbit
    screen.screen(catalog, 25544, (conj.tca_utc - timedelta(hours=0.5)).replace(microsecond=0), days=1 / 24)
    with pytest.raises(NoFeasibleManeuver):
        engine.plan_maneuver(soon, catalog, pc_target=1e-6)

"""M2.2 Asset-centric screening on a catalog: prefilter, chunked SGP4, closest approaches, Conjunctions.

Steps (PROJECT_CONTEXT.md Section 5.3, Screening):
1. Altitude-band prefilter (prefilter.py).
2. SGP4 for the asset and, in chunks, the candidates on the coarse grid (60 s over 7 days), TEME.
3. Range-rate brackets, gated, refined by Brent on direct SGP4 of the two objects (core.py).
4. Keep miss <= report_km and build contract Conjunctions (Section 8.3.2), Pc still pending.

Each screen also keeps, per asset, the candidate samples that pass near the asset (NearCache,
M4.3), so a manoeuvre's new trajectory can be re-screened without propagating the candidates again.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np

from orbitshield import config
from orbitshield.data.degrade import degrade
from orbitshield.models import (AssetRef, Catalog, CatalogObject, Conjunction, ConjunctionList, ConjunctionObject,
                                Degradation, RiskLevel, Window)
from orbitshield.propagation.sgp4_batch import julian, satrecs, teme_states, time_grid
from orbitshield.screening.core import Event, screen_trajectories
from orbitshield.screening.prefilter import prefilter


@dataclass
class ScreenStats:
    catalog_size: int = 0
    candidates: int = 0
    events: int = 0
    seconds: dict[str, float] = field(default_factory=dict)  # prefilter, propagation, search, refine, total


@dataclass
class NearCache:
    """Candidate samples near the asset from the latest screen of one asset (M4.3 re-screens).

    A sample pair (k, k+1) is kept when its coarse range is within RESCREEN_RADIUS_KM plus the
    screening gate (relative speed × step / 2), so a trajectory displaced by up to
    radius - report_km is re-screened exactly as a full screen would (same brackets, same gate).
    """

    catalog: Catalog
    asset: CatalogObject
    start: datetime  # window start (UTC)
    days: float
    report_km: float
    step_s: float
    radius_km: float
    secs: np.ndarray  # (T,) seconds after the window start (first sample at -step)
    jd0: float  # Julian date (whole, fraction) of the window start
    fr0: float
    asset_r: np.ndarray  # (T, 3) TEME km, SGP4
    asset_v: np.ndarray
    objects: list[CatalogObject]  # candidates with at least one kept sample
    obj_idx: np.ndarray  # (M,) index into objects, rows sorted by (object, time)
    t_idx: np.ndarray  # (M,) index into secs
    r: np.ndarray  # (M, 3) TEME km
    v: np.ndarray  # (M, 3) TEME km/s


_near: dict[tuple, NearCache] = {}  # latest screen per (asset NORAD ID, catalog degradation)


def near_cache(asset_id: int, degradation: tuple = (0.0, 0.0, 0.0)) -> NearCache | None:
    return _near.get((asset_id, degradation))


def find_asset(catalog: Catalog, asset_id: int) -> CatalogObject:
    asset = next((o for o in catalog.objects if o.norad_id == asset_id), None)
    if asset is None:
        raise ValueError(f"No TLE for NORAD {asset_id}")
    return asset


def _block(o: CatalogObject) -> ConjunctionObject:
    return ConjunctionObject(norad_id=o.norad_id, name=o.name, object_type=o.object_type, tle_age_days=o.tle_age_days)


def screen(catalog: Catalog, asset_id: int, start: datetime, days: float = config.PREDICTION_WINDOW_DAYS,
           report_km: float = config.REPORT_THRESHOLD_KM, step_s: float = config.COARSE_STEP_S,
           chunk: int = config.SCREEN_CHUNK_OBJECTS) -> tuple[list[Conjunction], ScreenStats]:
    """Conjunctions of the asset with every catalog object within report_km over the window, sorted by TCA."""
    t_start = time.perf_counter()
    stats = ScreenStats(catalog_size=catalog.count)
    asset = find_asset(catalog, asset_id)
    cands = prefilter(catalog.objects, asset)
    stats.candidates = len(cands)
    stats.seconds["prefilter"] = time.perf_counter() - t_start

    # One extra coarse step before and after the window (rounded up to whole steps), so a minimum
    # near either edge still has samples on both sides; only TCAs inside the window are reported.
    window_s = days * 86400.0
    n_steps = int(np.ceil(window_s / step_s - 1e-9)) + 2
    t0 = start.astimezone(timezone.utc)
    times = time_grid(t0 - timedelta(seconds=step_s), n_steps * step_s / 86400.0, step_s)
    secs = (times - times[0]) / np.timedelta64(1, "s") - step_s  # seconds after the window start
    jd0, fr0 = (float(x[0]) for x in julian(times[:1] + np.timedelta64(int(step_s * 1000), "ms")))
    (asset_sat,), asset_bad = satrecs([asset])
    tp = time.perf_counter()
    ra, va, _ = teme_states([asset_sat], asset_bad, times)
    stats.seconds["propagation"] = time.perf_counter() - tp
    stats.seconds["refine"] = 0.0
    stats.seconds["search"] = 0.0

    def sgp4_at(sat, s):
        e, r, v = sat.sgp4(jd0, fr0 + s / 86400.0)
        return (np.array(r), np.array(v)) if e == 0 else (np.full(3, np.nan), np.full(3, np.nan))

    events: list[tuple[Event, CatalogObject]] = []
    near_objs, near_rows = [], []  # NearCache parts
    for c0 in range(0, len(cands), chunk):
        objs = cands[c0:c0 + chunk]
        sats, bad = satrecs(objs)
        off = np.array([o._offset_km for o in objs])  # robustness-lab position noise (data/degrade.py), else 0
        tp = time.perf_counter()
        r, v, _ = teme_states(sats, bad, times)
        if off.any():
            r += off[:, None, :]
        stats.seconds["propagation"] += time.perf_counter() - tp

        refine_time = [0.0]

        def state_fn(i, s, sats=sats, off=off, refine_time=refine_time):
            tr = time.perf_counter()
            (rc, vc), (r_a, v_a) = sgp4_at(sats[i], s), sgp4_at(asset_sat, s)
            refine_time[0] += time.perf_counter() - tr
            return rc + off[i] - r_a, vc - v_a

        ts = time.perf_counter()
        found = screen_trajectories(secs, (ra[0], va[0]), (r, v), [o.norad_id for o in objs], report_km, state_fn)
        stats.seconds["search"] += time.perf_counter() - ts - refine_time[0]
        stats.seconds["refine"] += refine_time[0]
        by_id = {o.norad_id: o for o in objs}
        events += [(e, by_id[e.norad_id]) for e in found if 0.0 <= e.tca_s <= window_s]

        with np.errstate(invalid="ignore"):
            d = np.linalg.norm(r - ra, axis=2)
            speed = np.linalg.norm(v - va, axis=2)
            pair = (np.minimum(d[:, :-1], d[:, 1:])
                    <= config.RESCREEN_RADIUS_KM + np.maximum(speed[:, :-1], speed[:, 1:]) * step_s / 2)
        keep = np.zeros(d.shape, bool)
        keep[:, :-1] |= pair
        keep[:, 1:] |= pair
        rows_o, rows_t = np.nonzero(keep)  # row-major: sorted by (object, time)
        if len(rows_o):
            used, local = np.unique(rows_o, return_inverse=True)
            near_rows.append((local + len(near_objs), rows_t, r[keep], v[keep]))
            near_objs += [objs[i] for i in used]

    conjunctions = []
    for e, obj in sorted(events, key=lambda x: x[0].tca_s):
        tca = t0 + timedelta(milliseconds=round(e.tca_s * 1000))
        conjunctions.append(Conjunction(
            id=f"{asset.norad_id}-{obj.norad_id}-{tca:%Y%m%dT%H%M%SZ}",
            primary=_block(asset), secondary=_block(obj),
            tca_utc=tca, hours_to_tca=round(e.tca_s / 3600, 3),
            miss_distance_km=round(e.miss_km, 4), relative_speed_kms=round(e.rel_speed_kms, 4),
            pc=None, pc_method="pending", pc_mc=None, risk_score=None, risk_level=RiskLevel.UNASSESSED,
            confidence=None, encounter_plane=None, briefing=None,
        ))
    stats.events = len(conjunctions)
    cat = (lambda k, dt: np.concatenate([x[k] for x in near_rows]).astype(dt) if near_rows else np.zeros(0, dt))
    _near[(asset.norad_id, catalog._degradation)] = NearCache(
        catalog, asset, t0, days, report_km, step_s, config.RESCREEN_RADIUS_KM, secs, jd0, fr0, ra[0], va[0],
        near_objs, cat(0, np.int32), cat(1, np.int32),
        np.concatenate([x[2] for x in near_rows]) if near_rows else np.zeros((0, 3)),
        np.concatenate([x[3] for x in near_rows]) if near_rows else np.zeros((0, 3)))
    stats.seconds["total"] = time.perf_counter() - t_start
    return conjunctions, stats


def conjunction_list(catalog: Catalog, asset_id: int, start: datetime,
                     days: float = config.PREDICTION_WINDOW_DAYS, report_km: float = config.REPORT_THRESHOLD_KM,
                     age_offset_days: float = 0.0, noise_km: float = 0.0,
                     drop_fraction: float = 0.0) -> tuple[ConjunctionList, ScreenStats, Catalog]:
    """Degrade the catalog (robustness lab, data/degrade.py), screen it, and wrap the result in the
    Section 8.3.2 envelope. Returns the degraded catalog too: assess and plan with that one."""
    catalog = degrade(catalog, asset_id, age_offset_days, noise_km, drop_fraction)
    conjunctions, stats = screen(catalog, asset_id, start, days, report_km)
    asset = find_asset(catalog, asset_id)
    notes = (f"Screened {stats.candidates} of {stats.catalog_size} objects (altitude-band prefilter "
             f"±{config.PREFILTER_MARGIN_KM:g} km) over {days:g} days at {config.COARSE_STEP_S:g} s "
             f"in {stats.seconds['total']:.1f} s.")
    if catalog._degradation != (0.0, 0.0, 0.0):
        notes += " " + catalog.notes[catalog.notes.index("Degraded for the robustness lab"):]
    result = ConjunctionList(
        source=catalog.source, generated_at=datetime.now(timezone.utc).replace(microsecond=0), notes=notes,
        asset=AssetRef(norad_id=asset.norad_id, name=asset.name), window=Window(start_utc=start, days=days),
        degradation=Degradation(age_offset_days=age_offset_days, noise_km=noise_km, drop_fraction=drop_fraction),
        conjunctions=conjunctions,
    )
    return result, stats, catalog

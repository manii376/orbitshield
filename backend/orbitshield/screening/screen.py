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
from sgp4.api import Satrec

from orbitshield import config
from orbitshield.data.degrade import degrade
from orbitshield.models import (AssetRef, Catalog, CatalogObject, Conjunction, ConjunctionList, ConjunctionObject,
                                Degradation, RiskLevel, Window)
from orbitshield.propagation.sgp4_batch import julian, satrecs, teme_states, time_grid
from orbitshield.screening.core import screen_trajectories
from orbitshield.screening.prefilter import prefilter
from orbitshield.screening.workers import run_chunks


@dataclass
class ScreenStats:
    catalog_size: int = 0
    candidates: int = 0
    events: int = 0
    workers: int = 1  # processes that screened the chunks
    # prefilter and total: wall-clock; propagation, search, refine: summed over the workers (CPU time)
    seconds: dict[str, float] = field(default_factory=dict)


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


def screen_chunk(asset_lines: tuple[str, str], objs: list[tuple], times: np.ndarray, secs: np.ndarray,
                 jd0: float, fr0: float, report_km: float, step_s: float, window_s: float, radius_km: float) -> dict:
    """Screen one chunk of candidates (pure function: runs here or in a worker process, screening/workers.py).

    objs: (norad_id, line1, line2, offset_km) per candidate; offset_km is the robustness-lab position noise.
    Returns events (norad_id, tca_s, miss_km, rel_speed_kms) inside the window, the chunk's near-asset
    samples for NearCache (local object index, time index, r, v; sorted by object then time) and timings.
    """
    seconds = {"propagation": 0.0, "search": 0.0, "refine": 0.0}
    tp = time.perf_counter()
    asset_sat = Satrec.twoline2rv(*asset_lines)
    ra, va, _ = teme_states([asset_sat], np.zeros(1, bool), times)
    ra, va = ra[0], va[0]
    sats, bad = [], np.zeros(len(objs), bool)
    for k, (_, l1, l2, _) in enumerate(objs):
        try:
            sats.append(Satrec.twoline2rv(l1, l2))
        except Exception:  # an odd TLE must not stop the batch; sgp4 flags most bad TLEs via error codes
            bad[k] = True
            sats.append(None)
    off = np.array([o[3] for o in objs], dtype=float).reshape(len(objs), 3)
    r, v, _ = teme_states(sats, bad, times)
    if off.any():
        r += off[:, None, :]
    seconds["propagation"] = time.perf_counter() - tp

    def sgp4_at(sat, s):
        e, rr, vv = sat.sgp4(jd0, fr0 + s / 86400.0)
        return (np.array(rr), np.array(vv)) if e == 0 else (np.full(3, np.nan), np.full(3, np.nan))

    def state_fn(i, s):
        tr = time.perf_counter()
        (rc, vc), (r_a, v_a) = sgp4_at(sats[i], s), sgp4_at(asset_sat, s)
        seconds["refine"] += time.perf_counter() - tr
        return rc + off[i] - r_a, vc - v_a

    ts = time.perf_counter()
    found = screen_trajectories(secs, (ra, va), (r, v), [o[0] for o in objs], report_km, state_fn)
    events = [(e.norad_id, e.tca_s, e.miss_km, e.rel_speed_kms) for e in found if 0.0 <= e.tca_s <= window_s]

    with np.errstate(invalid="ignore"):
        d = np.linalg.norm(r - ra, axis=2)
        speed = np.linalg.norm(v - va, axis=2)
        pair = (np.minimum(d[:, :-1], d[:, 1:]) <= radius_km + np.maximum(speed[:, :-1], speed[:, 1:]) * step_s / 2)
    keep = np.zeros(d.shape, bool)
    keep[:, :-1] |= pair
    keep[:, 1:] |= pair
    rows_o, rows_t = np.nonzero(keep)  # row-major: sorted by (object, time)
    used, local = np.unique(rows_o, return_inverse=True)
    seconds["search"] = time.perf_counter() - ts - seconds["refine"]
    return {"events": events, "used": used.astype(np.int64), "obj": local.astype(np.int32), "t": rows_t.astype(np.int32),
            "r": r[keep], "v": v[keep], "seconds": seconds}


def screen(catalog: Catalog, asset_id: int, start: datetime, days: float = config.PREDICTION_WINDOW_DAYS,
           report_km: float = config.REPORT_THRESHOLD_KM, step_s: float = config.COARSE_STEP_S,
           chunk: int = config.SCREEN_CHUNK_OBJECTS,
           workers: int | None = None) -> tuple[list[Conjunction], ScreenStats]:
    """Conjunctions of the asset with every catalog object within report_km over the window, sorted by TCA.

    Chunks of candidates are screened in parallel worker processes (screening/workers.py; workers=None:
    config.SCREEN_WORKERS, 1: in this process). Chunks are independent, so the result is the same either way.
    """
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
    ra, va, _ = teme_states([asset_sat], asset_bad, times)

    asset_lines = (asset.tle_line1, asset.tle_line2)
    tasks = [(asset_lines, [(o.norad_id, o.tle_line1, o.tle_line2, o._offset_km) for o in cands[c0:c0 + chunk]],
              times, secs, jd0, fr0, report_km, step_s, window_s, config.RESCREEN_RADIUS_KM)
             for c0 in range(0, len(cands), chunk)]
    workers = config.SCREEN_WORKERS if workers is None else workers
    results, stats.workers = run_chunks(tasks, workers)
    stats.seconds.update({k: sum(res["seconds"][k] for res in results) for k in ("propagation", "search", "refine")})

    events: list[tuple[tuple, CatalogObject]] = []
    near_objs, near_rows = [], []  # NearCache parts
    by_id = {o.norad_id: o for o in cands}
    for c0, res in zip(range(0, len(cands), chunk), results):
        events += [(e, by_id[e[0]]) for e in res["events"]]
        if len(res["obj"]):
            near_rows.append((res["obj"] + len(near_objs), res["t"], res["r"], res["v"]))
            near_objs += [cands[c0 + i] for i in res["used"]]

    conjunctions = []
    for (_, tca_s, miss_km, speed_kms), obj in sorted(events, key=lambda x: x[0][1]):
        tca = t0 + timedelta(milliseconds=round(tca_s * 1000))
        conjunctions.append(Conjunction(
            id=f"{asset.norad_id}-{obj.norad_id}-{tca:%Y%m%dT%H%M%SZ}",
            primary=_block(asset), secondary=_block(obj),
            tca_utc=tca, hours_to_tca=round(tca_s / 3600, 3),
            miss_distance_km=round(miss_km, 4), relative_speed_kms=round(speed_kms, 4),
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

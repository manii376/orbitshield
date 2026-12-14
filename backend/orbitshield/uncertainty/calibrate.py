"""M3.2 Calibrate the TLE-age uncertainty model from Space-Track TLE history.

Run once:  python -m orbitshield.uncertainty.calibrate
Writes backend/orbitshield/uncertainty/calibration.json and notebooks/mani/calibration_rms_vs_age.png.

Method: for each sampled object, take every pair of its TLEs whose epochs are 0-10 days apart,
propagate the older TLE to the newer one's epoch with SGP4, and express the position and velocity
difference in the newer TLE's RIC frame. Bin the pairs by age (0.5-day bins), take the RMS per axis
(after dropping gross outliers: manoeuvres, cross-tags) and fit sigma = a + b·age + c·age² with
a, b, c >= 0 by non-negative least squares on relative residuals (each bin weighted by √count / RMS),
so the fit is as good at 1 day as at 10 days.
Limitation: the newer TLE is a proxy for the truth, not the truth, so the errors include the newer
TLE's own error (this mainly raises the intercept a).

Space-Track policy (space-track.org/documentation, read 2026-12-14): gp_history is "1 / lifetime":
store an object's history and never download it again; "for queries of many objects or large date
ranges" the yearly zip files are recommended; overall < 30 requests/min and < 300/hour.
We make one gp_history query per regime (comma-separated NORAD IDs, 30 days), cache the result in
data/cache/spacetrack/ and never query again while that file exists (each query = login, query, logout).
"""

import json
import logging
from datetime import datetime, timedelta, timezone

import numpy as np
from scipy.optimize import nnls
from sgp4.api import Satrec

from orbitshield import config
from orbitshield.data import spacetrack
from orbitshield.screening.prefilter import altitude_band
from orbitshield.uncertainty.model import AXES, CALIBRATION_PATH, VEL_AXES, ric_matrix

log = logging.getLogger(__name__)

OBJECTS_PER_REGIME = 300
HISTORY_DAYS = 30
MAX_AGE_DAYS = 10.0
BIN_EDGES = np.arange(0.0, MAX_AGE_DAYS + 0.25, 0.5)  # narrow bins: a bin's RMS is √mean(σ²), above σ(mean age)
MIN_BIN_COUNT = 30
OUTLIER_SIGMAS = 5.0  # drop |e - median| > 5 robust sigmas (1.4826 × MAD) per bin and axis
LEO_APOGEE_KM = 2000.0
MIN_PERIGEE_KM = 300.0  # below this, objects are re-entering and their errors are not representative
SEED = 42
PLOT_PATH = config.REPO_ROOT / "notebooks" / "mani" / "calibration_rms_vs_age.png"
REGIMES = {"low": "perigee < 600 km", "high": "perigee >= 600 km (LEO, apogee < 2000 km)"}


def select_objects(catalog, boundary_km: float) -> dict[str, list[int]]:
    """Random sample of LEO objects with a fresh TLE (< 3 days) per regime. Starlink is left out:
    its frequent autonomous manoeuvres would dominate the errors of the < 600 km sample."""
    pools: dict[str, list[int]] = {"low": [], "high": []}
    for o in catalog.objects:
        band = altitude_band(o)
        if (band is None or o.tle_age_days > 3 or o.name.upper().startswith("STARLINK")
                or band.apogee_km >= LEO_APOGEE_KM or band.perigee_km < MIN_PERIGEE_KM):
            continue
        pools["low" if band.perigee_km < boundary_km else "high"].append(o.norad_id)
    rng = np.random.default_rng(SEED)
    return {k: sorted(rng.choice(sorted(v), size=min(OBJECTS_PER_REGIME, len(v)), replace=False).tolist())
            for k, v in pools.items()}


def history(regime: str, ids: list[int], now: datetime, fetch=spacetrack.download_gp) -> dict:
    """The cached gp_history download for a regime, or one query (then cached for good)."""
    path = config.DATA_CACHE_DIR / "spacetrack" / f"gp_history_{regime}.json"
    if path.exists():
        log.info("using cached %s (never re-queried, Space-Track policy)", path.name)
        return json.loads(path.read_text(encoding="utf-8"))
    start, end = (now - timedelta(days=HISTORY_DAYS)).date(), (now + timedelta(days=1)).date()
    url = (f"{spacetrack.BASE}/basicspacedata/query/class/gp_history/NORAD_CAT_ID/{','.join(map(str, ids))}"
           f"/EPOCH/{start}--{end}/orderby/NORAD_CAT_ID,EPOCH"
           "/predicates/NORAD_CAT_ID,EPOCH,TLE_LINE1,TLE_LINE2/format/json")
    text = fetch(url)
    if not spacetrack.looks_like_gp_json(text):
        raise RuntimeError(f"unexpected gp_history response: {text[:80]!r}")
    data = {"ids": ids, "epoch_range": f"{start}--{end}", "downloaded_at": now.isoformat(), "rows": json.loads(text)}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def pair_errors(rows: list[dict]) -> np.ndarray:
    """(n, 7) rows of age (days), RIC position error (km) and RIC velocity error (km/s) for all
    TLE pairs of each object with 0 < age <= MAX_AGE_DAYS (older propagated to newer's epoch)."""
    by_obj: dict[str, dict[str, Satrec]] = {}
    for row in rows:
        l1, l2 = row["TLE_LINE1"], row["TLE_LINE2"]
        by_obj.setdefault(row["NORAD_CAT_ID"], {})[l1[18:32]] = Satrec.twoline2rv(l1, l2)  # dedupe by epoch
    out = []
    for sats in by_obj.values():
        sats = sorted(sats.values(), key=lambda s: s.jdsatepoch + s.jdsatepochF)
        jd = np.array([s.jdsatepoch for s in sats])
        fr = np.array([s.jdsatepochF for s in sats])
        ep = jd + fr
        states = [s.sgp4(s.jdsatepoch, s.jdsatepochF) for s in sats]  # each TLE at its own epoch
        for i, s in enumerate(sats):
            j = np.nonzero((ep > ep[i] + 1 / 1440) & (ep <= ep[i] + MAX_AGE_DAYS))[0]
            if not len(j):
                continue
            e, r, v = s.sgp4_array(jd[j], fr[j])
            for k, jj in enumerate(j):
                e_new, r_new, v_new = states[jj]
                if e[k] or e_new:
                    continue
                m = ric_matrix(r_new, v_new)
                out.append([ep[jj] - ep[i], *(m @ (r[k] - r_new)), *(m @ (v[k] - np.array(v_new)))])
    return np.array(out).reshape(-1, 7)


def bin_rms(err: np.ndarray) -> list[dict]:
    """Per age bin: count, mean age, outliers dropped and RMS per axis (position km, velocity km/s)."""
    bins = []
    for lo, hi in zip(BIN_EDGES[:-1], BIN_EDGES[1:]):
        sel = err[(err[:, 0] > lo) & (err[:, 0] <= hi)]
        if len(sel) < MIN_BIN_COUNT:
            continue
        rms, dropped = {}, 0
        for col, axis in enumerate(AXES + VEL_AXES, start=1):
            x = sel[:, col]
            med = np.median(x)
            robust = 1.4826 * np.median(np.abs(x - med))
            keep = np.abs(x - med) <= OUTLIER_SIGMAS * robust if robust > 0 else np.ones(len(x), bool)
            dropped = max(dropped, int((~keep).sum()))
            rms[axis] = float(np.sqrt(np.mean(x[keep] ** 2)))
        bins.append({"age_lo": float(lo), "age_hi": float(hi), "mean_age": float(sel[:, 0].mean()),
                     "pairs": len(sel), "max_outliers_dropped": dropped, "rms": rms})
    return bins


def fit(bins: list[dict], axis: str) -> list[float]:
    """a, b, c >= 0 of sigma = a + b·age + c·age², least squares on relative residuals, weighted by √pairs."""
    age = np.array([b["mean_age"] for b in bins])
    y = np.array([b["rms"][axis] for b in bins])
    w = np.sqrt([b["pairs"] for b in bins]) / y
    coef, _ = nnls(np.stack([w, w * age, w * age * age], axis=1), w * y)
    return [float(f"{c:.6g}") for c in coef]


def plot(result: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    ages = np.linspace(0, MAX_AGE_DAYS, 101)
    for ax, (name, reg) in zip(axs, result["regimes"].items()):
        for axis, color in zip(AXES, ("#1f77b4", "#d62728", "#2ca02c")):
            a, b, c = reg[axis]
            ax.plot([x["mean_age"] for x in reg["bins"]], [x["rms"][axis] for x in reg["bins"]], "o", color=color,
                    label=f"{axis.replace('_', '-')} RMS")
            ax.plot(ages, a + b * ages + c * ages ** 2, "-", color=color, alpha=0.7, label=f"{axis.replace('_', '-')} fit")
        ax.set_yscale("log")
        ax.set_title(f"{name}: {REGIMES[name]} ({reg['objects']} objects, {reg['pairs']:,} pairs)", fontsize=9)
        ax.set_xlabel("TLE age (days)")
        ax.grid(True, which="both", alpha=0.3)
    axs[0].set_ylabel("RMS position error (km)")
    axs[1].legend(fontsize=8)
    fig.suptitle("TLE prediction error vs age (older TLE propagated to newer TLE epoch, RIC frame)", fontsize=10)
    fig.tight_layout()
    PLOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(PLOT_PATH, dpi=120)


def calibrate(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    boundary = 600.0
    hist = {}
    for name in REGIMES:
        path = config.DATA_CACHE_DIR / "spacetrack" / f"gp_history_{name}.json"
        ids = None
        if not path.exists():
            catalog = spacetrack.load_catalog()
            ids = select_objects(catalog, boundary)[name]
        hist[name] = history(name, ids, now)
    result = {
        "model": "sigma(age) = a + b*age + c*age^2; age = TLE age in days (negative -> 0); "
                 "position sigma in km, velocity sigma in km/s; RIC axes",
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "source": "Space-Track gp_history, one query per regime, cached in data/cache/spacetrack/",
        "method": ("all TLE pairs of an object 0-10 days apart; older TLE propagated (SGP4) to the newer "
                   "TLE's epoch; error in the newer TLE's RIC frame; 0.5-day age bins; per bin and axis, "
                   f"|e - median| > {OUTLIER_SIGMAS:g} x 1.4826 x MAD dropped, then RMS; NNLS fit "
                   "on relative residuals, weighted by sqrt(pairs) / RMS"),
        "limitations": "the newer TLE is a proxy for truth, not truth; Starlink excluded; LEO only "
                       "(objects above 2000 km use the 'high' parameters)",
        "regime_boundary_perigee_km": boundary,
        "regimes": {},
    }
    for name, h in hist.items():
        err = pair_errors(h["rows"])
        bins = bin_rms(err)
        result["regimes"][name] = {
            "description": REGIMES[name], "history_epochs": h["epoch_range"], "objects": len(h["ids"]),
            "objects_with_tles": len({r["NORAD_CAT_ID"] for r in h["rows"]}), "tles": len(h["rows"]),
            "pairs": int(len(err)),
            **{axis: fit(bins, axis) for axis in AXES + VEL_AXES},
            "bins": bins,
        }
    CALIBRATION_PATH.write_text(json.dumps(result, indent=1), encoding="utf-8")
    plot(result)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = calibrate()
    for name, reg in res["regimes"].items():
        print(f"{name}: {reg['objects']} objects, {reg['tles']} TLEs, {reg['pairs']:,} pairs")
        for axis in AXES:
            a, b, c = reg[axis]
            print(f"  {axis:12s} a={a:.4g} b={b:.4g} c={c:.4g}  " +
                  "  ".join(f"{t}d={a + b * t + c * t * t:.3f} km" for t in (1, 3, 7)))

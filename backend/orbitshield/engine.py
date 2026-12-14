"""Public engine facade (PROJECT_CONTEXT.md Section 8.4).

This is the ONLY module teammate's code (scenarios/, benchmarks/) may import.
Signatures are part of the contract; change them only through Section 8.5.
"""

import logging
from datetime import datetime

from orbitshield import config
from orbitshield.data import celestrak, snapshot, spacetrack, synthetic, tle
from orbitshield.data.degrade import degrade
from orbitshield.models import Catalog, CatalogObject, Conjunction, ConjunctionList, ManeuverPlan
from orbitshield.maneuver import planner
from orbitshield.risk import assess as risk
from orbitshield.screening import screen

log = logging.getLogger(__name__)


def load_catalog(source: str = "auto", path: str | None = None,
                 as_of: datetime | None = None, norad_ids: list[int] | None = None) -> Catalog:
    """Load the object catalog (TLEs).

    source: "auto" (default: Space-Track if credentials are in .env, otherwise CelesTrak),
    "spacetrack" (full on-orbit catalog), "celestrak" (active + 3 debris groups),
    "spacetrack_history" (the objects in norad_ids as they stood at as_of, from Space-Track's
    gp_history: downloaded once, then cached for good in data/cache/spacetrack/), or
    "file" (TLE file at `path`). Live sources are cached for config.DATA_REFRESH_HOURS.
    With OFFLINE=1 (config.OFFLINE), "auto" returns the saved snapshot (data/snapshot.py) and never downloads.
    as_of: reference time for TLE ages; TLEs with epochs after it are ignored (historical replays).
    """
    if source == "spacetrack_history":
        if not norad_ids or as_of is None:
            raise ValueError('source="spacetrack_history" needs norad_ids and as_of')
        if config.OFFLINE:  # cached history only: a range not cached yet raises instead of downloading
            return spacetrack.load_history(norad_ids, as_of, fetch=_no_download)
        return spacetrack.load_history(norad_ids, as_of)
    if source == "auto":
        if config.OFFLINE:
            return snapshot.load()  # shortcut: as_of is ignored offline; replays use "spacetrack_history" (cached)
        if not spacetrack.has_credentials():
            log.warning("No Space-Track credentials in .env; using the CelesTrak groups")
            return celestrak.load_catalog(as_of=as_of)
        return _load_auto(as_of)
    if source == "spacetrack":
        return spacetrack.load_catalog(as_of=as_of)
    if source == "celestrak":
        return celestrak.load_catalog(as_of=as_of)
    if source == "file":
        if path is None:
            raise ValueError('source="file" needs a path')
        return tle.load_file(path, as_of=as_of)
    raise ValueError(f'unknown source {source!r}: use "auto", "spacetrack", "celestrak", "spacetrack_history" or "file"')


def _no_download(*_args, **_kwargs):
    raise RuntimeError("OFFLINE=1: this Space-Track history range is not cached; unset OFFLINE to download it once")


def _load_auto(as_of: datetime | None) -> Catalog:
    """Space-Track (fresh cache or download), else CelesTrak (fresh cache or download), else the
    Space-Track cache however old, else the CelesTrak cache. Each fallback is logged and added to notes.
    Only the first step may contact Space-Track, so a failure never adds requests."""
    steps = [("Space-Track", spacetrack.load_catalog, {"stale_ok": False}),
             ("CelesTrak", celestrak.load_catalog, {"stale_ok": False}),
             ("Space-Track cache", spacetrack.load_catalog, {"fetch_allowed": False}),
             ("CelesTrak cache", celestrak.load_catalog, {"fetch_allowed": False})]
    failed: list[str] = []
    for name, load, kwargs in steps:
        try:
            catalog = load(as_of=as_of, **kwargs)
        except RuntimeError as exc:
            log.warning("%s unavailable: %s", name, exc)
            failed.append(f"{name} unavailable ({exc})")
            continue
        if failed:
            catalog = catalog.model_copy(update={"notes": f"{catalog.notes or ''} Fallback to {name}: "
                                                          + "; ".join(failed)})
        return catalog
    raise RuntimeError("No catalog from any source: " + "; ".join(failed))


def screen_asset(catalog: Catalog, asset_id: int, start: datetime,
                 days: float = 7.0, report_km: float = 5.0) -> list[Conjunction]:
    """Find close approaches to the asset: TCA, miss distance, relative speed. pc may still be None.

    Raises ValueError if asset_id is not in the catalog.
    """
    return screen.screen(catalog, asset_id, start, days, report_km)[0]


def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction:
    """Fill encounter_plane, pc (Foster 2D), pc_mc, risk_score and risk_level.

    The covariance is built inside from the TLE ages (it is not a contract field); confidence and
    briefing are filled (M4.1). Raises KeyError if an object is not in the catalog, ValueError if
    SGP4 fails at TCA.
    """
    return risk.assess(conjunction, catalog)


def plan_maneuver(conjunction: Conjunction, catalog: Catalog,
                  pc_target: float = 1e-6) -> ManeuverPlan:
    """Find the smallest burn that brings Pc to pc_target or below, re-screened for new conjunctions.

    Uses the near-asset samples of the latest screen of this asset (screen_asset / run_pipeline with
    the same catalog and window start); screens again if there are none (~1 min).
    Raises planner.NoManeuverNeeded (a ValueError) if Pc is already <= pc_target, and
    planner.NoFeasibleManeuver (a ValueError) if no burn in the search space passes the checks.
    """
    return planner.plan(conjunction, catalog, pc_target)


def make_synthetic_threat(asset_id: int, tca: datetime, miss_km: float, relative_speed_kms: float,
                          approach: str = "crossing", catalog: Catalog | None = None) -> CatalogObject:
    """A made-up debris object ("SYNTHETIC DEBRIS (DEMO)", NORAD 90000-90999, DEBRIS) whose TLE (built with
    sgp4init) meets the asset at tca with this miss distance and relative speed, for demos.

    approach: "crossing" (orbits crossing at an angle, v_rel up to ~15 km/s) or "head-on" (against the
    asset). catalog: where the asset's TLE comes from (default: load_catalog()); the threat gets the lowest
    free ID there. Add it with catalog.model_copy(update={"objects": [*catalog.objects, threat],
    "count": catalog.count + 1}). Raises ValueError for an impossible geometry or an unknown asset.
    """
    catalog = catalog or load_catalog()
    return synthetic.make_synthetic_threat(screen.find_asset(catalog, asset_id), tca, miss_km, relative_speed_kms,
                                           approach, catalog=catalog)


def run_pipeline(asset_id: int, start: datetime | None = None, days: float = 7.0,
                 catalog: Catalog | None = None, age_offset_days: float = 0.0,
                 noise_km: float = 0.0, drop_fraction: float = 0.0,
                 as_of: datetime | None = None) -> ConjunctionList:
    """Load, screen and assess in one call.

    as_of: analysis time for historical replays. Without a catalog, the default source is loaded as it
    stood then (epochs after as_of ignored, ages relative to as_of); start defaults to as_of, else to the
    catalog's generated_at.

    The last three parameters degrade the data for the robustness lab (data/degrade.py, seeded):
    age_offset_days is added to every TLE age for the uncertainty model; noise_km is a Gaussian
    position error (1-sigma per axis) on every secondary, with its covariance inflated to match;
    drop_fraction removes that fraction of objects (never the asset). The result's "degradation"
    block gives the values applied. To plan a manoeuvre on a degraded result, use degraded_catalog().
    """
    catalog = catalog or load_catalog(as_of=as_of)
    start = start or as_of or catalog.generated_at
    result, _, degraded = screen.conjunction_list(catalog, asset_id, start, days, config.REPORT_THRESHOLD_KM,
                                                  age_offset_days, noise_km, drop_fraction)
    return risk.assess_all(result, degraded)


def degraded_catalog(catalog: Catalog, asset_id: int, age_offset_days: float = 0.0, noise_km: float = 0.0,
                     drop_fraction: float = 0.0) -> Catalog:
    """The catalog as run_pipeline degrades it (same seed: same noise and drops)."""
    return degrade(catalog, asset_id, age_offset_days, noise_km, drop_fraction)

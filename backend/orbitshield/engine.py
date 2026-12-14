"""Public engine facade (PROJECT_CONTEXT.md Section 8.4).

This is the ONLY module teammate's code (scenarios/, benchmarks/) may import.
Signatures are part of the contract; change them only through Section 8.5.
"""

import logging
from datetime import datetime

from orbitshield import config
from orbitshield.data import celestrak, spacetrack, tle
from orbitshield.models import Catalog, Conjunction, ConjunctionList, ManeuverPlan
from orbitshield.maneuver import planner
from orbitshield.risk import assess as risk
from orbitshield.screening import screen

log = logging.getLogger(__name__)


def load_catalog(source: str = "auto", path: str | None = None,
                 as_of: datetime | None = None) -> Catalog:
    """Load the object catalog (TLEs).

    source: "auto" (default: Space-Track if credentials are in .env, otherwise CelesTrak),
    "spacetrack" (full on-orbit catalog), "celestrak" (active + 3 debris groups), or
    "file" (TLE file at `path`). Live sources are cached for config.DATA_REFRESH_HOURS.
    as_of: reference time for TLE ages; TLEs with epochs after it are ignored (historical replays).
    """
    if source == "auto":
        if not spacetrack.has_credentials():
            log.warning("No Space-Track credentials in .env; using the CelesTrak groups")
            return celestrak.load_catalog(as_of=as_of)
        try:
            return spacetrack.load_catalog(as_of=as_of)
        except RuntimeError as exc:
            log.warning("Space-Track unavailable (%s); using the CelesTrak groups", exc)
            return celestrak.load_catalog(as_of=as_of)
    if source == "spacetrack":
        return spacetrack.load_catalog(as_of=as_of)
    if source == "celestrak":
        return celestrak.load_catalog(as_of=as_of)
    if source == "file":
        if path is None:
            raise ValueError('source="file" needs a path')
        return tle.load_file(path, as_of=as_of)
    raise ValueError(f'unknown source {source!r}: use "auto", "spacetrack", "celestrak" or "file"')


def screen_asset(catalog: Catalog, asset_id: int, start: datetime,
                 days: float = 7.0, report_km: float = 5.0) -> list[Conjunction]:
    """Find close approaches to the asset: TCA, miss distance, relative speed. pc may still be None.

    Raises ValueError if asset_id is not in the catalog.
    """
    return screen.screen(catalog, asset_id, start, days, report_km)[0]


def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction:
    """Fill encounter_plane, pc (Foster 2D), pc_mc, risk_score and risk_level.

    The covariance is built inside from the TLE ages (it is not a contract field). confidence and
    briefing stay None until M4.1. Raises KeyError if an object is not in the catalog.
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


def run_pipeline(asset_id: int, start: datetime, days: float = 7.0,
                 catalog: Catalog | None = None, age_offset_days: float = 0.0,
                 noise_km: float = 0.0, drop_fraction: float = 0.0) -> ConjunctionList:
    """Load, screen and assess in one call.

    The last three parameters degrade the data for the robustness lab; until M5.1 they are only
    echoed in the result's "degradation" block.
    """
    catalog = catalog or load_catalog(as_of=None)
    result = screen.conjunction_list(catalog, asset_id, start, days, config.REPORT_THRESHOLD_KM,
                                     age_offset_days, noise_km, drop_fraction)[0]
    return risk.assess_all(result, catalog)

"""Public engine facade (PROJECT_CONTEXT.md Section 8.4).

This is the ONLY module teammate's code (scenarios/, benchmarks/) may import.
Signatures are part of the contract; change them only through Section 8.5.
"""

from datetime import datetime

from orbitshield.models import Catalog, Conjunction, ConjunctionList, ManeuverPlan


def load_catalog(source: str = "celestrak", path: str | None = None,
                 as_of: datetime | None = None) -> Catalog:
    """Load the object catalog (TLEs). source: "celestrak" (live, cached) or "file" (TLE file at `path`)."""
    raise NotImplementedError("Phase 1")


def screen_asset(catalog: Catalog, asset_id: int, start: datetime,
                 days: float = 7.0, report_km: float = 5.0) -> list[Conjunction]:
    """Find close approaches to the asset: TCA, miss distance, relative speed. pc may still be None."""
    raise NotImplementedError("Phase 2")


def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction:
    """Fill covariance, encounter_plane, pc, pc_mc, risk_score, risk_level, confidence, briefing."""
    raise NotImplementedError("Phase 3")


def plan_maneuver(conjunction: Conjunction, catalog: Catalog,
                  pc_target: float = 1e-6) -> ManeuverPlan:
    """Find the smallest burn that brings Pc to pc_target or below, re-screened for new conjunctions."""
    raise NotImplementedError("Phase 4")


def run_pipeline(asset_id: int, start: datetime, days: float = 7.0,
                 catalog: Catalog | None = None, age_offset_days: float = 0.0,
                 noise_km: float = 0.0, drop_fraction: float = 0.0) -> ConjunctionList:
    """Load, screen and assess in one call; the last three parameters degrade the data (robustness lab)."""
    raise NotImplementedError("Phase 2")

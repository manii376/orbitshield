"""Build the demo scenarios into scenarios/output/<name>.json (one ScenarioDetail each), served by /api/scenarios.

Uses only the engine facade (PROJECT_CONTEXT.md Section 8.4). Run from the repo root, ideally with OFFLINE=1:
    python scenarios/build_scenarios.py

- iridium-cosmos-2009 (+ -t2d, -t1d, -t12h): Iridium 33 (asset) vs Cosmos 2251, analysed 3 d, 2 d, 1 d and 12 h
  before the 10 Feb 2009 collision, from the cached Space-Track gp_history (notebooks/mani/iridium_replay.md).
  The frontend draws the four as the replay timeline (A5.1).
- synthetic-threat-cartosat3: a made-up "SYNTHETIC DEBRIS (DEMO)" object placed 0.2 km from Cartosat-3,
  30 h after the catalog time, added to the current catalog (notebooks/mani/synthetic_demo.md: HIGH).
- deceptive-miss-cartosat3: the same geometry with every TLE treated as 7 days older (age_offset_days=7):
  the miss is just as small, but the uncertainty ellipse is much larger, so Pc and confidence are low.
Each scenario carries a manoeuvre plan for every event the planner can improve (Pc above the target).
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from orbitshield import engine

OUT = Path(__file__).resolve().parent / "output"
COLLISION = datetime(2009, 2, 10, 16, 56, tzinfo=timezone.utc)  # Iridium 33 / Cosmos 2251, CelesTrak "1656 UTC"
IRIDIUM, COSMOS, CARTOSAT = 24946, 22675, 44804


def plans_for(result, catalog) -> dict:
    """Manoeuvre plans keyed by conjunction id; events already at or below the Pc target are skipped."""
    plans = {}
    for c in result.conjunctions:
        try:
            plans[c.id] = engine.plan_maneuver(c, catalog).model_dump(mode="json")
        except ValueError as exc:  # NoManeuverNeeded / NoFeasibleManeuver
            print(f"  no plan for {c.id}: {exc}")
    return plans


def write(name: str, title: str, description: str, asset: int, as_of: datetime, result, plans: dict) -> None:
    scenario = {"name": name, "title": title, "description": description, "asset_norad_id": asset,
                "as_of_utc": as_of.strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    plans = {k: {**v, "source": "scenario"} for k, v in plans.items()}
    OUT.mkdir(exist_ok=True)
    body = {"scenario": scenario, "conjunctions": {**result.model_dump(mode="json"), "source": "scenario"},
            "maneuvers": plans}
    (OUT / f"{name}.json").write_text(json.dumps(body, indent=1), encoding="utf-8")
    levels = [c.risk_level.value for c in result.conjunctions]
    print(f"{name}: {len(levels)} events {levels}, {len(plans)} plans")


IRIDIUM_RUNS = [("iridium-cosmos-2009", timedelta(days=3), "T-3 days"),
                ("iridium-cosmos-2009-t2d", timedelta(days=2), "T-2 days"),
                ("iridium-cosmos-2009-t1d", timedelta(days=1), "T-1 day"),
                ("iridium-cosmos-2009-t12h", timedelta(hours=12), "T-12 hours")]


def iridium() -> None:
    for name, before, label in IRIDIUM_RUNS:
        as_of = COLLISION - before
        catalog = engine.load_catalog("spacetrack_history", norad_ids=[IRIDIUM, COSMOS], as_of=as_of)
        days = (COLLISION + timedelta(hours=6) - as_of) / timedelta(days=1)  # screen to T + 6 h
        result = engine.run_pipeline(IRIDIUM, as_of, days=days, catalog=catalog)
        write(name, f"Iridium 33 / Cosmos 2251 replay ({label})",
              f"The real 10 Feb 2009 collision, analysed with only the public TLEs available {label[2:]} before it.",
              IRIDIUM, as_of, result, plans_for(result, catalog))


def threat_catalog():
    """The current catalog plus the synthetic threat (tried at nearby TCAs: the orbit fit fails for some)."""
    catalog = engine.load_catalog()
    for hours in (30, 30.5, 29.5, 31, 29, 32, 28):
        try:
            tca = catalog.generated_at + timedelta(hours=hours)
            threat = engine.make_synthetic_threat(CARTOSAT, tca, miss_km=0.2, relative_speed_kms=14.0, catalog=catalog)
            return catalog, catalog.model_copy(update={"objects": [*catalog.objects, threat], "count": catalog.count + 1}), threat
        except ValueError as exc:
            print(f"  TCA +{hours} h: {exc}")
    raise RuntimeError("no synthetic threat geometry converged")


def synthetic(catalog, demo, threat) -> None:
    result = engine.run_pipeline(CARTOSAT, catalog.generated_at, 7.0, catalog=demo)
    top = [c for c in result.conjunctions if c.secondary.norad_id == threat.norad_id][:1]
    write("synthetic-threat-cartosat3", "Synthetic HIGH threat on Cartosat-3 (demo)",
          "A made-up debris object (SYNTHETIC DEBRIS (DEMO), not real) placed 0.2 km from Cartosat-3, "
          "about 30 h ahead, among the real catalog's close approaches.",
          CARTOSAT, catalog.generated_at, result, plans_for(result.model_copy(update={"conjunctions": top}), demo))


AGE_OFFSET_DAYS = 7.0


def deceptive(catalog, demo, threat) -> None:
    result = engine.run_pipeline(CARTOSAT, catalog.generated_at, 7.0, catalog=demo, age_offset_days=AGE_OFFSET_DAYS)
    top = [c for c in result.conjunctions if c.secondary.norad_id == threat.norad_id][:1]
    degraded = engine.degraded_catalog(demo, CARTOSAT, age_offset_days=AGE_OFFSET_DAYS)
    write("deceptive-miss-cartosat3", "Small miss, low probability: same threat, 7-day-old data (demo)",
          "The synthetic threat again (0.2 km miss), but every TLE treated as 7 days older. The uncertainty "
          "ellipse grows, so Pc and confidence fall: a small miss is not automatically a high risk.",
          CARTOSAT, catalog.generated_at, result, plans_for(result.model_copy(update={"conjunctions": top}), degraded))


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["iridium", "synthetic", "deceptive"]
    if "iridium" in wanted:
        iridium()
    if {"synthetic", "deceptive"} & set(wanted):
        base = threat_catalog()
        if "synthetic" in wanted:
            synthetic(*base)
        if "deceptive" in wanted:
            deceptive(*base)

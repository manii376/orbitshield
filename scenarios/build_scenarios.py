"""Build the demo scenarios into scenarios/output/<name>.json (one ScenarioDetail each), served by /api/scenarios.

Uses only the engine facade (PROJECT_CONTEXT.md Section 8.4). Run from the repo root, ideally with OFFLINE=1:
    python scenarios/build_scenarios.py

- iridium-cosmos-2009: Iridium 33 (asset) vs Cosmos 2251, analysed 3 days before the 10 Feb 2009 collision,
  from the cached Space-Track gp_history (notebooks/mani/iridium_replay.md: HIGH at T-3 d).
- synthetic-threat-cartosat3: a made-up "SYNTHETIC DEBRIS (DEMO)" object placed 0.2 km from Cartosat-3,
  30 h after the catalog time, added to the current catalog (notebooks/mani/synthetic_demo.md: HIGH).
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


def iridium() -> None:
    as_of = COLLISION - timedelta(days=3)
    catalog = engine.load_catalog("spacetrack_history", norad_ids=[IRIDIUM, COSMOS], as_of=as_of)
    result = engine.run_pipeline(IRIDIUM, as_of, days=3.25, catalog=catalog)  # to T + 6 h
    write("iridium-cosmos-2009", "Iridium 33 / Cosmos 2251 replay (T-3 days)",
          "The real 10 Feb 2009 collision, analysed with only the public TLEs available 3 days before it.",
          IRIDIUM, as_of, result, plans_for(result, catalog))


def synthetic() -> None:
    catalog = engine.load_catalog()
    for hours in (30, 30.5, 29.5, 31, 29, 32, 28):  # the orbit fit fails for some geometries: try nearby TCAs
        try:
            tca = catalog.generated_at + timedelta(hours=hours)
            threat = engine.make_synthetic_threat(CARTOSAT, tca, miss_km=0.2, relative_speed_kms=14.0, catalog=catalog)
            break
        except ValueError as exc:
            print(f"  TCA +{hours} h: {exc}")
    else:
        raise RuntimeError("no synthetic threat geometry converged")
    demo = catalog.model_copy(update={"objects": [*catalog.objects, threat], "count": catalog.count + 1})
    result = engine.run_pipeline(CARTOSAT, catalog.generated_at, 7.0, catalog=demo)
    top = max(result.conjunctions, key=lambda c: c.pc or 0)
    write("synthetic-threat-cartosat3", "Synthetic HIGH threat on Cartosat-3 (demo)",
          "A made-up debris object (SYNTHETIC DEBRIS (DEMO), not real) placed 0.2 km from Cartosat-3, "
          "about 30 h ahead, among the real catalog's close approaches.",
          CARTOSAT, catalog.generated_at, result, plans_for(result.model_copy(update={"conjunctions": [top]}), demo))


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["iridium", "synthetic"]
    for name in wanted:
        {"iridium": iridium, "synthetic": synthetic}[name]()

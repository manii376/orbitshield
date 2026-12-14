"""CelesTrak download with a local cache (PROJECT_CONTEXT.md Section 5.3, Data).

GP (orbit) data in TLE format, plus SATCAT records for each object's OBJECT_TYPE.
URL formats checked on celestrak.org (2026-12-14):
  https://celestrak.org/NORAD/elements/gp.php?GROUP=<group>&FORMAT=TLE
  https://celestrak.org/satcat/records.php?GROUP=<group>&FORMAT=CSV
Caching rules: see data/cache.py.
"""

import csv
import io
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests

from orbitshield import config
from orbitshield.data.cache import Fetcher, cached_get
from orbitshield.data.tle import SATCAT_TYPES, TleRecord, build_catalog, parse_tle_text
from orbitshield.models import Catalog, ObjectType, Source

log = logging.getLogger(__name__)

# Active satellites plus the debris clouds of the 2009 Iridium 33 / Cosmos 2251 collision
# and the 2007 Fengyun-1C ASAT test.
GROUPS = ["active", "cosmos-2251-debris", "iridium-33-debris", "fengyun-1c-debris"]
GP_URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=TLE"
SATCAT_URL = "https://celestrak.org/satcat/records.php?GROUP={group}&FORMAT=CSV"

def http_get(url: str) -> str:
    resp = requests.get(url, timeout=60, headers={"User-Agent": "OrbitShield/0.1"})
    resp.raise_for_status()
    return resp.text


def parse_satcat_csv(text: str) -> dict[int, ObjectType]:
    return {
        int(row["NORAD_CAT_ID"]): SATCAT_TYPES.get(row["OBJECT_TYPE"], ObjectType.UNKNOWN)
        for row in csv.DictReader(io.StringIO(text))
        if row.get("NORAD_CAT_ID", "").isdigit()
    }


def load_catalog(as_of: datetime | None = None, now: datetime | None = None,
                 fetch: Fetcher = http_get, cache_dir: Path | None = None,
                 groups: list[str] = GROUPS, fetch_allowed: bool = True, stale_ok: bool = True) -> Catalog:
    """Live catalog from CelesTrak. TLE ages are relative to as_of (default: now).
    fetch_allowed / stale_ok: see data/cache.cached_get. Raises RuntimeError when no group has usable data."""
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    cache_dir = (cache_dir or config.DATA_CACHE_DIR) / "celestrak"
    warnings: list[str] = []
    records: list[TleRecord] = []
    satcat: dict[int, ObjectType] = {}
    counts, malformed = [], 0
    for group in groups:
        gp = cached_get(GP_URL.format(group=group), cache_dir / f"gp-{group}.tle", now, fetch,
                        lambda t: "\n1 " in t, warnings, fetch_allowed, stale_ok)
        if gp is None:
            counts.append(f"{group} 0 (unavailable)")
            continue
        recs, bad = parse_tle_text(gp, group)
        records += recs
        malformed += bad
        counts.append(f"{group} {len(recs)}")
        sc = cached_get(SATCAT_URL.format(group=group), cache_dir / f"satcat-{group}.csv", now, fetch,
                        lambda t: t.startswith("OBJECT_NAME,"), warnings, fetch_allowed, stale_ok)
        if sc is not None:
            satcat.update(parse_satcat_csv(sc))
    if not records:
        raise RuntimeError("No CelesTrak data: " + "; ".join(warnings))
    notes = f"CelesTrak GP groups: {', '.join(counts)}. Malformed TLEs skipped: {malformed}."
    if warnings:
        notes += " Warnings: " + "; ".join(warnings)
    return build_catalog(records, Source.LIVE, as_of or now, satcat=satcat, notes=notes, as_of=as_of)

"""Full current catalog from Space-Track.org (PROJECT_CONTEXT.md Section 5.3, Data).

Space-Track API policy (space-track.org/documentation, checked 2026-12-14):
- fewer than 30 requests per minute and 300 per hour; one account per person;
- GP class (current TLEs) at most once per hour; add /decay_date/null-val/epoch/>now-10/
  to get only propagable elements of on-orbit objects;
- never one query per satellite: one bulk query.
We refresh at most every config.DATA_REFRESH_HOURS (2 h), stricter than the 1 h limit,
and each refresh is three requests: login, the query, logout.

Credentials come from .env (SPACETRACK_USER, SPACETRACK_PASSWORD). They are sent only in the
POST body to the login URL and are never logged.
"""

import json
import logging
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from orbitshield import config
from orbitshield.data.cache import Fetcher, cached_get
from orbitshield.data.tle import TleRecord, build_catalog, parse_record
from orbitshield.models import Catalog, ObjectType, Source

log = logging.getLogger(__name__)

BASE = "https://www.space-track.org"
LOGIN_URL = f"{BASE}/ajaxauth/login"
LOGOUT_URL = f"{BASE}/ajaxauth/logout"
GP_QUERY = (f"{BASE}/basicspacedata/query/class/gp/decay_date/null-val/epoch/%3Enow-10"
            "/orderby/norad_cat_id/predicates/NORAD_CAT_ID,OBJECT_NAME,OBJECT_TYPE,TLE_LINE1,TLE_LINE2"
            "/format/json")

# Space-Track OBJECT_TYPE values -> our enum; anything else (e.g. "TBA") is UNKNOWN.
OBJECT_TYPES = {
    "PAYLOAD": ObjectType.PAYLOAD,
    "ROCKET BODY": ObjectType.ROCKET_BODY,
    "DEBRIS": ObjectType.DEBRIS,
}


def has_credentials() -> bool:
    return bool(os.getenv("SPACETRACK_USER") and os.getenv("SPACETRACK_PASSWORD"))


def download_gp(url: str, session: requests.Session | None = None) -> str:
    """Log in, run the query, log out (3 requests). Returns the JSON text.

    Sending the query inside the login POST returned HTTP 400 (tested 2026-12-14), so the
    query is a separate GET on the logged-in session.
    """
    session = session or requests.Session()
    form = {"identity": os.environ["SPACETRACK_USER"], "password": os.environ["SPACETRACK_PASSWORD"]}
    headers = {"User-Agent": "OrbitShield/0.1"}
    try:
        login = session.post(LOGIN_URL, data=form, timeout=60, headers=headers)
        login.raise_for_status()
        if '"Login":"Failed"' in login.text.replace(" ", ""):
            raise PermissionError("Space-Track login failed: check SPACETRACK_USER / SPACETRACK_PASSWORD in .env")
        resp = session.get(url, timeout=300, headers=headers)
        resp.raise_for_status()
        return resp.text
    finally:
        try:
            session.get(LOGOUT_URL, timeout=30)
        except requests.RequestException:
            pass


def looks_like_gp_json(text: str) -> bool:
    return text.lstrip().startswith("[") and "TLE_LINE1" in text


def parse_gp_json(text: str) -> tuple[list[TleRecord], dict[int, ObjectType], int]:
    """Rows -> (records, object types by NORAD ID, malformed count)."""
    records, types, malformed = [], {}, 0
    for row in json.loads(text):
        try:
            rec = parse_record((row.get("OBJECT_NAME") or "").strip() or None,
                               (row.get("TLE_LINE1") or "").rstrip(), (row.get("TLE_LINE2") or "").rstrip())
        except ValueError:
            malformed += 1
            continue
        types[rec.norad_id] = OBJECT_TYPES.get((row.get("OBJECT_TYPE") or "").upper(), ObjectType.UNKNOWN)
        records.append(rec)
    return records, types, malformed


def load_catalog(as_of: datetime | None = None, now: datetime | None = None,
                 fetch: Fetcher = download_gp, cache_dir: Path | None = None,
                 fetch_allowed: bool = True, stale_ok: bool = True) -> Catalog:
    """Live catalog of all on-orbit objects (latest TLE each). TLE ages are relative to as_of (default now).
    fetch_allowed / stale_ok: see data/cache.cached_get. Raises RuntimeError when there is no usable data."""
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    path = (cache_dir or config.DATA_CACHE_DIR) / "spacetrack" / "gp.json"
    warnings: list[str] = []
    text = cached_get(GP_QUERY, path, now, fetch, looks_like_gp_json, warnings, fetch_allowed, stale_ok)
    if text is None:
        raise RuntimeError("No Space-Track data: " + "; ".join(warnings))
    try:
        records, types, malformed = parse_gp_json(text)
    except ValueError as exc:  # corrupt cache file
        raise RuntimeError(f"Space-Track data unreadable: {exc}") from exc
    if not records:
        raise RuntimeError("Space-Track data has no usable TLEs")
    catalog = build_catalog(records, Source.LIVE, as_of or now, satcat=types, as_of=as_of)
    stale = sum(1 for o in catalog.objects if o.tle_age_days > config.STALE_TLE_DAYS)
    if stale:
        log.warning("%d Space-Track objects have TLEs older than %g days", stale, config.STALE_TLE_DAYS)
    notes = (f"Space-Track GP catalog: {len(records)} TLEs, {malformed} malformed skipped, "
             f"{stale} stale (older than {config.STALE_TLE_DAYS:g} days).")
    if warnings:
        notes += " Warnings: " + "; ".join(warnings)
    return catalog.model_copy(update={"notes": notes})


# --- M5.4 historical element sets (gp_history) ---

HISTORY_LOOKBACK_DAYS: float = 10.0  # element sets older than this before as_of are not needed (latest one wins)
HISTORY_QUERY = (f"{BASE}/basicspacedata/query/class/gp_history/NORAD_CAT_ID/{{ids}}/EPOCH/{{start}}--{{end}}"
                 "/orderby/NORAD_CAT_ID,EPOCH"
                 "/predicates/NORAD_CAT_ID,OBJECT_NAME,OBJECT_TYPE,EPOCH,CREATION_DATE,TLE_LINE1,TLE_LINE2/format/json")


def history_path(norad_ids: list[int], cache_dir: Path | None = None) -> Path:
    return (cache_dir or config.DATA_CACHE_DIR) / "spacetrack" / f"gp_history_ids_{'-'.join(map(str, sorted(norad_ids)))}.json"


def load_history(norad_ids: list[int], as_of: datetime, fetch: Fetcher = download_gp,
                 cache_dir: Path | None = None) -> Catalog:
    """Catalog of the given objects as it stood at as_of: each object's latest element set with epoch <= as_of,
    TLE ages relative to as_of (historical replays).

    Space-Track's gp_history policy is "1 / lifetime": download an object's history once and keep it. The
    file for this set of IDs covers an epoch range [start, end]; a request needs [as_of - 10 d, as_of].
    Only the uncovered part (before start or after end) is queried, and merged into the file, so no
    element set is downloaded twice. Each query is 3 requests (login, query, logout).
    """
    if not norad_ids:
        raise ValueError("spacetrack_history needs norad_ids")
    ids = sorted(set(int(i) for i in norad_ids))
    as_of = as_of.astimezone(timezone.utc)
    path = history_path(ids, cache_dir)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    need_start = (as_of - timedelta(days=HISTORY_LOOKBACK_DAYS)).date()
    need_end = (as_of + timedelta(days=1)).date()  # whole days; epochs after as_of are filtered below
    gaps = []
    if data is None:
        gaps.append((need_start, need_end))
    else:
        start, end = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
        if need_start < start:
            gaps.append((need_start, start))
        if need_end > end:
            gaps.append((end, need_end))
    for g0, g1 in gaps:
        url = HISTORY_QUERY.format(ids=",".join(map(str, ids)), start=g0, end=g1)
        text = fetch(url)
        if not (text.lstrip().startswith("[") and ("TLE_LINE1" in text or text.strip() == "[]")):
            raise RuntimeError(f"unexpected gp_history response: {text[:80]!r}")
        rows = json.loads(text)
        log.info("gp_history %s %s--%s: %d element sets (cached for good)", ids, g0, g1, len(rows))
        if data is None:
            data = {"ids": ids, "start": str(g0), "end": str(g1), "rows": rows}
        else:
            seen = {r.get("TLE_LINE1") for r in data["rows"]}  # line 1 holds the ID and the epoch
            data["rows"] += [r for r in rows if r.get("TLE_LINE1") not in seen]
            data["start"], data["end"] = str(min(g0, date.fromisoformat(data["start"]))), str(max(g1, date.fromisoformat(data["end"])))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    records, types, malformed = parse_gp_json(json.dumps(data["rows"]))
    records = [r for r in records if r.norad_id in ids]  # defensive: only the objects asked for
    catalog = build_catalog(records, Source.SCENARIO, as_of, satcat=types, as_of=as_of)
    missing = sorted(set(ids) - {o.norad_id for o in catalog.objects})
    notes = (f"Space-Track gp_history for NORAD {', '.join(map(str, ids))} as of {as_of:%Y-%m-%d %H:%M:%S}Z: "
             f"latest element set per object with epoch <= as_of ({len(records)} sets cached, {malformed} malformed).")
    if missing:
        notes += f" No element set at or before as_of for: {', '.join(map(str, missing))}."
    if gaps:
        notes += f" Downloaded {len(gaps)} new epoch range(s) this call."
    return catalog.model_copy(update={"notes": notes})

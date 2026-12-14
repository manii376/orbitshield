"""Download-with-cache shared by the CelesTrak and Space-Track sources.

A cached file is reused while younger than config.DATA_REFRESH_HOURS; otherwise it is
re-downloaded. If a download fails, the cache is used (with a warning giving its age) however old
it is, unless the caller asks for fresh data only (stale_ok=False) or for the cache only
(fetch_allowed=False): engine.load_catalog uses these to try Space-Track, then CelesTrak, then any cache.
"""

import logging
import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from orbitshield import config

log = logging.getLogger(__name__)

Fetcher = Callable[[str], str]


def is_fresh(path: Path, now: datetime) -> bool:
    """True if the cache file exists and is younger than the refresh interval."""
    if not path.exists():
        return False
    age_h = (now.timestamp() - path.stat().st_mtime) / 3600
    return age_h < config.DATA_REFRESH_HOURS


def cache_age_hours(path: Path, now: datetime) -> float:
    return (now.timestamp() - path.stat().st_mtime) / 3600


def cached_get(url: str, path: Path, now: datetime, fetch: Fetcher,
               looks_valid: Callable[[str], bool], warnings: list[str],
               fetch_allowed: bool = True, stale_ok: bool = True) -> str | None:
    """Text for url from a fresh cache, else download (and cache), else stale cache (if stale_ok), else None."""
    if is_fresh(path, now):
        return path.read_text(encoding="utf-8")
    use_stale = stale_ok and path.exists()
    if not fetch_allowed:
        reason = "downloads not attempted"
    else:
        try:
            text = fetch(url)
            if not looks_valid(text):
                raise ValueError(f"unexpected content: {text[:80]!r}")
        except Exception as exc:  # network errors, HTTP errors, error pages
            reason = f"download failed ({exc})"
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)  # atomic: a crash never leaves a half-written cache
            return text
    if use_stale:
        msg = f"{reason}; using cached {path.name}, {cache_age_hours(path, now):.1f} h old (stale)"
    else:
        msg = f"{reason}; no {'usable ' if path.exists() else ''}cache for {path.name}"
    log.warning(msg)
    warnings.append(msg)
    return path.read_text(encoding="utf-8") if use_stale else None

"""Download-with-cache shared by the CelesTrak and Space-Track sources.

A cached file is reused while younger than config.DATA_REFRESH_HOURS; otherwise it is
re-downloaded. If a download fails, the cache is used (with a warning) however old it is.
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


def cached_get(url: str, path: Path, now: datetime, fetch: Fetcher,
               looks_valid: Callable[[str], bool], warnings: list[str]) -> str | None:
    """Text for url from a fresh cache, else download (and cache), else stale cache, else None."""
    if is_fresh(path, now):
        return path.read_text(encoding="utf-8")
    try:
        text = fetch(url)
        if not looks_valid(text):
            raise ValueError(f"unexpected content: {text[:80]!r}")
    except Exception as exc:  # network errors, HTTP errors, error pages
        if path.exists():
            msg = f"download failed ({exc}); using cached {path.name}"
        else:
            msg = f"download failed ({exc}); no cache for {path.name}"
        log.warning(msg)
        warnings.append(msg)
        return path.read_text(encoding="utf-8") if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written cache
    return text

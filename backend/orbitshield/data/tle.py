"""TLE parsing and catalog building (no network).

A TLE (two-line element set) is a satellite's mean orbit at one instant, the epoch.
Files hold records of an optional name line plus line 1 and line 2 (69 characters each,
last character a mod-10 checksum). Bad records are skipped and counted, never fatal.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from orbitshield import config
from orbitshield.models import Catalog, CatalogObject, ObjectType, Source

log = logging.getLogger(__name__)

# CelesTrak SATCAT OBJECT_TYPE codes -> our enum (celestrak.org/satcat/satcat-format.php)
SATCAT_TYPES = {
    "PAY": ObjectType.PAYLOAD,
    "R/B": ObjectType.ROCKET_BODY,
    "DEB": ObjectType.DEBRIS,
    "UNK": ObjectType.UNKNOWN,
}

# Alpha-5 catalog numbers (> 99999): first character A-Z without I and O stands for 10-33.
_ALPHA5 = "ABCDEFGHJKLMNPQRSTUVWXYZ"


@dataclass
class TleRecord:
    norad_id: int
    name: str
    epoch: datetime
    line1: str
    line2: str
    group: str | None = None  # CelesTrak group it came from, if any


def checksum_ok(line: str) -> bool:
    """TLE checksum: digits summed, each '-' counts 1, everything else 0; result mod 10."""
    total = sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in line[:68])
    return line[68].isdigit() and total % 10 == int(line[68])


def parse_norad_id(field: str) -> int:
    field = field.strip()
    if field and field[0].isalpha():
        return (_ALPHA5.index(field[0].upper()) + 10) * 10000 + int(field[1:])
    return int(field)


def parse_epoch(field: str) -> datetime:
    """Epoch field YYDDD.DDDDDDDD: two-digit year (57-99 -> 19xx) and fractional day of year (1 = 1 Jan)."""
    yy, day = int(field[:2]), float(field[2:])
    year = 1900 + yy if yy >= 57 else 2000 + yy
    return datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day - 1)


def parse_record(name: str | None, line1: str, line2: str) -> TleRecord:
    """Validate and parse one TLE. Raises ValueError if it is malformed."""
    if len(line1) != 69 or len(line2) != 69:
        raise ValueError("TLE lines must be 69 characters")
    if not (checksum_ok(line1) and checksum_ok(line2)):
        raise ValueError("bad checksum")
    if line1[2:7] != line2[2:7]:
        raise ValueError("catalog numbers of line 1 and line 2 differ")
    norad_id = parse_norad_id(line1[2:7])
    return TleRecord(norad_id, name or f"NORAD {norad_id}", parse_epoch(line1[18:32]), line1, line2)


def parse_tle_text(text: str, group: str | None = None) -> tuple[list[TleRecord], int]:
    """Parse 3-line (name + 2 lines, Space-Track's '0 NAME' too) or bare 2-line text.

    Returns (records, malformed_count). A run of unusable lines counts as one malformed entry.
    """
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    records: list[TleRecord] = []
    malformed, in_bad, i = 0, False, 0
    while i < len(lines):
        name = None
        if not lines[i].startswith(("1 ", "2 ")):
            name = lines[i].removeprefix("0 ").strip()
            i += 1
        try:
            if not (i + 1 < len(lines) and lines[i].startswith("1 ") and lines[i + 1].startswith("2 ")):
                raise ValueError("expected line 1 and line 2")
            rec = parse_record(name, lines[i], lines[i + 1])
        except ValueError as exc:
            if not in_bad:
                malformed += 1
                log.debug("skipping malformed TLE near %r: %s", name, exc)
            in_bad = True
            if name is None:
                i += 1
            continue
        rec.group = group
        records.append(rec)
        in_bad = False
        i += 2
    return records, malformed


def object_type(rec: TleRecord, satcat: dict[int, ObjectType]) -> ObjectType:
    """SATCAT type when known; otherwise name rules: ' DEB' -> DEBRIS, 'R/B' -> ROCKET_BODY,
    anything else is PAYLOAD in the active-satellites group and UNKNOWN elsewhere."""
    if rec.norad_id in satcat:
        return satcat[rec.norad_id]
    name = rec.name.upper()
    if " DEB" in name:
        return ObjectType.DEBRIS
    if "R/B" in name:
        return ObjectType.ROCKET_BODY
    return ObjectType.PAYLOAD if rec.group == "active" else ObjectType.UNKNOWN


def latest_per_object(records: list[TleRecord], as_of: datetime | None = None) -> list[TleRecord]:
    """One TLE per object: the newest epoch, ignoring epochs after as_of (data not yet available then)."""
    best: dict[int, TleRecord] = {}
    for rec in records:
        if as_of is not None and rec.epoch > as_of:
            continue
        if rec.norad_id not in best or rec.epoch > best[rec.norad_id].epoch:
            best[rec.norad_id] = rec
    return list(best.values())


def build_catalog(records: list[TleRecord], source: Source, generated_at: datetime,
                  satcat: dict[int, ObjectType] | None = None, notes: str | None = None,
                  as_of: datetime | None = None) -> Catalog:
    """De-duplicate, tag object types and the asset, and compute TLE age at generated_at."""
    satcat = satcat or {}
    objects = [
        CatalogObject(
            norad_id=rec.norad_id,
            name=rec.name,
            object_type=object_type(rec, satcat),
            is_asset=rec.norad_id == config.ASSET_NORAD_ID,
            # Whole seconds for display (contract style); the TLE lines keep the exact epoch.
            epoch_utc=rec.epoch.replace(microsecond=0) + timedelta(seconds=round(rec.epoch.microsecond / 1e6)),
            tle_age_days=round((generated_at - rec.epoch).total_seconds() / 86400, 3),
            tle_line1=rec.line1,
            tle_line2=rec.line2,
        )
        for rec in sorted(latest_per_object(records, as_of), key=lambda r: r.norad_id)
    ]
    return Catalog(source=source, generated_at=generated_at, notes=notes, count=len(objects), objects=objects)


def load_file(path: str | Path, as_of: datetime | None = None) -> Catalog:
    """Catalog from a local TLE file (e.g. historical TLEs in scenarios/raw/). Ages are relative to
    as_of (or now); TLEs with epochs after as_of are ignored. Object types come from name rules."""
    generated_at = as_of or datetime.now(timezone.utc).replace(microsecond=0)
    records, malformed = parse_tle_text(Path(path).read_text(encoding="utf-8"))
    notes = f"TLE file {Path(path).name}: {len(records)} TLEs, {malformed} malformed skipped."
    return build_catalog(records, Source.SCENARIO, generated_at, notes=notes, as_of=as_of)

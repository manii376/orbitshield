"""M6.1 Offline catalog snapshot, so the demo runs without network (OFFLINE=1).

    python -m orbitshield.data.snapshot     # downloads (or reuses the cache) and saves data/snapshot/catalog.json

The snapshot is for our own laptops only: Space-Track's user agreement does not allow redistributing its
data, so data/snapshot/ gets its own .gitignore ("*") and is never committed or shared.
With OFFLINE=1 in .env, engine.load_catalog() (source "auto", what the API uses) returns this snapshot
unchanged: TLE ages and generated_at stay as they were when it was saved, so screens start at that time.
"""

import sys
from pathlib import Path

from orbitshield import config
from orbitshield.models import Catalog

FILE = "catalog.json"


def save(catalog: Catalog, directory: Path | None = None) -> Path:
    """Write the catalog as contract JSON, plus a .gitignore that keeps the folder out of git."""
    directory = directory or config.SNAPSHOT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ".gitignore").write_text("# Space-Track data must not be redistributed: never commit this folder\n*\n",
                                          encoding="utf-8")
    path = directory / FILE
    tmp = path.with_suffix(".tmp")
    tmp.write_text(catalog.model_dump_json(), encoding="utf-8")
    tmp.replace(path)  # never leave a half-written snapshot
    return path


def load(directory: Path | None = None) -> Catalog:
    """The saved catalog. RuntimeError if there is none (the API answers 503 CATALOG_UNAVAILABLE)."""
    path = (directory or config.SNAPSHOT_DIR) / FILE
    if not path.exists():
        raise RuntimeError(f"OFFLINE=1 but there is no snapshot at {path}: run python -m orbitshield.data.snapshot")
    catalog = Catalog.model_validate_json(path.read_text(encoding="utf-8"))
    note = f"Offline snapshot saved at {catalog.generated_at:%Y-%m-%d %H:%M} UTC (OFFLINE=1)."
    return catalog.model_copy(update={"notes": f"{catalog.notes} {note}".strip() if catalog.notes else note})


def main() -> None:
    from orbitshield import engine

    if config.OFFLINE:
        sys.exit("Unset OFFLINE first: the snapshot is taken from the live sources.")
    catalog = engine.load_catalog()
    path = save(catalog)
    print(f"Saved {catalog.count} objects ({catalog.source}, generated {catalog.generated_at:%Y-%m-%d %H:%M} UTC) "
          f"to {path}")


if __name__ == "__main__":
    main()

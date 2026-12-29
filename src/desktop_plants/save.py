"""Save file: one versioned JSON document, replaced atomically."""

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from desktop_plants.garden import Garden, Plant

VERSION = 1
log = logging.getLogger(__name__)


@dataclass
class SaveData:
    garden: Garden
    # Window positions: "shelf" or a plant id -> [x, y]
    positions: dict[str, list[int]] = field(default_factory=dict)
    on_shelf: list[str] = field(default_factory=list)


def store(path: Path, data: SaveData) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({"version": VERSION, **asdict(data)}, indent=2), encoding="utf-8")
    os.replace(temp, path)


def load(path: Path) -> SaveData | None:
    """Return the save, or None if there is none. An unreadable save is kept as a backup."""
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw["version"] != VERSION:
            raise ValueError(f"unsupported save version {raw['version']}")
        garden = raw["garden"]
        plants = [Plant(**p) for p in garden["plants"]]
        for plant in plants:
            _ = plant.species  # fail here, not later, on an unknown species
        return SaveData(
            Garden(garden["simulated_until"], plants), raw["positions"], raw["on_shelf"]
        )
    except (ValueError, KeyError, TypeError):
        backup = path.with_name(f"{path.stem}.unreadable-{int(path.stat().st_mtime)}.json")
        os.replace(path, backup)
        log.exception("Could not read the save; kept it as %s", backup)
        return None

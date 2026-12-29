"""Save file: one versioned JSON document, replaced atomically."""

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from desktop_plants.botany import Shoot
from desktop_plants.furniture import KINDS, Furniture
from desktop_plants.garden import Garden, Plant

VERSION = 4
log = logging.getLogger(__name__)


@dataclass
class Settings:
    size: int = 3  # screen pixels per art pixel
    locked: bool = False  # clicks pass through the whole garden
    on_top: bool = False
    sound: bool = True
    background: str = ""  # a name in backdrop.SCENES
    own_wallpaper: str = ""  # to go back to


@dataclass
class SaveData:
    garden: Garden
    # A furniture id -> its top left corner, a plant id -> the point where its pot stands
    positions: dict[str, list[int]] = field(default_factory=dict)
    furniture: list[Furniture] = field(default_factory=list)
    resting: dict[str, str] = field(default_factory=dict)  # plant id -> furniture id
    settings: Settings = field(default_factory=Settings)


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
        if raw["version"] == 1:
            _from_version_1(raw)
        if raw["version"] == 2:  # plants without shoots get fresh ones
            raw["version"] = 3
        if raw["version"] == 3:  # there was exactly one shelf
            raw["furniture"] = [{"kind": "long_shelf", "wood": "walnut", "id": "shelf"}]
            raw["resting"] = dict.fromkeys(raw["on_shelf"], "shelf")
            raw["version"] = 4
        if raw["version"] != VERSION:
            raise ValueError(f"unsupported save version {raw['version']}")
        garden = raw["garden"]
        plants = [_plant(p) for p in garden["plants"]]
        furniture = [Furniture(**f) for f in raw["furniture"]]
        if any(f.kind not in KINDS for f in furniture):
            raise ValueError("unknown furniture")
        return SaveData(
            Garden(garden["simulated_until"], plants),
            raw["positions"],
            furniture,
            raw["resting"],
            Settings(**raw.get("settings", {})),
        )
    except (ValueError, KeyError, TypeError):
        backup = path.with_name(f"{path.stem}.unreadable-{int(path.stat().st_mtime)}.json")
        os.replace(path, backup)
        log.exception("Could not read the save; kept it as %s", backup)
        return None


def _plant(raw: dict) -> Plant:
    raw["shoots"] = tuple(Shoot(**s) for s in raw.get("shoots", ()))
    raw["journal"] = [tuple(entry) for entry in raw.get("journal", ())]
    return Plant(**raw)


def _from_version_1(raw: dict) -> None:
    """Version 1 stored the top left corner of plants, which were all 69 x 93 pixels."""
    for key, (x, y) in raw["positions"].items():
        if key != "shelf":
            raw["positions"][key] = [x + 34, y + 93]
    raw["version"] = 2

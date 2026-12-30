"""Save file: one versioned JSON document, replaced atomically."""

import json
import logging
import os
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from desktop_plants.botany import Shoot
from desktop_plants.cat_art import CatLook
from desktop_plants.furniture import KINDS, Furniture
from desktop_plants.garden import Garden, Plant
from desktop_plants.progress import FIRST_POINTS, Collection

VERSION = 10
# Version 5 made furniture life-size. How far each corner moves so that feet stay on the floor
# and the window sill stays where it was, in art pixels.
GROWN = {"stand": (0, -26), "stool": (0, -24), "table": (0, -36), "window": (-12, -38)}
# Version 7 took these out of the rooms and made some furniture taller
MOVED_OUT = ("sconce", "sconce", "fern_print", "hills_picture", "fairy_lights", "rug")
TALLER = {"bookcase": 2, "cat_house": 8, "cat_bed": 2, "cat_step": 0}
# Versions 7 and 8 had levels: the experience each took, what it unlocked, and furniture pieces
LEVELS = (
    (0, "pothos_golden spider_plant snake_plant plaster striped",
     "shelf stand hanger table lamp fern_print cat_bed box ball"),
    (3, "sweet_basil", "stool sconce rug"),
    (8, "monstera_deliciosa", "long_shelf hills_picture stand"),
    (16, "mexican_snowball brick", "shelf sconce cat_step scratcher"),
    (28, "rubber_plant", "armchair fairy_lights hanger stool"),
    (44, "fiddle_leaf_fig morning", "ladder shelf lamp cat_step"),
    (64, "", "bookcase ship_picture cat_house table sconce"),
    (90, "giant_strelitzia night", "cat_tree long_shelf hanger stand"),
    (120, "kentia_palm greenhouse", ""),
)  # fmt: skip
log = logging.getLogger(__name__)


@dataclass
class Settings:
    size: int = 2  # screen pixels per art pixel
    locked: bool = False  # clicks pass through the whole garden
    on_top: bool = False
    sound: bool = True
    background: str = ""  # a name in backdrop.SCENES
    own_wallpaper: str = ""  # to go back to
    curtains: bool = False


@dataclass
class Cat:
    name: str
    look: CatLook = field(default_factory=CatLook)


@dataclass
class SaveData:
    garden: Garden
    # A furniture id -> its top left corner, a plant or tool -> the point where it stands
    positions: dict[str, list[int]] = field(default_factory=dict)
    furniture: list[Furniture] = field(default_factory=list)
    resting: dict[str, str] = field(default_factory=dict)  # plant or tool -> furniture id
    settings: Settings = field(default_factory=Settings)
    cat: Cat | None = None
    tutorial: str = ""  # the step the player is at, see tutorial.py
    announced: float = FIRST_POINTS  # the player knows what these points can unlock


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
        if raw["version"] == 4:
            _from_version_4(raw)
        if raw["version"] == 5:
            _from_version_5(raw)
        if raw["version"] == 6:
            _from_version_6(raw)
        if raw["version"] == 7:  # curtains became optional; Settings fills in the choice
            raw["version"] = 8
        if raw["version"] == 8:
            _from_version_8(raw)
        if raw["version"] == 9:  # whoever has a garden needs no tutorial
            raw["tutorial"] = ""
            raw["version"] = 10
        if raw["version"] != VERSION:
            raise ValueError(f"unsupported save version {raw['version']}")
        garden = raw["garden"]
        plants = [_plant(p) for p in garden["plants"]]
        furniture = [Furniture(**f) for f in raw["furniture"]]
        if any(f.kind not in KINDS for f in furniture):
            raise ValueError("unknown furniture")
        return SaveData(
            Garden(garden["simulated_until"], plants, Collection(**garden["collection"])),
            raw["positions"],
            furniture,
            raw["resting"],
            Settings(
                **{"size": 3, **raw.get("settings", {})}
            ),  # 3 was the size before it was saved
            _cat(raw["cat"]) if raw.get("cat") else None,
            raw["tutorial"],
            raw["announced"],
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


def _cat(raw: dict) -> Cat:
    return Cat(raw["name"], CatLook(**raw["look"]))


def _from_version_1(raw: dict) -> None:
    """Version 1 stored the top left corner of plants, which were all 69 x 93 pixels."""
    for key, (x, y) in raw["positions"].items():
        if key != "shelf":
            raw["positions"][key] = [x + 34, y + 93]
    raw["version"] = 2


def _from_version_4(raw: dict) -> None:
    size, positions = raw.get("settings", {}).get("size", 3), raw["positions"]
    positions.pop("rack", None)  # tools now stand on their own
    for piece in raw["furniture"]:
        dx, dy = GROWN.get(piece["kind"], (0, 0))
        if piece["id"] in positions:
            x, y = positions[piece["id"]]
            positions[piece["id"]] = [x + dx * size, y + dy * size]
        if piece["kind"] == "window":
            continue
        for plant_id, furniture_id in raw["resting"].items():
            if furniture_id == piece["id"] and plant_id in positions:
                x, y = positions[plant_id]
                positions[plant_id] = [x, y + dy * size]
    raw["version"] = 5


def _from_version_5(raw: dict) -> None:
    """Windows became part of the rooms. Plants from one go to a sill of the room."""
    gone = {f["id"] for f in raw["furniture"] if f["kind"] == "window"}
    raw["furniture"] = [f for f in raw["furniture"] if f["id"] not in gone]
    raw["resting"] = {k: "room" if f in gone else f for k, f in raw["resting"].items()}
    for key in gone:
        raw["positions"].pop(key, None)
    raw["version"] = 6


def _from_version_6(raw: dict) -> None:
    """Progression began, and nobody loses anything: whatever is owned stays available. Lamps,
    pictures and rugs came out of the rooms and became furniture."""
    settings, garden = raw.get("settings", {}), raw["garden"]
    owned = {p["species_id"] for p in garden["plants"]} | {f["kind"] for f in raw["furniture"]}
    if settings.get("background"):
        owned.add(settings["background"])
        raw["furniture"] += [{"kind": kind} for kind in MOVED_OUT]
    grown = sum(plant.get("growth_days", 0) for plant in garden["plants"])
    levels = [at for at, unlocked, pieces in LEVELS if owned & {*unlocked.split(), *pieces.split()}]
    garden["experience"] = max([grown, *levels])
    for piece in raw["furniture"]:
        if piece.get("id") in raw["positions"]:
            raw["positions"][piece["id"]][1] -= TALLER.get(piece["kind"], 0) * settings.get(
                "size", 3
            )
    if raw.get("cat") and raw["cat"]["look"].get("collar") == "pink":
        raw["cat"]["look"]["collar"] = "red"
    raw["version"] = 7


def _from_version_8(raw: dict) -> None:
    """Levels became points to spend. What the levels had opened stays, and what was left over
    toward the next level can be spent."""
    garden = raw["garden"]
    experience = garden.pop("experience")
    past = [level for level in LEVELS if level[0] <= experience]
    unlocked = ["pothos_golden", "spider_plant", "snake_plant", "plaster"]  # free at the time
    unlocked += [p["species_id"] for p in garden["plants"]]
    if raw.get("settings", {}).get("background"):
        unlocked.append(raw["settings"]["background"])
    unlocked += [thing for _, things, _ in past for thing in things.split()]
    placed = Counter(f["kind"] for f in raw["furniture"])
    allowed = Counter(kind for _, _, kinds in past for kind in kinds.split())
    points = max(5.0, experience - past[-1][0])
    garden["collection"] = {
        "points": points,
        "unlocked": list(dict.fromkeys(unlocked)),
        "pieces": dict(placed | allowed),  # the larger number of each
    }
    raw["announced"] = points
    raw["version"] = 9

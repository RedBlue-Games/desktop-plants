"""Species definitions, loaded from data/species.json."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Species:
    id: str
    name: str
    scientific_name: str
    habit: str  # how it grows (botany.py) and is drawn (plant_art.py)
    growth_rate: float  # 1.0 = Pothos
    water_use_per_day: float  # share of a full pot
    dry_below: float  # soil moisture under this stresses the plant
    soggy_above: float  # soil moisture over this slows growth
    root_days: float  # days for a cutting to root in water
    about: str


@cache
def all_species() -> dict[str, Species]:
    raw = json.loads((PACKAGE / "data" / "species.json").read_text(encoding="utf-8"))
    return {s["id"]: Species(**s) for s in raw}

"""Species definitions, loaded from data/species.json. Adding a species needs no code."""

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
    growth_rate: float  # 1.0 = Pothos
    water_use_per_day: float  # share of a full pot
    dry_below: float  # soil moisture under this stresses the plant
    soggy_above: float  # soil moisture over this slows growth
    stage_days: tuple[float, ...]  # growth days at which stages 1, 2, ... begin
    sprites: str = "placeholder"  # folder in assets/plants
    drawer: str | None = None  # drawn by plant_art.py instead of sprites

    def stage(self, growth_days: float) -> int:
        return sum(growth_days >= start for start in self.stage_days)

    def sprite_path(self, growth_days: float) -> Path:
        name = f"stage_{self.stage(growth_days)}.png"
        return PACKAGE / "assets" / "plants" / self.sprites / name


@cache
def all_species() -> dict[str, Species]:
    raw = json.loads((PACKAGE / "data" / "species.json").read_text(encoding="utf-8"))
    return {s["id"]: Species(**{**s, "stage_days": tuple(s["stage_days"])}) for s in raw}

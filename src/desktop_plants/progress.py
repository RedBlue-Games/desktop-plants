"""Points, and what players choose to get for them. Must not import Qt.

Points come from healthy plants over time, from watering that was needed, and from rooted
cuttings. They are never lost, and nothing has to be done on any particular day. There is no
order: everything can be had as soon as there are enough points for it.
"""

import math
from dataclasses import dataclass, field

COUNTED = 4  # plants that count at the same time, so a small garden is enough
WATERED, ROOTED = 1.0, 3.0
USEFUL_BELOW = 0.5  # moisture under which watering helps
FIRST_POINTS = 25.0  # to choose the first plants and furniture with

# About one point per healthy plant and day. A species or room is unlocked for good; furniture
# is paid for by the piece.
SPECIES = {
    "pothos_golden": 3,
    "spider_plant": 3,
    "snake_plant": 3,
    "sweet_basil": 4,
    "monstera_deliciosa": 8,
    "mexican_snowball": 8,
    "rubber_plant": 12,
    "fiddle_leaf_fig": 15,
    "giant_strelitzia": 20,
    "kentia_palm": 24,
}
ROOMS = {"plaster": 0, "striped": 5, "brick": 10, "morning": 10, "night": 10, "greenhouse": 20}
FURNITURE = {
    "shelf": 3,
    "long_shelf": 5,
    "hanger": 3,
    "stand": 3,
    "stool": 3,
    "table": 5,
    "ladder": 8,
    "bookcase": 10,
    "armchair": 10,
    "rug": 5,
    "lamp": 5,
    "sconce": 4,
    "fairy_lights": 5,
    "fern_print": 3,
    "hills_picture": 4,
    "ship_picture": 4,
    "cat_tree": 12,
    "cat_house": 8,
    "cat_bed": 3,
    "cat_step": 3,
    "scratcher": 5,
    "box": 1,
    "ball": 1,
}
PRICES = SPECIES | ROOMS | FURNITURE
FREE = [thing for thing, price in (SPECIES | ROOMS).items() if price == 0]


@dataclass
class Collection:
    points: float = FIRST_POINTS
    unlocked: list[str] = field(default_factory=lambda: list(FREE))  # species and rooms
    pieces: dict[str, int] = field(default_factory=lambda: {"box": 1, "ball": 1})  # furniture

    def has(self, thing: str) -> bool:
        return thing in self.unlocked or self.pieces.get(thing, 0) > 0

    def missing(self, thing: str) -> int:
        """How many points are still needed for something."""
        return max(0, math.ceil(PRICES[thing] - self.points))

    def get(self, thing: str) -> bool:
        """Pay for something. False if it is unlocked already or there are too few points."""
        if thing in self.unlocked or self.missing(thing):
            return False
        self.points -= PRICES[thing]
        if thing in FURNITURE:
            self.pieces[thing] = self.pieces.get(thing, 0) + 1
        else:
            self.unlocked.append(thing)
        return True

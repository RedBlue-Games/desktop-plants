"""What a gardener has access to. Must not import Qt.

Experience comes from healthy plants over time, from watering that was needed, and from rooted
cuttings. It is never lost, never spent, and nothing has to be done on any particular day.
"""

from dataclasses import dataclass

COUNTED = 4  # plants that count at the same time, so a small garden is enough
WATERED, ROOTED = 1.0, 3.0
USEFUL_BELOW = 0.5  # moisture under which watering helps


@dataclass(frozen=True)
class Step:
    """Experience is about one per healthy plant and day."""

    at: float
    species: tuple[str, ...] = ()
    furniture: tuple[str, ...] = ()
    rooms: tuple[str, ...] = ()

    @property
    def things(self) -> tuple[str, ...]:
        return self.species + self.furniture + self.rooms


STEPS = (
    Step(
        0,
        ("pothos_golden", "spider_plant", "snake_plant"),
        (
            "shelf",
            "stand",
            "stool",
            "hanger",
            "table",
            "lamp",
            "fern_print",
            "cat_bed",
            "box",
            "ball",
        ),
        ("plaster", "striped"),
    ),
    Step(3, ("sweet_basil",), ("sconce", "rug")),
    Step(8, ("monstera_deliciosa",), ("long_shelf", "hills_picture")),
    Step(16, ("mexican_snowball",), ("cat_step", "scratcher"), ("brick",)),
    Step(28, ("rubber_plant",), ("armchair", "fairy_lights")),
    Step(44, ("fiddle_leaf_fig",), ("ladder",), ("morning",)),
    Step(64, (), ("bookcase", "ship_picture", "cat_house")),
    Step(90, ("giant_strelitzia",), ("cat_tree",), ("night",)),
    Step(120, ("kentia_palm",), (), ("greenhouse",)),
)


def reached(experience: float) -> int:
    """The number of the last step."""
    return max(i for i, step in enumerate(STEPS) if experience >= step.at)


def needed(thing: str) -> float:
    """The experience that opens a species, a kind of furniture or a room."""
    return next(step.at for step in STEPS if thing in step.things)


def is_open(thing: str, experience: float) -> bool:
    return experience >= needed(thing)


def toward_next(experience: float) -> float:
    """How far along the way to the next step, from 0 to 1."""
    now = reached(experience)
    if now == len(STEPS) - 1:
        return 1.0
    start, end = STEPS[now].at, STEPS[now + 1].at
    return (experience - start) / (end - start)

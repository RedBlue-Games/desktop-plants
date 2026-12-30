"""The debug page: shortcuts for trying out everything. Only there with `--debug`."""

import time

from desktop_plants import progress
from desktop_plants.garden import DAY
from desktop_plants.save import Cat
from desktop_plants.species import all_species

PLENTY = 999
SPEEDS = {"Real": 1.0, "1 hour/s": 3600.0, "1 day/s": DAY}
LIGHTS = {"Clock": None, "Dawn": "dawn", "Day": "day", "Dusk": "dusk", "Night": "night"}
SKIPS = {"1 day": 1, "1 week": 7, "1 month": 30}


class Debug:
    def __init__(self, desktop):
        self.desktop = desktop
        self.keep_watered = True
        self.light: str | None = None  # None follows the clock

    def start(self) -> None:
        """A new debug garden has everything, in the smallest size."""
        desktop = self.desktop
        desktop.set_size(2)
        desktop.data.tutorial = ""
        desktop.start_garden(
            ["pothos_golden", "snake_plant", "spider_plant"], ["hanger", "stand", "shelf"]
        )
        self.unlock_all()
        for kind in ("scratcher", "cat_step", "ball"):
            desktop.add_furniture(kind)
        desktop.adopt(Cat("Mia"))
        desktop.open_book("debug")

    # Time

    def set_speed(self, speed: float) -> None:
        now = time.time()
        self.desktop.garden.advance(now, self.desktop.speed)
        self.desktop.garden.simulated_until = now  # a started step must not count at the new speed
        self.desktop.speed = speed

    def skip(self, days: int) -> None:
        garden, speed = self.desktop.garden, self.desktop.speed
        for _ in range(days):
            self.refill()
            garden.simulated_until -= DAY / speed
            garden.advance(time.time(), speed)
        self._show()

    def refill(self) -> None:
        if self.keep_watered:
            self.water_all()

    def set_light(self, light: str | None) -> None:
        self.light = light
        self._show()

    # Plants

    def water_all(self) -> None:
        for plant in self.desktop.garden.plants:
            species = plant.species
            middle = 1.0 if plant.in_glass else (species.dry_below + species.soggy_above) / 2
            plant.moisture = max(plant.moisture, middle)

    def dry_all(self) -> None:
        self.keep_watered = False
        for plant in self.desktop.garden.plants:
            plant.moisture = 0.0

    def root_cuttings(self) -> None:
        for plant in self.desktop.garden.plants:
            if plant.in_glass:
                plant.root_days = plant.species.root_days
        self._show()

    def one_of_each(self) -> None:
        grown = {plant.species_id for plant in self.desktop.garden.plants}
        for species_id in all_species():
            if species_id not in grown:
                self.desktop.add_plant(species_id)

    # Points

    def set_points(self, points: float) -> None:
        self.desktop.garden.collection.points = self.desktop.data.announced = points
        self.desktop.save()

    def add_points(self, points: float) -> None:
        """Like earning them: the player hears what has come within reach."""
        self.desktop.garden.collection.points += points
        self._show()

    def unlock_all(self) -> None:
        mine = self.desktop.garden.collection
        mine.unlocked = [*progress.SPECIES, *progress.ROOMS]
        self.set_points(PLENTY)

    def lock_all(self) -> None:
        """Back to the start of the progression, except for what is in use."""
        desktop, fresh = self.desktop, progress.Collection(points=0)
        for piece in desktop.data.furniture:
            used = sum(p.kind == piece.kind for p in desktop.data.furniture)
            fresh.pieces[piece.kind] = max(used, fresh.pieces.get(piece.kind, 0))
        fresh.unlocked += {plant.species_id for plant in desktop.garden.plants}
        desktop.garden.collection = fresh
        self.set_points(fresh.points)

    # Cat

    def cat(self, action: str) -> None:
        life = self.desktop.cat_life
        if not life:
            return
        needs = {"scratch": "scratcher", "ball": "ball"}.get(action)
        if needs and not any(p.kind == needs for p in self.desktop.data.furniture):
            self.desktop.add_furniture(needs)
        life.play(life.act(action))

    def _show(self) -> None:
        self.desktop.tick()
        self.desktop.save()

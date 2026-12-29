"""The gardening simulation. Must not import Qt: it knows nothing about windows."""

import uuid
from dataclasses import dataclass, field

from desktop_plants.species import Species, all_species

DAY = 86_400.0
STEP = 600.0  # simulated seconds per step
MAX_CATCH_UP = 365 * DAY
WATERING = 0.4
MIN_HEALTH = 0.2  # plants wilt but never die
WILT_PER_DAY = 0.08
RECOVER_PER_DAY = 0.25
SOGGY_GROWTH = 0.5


@dataclass
class Plant:
    species_id: str
    name: str
    planted_at: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    parent_id: str | None = None
    generation: int = 1
    moisture: float = 0.6
    health: float = 1.0
    growth_days: float = 0.0

    @property
    def species(self) -> Species:
        return all_species()[self.species_id]

    @property
    def stage(self) -> int:
        return self.species.stage(self.growth_days)

    @property
    def status(self) -> str:
        if self.moisture < self.species.dry_below:
            return "Thirsty"
        if self.moisture > self.species.soggy_above:
            return "Soggy"
        return "Healthy" if self.health > 0.7 else "Recovering"

    def water(self) -> None:
        """Watering never grants growth. It only fills the soil."""
        self.moisture = min(1.0, self.moisture + WATERING)

    def step(self, days: float) -> None:
        species = self.species
        self.moisture = max(0.0, self.moisture - species.water_use_per_day * days)
        if self.moisture < species.dry_below:
            self.health = max(MIN_HEALTH, self.health - WILT_PER_DAY * days)
            return  # dry plants pause
        self.health = min(1.0, self.health + RECOVER_PER_DAY * days)
        rate = species.growth_rate * self.health
        if self.moisture > species.soggy_above:
            rate *= SOGGY_GROWTH
        self.growth_days += rate * days


@dataclass
class Garden:
    simulated_until: float  # real timestamp the simulation has caught up to
    plants: list[Plant] = field(default_factory=list)

    def add(self, species_id: str, now: float) -> Plant:
        plant = Plant(species_id, all_species()[species_id].name, planted_at=now)
        self.plants.append(plant)
        return plant

    def advance(self, now: float, speed: float = 1.0) -> None:
        """Catch up to `now` in whole steps, so results don't depend on how often this runs."""
        if now < self.simulated_until:  # the system clock was moved back
            self.simulated_until = now
            return
        real_step = STEP / speed
        elapsed = min(now - self.simulated_until, MAX_CATCH_UP / speed)
        steps = int(elapsed / real_step)
        for plant in self.plants:
            for _ in range(steps):
                plant.step(STEP / DAY)
        if elapsed < now - self.simulated_until:
            self.simulated_until = now
        else:
            self.simulated_until += steps * real_step

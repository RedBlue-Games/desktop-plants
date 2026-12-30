"""The gardening simulation. Must not import Qt: it knows nothing about windows."""

import uuid
from dataclasses import dataclass, field

from desktop_plants import botany, progress
from desktop_plants.botany import Shoot
from desktop_plants.progress import Collection
from desktop_plants.species import Species, all_species

DAY = 86_400.0
STEP = 600.0  # simulated seconds per step
MAX_CATCH_UP = 365 * DAY
WATERING = 0.4
MIN_HEALTH = 0.2  # plants wilt but never die
WILT_PER_DAY = 0.08
RECOVER_PER_DAY = 0.25
SOGGY_GROWTH = 0.5
GLASS_GROWTH = 0.3  # cuttings put their energy into roots
GLASS_WATER_USE = 0.04


@dataclass
class Plant:
    species_id: str
    name: str
    planted_at: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    parent_id: str | None = None
    parent_name: str | None = None
    generation: int = 1
    moisture: float = 0.6  # of the soil, or how full the glass is
    health: float = 1.0
    growth_days: float = 0.0
    shoots: tuple[Shoot, ...] = ()
    in_glass: bool = False
    root_days: float = 0.0
    pot: str = "terracotta"
    pot_shape: str = "classic"
    journal: list[tuple[float, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.shoots:
            self.shoots = botany.starter_shoots(self.species.habit, self.id)

    @property
    def species(self) -> Species:
        return all_species()[self.species_id]

    @property
    def leaves(self) -> int:
        return botany.leaf_count(self.species.habit, self.shoots, self.growth_days)

    @property
    def rooted(self) -> float:
        """Root growth of a cutting, from 0 to 1."""
        return min(1.0, self.root_days / self.species.root_days)

    @property
    def thirsty(self) -> bool:
        return self.moisture < (0.1 if self.in_glass else self.species.dry_below)

    @property
    def status(self) -> str:
        if self.thirsty:
            return "Needs fresh water" if self.in_glass else "Thirsty"
        if self.in_glass:
            return "Ready to pot" if self.rooted >= 1 else f"Rooting {self.rooted:.0%}"
        if self.moisture > self.species.soggy_above:
            return "Soggy"
        return "Healthy" if self.health > 0.7 else "Recovering"

    def note(self, now: float, text: str) -> None:
        self.journal.append((now, text))

    def water(self) -> None:
        """Watering never grants growth. It only fills the soil or the glass."""
        self.moisture = 1.0 if self.in_glass else min(1.0, self.moisture + WATERING)

    def cut_points(self) -> list[tuple[str, int]]:
        if self.in_glass:
            return []
        return botany.cut_points(self.species.habit, self.shoots, self.growth_days)

    def move_to_pot(self, now: float, shape: str = "classic", pot: str = "terracotta") -> None:
        if self.in_glass and self.rooted < 1:
            raise ValueError("this cutting has no roots yet")
        if self.in_glass:
            self.in_glass = False
            self.moisture = 0.6
            self.note(now, "Moved into a pot")
        elif (shape, pot) != (self.pot_shape, self.pot):
            self.note(now, "Got a new pot")
        self.pot_shape, self.pot = shape, pot

    def step(self, days: float) -> None:
        species = self.species
        use = GLASS_WATER_USE if self.in_glass else species.water_use_per_day
        self.moisture = max(0.0, self.moisture - use * days)
        if self.thirsty:
            self.health = max(MIN_HEALTH, self.health - WILT_PER_DAY * days)
            return  # dry plants pause
        self.health = min(1.0, self.health + RECOVER_PER_DAY * days)
        rate = species.growth_rate * self.health
        if self.in_glass:
            self.root_days += self.health * days
            rate *= GLASS_GROWTH
        elif self.moisture > species.soggy_above:
            rate *= SOGGY_GROWTH
        self.growth_days += rate * days
        self.shoots = botany.sprout(species.habit, self.shoots, self.growth_days)


@dataclass
class Garden:
    simulated_until: float  # real timestamp the simulation has caught up to
    plants: list[Plant] = field(default_factory=list)
    collection: Collection = field(default_factory=Collection)

    def add(self, species_id: str, now: float, **details) -> Plant:
        plant = Plant(species_id, all_species()[species_id].name, planted_at=now, **details)
        plant.note(now, "Joined the garden")
        self.plants.append(plant)
        return plant

    def take_cutting(self, parent: Plant, seed: str, node: int, now: float) -> Plant:
        """Take a piece off. It goes into a glass of water, or into a pot if it has roots."""
        habit = parent.species.habit
        offset = any(s.seed == seed and s.kind != "stem" for s in parent.shoots)
        rooted = offset and botany.HABITS[habit].offset_rooted
        parent.shoots, piece = botany.cut(habit, parent.shoots, parent.growth_days, seed, node)
        cutting = Plant(
            parent.species_id,
            parent.species.name,
            planted_at=now,
            parent_id=parent.id,
            parent_name=parent.name,
            generation=parent.generation + 1,
            moisture=0.6 if rooted else 1.0,
            health=parent.health,
            shoots=botany.regrow_piece(habit, piece),
            in_glass=not rooted,
            pot=parent.pot,
            pot_shape=parent.pot_shape,
        )
        parent.note(now, "A young plant was separated" if offset else "A cutting was taken")
        cutting.note(now, f"Taken from {parent.name}")
        self.plants.append(cutting)
        return cutting

    def water(self, plant: Plant) -> None:
        if plant.moisture < progress.USEFUL_BELOW:
            self.collection.points += progress.WATERED
        plant.water()

    def pot(self, plant: Plant, now: float, shape: str, pot: str) -> None:
        if plant.in_glass and plant.rooted >= 1:
            self.collection.points += progress.ROOTED
        plant.move_to_pot(now, shape, pot)

    def advance(self, now: float, speed: float = 1.0) -> None:
        """Catch up to `now` in whole steps, so results don't depend on how often this runs."""
        if now < self.simulated_until:  # the system clock was moved back
            self.simulated_until = now
            return
        real_step = STEP / speed
        elapsed = min(now - self.simulated_until, MAX_CATCH_UP / speed)
        steps = int(elapsed / real_step)
        for _ in range(steps):
            for plant in self.plants:
                plant.step(STEP / DAY)
            thriving = sum(p.health > 0.7 and not p.thirsty for p in self.plants)
            self.collection.points += min(thriving, progress.COUNTED) * STEP / DAY
        if elapsed < now - self.simulated_until:
            self.simulated_until = now
        else:
            self.simulated_until += steps * real_step

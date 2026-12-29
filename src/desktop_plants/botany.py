"""How each species builds its body: shoots made of nodes, one leaf per node.

Sources and estimates are in docs/botany.md. No Qt here. Times are in growth days.
"""

import random
import uuid
from dataclasses import dataclass, replace

READY_LEAF_AGE = 3.0  # a cutting needs at least one leaf this old
BUD_DELAY = 4.0  # until a cut stem sprouts from the node below
HEAD_START = 6.0  # the first leaf of a new plant is already open


@dataclass(frozen=True)
class Shoot:
    seed: str  # leaves draw their individual look from this and their node number
    started: float  # growth day when its first node appears
    slot: int = 0  # which of the plant's positions it grows from
    kind: str = "stem"  # or an offset: "stolon", "pup"
    first: int = 0  # number of its first node; above 0 for a cutting
    height: int = 0  # nodes between the soil and its first node
    kept: int | None = None  # nodes left after pruning; None = still growing
    parent: str | None = None  # seed of the shoot it branches from
    parent_node: int = 0
    # (nodes above the first, days): growth from there on was held up, because the
    # shoot had reached full length before it was cut
    pauses: tuple[tuple[int, float], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "pauses", tuple(tuple(p) for p in self.pauses))


@dataclass(frozen=True)
class Habit:
    days_per_leaf: float
    max_nodes: int = 10_000  # rosettes keep making leaves and shed old ones
    shown_nodes: int = 10_000
    leaves_per_node: int = 1
    starter_shoots: int = 1
    starter_leaves: int = 1
    buds: int = 0  # new shoots below a stem cut; 0 = stems can't be cut
    offset: str = ""  # kind of young plant it makes
    offsets: int = 0
    first_offset: float = 0.0
    days_per_offset: float = 0.0
    offset_ready: float = 0.0  # age at which it can be taken
    offset_leaves: int = 0
    offset_rooted: bool = False  # goes straight into a pot


HABITS = {
    "pothos": Habit(days_per_leaf=3.0, max_nodes=11, starter_shoots=3, buds=1),
    "monstera": Habit(days_per_leaf=4.0, max_nodes=9, starter_leaves=2, buds=1),
    "spider": Habit(
        days_per_leaf=1.3,
        shown_nodes=20,
        starter_leaves=6,
        offset="stolon",
        offsets=3,
        first_offset=12.0,
        days_per_offset=4.0,
        offset_ready=8.0,
        offset_leaves=5,
    ),
    "snake": Habit(
        days_per_leaf=5.0,
        max_nodes=7,
        starter_leaves=4,
        offset="pup",
        offsets=3,
        first_offset=6.0,
        days_per_offset=8.0,
        offset_ready=8.0,
        offset_leaves=2,
        offset_rooted=True,
    ),
    "basil": Habit(
        days_per_leaf=2.2,
        max_nodes=8,
        leaves_per_node=2,
        starter_shoots=3,
        starter_leaves=2,
        buds=2,
    ),
    "echeveria": Habit(
        days_per_leaf=1.5,
        shown_nodes=17,
        starter_leaves=13,
        offset="pup",
        offsets=3,
        first_offset=10.0,
        days_per_offset=6.0,
        offset_ready=8.0,
        offset_leaves=9,
        offset_rooted=True,
    ),
    "fiddle": Habit(days_per_leaf=3.0, max_nodes=21, starter_leaves=8, buds=2),
    "rubber": Habit(days_per_leaf=2.8, max_nodes=21, starter_leaves=8, buds=2),
    "strelitzia": Habit(
        days_per_leaf=5.0,
        shown_nodes=9,
        starter_leaves=5,
        offset="pup",
        offsets=3,
        first_offset=14.0,
        days_per_offset=8.0,
        offset_ready=10.0,
        offset_leaves=3,
        offset_rooted=True,
    ),
    "kentia": Habit(days_per_leaf=9.0, shown_nodes=8, starter_leaves=5),  # only from seed
}


def starter_shoots(habit_name: str, plant_id: str) -> tuple[Shoot, ...]:
    habit = HABITS[habit_name]
    count = habit.starter_shoots
    return tuple(
        Shoot(
            f"{plant_id}/{slot}",
            started=-habit.days_per_leaf * (habit.starter_leaves - 1 + slot / count),
            slot=slot,
        )
        for slot in range(count)
    )


def _pace(shoot: Shoot) -> float:
    return random.Random(shoot.seed).uniform(0.9, 1.1)


def leaf_ages(habit_name: str, shoot: Shoot, growth: float) -> dict[int, float]:
    """Age of each leaf by node number, oldest first."""
    habit = HABITS[habit_name]
    if shoot.kind != "stem":
        return {}
    time = (growth - shoot.started) * _pace(shoot)
    limit = habit.max_nodes - shoot.height
    if shoot.kept is not None:
        limit = min(limit, shoot.kept)
    ages = {}
    for i in range(limit):
        age = time - habit.days_per_leaf * i - sum(d for at, d in shoot.pauses if i >= at)
        if age < 0:
            break
        ages[shoot.first + i] = age
    if shoot.first == 0 and shoot.parent is None and 0 in ages:
        ages[0] += HEAD_START
    return ages


def leaf_count(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> int:
    habit = HABITS[habit_name]
    nodes = sum(len(leaf_ages(habit_name, s, growth)) for s in shoots)
    return min(nodes, habit.shown_nodes) * habit.leaves_per_node


def sprout(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> tuple[Shoot, ...]:
    """Start a new offset when a mature plant is due for one."""
    habit = HABITS[habit_name]
    offsets = [s for s in shoots if s.kind != "stem"]
    if len(offsets) >= habit.offsets or growth < habit.first_offset:
        return shoots
    if offsets and growth - max(s.started for s in offsets) < habit.days_per_offset:
        return shoots
    slot = min(set(range(habit.offsets)) - {s.slot for s in offsets})
    return (*shoots, Shoot(uuid.uuid4().hex[:12], growth, slot, habit.offset))


def cut_points(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> list[tuple[str, int]]:
    """Every (shoot seed, node) where a cut gives a piece that can root."""
    points = []
    for shoot in shoots:
        if shoot.kind != "stem":
            if growth - shoot.started >= HABITS[habit_name].offset_ready:
                points.append((shoot.seed, 0))
        elif HABITS[habit_name].buds:
            ages = leaf_ages(habit_name, shoot, growth)
            points += [
                (shoot.seed, n) for n, a in ages.items() if n > shoot.first and a >= READY_LEAF_AGE
            ]
    return points


def cut(
    habit_name: str, shoots: tuple[Shoot, ...], growth: float, seed: str, node: int
) -> tuple[tuple[Shoot, ...], Shoot]:
    """Cut a shoot. Returns what stays on the plant and the piece that came off."""
    if (seed, node) not in cut_points(habit_name, shoots, growth):
        raise ValueError("not a valid place to cut")
    shoot = next(s for s in shoots if s.seed == seed)
    habit = HABITS[habit_name]
    if shoot.kind != "stem":
        stays = tuple(s for s in shoots if s is not shoot)
        age = habit.days_per_leaf * (habit.offset_leaves - 1)
        return stays, Shoot(uuid.uuid4().hex[:12], started=-age)

    ages = leaf_ages(habit_name, shoot, growth)
    age, offset = ages[node], node - shoot.first
    pauses = [(at - offset, days) for at, days in shoot.pauses if at > offset]
    if shoot.kept is None:
        carried = len(ages) - offset
        overdue = age - habit.days_per_leaf * carried - sum(days for _, days in pauses)
        if overdue > 0:
            pauses.append((carried, overdue + 0.5))  # the next leaf comes soon, not at once
    piece = replace(
        shoot,
        started=-age / _pace(shoot),
        slot=0,
        first=node,
        height=0,
        kept=None if shoot.kept is None else shoot.kept - (node - shoot.first),
        parent=None,
        parent_node=0,
        pauses=tuple(pauses),
    )
    removed = {seed}
    stays = []
    for other in shoots:  # parents always come before their branches
        if other is shoot:
            stays.append(replace(shoot, kept=node - shoot.first))
        elif other.parent == seed and other.parent_node >= node:
            removed.add(other.seed)
        elif other.parent in removed and other.parent != seed:
            removed.add(other.seed)
        else:
            stays.append(other)
    height = shoot.height + node - shoot.first
    stays += _buds(habit, seed, shoot.slot, height, node - 1, growth + BUD_DELAY)
    return tuple(stays), piece


def regrow_piece(habit_name: str, piece: Shoot) -> tuple[Shoot, ...]:
    """A piece whose tip was already pruned off sprouts again from its last node."""
    if piece.kept is None or piece.kind != "stem":
        return (piece,)
    last = piece.first + piece.kept - 1
    buds = _buds(HABITS[habit_name], piece.seed, piece.slot, piece.kept, last, BUD_DELAY)
    return (piece, *buds)


def _buds(
    habit: Habit, parent: str, slot: int, height: int, node: int, started: float
) -> list[Shoot]:
    if height >= habit.max_nodes:
        return []
    return [
        Shoot(
            uuid.uuid4().hex[:12],
            started,
            slot,
            height=height,
            parent=parent,
            parent_node=node,
        )
        for _ in range(habit.buds)
    ]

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
    kind: str = "stem"  # or "stolon"
    first: int = 0  # number of its first node; above 0 for a cutting
    height: int = 0  # nodes between the soil and its first node
    kept: int | None = None  # nodes left after pruning; None = still growing
    parent: str | None = None  # seed of the shoot it branches from
    parent_node: int = 0


@dataclass(frozen=True)
class Habit:
    days_per_leaf: float
    max_nodes: int
    starter_shoots: int = 1
    starter_leaves: int = 1
    stolons: int = 0
    first_stolon: float = 0.0
    days_per_stolon: float = 0.0
    plantlet_days: float = 0.0  # until a stolon's plantlet can be cut


HABITS = {
    "pothos": Habit(days_per_leaf=3.0, max_nodes=11, starter_shoots=3),
    "monstera": Habit(days_per_leaf=4.0, max_nodes=9, starter_leaves=2),
    "spider": Habit(
        days_per_leaf=1.3,
        max_nodes=10_000,  # a rosette keeps making leaves and sheds old ones
        starter_leaves=6,
        stolons=3,
        first_stolon=12.0,
        days_per_stolon=4.0,
        plantlet_days=8.0,
    ),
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
    if shoot.kind == "stolon":
        return {}
    time = (growth - shoot.started) * _pace(shoot)
    count = min(habit.max_nodes - shoot.height, int(time / habit.days_per_leaf) + 1)
    if time < 0:
        return {}
    if shoot.kept is not None:
        count = min(count, shoot.kept)
    ages = {shoot.first + i: time - habit.days_per_leaf * i for i in range(count)}
    if shoot.first == 0 and shoot.parent is None and 0 in ages:
        ages[0] += HEAD_START
    return ages


def leaf_count(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> int:
    counts = sum(len(leaf_ages(habit_name, s, growth)) for s in shoots)
    return min(counts, 20) if habit_name == "spider" else counts


def sprout(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> tuple[Shoot, ...]:
    """Start a new stolon when a mature plant is due for one."""
    habit = HABITS[habit_name]
    stolons = [s for s in shoots if s.kind == "stolon"]
    if len(stolons) >= habit.stolons or growth < habit.first_stolon:
        return shoots
    if stolons and growth - max(s.started for s in stolons) < habit.days_per_stolon:
        return shoots
    slot = min(set(range(habit.stolons)) - {s.slot for s in stolons})
    return (*shoots, Shoot(uuid.uuid4().hex[:12], growth, slot, "stolon"))


def cut_points(habit_name: str, shoots: tuple[Shoot, ...], growth: float) -> list[tuple[str, int]]:
    """Every (shoot seed, node) where a cut gives a piece that can root."""
    points = []
    for shoot in shoots:
        if shoot.kind == "stolon":
            if growth - shoot.started >= HABITS[habit_name].plantlet_days:
                points.append((shoot.seed, 0))
        elif habit_name != "spider":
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
    if shoot.kind == "stolon":
        stays = tuple(s for s in shoots if s is not shoot)
        days = HABITS[habit_name].days_per_leaf
        return stays, Shoot(uuid.uuid4().hex[:12], started=-4 * days)

    age = leaf_ages(habit_name, shoot, growth)[node]
    piece = replace(
        shoot,
        started=-age / _pace(shoot),
        slot=0,
        first=node,
        height=0,
        kept=None if shoot.kept is None else shoot.kept - (node - shoot.first),
        parent=None,
        parent_node=0,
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
    if height < HABITS[habit_name].max_nodes:
        bud = Shoot(
            uuid.uuid4().hex[:12],
            started=growth + BUD_DELAY,
            slot=shoot.slot,
            height=height,
            parent=seed,
            parent_node=node - 1,
        )
        stays.append(bud)
    return tuple(stays), piece


def regrow_piece(piece: Shoot) -> tuple[Shoot, ...]:
    """A piece whose tip was already pruned off sprouts a new shoot from its last node."""
    if piece.kept is None:
        return (piece,)
    bud = Shoot(
        uuid.uuid4().hex[:12],
        started=BUD_DELAY,
        height=piece.kept,
        parent=piece.seed,
        parent_node=piece.first + piece.kept - 1,
    )
    return piece, bud

"""Draws plants leaf by leaf, following how each species really grows (docs/botany.md).

Every leaf's look comes from its shoot's seed and node number, so it never changes, even
when the leaf travels to a new plant on a cutting.
"""

import math
import random
from dataclasses import dataclass, field

from PySide6.QtGui import QColor, QImage

from desktop_plants.botany import Shoot, leaf_ages
from desktop_plants.garden import Plant

INK = "#17301f"
GREENS = ["#1f4a2c", "#2f6b35", "#469040", "#6cb24a", "#a5cf5c"]
DEEP_GREENS = ["#173d2b", "#215a38", "#2f7a42", "#4b9a4f", "#86bf66"]
TIRED = ["#4a4a26", "#6f6f30", "#94913d", "#b5ab50", "#cfc673"]
CREAM = "#e6dc82"
BLUE_GREENS = ["#3f6f6c", "#5b918a", "#7fb3a6", "#a9d1c2", "#d3ebdf"]
BLUSH = "#d98f9a"
STEM = ["#3c6b30", "#7fa548"]
STOLON = ["#8a8f4a", "#cfca7c"]
ROOT = ["#b9a88a", "#efe6d2"]
GLASS, WATER = ["#6f8f9c", "#dcebf0"], ["#8fbccb", "#a9d0db"]
DRY_SOIL, WET_SOIL = ["#46302a", "#7a5a49"], ["#241613", "#3a2520"]
POTS = {  # outline, then dark to light
    "terracotta": ["#5e2a26", "#8f4030", "#b9573c", "#d97a50", "#f0a06e"],
    "cream": ["#6b5a4a", "#b39c7d", "#d9c6a3", "#efe2c4", "#fdf6e3"],
    "sage": ["#2f4a40", "#53776a", "#74998a", "#98b9a9", "#c0d8ca"],
    "blue": ["#243550", "#3a5680", "#5179a8", "#76a0c9", "#a8c8e4"],
    "charcoal": ["#1d1f24", "#33373f", "#484d57", "#646a76", "#8b919d"],
}

WIDTH, HEIGHT = 116, 122
CENTER, SOIL_Y = WIDTH // 2, 64
FOOT = (CENTER, SOIL_Y + 27)  # where the pot stands, in art pixels
RIM_Y = SOIL_Y + 3  # of the glass
UNFURL_DAYS = 5.0


@dataclass(frozen=True)
class Look:
    """The visible state. The plant is only redrawn when this changes."""

    habit: str
    shoots: tuple[Shoot, ...]
    growth: float
    wilt: int = 0  # 0 fresh .. 3 badly wilted
    wet: bool = True
    in_glass: bool = False
    roots: float = 0.0
    water: float = 1.0
    pot: str = "terracotta"


@dataclass
class Drawing:
    image: QImage
    cuts: dict[tuple[str, int], tuple[int, int]]  # where each node can be cut


@dataclass
class Canvas:
    pixels: dict[tuple[int, int], str] = field(default_factory=dict)
    cuts: dict[tuple[str, int], tuple[int, int]] = field(default_factory=dict)

    def __setitem__(self, xy, color) -> None:
        self.pixels[xy] = color


def look(plant: Plant) -> Look:
    return Look(
        plant.species.habit,
        plant.shoots,
        round(plant.growth_days, 1),
        min(3, int((1 - plant.health) / 0.2 + 1e-6)),
        plant.moisture > 0.45,
        plant.in_glass,
        round(plant.rooted, 1) if plant.in_glass else 0.0,
        round(plant.moisture, 1) if plant.in_glass else 1.0,
        plant.pot,
    )


def draw(state: Look) -> Drawing:
    canvas = Canvas()
    if state.in_glass:
        _glass(canvas, state)
    else:
        _pot(canvas, state)
    DRAWERS[state.habit](canvas, state)
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0)
    for (x, y), color in canvas.pixels.items():
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            image.setPixelColor(x, y, QColor(color))
    return Drawing(image, canvas.cuts)


def _unfurled(age: float) -> float:
    return min(1.0, 0.25 + 0.75 * age / UNFURL_DAYS)


def _root_point(state: Look, offset: int) -> tuple[float, float]:
    return (CENTER, RIM_Y + 5) if state.in_glass else (CENTER + offset, SOIL_Y + 1)


# Epipremnum aureum: vines that arch over and hang, alternate heart-shaped leaves


def _pothos(canvas: Canvas, state: Look) -> None:
    first_seed = state.shoots[0].seed
    lean = 1 if random.Random(first_seed + "lean").random() < 0.5 else -1
    # base offset, side, starting angle above horizontal, bend per node
    spots = [(-7, -1, 66, 27), (7, 1, 66, 27), (0, lean, 84, 19)]
    if sum(s.parent is None for s in state.shoots) == 1:
        spots = [(0, lean, 80, 22)] * 3
    nodes: dict[tuple[str, int], tuple[float, float, float]] = {}
    leaves = []
    for shoot in state.shoots:
        base, side, angle, bend = spots[shoot.slot]
        x, y = _root_point(state, base)
        if shoot.parent:
            x, y, angle = nodes[shoot.parent, shoot.parent_node]
            angle += 34
        for i, (node, age) in enumerate(leaf_ages("pothos", shoot, state.growth).items()):
            rng = random.Random(f"{shoot.seed}/{node}")
            size = _unfurled(age)
            degrees = max(-88, angle - bend * i + rng.uniform(-7, 7))
            heading = math.radians(degrees)
            length = (5 + rng.random() * 2) * min(1.0, 0.4 + size)
            nx, ny = x + side * math.cos(heading) * length, y - math.sin(heading) * length
            _line(canvas, (x, y), (nx, ny), thick=True)
            canvas.cuts[shoot.seed, node] = (round((x + nx) / 2), round((y + ny) / 2))
            x, y = nx, ny
            nodes[shoot.seed, node] = (x, y, degrees)
            # Petiole shorter than the blade, blade tip drooping
            turn = 1 if (node + shoot.slot) % 2 else -1
            hanging = heading < -0.6
            blade = (12.5 if hanging else 15.5) * size * rng.uniform(0.92, 1.08)
            lift = 12 if hanging else 58 - 4 * i
            lift = math.radians(lift + rng.uniform(-10, 10) - 28 * state.wilt)
            px = x + turn * math.cos(lift) * blade * 0.62
            py = y - math.sin(lift) * blade * 0.62
            droop = (62 if hanging else 34) + rng.uniform(-14, 14) + 16 * state.wilt
            leaves.append(((x, y), (px, py), turn, min(droop, 88), blade, size, rng))
    for start, end, *_ in leaves:
        _line(canvas, start, end)
    for _, end, turn, droop, blade, size, rng in leaves:
        _heart_leaf(canvas, end, turn, droop, blade, size, state.wilt, rng, marbled=True)


# Monstera deliciosa: one stout stem, long petioles, splits only in later leaves


def _monstera(canvas: Canvas, state: Look) -> None:
    nodes: dict[tuple[str, int], tuple[float, float]] = {}
    leaves = []
    for shoot in state.shoots:
        x, y = _root_point(state, 0)
        lean = random.Random(shoot.seed + "lean").uniform(-0.5, 0.5)
        if shoot.parent:
            x, y = nodes[shoot.parent, shoot.parent_node]
            lean = 0.9 if lean > 0 else -0.9
        for i, (node, age) in enumerate(leaf_ages("monstera", shoot, state.growth).items()):
            rng = random.Random(f"{shoot.seed}/{node}")
            size = _unfurled(age)
            nx, ny = x + lean * 1.6 + rng.uniform(-0.6, 0.6), y - 3.4 * min(1.0, 0.4 + size)
            _line(canvas, (x, y), (nx, ny), thick=True)
            canvas.cuts[shoot.seed, node] = (round((x + nx) / 2), round((y + ny) / 2))
            x, y = nx, ny
            nodes[shoot.seed, node] = (x, y)
            turn = 1 if node % 2 else -1
            maturity = shoot.height + node
            blade = min(25, 12 + 1.9 * maturity) * size * rng.uniform(0.95, 1.05)
            # Older petioles are pushed outward by the new leaves above
            newer = min(6, max(0, age / 4))
            lift = math.radians(max(8, 74 - 9 * newer + rng.uniform(-6, 6)) - 22 * state.wilt)
            reach = blade * 0.55 + 6
            end = (x + turn * math.cos(lift) * reach, y - math.sin(lift) * reach)
            droop = min(86, 30 + 3 * newer + rng.uniform(-10, 10) + 16 * state.wilt)
            splits = max(0, min(4, maturity - 2))
            holes = max(0, min(3, maturity - 4))
            leaves.append((i, (x, y), end, turn, droop, blade, size, rng, splits, holes))
    for _, start, end, *_ in leaves:
        _line(canvas, start, end, thick=True)
    for _, _, end, turn, droop, blade, size, rng, splits, holes in leaves:
        _heart_leaf(
            canvas, end, turn, droop, blade, size, state.wilt, rng, splits=splits, holes=holes
        )


# Chlorophytum comosum: a rosette of strap leaves, stolons carrying plantlets


def _spider(canvas: Canvas, state: Look) -> None:
    rosette = next(s for s in state.shoots if s.kind == "stem")
    center = (CENTER, SOIL_Y + 1) if not state.in_glass else (CENTER, RIM_Y + 1)
    if state.in_glass:
        _line(canvas, (CENTER, RIM_Y + 5), center, thick=True)
    ages = leaf_ages("spider", rosette, state.growth)
    newest = dict(list(ages.items())[-20:])
    _rosette(canvas, center, rosette.seed, newest, 40, state.wilt, thick=1.7)
    for shoot in state.shoots:
        if shoot.kind != "stolon":
            continue
        rng = random.Random(shoot.seed)
        age = state.growth - shoot.started
        side = (1, -1, 1)[shoot.slot]
        out = (38, 40, 25)[shoot.slot] + rng.uniform(-2, 2)
        drop = (14, 20, 26)[shoot.slot]
        path = _curve(
            (CENTER + side * 3, SOIL_Y),
            (CENTER + side * out * 0.75, SOIL_Y - 30),
            (CENTER + side * out, SOIL_Y + drop),
        )
        shown = path[: max(2, int(len(path) * min(1.0, 0.1 + age / 6)))]
        for start, end in zip(shown, shown[1:], strict=False):
            _line(canvas, start, end, colors=STOLON)
        tip = shown[-1]
        if age > 3:
            size = min(1.0, (age - 3) / 7)
            count = 3 + int(size * 6)
            plantlet = {n: (count - n) * 2.0 for n in range(count)}
            _rosette(canvas, tip, shoot.seed, plantlet, 5 + 8 * size, state.wilt, thick=0.6)
        canvas.cuts[shoot.seed, 0] = (round(tip[0]), round(tip[1]) - 3)


def _rosette(canvas, center, seed, ages, longest, wilt, thick) -> None:
    straps = []
    for node, age in ages.items():
        rng = random.Random(f"{seed}/{node}")
        turn = math.radians(node * 137.5)  # each leaf faces a new direction
        spread = min(1.0, 0.15 + age / 14)  # young leaves stand up, old ones arch out
        length = longest * min(1.0, 0.3 + 0.7 * age / 6) * rng.uniform(0.85, 1.05)
        out = math.cos(turn) * length * (0.2 + 0.6 * spread)
        rise = length * (1.1 - 0.3 * spread) * (1 - 0.18 * wilt)
        end_y = -rise * (1 - 1.15 * spread) + math.sin(turn) * 3 + 4 * wilt * spread
        x, y = center
        path = _curve((x, y), (x + out * 0.45, y - rise), (x + out, y + end_y))
        straps.append((math.sin(turn) - spread, path, rng.random() < 0.25 * wilt))
    for _, path, tired in sorted(straps, key=lambda s: s[0]):
        _strap(canvas, path, thick, TIRED if tired else GREENS)


def _strap(canvas, path, thick, palette) -> None:
    """A narrow leaf with a pale central stripe, as in the variety 'Vittatum'."""
    cells: dict[tuple[int, int], float] = {}
    for i, (x, y) in enumerate(path):
        t = i / (len(path) - 1)
        width = thick * (0.7 + 0.6 * math.sin(math.pi * min(1, t * 1.1))) * (1 - t**4)
        reach = int(width) + 1
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                spot = (round(x) + dx, round(y) + dy)
                distance = math.hypot(spot[0] - x, spot[1] - y)
                if distance <= width + 0.35:
                    cells[spot] = min(distance, cells.get(spot, 9))
    for x, y in cells:
        for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if spot not in cells:
                canvas[spot] = INK
    for (x, y), distance in cells.items():
        above = (x, y - 1) not in cells
        canvas[x, y] = CREAM if distance < 0.55 else palette[3 if above else 2]


# Dracaena trifasciata: stiff upright leaves, pups from the underground stem


def _snake(canvas: Canvas, state: Look) -> None:
    spots = {"stem": (0,), "pup": (-9, 9, 4)}
    tufts = []
    for shoot in state.shoots:
        if shoot.kind == "stem":
            leaves = leaf_ages("snake", shoot, state.growth)
            tallest = 52
        else:
            age = state.growth - shoot.started
            leaves = {n: age - 5 * n for n in range(3) if age > 5 * n}
            tallest = 26
        tufts.append((CENTER + spots[shoot.kind][shoot.slot], shoot, leaves, tallest))
        canvas.cuts[shoot.seed, 0] = (CENTER + spots[shoot.kind][shoot.slot], SOIL_Y - 4)
    # Pups stand in front of the tall leaves
    for x, shoot, leaves, tallest in sorted(tufts, key=lambda tuft: tuft[1].kind == "pup"):
        for node, age in leaves.items():
            rng = random.Random(f"{shoot.seed}/{node}")
            height = tallest * min(1.0, 0.25 + 0.75 * age / 16) * rng.uniform(0.78, 1.0)
            side = 1 if node % 2 else -1
            lean = side * rng.uniform(1, 4 + min(node, 4) * 1.6) * (1 + 0.8 * state.wilt)
            base = x + side * min(node, 5) * 1.1
            half = 3.1 if tallest > 30 else 2.1
            _sword(canvas, base, lean, height, half, state.wilt, rng)


def _sword(canvas, base, lean, height, half, wilt, rng) -> None:
    """Dark leaf with pale crossbands and yellow edges, as in the variety 'Laurentii'."""
    phase = rng.uniform(0, 9)
    faded = rng.random() < 0.2 * wilt
    for i in range(int(height) + 1):
        t = i / height
        middle = base + lean * t**1.6
        width = half * (0.65 + 0.5 * math.sin(math.pi * min(1, t * 0.9 + 0.1))) * (1 - t**6)
        width *= 1 - 0.12 * wilt
        y = SOIL_Y + 1 - i
        left, right = round(middle - width), round(middle + width)
        for x in range(left, right + 1):
            band = math.sin(phase + i * 0.75 + math.sin(x * 1.3 + phase) * 0.9) > 0.35
            color = (TIRED if faded else DEEP_GREENS)[3 if band else 1]
            if right - left >= 3 and x in (left, right):
                color = CREAM
            canvas[x, y] = color
        canvas[left - 1, y] = INK
        canvas[right + 1, y] = INK


# Ocimum basilicum: square upright stems, leaves in crossed pairs, two buds below a cut


def _basil(canvas: Canvas, state: Look) -> None:
    nodes: dict[tuple[str, int], tuple[float, float, float]] = {}
    branches: dict[tuple[str, int], int] = {}
    alone = sum(s.parent is None for s in state.shoots) == 1
    leaves = []
    for shoot in state.shoots:
        x, y = _root_point(state, 0 if alone else (-7, 7, 0)[shoot.slot])
        lean = 0.0 if alone else (-0.22, 0.22, 0.0)[shoot.slot]
        if shoot.parent:
            fork = (shoot.parent, shoot.parent_node)
            x, y, lean = nodes[fork]
            branches[fork] = branches.get(fork, 0) + 1
            lean += 0.55 if branches[fork] % 2 else -0.55
        lean = max(-0.9, min(0.9, lean))
        for node, age in leaf_ages("basil", shoot, state.growth).items():
            rng = random.Random(f"{shoot.seed}/{node}")
            size = min(1.0, 0.3 + 0.7 * age / UNFURL_DAYS)
            step = 5.6 * min(1.0, 0.3 + size)
            nx, ny = x + lean * step + rng.uniform(-0.4, 0.4), y - step * (1 - 0.3 * abs(lean))
            _line(canvas, (x, y), (nx, ny), thick=True)
            canvas.cuts[shoot.seed, node] = (round((x + nx) / 2), round((y + ny) / 2))
            x, y = nx, ny
            nodes[shoot.seed, node] = (x, y, lean)
            crossed = (shoot.height + node) % 2  # each pair is turned a quarter
            for turn in (-1, 1):
                blade = (8 if crossed else 11.5) * size * rng.uniform(0.92, 1.08)
                droop = (52 if crossed else 12) + rng.uniform(-8, 8) + 20 * state.wilt
                reach = 1.5 if crossed else 3.0
                end = (x + turn * reach * size, y - 1)
                leaves.append((crossed, end, turn, min(86, droop), blade, size, rng))
    for _, end, turn, droop, blade, size, rng in sorted(leaves, key=lambda leaf: leaf[0]):
        _heart_leaf(canvas, end, turn, droop, blade, size, state.wilt, rng, plain=True)


# Echeveria elegans: a spiral rosette of fleshy leaves, offsets around its foot


def _echeveria(canvas: Canvas, state: Look) -> None:
    for shoot in state.shoots:
        if shoot.kind == "stem":
            newest = dict(list(leaf_ages("echeveria", shoot, state.growth).items())[-17:])
            size = min(1.0, 0.62 + 0.38 * (state.growth - shoot.started - 18) / 40)
            _succulent(canvas, (CENTER, SOIL_Y - 5), shoot.seed, newest, 23 * size, state.wilt)
        else:
            age = state.growth - shoot.started
            x = CENTER + (-19, 19, 4)[shoot.slot]
            y = SOIL_Y + (3, 4, 6)[shoot.slot]
            count = 5 + min(7, int(age / 2))
            leaves = {n: (count - n) * 1.5 for n in range(count)}
            radius = 4 + 5 * min(1.0, age / 12)
            _succulent(canvas, (x, y - 2), shoot.seed, leaves, radius, state.wilt)
            canvas.cuts[shoot.seed, 0] = (x, y - 2)


def _succulent(canvas, center, seed, ages, radius, wilt) -> None:
    """Seen from slightly above: wide outer leaves lie flat, the young heart stands up."""
    count, turned = len(ages), random.Random(seed).uniform(0, 360)
    for place, node in enumerate(ages):  # oldest first, so the heart is on top
        turn = math.radians(node * 137.5 + turned)
        outer = (1 - place / count) ** 0.8
        length = radius * (0.24 + 0.76 * outer) * (1 - 0.1 * wilt)
        half = radius * (0.13 + 0.19 * outer) * (1 - 0.2 * wilt)
        ax, ay = math.cos(turn), math.sin(turn)
        lift = (1 - outer) * radius * 0.4
        body = {}
        reach = int(length) + 2
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                # Undo the tilt, then measure along and across the leaf
                fx, fy = dx, dy / 0.58
                u, v = (fx * ax + fy * ay) / length, (-fx * ay + fy * ax) / half
                if 0 <= u <= 1 and abs(v) <= _spoon(u):
                    spot = (round(center[0]) + dx, round(center[1] - lift) + dy)
                    body[spot] = (u, v)
        tired = place < count * 0.15 * wilt
        palette = TIRED if tired else BLUE_GREENS
        for spot, (u, v) in body.items():
            tone = 2 + (u > 0.55) + (outer < 0.35) - (u < 0.3)
            if v * ax > 0.45:
                tone -= 1
            canvas[spot] = palette[max(0, min(4, tone))]
            if u > 0.93 and radius > 10 and not tired:
                canvas[spot] = BLUSH
        for px, py in body:
            for spot in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                if spot not in body:
                    canvas[spot] = INK if outer > 0.6 else "#2c5254"


def _spoon(u: float) -> float:
    """Half-width of a fleshy leaf: narrow foot, widest near the tip, short point."""
    if u < 0.6:
        return 0.45 + 0.55 * math.sin(math.pi / 2 * u / 0.6)
    return (1 - ((u - 0.6) / 0.4) ** 1.5) * 0.98


DRAWERS = {
    "pothos": _pothos,
    "monstera": _monstera,
    "spider": _spider,
    "snake": _snake,
    "basil": _basil,
    "echeveria": _echeveria,
}


# Shared parts


def _heart_leaf(
    canvas, at, turn, droop, blade, size, wilt, rng, marbled=False, splits=0, holes=0, plain=False
) -> None:
    """Heart-shaped base, smooth edge, pointed tip. New leaves are furled and paler."""
    x, y = round(at[0]), round(at[1])
    angle = math.radians(droop)
    along = (turn * math.cos(angle), math.sin(angle))
    broad = 0.36 if plain else 0.44 if marbled else 0.5
    half = blade * broad * (0.35 + 0.65 * size) * (1 - 0.13 * wilt)
    fresh = GREENS if marbled or plain else DEEP_GREENS
    palette = TIRED if wilt >= 2 and rng.random() < 0.3 * wilt - 0.2 else fresh
    phase, marbled = rng.uniform(0, 9), marbled and rng.random() < 0.7
    reach, body = int(blade) + 4, {}
    for py in range(-reach, reach + 1):
        for px in range(-reach, reach + 1):
            u = px * along[0] + py * along[1]
            v = (-px * along[1] + py * along[0]) * turn  # negative = upper half
            t = (u + blade * 0.14) / (blade * 1.14)
            if not 0 <= t <= 1 or abs(v) > half * _heart(t):
                continue
            if not plain and t < 0.14 and abs(v) < half * 0.22:
                continue
            if size > 0.6 and _is_open(t, v / half, splits, holes):
                continue
            body[px, py] = (t, v)
    for (px, py), (t, v) in body.items():
        tone = 2 + (v < -half * 0.3) - (v > half * 0.25) + (size < 0.75)
        color = palette[min(4, tone)]
        if blade > 8:
            marbling = math.sin(phase + t * 9 + v * 1.1) * math.sin(phase * 2 + v * 1.6 - t * 6)
            if abs(v) < 0.5 and 0.1 < t < 0.85:
                color = palette[4]
            elif marbled and marbling > 0.6:
                color = CREAM
        canvas[x + px, y + py] = color
    for px, py in body:
        for q in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
            if q not in body:
                canvas[x + q[0], y + q[1]] = INK


def _is_open(t: float, v: float, splits: int, holes: int) -> bool:
    """Splits run from the edge toward the midrib; holes sit beside the midrib."""
    side = abs(v)
    for i in range(splits):
        middle = 0.3 + 0.15 * i + 0.16 * side + (0.05 if v > 0 else 0)
        if side > 0.42 and abs(t - middle) < 0.012 + 0.04 * side:
            return True
    for i in range(holes):
        middle = 0.34 + 0.15 * i + (0.05 if v > 0 else 0)
        if ((t - middle) / 0.035) ** 2 + ((side - 0.25) / 0.09) ** 2 < 1:
            return True
    return False


def _heart(t: float) -> float:
    """Half-width along the leaf: widest a third of the way, tapering to a point."""
    if t < 0.3:
        return math.sqrt(max(0.0, 1 - ((0.3 - t) / 0.34) ** 2))
    s = (t - 0.3) / 0.7
    return (1 - s**1.7) * (1 - 0.15 * s)


def _curve(a, b, c, steps=40) -> list[tuple[float, float]]:
    points = []
    for i in range(steps + 1):
        t = i / steps
        points.append(
            tuple((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * b[k] + t * t * c[k] for k in (0, 1))
        )
    return points


def _line(canvas, start, end, thick=False, colors=STEM) -> None:
    steps = int(max(abs(end[0] - start[0]), abs(end[1] - start[1]))) + 1
    for i in range(steps + 1):
        x = round(start[0] + (end[0] - start[0]) * i / steps)
        y = round(start[1] + (end[1] - start[1]) * i / steps)
        if thick:
            canvas[x + 1, y] = colors[0]
            canvas[x, y + 1] = colors[0]
        canvas[x, y] = colors[1]


def _glass(canvas, state: Look) -> None:
    bottom, half = FOOT[1] - 1, 10
    surface = RIM_Y + 4 + round((1 - state.water) * 12)
    for y in range(RIM_Y, bottom + 1):
        for x in range(-half, half + 1):
            if abs(x) == half or y == bottom:
                canvas[CENTER + x, y] = GLASS[0]
            elif y >= surface:
                canvas[CENTER + x, y] = GLASS[1] if y == surface else WATER[x > -5]
    for y in range(RIM_Y + 2, bottom - 3):
        canvas[CENTER - half + 2, y] = GLASS[1]
    stem_end = RIM_Y + 11
    _line(canvas, (CENTER, RIM_Y + 5), (CENTER, stem_end), thick=True)
    rng = random.Random(state.shoots[0].seed + "roots")
    for i in range(7):
        start = RIM_Y + 6 + i % 4 * 1.5
        drift, length = rng.uniform(-7, 7), rng.uniform(8, 13) * state.roots
        if length < 1 or (state.roots < 0.4 and i > 3):
            continue
        path = _curve(
            (CENTER, start), (CENTER + drift, start + 2), (CENTER + drift, start + length)
        )
        for x, y in path:
            if y < bottom - 1:
                canvas[round(x), round(y)] = ROOT[i % 3 > 0]


def _pot(canvas, state: Look) -> None:
    colors = POTS[state.pot]

    def shade(f: float) -> int:
        return 4 if 0.13 < f < 0.24 else 3 if f < 0.52 else 2 if f < 0.81 else 1

    for y in range(6):
        for x in range(-17, 18):
            edge = abs(x) == 17 or y in (0, 5)
            if abs(x) == 17 and y in (0, 5):
                continue
            canvas[CENTER + x, SOIL_Y + y] = colors[0 if edge else shade((x + 17) / 34)]
    soil = WET_SOIL if state.wet else DRY_SOIL
    for x in range(-14, 15):
        canvas[CENTER + x, SOIL_Y] = soil[0]
        canvas[CENTER + x, SOIL_Y + 1] = soil[(x * 7) % 5 != 0]
    for y in range(6, 27):
        half = 14 - (y - 6) / 5
        for x in range(-14, 15):
            if abs(x) > half + 0.5:
                continue
            tone = shade((x + half) / (2 * half))
            if y < 8:
                tone = max(1, tone - 1)
            edge = abs(x) > half - 0.5 or y == 26
            canvas[CENTER + x, SOIL_Y + y] = colors[0 if edge else tone]

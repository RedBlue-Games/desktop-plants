"""Draws plants leaf by leaf, following how each species really grows (docs/botany.md).

Every leaf's look comes from its shoot's seed and node number, so it never changes, even
when the leaf travels to a new plant on a cutting.
"""

import math
import random
from dataclasses import dataclass, field
from functools import lru_cache

from PySide6.QtGui import QImage

from desktop_plants import craft, palette
from desktop_plants.botany import Shoot, leaf_ages
from desktop_plants.garden import Plant

# Everything in the game shares one scale: 2 art pixels are 1 cm.
INK = "#17301f"
# Each species in its own natural greens, dark to light
POTHOS = ["#23491f", "#3f8030", "#62ab3a", "#94cc4a", "#cfe070"]
MONSTERA = ["#12302a", "#1a4d36", "#23703f", "#3f9150", "#86bb68"]
SPIDER = ["#33602c", "#55903c", "#82b850", "#aad468", "#d8ecA0"]
SNAKE = ["#1a2e2c", "#2b483f", "#4b6a55", "#87a283", "#b9c8a6"]
BASIL = ["#2a6a1c", "#3f9a26", "#66c234", "#98dc48", "#d2f47e"]
ECHEVERIA = ["#577277", "#819796", "#a8b5b2", "#a4dddb", "#ebede9"]
FIDDLE = ["#2b3f1c", "#465f26", "#66832f", "#8fa644", "#c8cf7c"]
RUBBER = ["#17161a", "#33222a", "#2f4038", "#55685a", "#a3b0a0"]
STRELITZIA = ["#19332d", "#25562e", "#468232", "#468232", "#a8ca58"]
KENTIA = ["#122b1c", "#1d4a26", "#33702e", "#5a963a", "#9cc054"]
TIRED = ["#4a4a26", "#6f6f30", "#94913d", "#b5ab50", "#cfc673"]
CREAM = "#f0ecc0"
YELLOW = "#ead95e"
BLUSH = "#d98f9a"
STEM = ["#3c6b30", "#7fa548"]
BARK = ["#4c3426", "#8a6a4c", "#a98a66"]
STOLON = ["#8a8f4a", "#cfca7c"]
ROOT = ["#b9a88a", "#efe6d2"]
GLASS, WATER = ["#6f8f9c", "#dcebf0"], ["#8fbccb", "#a9d0db"]
DRY_SOIL, WET_SOIL = ["#46302a", "#7a5a49"], ["#241613", "#3a2520"]
POTS = {  # outline, then dark to light
    "terracotta": ["#602c2c", "#884b2b", "#cf573c", "#cf573c", "#da863e"],
    "cream": ["#6b5a4a", "#b39c7d", "#d9c6a3", "#efe2c4", "#fdf6e3"],
    "sage": ["#2f4a40", "#53776a", "#74998a", "#98b9a9", "#c0d8ca"],
    "blue": ["#243550", "#3a5680", "#5179a8", "#76a0c9", "#a8c8e4"],
    "charcoal": ["#1d1f24", "#33373f", "#484d57", "#646a76", "#8b919d"],
}
SHAPES = {
    "classic": "Classic",
    "cylinder": "Cylinder",
    "round": "Round",
    "footed": "On feet",
    "basket": "Basket",
}
UNFURL_DAYS = 5.0


@dataclass(frozen=True)
class Frame:
    """The picture a species is drawn in. Pots stand on the point `foot`."""

    width: int
    height: int
    soil_y: int
    pot_half: int  # of the rim
    pot_height: int

    @property
    def center(self) -> int:
        return self.width // 2

    @property
    def foot(self) -> tuple[int, int]:
        return self.center, self.soil_y + self.pot_height

    @property
    def rim_y(self) -> int:
        """Of the glass a cutting stands in."""
        return self.soil_y + 3


SMALL = Frame(116, 122, 64, 17, 27)
LARGE = Frame(240, 256, 192, 29, 46)
FRAMES = {"fiddle": LARGE, "rubber": LARGE, "strelitzia": LARGE, "kentia": LARGE}


def frame(habit: str) -> Frame:
    return FRAMES.get(habit, SMALL)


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
    shape: str = "classic"


@dataclass
class Drawing:
    image: QImage
    cuts: dict[tuple[str, int], tuple[int, int]]  # where each node can be cut


@dataclass
class Canvas:
    frame: Frame
    pixels: dict[tuple[int, int], str] = field(default_factory=dict)
    cuts: dict[tuple[str, int], tuple[int, int]] = field(default_factory=dict)

    def __setitem__(self, xy, color) -> None:
        self.pixels[xy] = color

    @property
    def center(self) -> int:
        return self.frame.center

    @property
    def soil_y(self) -> int:
        return self.frame.soil_y

    @property
    def rim_y(self) -> int:
        return self.frame.rim_y

    def image(self) -> QImage:
        width, height = self.frame.width, self.frame.height
        image = QImage(width, height, QImage.Format.Format_ARGB32)
        image.fill(0)
        craft.join_clusters(self.pixels)
        for (x, y), wanted in self.pixels.items():
            if 0 <= x < width and 0 <= y < height:
                image.setPixel(x, y, palette.argb(wanted))
        return image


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
        plant.pot_shape,
    )


def draw(state: Look) -> Drawing:
    canvas = Canvas(frame(state.habit))
    if state.in_glass:
        _glass(canvas, state)
    else:
        _pot(canvas, state.shape, state.pot, state.wet)
    DRAWERS[state.habit](canvas, state)
    image, size = canvas.image(), canvas.frame
    if state.in_glass or state.shape != "bare":
        palette.cast_shadow(
            image, size.foot[1], size.center - size.pot_half, size.center + size.pot_half
        )
    return Drawing(image, canvas.cuts)


def draw_pot(shape: str, pot: str, size: Frame = SMALL, filled: bool = True) -> QImage:
    """A pot on its own, with or without soil."""
    canvas = Canvas(size)
    _pot(canvas, shape, pot, wet=True)
    if not filled:
        for spot in [s for s, color in canvas.pixels.items() if color in WET_SOIL]:
            canvas[spot] = "#090a14"
    half, top = size.pot_half + 2, size.soil_y - 2
    return canvas.image().copy(size.center - half, top, 2 * half + 1, size.pot_height + 4)


def _unfurled(age: float) -> float:
    return min(1.0, 0.25 + 0.75 * age / UNFURL_DAYS)


def _root_point(canvas: Canvas, state: Look, offset: int) -> tuple[float, float]:
    if state.in_glass:
        return canvas.center, canvas.rim_y + 5
    return canvas.center + offset, canvas.soil_y + 1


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
        x, y = _root_point(canvas, state, base)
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
        _heart_leaf(canvas, end, turn, droop, blade, size, state.wilt, rng, POTHOS, marbled=True)


# Monstera deliciosa: one stout stem, long petioles, splits only in later leaves


def _monstera(canvas: Canvas, state: Look) -> None:
    nodes: dict[tuple[str, int], tuple[float, float]] = {}
    leaves = []
    for shoot in state.shoots:
        x, y = _root_point(canvas, state, 0)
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
        _heart_leaf(canvas, end, turn, droop, blade, size, state.wilt, rng, MONSTERA, splits, holes)


# Chlorophytum comosum: a rosette of strap leaves, stolons carrying plantlets


def _spider(canvas: Canvas, state: Look) -> None:
    rosette = next(s for s in state.shoots if s.kind == "stem")
    center = (canvas.center, canvas.rim_y + 1 if state.in_glass else canvas.soil_y + 1)
    if state.in_glass:
        _line(canvas, (canvas.center, canvas.rim_y + 5), center, thick=True)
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
            (canvas.center + side * 3, canvas.soil_y),
            (canvas.center + side * out * 0.75, canvas.soil_y - 30),
            (canvas.center + side * out, canvas.soil_y + drop),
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
        _strap(canvas, path, thick, TIRED if tired else SPIDER)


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
    thin = thick < 1
    for x, y in cells:  # a shadow below is enough; a full outline would swallow the leaf
        for spot in ((x, y + 1),) if thin else ((x, y + 1), (x + 1, y)):
            if spot not in cells:
                canvas[spot] = palette[0] if thin else INK
    for (x, y), distance in cells.items():
        above = (x, y - 1) not in cells
        pale = distance < 0.55 and not thin
        canvas[x, y] = CREAM if pale else palette[3 if above else 2]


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
        x = canvas.center + spots[shoot.kind][shoot.slot]
        tufts.append((x, shoot, leaves, tallest))
        canvas.cuts[shoot.seed, 0] = (x, canvas.soil_y - 4)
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
    colors = TIRED if faded else SNAKE
    body, rows = set(), []
    for i in range(int(height) + 1):
        t = i / height
        width = half * (0.65 + 0.5 * math.sin(math.pi * min(1, t * 0.9 + 0.1))) * (1 - t**6)
        whole = max(1, round(2 * width * (1 - 0.12 * wilt)))
        left = round(base + lean * t**1.6 - whole / 2)
        rows.append((canvas.soil_y + 1 - i, left, left + whole - 1))
        body |= {(x, rows[-1][0]) for x in range(left, left + whole)}
    for spot, color in craft.outline(body, colors[0], INK).items():
        canvas[spot] = color
    for i, (y, left, right) in enumerate(rows):
        for x in range(left, right + 1):
            step = i + (x - left) // 2 % 2  # bands zigzag in two-pixel clusters
            banded = math.sin(phase + step * 0.75) > 0.3
            edged = right - left >= 3 and x in (left, right)
            canvas[x, y] = YELLOW if edged else colors[3 if banded else 1]


# Ocimum basilicum: square upright stems, leaves in crossed pairs, two buds below a cut


def _basil(canvas: Canvas, state: Look) -> None:
    nodes: dict[tuple[str, int], tuple[float, float, float]] = {}
    branches: dict[tuple[str, int], int] = {}
    alone = sum(s.parent is None for s in state.shoots) == 1
    leaves = []
    for shoot in state.shoots:
        x, y = _root_point(canvas, state, 0 if alone else (-7, 7, 0)[shoot.slot])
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
        _heart_leaf(canvas, end, turn, droop, blade, size, state.wilt, rng, BASIL, plain=True)


# Echeveria elegans: a spiral rosette of fleshy leaves, offsets around its foot


def _echeveria(canvas: Canvas, state: Look) -> None:
    for shoot in state.shoots:
        if shoot.kind == "stem":
            newest = dict(list(leaf_ages("echeveria", shoot, state.growth).items())[-17:])
            size = min(1.0, 0.62 + 0.38 * (state.growth - shoot.started - 18) / 40)
            middle = (canvas.center, canvas.soil_y - 5)
            _succulent(canvas, middle, shoot.seed, newest, 23 * size, state.wilt)
        else:
            age = state.growth - shoot.started
            x = canvas.center + (-19, 19, 4)[shoot.slot]
            y = canvas.soil_y + (3, 4, 6)[shoot.slot]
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
        cells = {}
        reach = int(length) + 2
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                # Undo the tilt, then measure along and across the leaf
                fx, fy = dx, dy / 0.62
                u, v = (fx * ax + fy * ay) / length, (-fx * ay + fy * ax) / half
                if 0 <= u <= 1 and abs(v) <= _spoon(u):
                    spot = (round(center[0]) + dx, round(center[1] - lift) + dy)
                    cells[spot] = (u, v)
        body = craft.smooth(set(cells))
        colors = TIRED if place < count * 0.15 * wilt else ECHEVERIA
        edge = colors[0] if outer < 0.7 else "#394a50"
        for spot, color in craft.outline(body, colors[0], edge).items():
            canvas[spot] = color
        for spot in body:
            u, v = cells.get(spot, (0.5, 0))
            # The cupped upper side catches light toward the tip and on the left
            tone = 2 + (u > 0.5) + (outer < 0.35 and v * ax < 0.3) - (u < 0.28)
            if v * ax > 0.4:
                tone -= 1
            blush = u > 0.86 and radius > 12 and 0.3 < outer and colors is ECHEVERIA
            canvas[spot] = BLUSH if blush else colors[max(1, min(4, tone))]


def _spoon(u: float) -> float:
    """Half-width of a fleshy leaf: narrow foot, widest near the tip, short point."""
    if u < 0.6:
        return 0.45 + 0.55 * math.sin(math.pi / 2 * u / 0.6)
    return (1 - ((u - 0.6) / 0.4) ** 1.5) * 0.98


# Ficus: a woody trunk with large leaves spiralling around it


def _ficus(canvas: Canvas, state: Look) -> None:
    rubber = state.habit == "rubber"
    nodes: dict[tuple[str, int], tuple[float, float, float]] = {}
    branches: dict[tuple[str, int], int] = {}
    leaves = []
    for shoot in state.shoots:
        x, y = _root_point(canvas, state, 0)
        lean = random.Random(shoot.seed + "lean").uniform(-0.08, 0.08)
        ages = leaf_ages(state.habit, shoot, state.growth)
        if shoot.parent:
            fork = (shoot.parent, shoot.parent_node)
            x, y, lean = nodes[fork]
            branches[fork] = branches.get(fork, 0) + 1
            lean += 0.5 if branches[fork] % 2 else -0.5
        elif not state.in_glass:  # the bare foot of the trunk
            foot = y - 6 - min(16, 0.6 * state.growth)
            _bark(canvas, (x, y), (x + lean * 10, foot), 2)
            x, y = x + lean * 10, foot
        lean = max(-0.8, min(0.8, lean))
        for i, (node, age) in enumerate(ages.items()):
            rng = random.Random(f"{shoot.seed}/{node}")
            size = _unfurled(age)
            step = 6.2 * min(1.0, 0.3 + size)
            nx = x + lean * step + rng.uniform(-0.7, 0.7)
            ny = y - step * (1 - 0.3 * abs(lean))
            if age > 14:
                _bark(canvas, (x, y), (nx, ny), 2 if age > 45 else 1)
            else:
                _line(canvas, (x, y), (nx, ny), thick=True)
            canvas.cuts[shoot.seed, node] = (round((x + nx) / 2), round((y + ny) / 2))
            x, y = nx, ny
            nodes[shoot.seed, node] = (x, y, lean)
            around = math.radians((shoot.height + i) * 137.5)
            side, front = math.cos(around), math.sin(around)
            turn = 1 if side >= 0 else -1
            # Young leaves point up, old ones hang out to the side
            droop = -58 + min(78, 2.6 * age) + rng.uniform(-9, 9) + 22 * state.wilt
            seen = 0.62 + 0.38 * abs(side)
            blade = (31 if rubber else 36) * size * seen * rng.uniform(0.88, 1.06)
            reach = 5 + 5 * abs(side)
            lift = math.radians(max(-10, 50 - 1.4 * age) - 14 * state.wilt)
            end = (x + turn * math.cos(lift) * reach, y - math.sin(lift) * reach)
            leaves.append((front, (x, y), end, turn, min(84, droop), blade, size, rng.random()))
        if rubber and ages and shoot.kept is None:  # the red sheath of the next leaf
            for i in range(9):
                for dx in range(2 if i < 6 else 1):
                    canvas[round(x + lean * i) + dx, round(y) - i] = "#b8384a"
    for _, start, end, *_ in leaves:
        _line(canvas, start, end, thick=True, colors=["#7a3038", "#a8505a"] if rubber else STEM)
    kind = "rubber" if rubber else "fiddle"
    for _, _, end, turn, droop, blade, size, luck in sorted(leaves, key=lambda leaf: leaf[0]):
        tired = state.wilt >= 2 and luck < 0.3 * state.wilt - 0.2
        _stamp(canvas, end, _big_leaf(kind, turn, round(droop / 3) * 3, round(blade), size, tired))


def _bark(canvas, start, end, half: int) -> None:
    steps = round(max(abs(end[0] - start[0]), abs(end[1] - start[1]))) + 1
    for i in range(steps + 1):
        x = round(start[0] + (end[0] - start[0]) * i / steps)
        y = round(start[1] + (end[1] - start[1]) * i / steps)
        canvas[x - half - 1, y] = BARK[0]
        canvas[x + half + 1, y] = BARK[0]
        for dx in range(-half, half + 1):
            canvas[x + dx, y] = BARK[0 if (y * 5 + dx) % 13 == 0 else 2 if dx < 0 else 1]


def _stamp(canvas, at, pixels) -> None:
    x, y = round(at[0]), round(at[1])
    for (dx, dy), color in pixels:
        canvas[x + dx, y + dy] = color


def _outline_width(kind: str, t: float) -> float:
    """Half-width of a leaf from its base (0) to its tip (1), at most 1."""
    if kind == "fiddle":  # like a violin: small base, waist, broad rounded top
        base = 0.62 * math.sin(math.pi * min(1, t / 0.52)) ** 0.7 if t < 0.52 else 0
        top = max(0.0, 1 - ((t - 0.7) / 0.31) ** 2) ** 0.55
        return max(base, top, 0.46 if 0.2 < t < 0.6 else 0)
    if kind == "rubber":  # an oval with a short drip tip
        return max(0.0, math.sin(math.pi * min(1, t / 0.93))) ** 0.65 if t < 0.93 else 0.12
    return max(0.0, math.sin(math.pi * min(1, 0.06 + t * 0.94))) ** 0.6  # a paddle


@lru_cache(maxsize=1500)
def _big_leaf(
    kind: str, turn: int, droop: int, blade: int, size: float, tired: bool, tears: int = 0
) -> tuple[tuple[tuple[int, int], str], ...]:
    """The pixels of one large leaf, relative to where its stalk ends."""
    colors, broad = {
        "fiddle": (FIDDLE, 0.36),
        "rubber": (RUBBER, 0.27),
        "paddle": (STRELITZIA, 0.23),
    }[kind]
    if tired:
        colors = TIRED
    angle, half = math.radians(craft.clean_angle(droop)), blade * broad * (0.3 + 0.7 * size)
    along = (turn * math.cos(angle), math.sin(angle))
    reach, body = blade + 3, {}
    for py in range(-reach, reach + 1):
        for px in range(-reach, reach + 1):
            t = (px * along[0] + py * along[1]) / max(1, blade)
            v = (-px * along[1] + py * along[0]) * turn  # negative = upper half
            if not 0 <= t <= 1 or abs(v) > half * _outline_width(kind, t):
                continue
            slant = t * 1.0 - abs(v) / max(1.0, half) * 0.13
            if tears and abs(v) > half * 0.3 and (slant * (tears + 1) + (v > 0) * 0.4) % 1 < 0.07:
                continue
            body[px, py] = (t, v, slant)
    shape = craft.smooth(set(body))
    edge = "#140f14" if kind == "rubber" else INK
    pixels = craft.outline(shape, edge if kind == "rubber" else colors[0], edge)
    veins = {"fiddle": 5, "rubber": 0, "paddle": 0}[kind] if blade > 20 else 0
    for spot in shape:
        t, v, slant = body.get(spot, (0.5, half, 0.5))
        tone = 2 + (v < -half * 0.35) - (v > half * 0.2) + (size < 0.75)
        if kind == "fiddle" and veins and slant * veins % 1 < 0.17 and abs(v) < half * 0.75:
            tone += 1
        if kind == "rubber" and -half * 0.75 < v < -half * 0.4 and 0.2 < t < 0.65:
            tone = 4  # a gloss line
        pixels[spot] = colors[max(1 if kind == "paddle" else 0, min(3 if veins else 4, tone))]
    rib = "#a8505a" if kind == "rubber" and not tired else colors[4]
    for spot in craft.line((0, 0), (along[0] * blade * 0.9, along[1] * blade * 0.9)):
        if spot in shape:
            pixels[spot] = rib
    return tuple(pixels.items())


# Strelitzia nicolai: a flat fan of paddle leaves on long stalks


def _strelitzia(canvas: Canvas, state: Look) -> None:
    fans = []
    for shoot in state.shoots:
        if shoot.kind == "stem":
            ages = dict(list(leaf_ages("strelitzia", shoot, state.growth).items())[-9:])
            fans.append((canvas.center, shoot, ages, 1.0))
        else:
            age = state.growth - shoot.started
            x = canvas.center + (-18, 18, 9)[shoot.slot]
            fans.append((x, shoot, {n: age - 5 * n for n in range(3) if age > 5 * n}, 0.42))
            canvas.cuts[shoot.seed, 0] = (x, canvas.soil_y - 4)
    for x, shoot, ages, scale in fans:
        young = max(ages) if ages else 0
        stalks = []
        for node, age in ages.items():
            rng = random.Random(f"{shoot.seed}/{node}")
            size, order = _unfurled(age), min(1.0, (young - node) / 8)
            side = 1 if node % 2 else -1
            tilt = math.radians(4 + 44 * order + 4 * state.wilt * order + rng.uniform(-3, 3))
            length = (90 - 36 * order) * scale * min(1.0, 0.4 + 0.6 * size)
            top = (x + side * math.sin(tilt) * length, canvas.soil_y - math.cos(tilt) * length)
            bend = (x + side * math.sin(tilt) * length * 0.35, canvas.soil_y - length * 0.6)
            droop = -86 + 74 * order + 12 * state.wilt + rng.uniform(-6, 6)
            blade = round(60 * scale * (0.5 + 0.5 * size) * rng.uniform(0.92, 1.04))
            tears = 0 if age < 18 else 2 + rng.randrange(3)
            tired = state.wilt >= 2 and rng.random() < 0.25 * state.wilt
            stalks.append((order, side, bend, top, droop, blade, size, tired, tears))
        for _, side, bend, top, droop, blade, size, tired, tears in sorted(stalks, reverse=True):
            path = _curve((x + side * 2, canvas.soil_y + 1), bend, top)
            stalk = [s for a, b in zip(path, path[1:], strict=False) for s in craft.line(a, b)]
            for dx, color in ((1, STRELITZIA[0]), (0, STRELITZIA[3])):
                for px, py in stalk:
                    canvas[px + dx, py] = color
            leaf = _big_leaf("paddle", side, round(droop / 3) * 3, blade, size, tired, tears)
            _stamp(canvas, top, leaf)


# Howea forsteriana: arching fronds with two rows of hanging leaflets


def _kentia(canvas: Canvas, state: Look) -> None:
    fronds = dict(list(leaf_ages("kentia", state.shoots[0], state.growth).items())[-8:])
    young = max(fronds)
    x = canvas.center
    _bark(canvas, (x, canvas.soil_y + 1), (x, canvas.soil_y - 10), 2)
    drawn = []
    for node, age in fronds.items():
        rng = random.Random(f"{state.shoots[0].seed}/{node}")
        order = min(1.0, (young - node) / 7)
        side = 1 if node % 2 else -1
        size = min(1.0, 0.35 + 0.65 * age / 14)
        length = (128 - 14 * order) * size * rng.uniform(0.9, 1.04)
        out = side * length * (0.1 + 0.52 * order) * rng.uniform(0.9, 1.1)
        rise = length * (1.05 - 0.3 * order) * (1 - 0.07 * state.wilt)
        drop = length * (0.08 + 0.42 * order) + 9 * state.wilt
        tired = state.wilt >= 2 and rng.random() < 0.25 * state.wilt
        drawn.append((order, out, rise, drop, size, tired))
    for order, out, rise, drop, size, tired in sorted(drawn, reverse=True):
        path = _curve(
            (x, canvas.soil_y - 8),
            (x + out * 0.3, canvas.soil_y - 8 - rise),
            (x + out, canvas.soil_y - 8 - rise + drop),
            steps=70,
        )
        colors = TIRED if tired else KENTIA
        back = 1 if order > 0.6 else 0
        for row in (1, -1):  # the far row of leaflets first
            for i in range(22, 70, 3):
                t = (i - 22) / 48
                (px, py), (qx, qy) = path[i], path[i + 1]
                heading = math.atan2(qy - py, qx - px)
                reach = 34 * size * math.sin(math.pi * (0.2 + 0.72 * t)) ** 0.7
                fan = heading + row * (0.8 - 0.45 * t)
                tip = (
                    px + math.cos(fan) * reach,
                    py + math.sin(fan) * reach + reach * 0.45 + 3 * state.wilt,
                )
                bend = ((px + tip[0]) / 2, (py + tip[1]) / 2 - 4)
                _leaflet(canvas, _curve((px, py), bend, tip, 24), colors, row < 0, back)
        for start, end in zip(path, path[1:], strict=False):
            _line(canvas, start, end, colors=["", colors[4]])


def _leaflet(canvas, path, colors, near: bool, back: int) -> None:
    """Three pixels wide, tapering to a point, with its own dark lower edge."""
    cells = {}
    for i, (x, y) in enumerate(path):
        wide = 1 if i > len(path) * 0.72 or i < 2 else 2
        for k in range(wide):
            cells[round(x), round(y) + k] = k
    for x, y in cells:
        for spot in ((x, y + 1), (x + 1, y)):
            if spot not in cells:
                canvas[spot] = colors[0]
    for spot, k in cells.items():
        canvas[spot] = colors[max(1, (3 if near else 2) - back - (k > 0 and near))]


DRAWERS = {
    "fiddle": _ficus,
    "rubber": _ficus,
    "strelitzia": _strelitzia,
    "kentia": _kentia,
    "pothos": _pothos,
    "monstera": _monstera,
    "spider": _spider,
    "snake": _snake,
    "basil": _basil,
    "echeveria": _echeveria,
}


# Shared parts


def _heart_leaf(
    canvas,
    at,
    turn,
    droop,
    blade,
    size,
    wilt,
    rng,
    fresh,
    splits=0,
    holes=0,
    marbled=False,
    plain=False,
) -> None:
    """Heart-shaped base, smooth edge, pointed tip. New leaves are furled and paler."""
    x, y = round(at[0]), round(at[1])
    angle = math.radians(craft.clean_angle(droop))
    along = (turn * math.cos(angle), math.sin(angle))
    broad = 0.36 if plain else 0.44 if marbled else 0.5
    half = blade * broad * (0.35 + 0.65 * size) * (1 - 0.13 * wilt)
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
    shape = craft.smooth(set(body))
    for (px, py), color in craft.outline(shape, palette[0], INK).items():
        canvas[x + px, y + py] = color
    for px, py in shape:
        t, v = body.get((px, py), (0.5, half))
        tone = 2 + (v < -half * 0.3) - (v > half * 0.25) + (size < 0.75)
        color = palette[min(4, tone)]
        if blade > 8:
            marbling = math.sin(phase + t * 9 + v * 1.1) * math.sin(phase * 2 + v * 1.6 - t * 6)
            if marbled and marbling > 0.6:
                color = YELLOW
        canvas[x + px, y + py] = color
    if blade > 8:
        tip = (along[0] * blade * 0.8, along[1] * blade * 0.8)
        for px, py in craft.line((0, 0), tip):
            if (px, py) in shape:
                canvas[x + px, y + py] = palette[4]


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
    spots = craft.line(start, end)
    if thick:
        for x, y in spots:
            canvas[x + 1, y] = colors[0]
            canvas[x, y + 1] = colors[0]
    for spot in spots:
        canvas[spot] = colors[1]


def _glass(canvas, state: Look) -> None:
    large = canvas.frame is LARGE
    bottom, half = canvas.frame.foot[1] - 1, 14 if large else 10
    surface = canvas.rim_y + 4 + round((1 - state.water) * (24 if large else 12))
    for y in range(canvas.rim_y, bottom + 1):
        for x in range(-half, half + 1):
            if abs(x) == half or y == bottom:
                canvas[canvas.center + x, y] = GLASS[0]
            elif y >= surface:
                canvas[canvas.center + x, y] = GLASS[1] if y == surface else WATER[x > -5]
    for y in range(canvas.rim_y + 2, bottom - 3):
        canvas[canvas.center - half + 2, y] = GLASS[1]
    stem_end = canvas.rim_y + 11
    _line(canvas, (canvas.center, canvas.rim_y + 5), (canvas.center, stem_end), thick=True)
    rng = random.Random(state.shoots[0].seed + "roots")
    for i in range(7):
        start = canvas.rim_y + 6 + i % 4 * 1.5
        drift, length = rng.uniform(-7, 7), rng.uniform(8, 13) * state.roots
        if length < 1 or (state.roots < 0.4 and i > 3):
            continue
        x = canvas.center + drift
        path = _curve((canvas.center, start), (x, start + 2), (x, start + length))
        for x, y in path:
            if y < bottom - 1:
                canvas[round(x), round(y)] = ROOT[i % 3 > 0]


def _root_ball(canvas) -> None:
    """Soil held together by roots, as it comes out of a pot."""
    size, rng = canvas.frame, random.Random(5)
    half, tall = size.pot_half * 0.68, round(size.pot_height * 0.72)
    for y in range(tall):
        wide = round(half * (1 - 0.35 * (y / tall) ** 2))
        for x in range(-wide, wide + 1):
            edge = abs(x) == wide or y == tall - 1
            root = rng.random() < 0.16
            canvas[canvas.center + x, canvas.soil_y + y] = (
                WET_SOIL[0] if edge else ROOT[0] if root else DRY_SOIL[rng.random() < 0.5]
            )


def _pot(canvas, shape: str, pot: str, wet: bool) -> None:
    if shape == "bare":
        _root_ball(canvas)
        return
    colors, size = POTS[pot], canvas.frame
    rim, tall = size.pot_half, size.pot_height
    lip = round(tall * 0.22)

    def half_width(y: int) -> float:
        t = y / (tall - 1)
        if shape == "classic":
            return rim if y < lip else rim * (0.83 - 0.24 * (t - 0.22) / 0.78)
        if shape == "round":
            return rim * (0.86 + 0.16 * math.sin(math.pi * min(1, t * 1.25))) * (1 - 0.42 * t**4)
        if shape == "basket":
            return rim * (0.97 - 0.12 * t)
        return rim * 0.92  # cylinder and footed

    def tone(f: float) -> int:
        return 4 if 0.13 < f < 0.24 else 3 if f < 0.52 else 2 if f < 0.81 else 1

    body = tall - round(tall * 0.24) if shape == "footed" else tall
    if shape == "footed":
        for side in (-1, 1):
            for y in range(body - 1, tall):
                x = canvas.center + side * round(rim * 0.62 + (y - body) * 0.2)
                for dx in range(-2, 3):
                    wood = BARK[0] if abs(dx) == 2 or y == tall - 1 else BARK[2 if dx < 0 else 1]
                    canvas[x + dx, canvas.soil_y + y] = wood
    for y in range(body):
        half = half_width(y)
        whole = int(half + 0.5)
        for x in range(-whole, whole + 1):
            shade = tone((x + half) / (2 * half))
            edge = abs(x) >= whole or y == body - 1
            if shape == "classic":
                edge = edge or y in (0, lip - 1)
                if lip <= y < lip + 2:
                    shade = max(1, shade - 1)  # the shadow under the rim
                if abs(x) == whole and y in (0, lip - 1):
                    continue
            elif shape == "basket" and not edge:
                weave = (x // 3 + y // 3) % 2
                shade = max(1, shade - 1) if weave else shade
                if y % 3 == 2:
                    shade = max(1, shade - 1)
            canvas[canvas.center + x, canvas.soil_y + y] = colors[0 if edge else shade]
    soil = WET_SOIL if wet else DRY_SOIL
    inner = round(half_width(0)) - 3
    for x in range(-inner, inner + 1):
        canvas[canvas.center + x, canvas.soil_y] = soil[0]
        canvas[canvas.center + x, canvas.soil_y + 1] = soil[(x * 7) % 5 != 0]

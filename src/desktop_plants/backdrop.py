"""Room backgrounds, shown as the Windows wallpaper so desktop icons stay usable.

A room is only the building: walls, windows, curtains and floor. Everything else in it is
furniture that the player can move. Rooms use the same scale as everything else (2 art pixels
are 1 cm). Surfaces are painted with ramps, colors from dark to light. The room is painted once
per light level, each a step along the ramps, and the levels are joined where the light falls.
"""

import math
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPolygon, QRadialGradient, QRegion

from desktop_plants import palette

SUPPORTED = sys.platform == "win32"
FILE_NAME = "background.png"
GLOW = 0.6  # how much a lamp brightens the wall right behind it
FLOOR = 44  # art pixels of floor that stay visible above the taskbar

Ramp = tuple[str, ...]
WOOD: Ramp = ("#241527", "#341c27", "#4d2b32", "#7a4841", "#ad7757", "#c09473", "#d7b594")
HONEY: Ramp = ("#341c27", "#4d2b32", "#602c2c", "#884b2b", "#be772b", "#de9e41", "#e8c170")
SAND: Ramp = ("#341c27", "#4d2b32", "#7a4841", "#ad7757", "#c09473", "#d7b594", "#e7d5b3")
CREAM: Ramp = ("#4d2b32", "#7a4841", "#ad7757", "#c09473", "#d7b594", "#e7d5b3", "#ebede9")
BLUE: Ramp = ("#10141f", "#172038", "#172038", "#253a5e", "#3c5e8b", "#819796", "#c09473")
WINE: Ramp = ("#241527", "#341c27", "#411d31", "#752438", "#a53030", "#cf573c", "#da863e")
SLATE: Ramp = ("#10141f", "#151d28", "#202e37", "#394a50", "#577277", "#819796", "#d7b594")
IRON: Ramp = ("#090a14", "#10141f", "#10141f", "#151d28", "#202e37", "#394a50", "#577277")
MOSS: Ramp = ("#10141f", "#151d28", "#19332d", "#25562e", "#468232", "#75a743", "#a8ca58")

SKIES = {  # sky from top to bottom, then the land from far to near
    "dawn": (["#4f8fba", "#73bed3", "#c7cfcc", "#e7d5b3"], ["#a8b5b2", "#577277", "#25562e"]),
    "day": (["#4f8fba", "#73bed3", "#73bed3", "#a4dddb"], ["#819796", "#468232", "#25562e"]),
    "dusk": (["#402751", "#752438", "#cf573c", "#de9e41"], ["#752438", "#411d31", "#241527"]),
    "night": (["#172038", "#172038", "#253a5e", "#3c5e8b"], ["#253a5e", "#19332d", "#10141f"]),
}
DITHERS = (Qt.BrushStyle.Dense6Pattern, Qt.BrushStyle.Dense4Pattern, Qt.BrushStyle.Dense2Pattern)


def sky_at(hour: int) -> str:
    if 6 <= hour < 8:
        return "dawn"
    if 8 <= hour < 17:
        return "day"
    return "dusk" if 17 <= hour < 20 else "night"


@dataclass(frozen=True)
class Opening:
    """The glass of one window."""

    left: int
    top: int
    width: int
    height: int

    @property
    def sill(self) -> int:
        return self.top + self.height + 5


@dataclass(frozen=True)
class Light:
    """A lamp that the player put somewhere, in art pixels."""

    x: int
    y: int
    reach: int = 130


SPRIG = (
    ".....#.....", "....###....", "....###....", "##...#...##", "###..#..###", ".###.#.###.",
    "...#.#.#...", "##..###..##", "###..#..###", ".###.#.###.", "...#####...", ".....#.....",
    ".....#.....",
)  # fmt: skip
STAR = ("...#...", "...#...", "..###..", "#######", "..###..", "...#...", "...#...")
DIAMOND = (
    "....#....", "...###...", "..##.##..", ".##...##.", "##..#..##", ".##...##.", "..##.##..",
    "...###...", "....#....",
)  # fmt: skip


class Scene:
    """One light level of a room."""

    def __init__(self, width: int, height: int, floor: int, level: int = 0, curtains: bool = False):
        self.curtained = curtains
        self.width, self.height, self.floor, self.level = width, height, floor, level
        self.image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        self.painter = QPainter(self.image)
        self.rng = random.Random(11)
        self.panes: list[QRect] = []

    def fill(self, x: float, y: float, wide: float, tall: float, ramp: Ramp | str, tone=0) -> None:
        """Paint with a tone of a ramp, or with a plain color that light doesn't change."""
        if not isinstance(ramp, str):
            ramp = ramp[max(0, min(len(ramp) - 1, tone + self.level))]
        area = (round(x), round(y), round(wide), round(tall))
        self.painter.fillRect(*area, palette.color(ramp))

    def disc(self, x: float, y: float, wide: float, tall: float, ramp: Ramp | str, tone=0) -> None:
        for dy in range(-int(tall), int(tall) + 1):
            half = round(wide * math.sqrt(max(0, 1 - (dy / (tall + 0.5)) ** 2)))
            self.fill(round(x) - half, y + dy, 2 * half + 1, 1, ramp, tone)

    # Walls

    def motif(self, shape: tuple[str, ...], top: int, bottom: int, ramp: Ramp, tone: int) -> None:
        """Wallpaper: a small figure in calm, staggered rows."""
        for row, y in enumerate(range(top, bottom - len(shape), 38)):
            for x in range(-26 * (row % 2) + 6, self.width, 52):
                for dy, line in enumerate(shape):
                    for dx, mark in enumerate(line):
                        if mark == "#":
                            self.fill(x + dx, y + dy, 1, 1, ramp, tone)

    def beam(self, y: int, tall: int, ramp: Ramp) -> None:
        """A heavy beam along the ceiling."""
        self.fill(0, y, self.width, tall, ramp, 3)
        self.fill(0, y, self.width, 2, ramp, 4)
        self.fill(0, y + tall - 5, self.width, 5, ramp, 2)
        self.fill(0, y + tall - 1, self.width, 1, ramp, 0)
        self.grain(0, y + 3, self.width, tall - 9, ramp, 2)

    def grain(self, x: int, y: int, wide: int, tall: int, ramp: Ramp, tone: int) -> None:
        """A few long, tapering streaks and now and then a knot."""
        for _ in range(max(1, wide * tall // 1000)):
            long = self.rng.randrange(14, 46)
            if long >= wide or tall < 3:
                continue
            gx, gy = x + self.rng.randrange(wide - long), y + self.rng.randrange(tall)
            self.fill(gx, gy, long, 1, ramp, tone)
            if self.rng.random() < 0.3 and tall > 5 and gy + 2 < y + tall:
                self.fill(gx + long // 3, gy + 1, long // 3, 1, ramp, tone)

    def panels(self, tall: int, ramp: Ramp) -> None:
        """Wooden panelling along the lower wall, with a rail on top and a skirting board."""
        top, bottom = self.floor - tall, self.floor - 17
        self.fill(0, top, self.width, tall, ramp, 3)
        self.fill(0, top - 3, self.width, 7, ramp, 4)
        self.fill(0, top - 3, self.width, 1, ramp, 5)
        self.fill(0, top + 4, self.width, 3, ramp, 1)
        wide = 74
        for x in range(-20, self.width, wide):
            left, high, across, down = x + 9, top + 15, wide - 18, bottom - top - 24
            self.fill(left, high, across, down, ramp, 2)
            self.fill(left, high, across, 2, ramp, 1)
            self.fill(left, high, 2, down, ramp, 1)
            self.fill(left + 2, high + down - 2, across - 2, 2, ramp, 4)
            self.fill(left + across - 1, high + 2, 1, down - 2, ramp, 4)
            self.fill(left + 7, high + 7, across - 14, down - 14, ramp, 3)
            self.fill(left + 7, high + 7, across - 14, 1, ramp, 4)
            self.fill(left + 7, high + down - 8, across - 14, 1, ramp, 1)
            self.grain(left + 9, high + 10, across - 18, down - 20, ramp, 2)
        self.skirting(ramp)

    def skirting(self, ramp: Ramp) -> None:
        y = self.floor - 17
        self.fill(0, y, self.width, 17, ramp, 3)
        self.fill(0, y, self.width, 2, ramp, 5)
        self.fill(0, y + 2, self.width, 1, ramp, 2)
        self.fill(0, y + 14, self.width, 3, ramp, 1)

    def planks(self, ramp: Ramp) -> None:
        """Floorboards. Like everything else they keep their size, near or far."""
        for row, y in enumerate(range(self.floor, self.height, 11)):
            x = -self.rng.randrange(150)
            while x < self.width:
                long = self.rng.randrange(110, 200)
                tone = self.rng.choice((3, 3, 3, 3, 4, 3, 2)) if row else 2
                self.fill(x, y, long, 11, ramp, tone)
                self.fill(x, y + 1, long, 1, ramp, tone + 1)
                self.grain(x + 3, y + 3, long - 6, 6, ramp, tone - 1)
                self.fill(x, y, 1, 11, ramp, 1)
                self.fill(x + 3, y + 5, 1, 1, ramp, 1)
                self.fill(x + long - 3, y + 5, 1, 1, ramp, 1)
                x += long
            self.fill(0, y, self.width, 1, ramp, 1)
        self.fill(0, self.floor, self.width, 3, ramp, 1)

    def bricks(self, top: int, bottom: int, ramp: Ramp) -> None:
        """Groups of bricks with calm, plastered wall between them."""
        for row, y in enumerate(range(top, bottom, 13)):
            for col, x in enumerate(range(-18 * (row % 2) - 6, self.width, 36)):
                near = math.sin(col * 0.55 + row * 0.3) + math.sin(row * 0.42 - col * 0.21 + 1)
                chance = self.rng.random()
                if near + chance < 0.75:
                    continue
                tone = 4 if chance > 0.86 else 2 if chance < 0.16 else 3
                tall = min(11, bottom - y)
                self.fill(x + 1, y + 1, 33, tall, ramp, tone)
                self.fill(x + 2, y + 1, 31, 1, ramp, tone + 1)
                self.fill(x + 1, y + tall, 33, 1, ramp, tone - 1)

    def logs(self, ramp: Ramp) -> None:
        for y in range(self.floor % 30 - 30, self.floor, 30):
            for dy, tall, tone in ((0, 2, 1), (2, 4, 4), (6, 14, 3), (20, 7, 2), (27, 3, 1)):
                self.fill(0, y + dy, self.width, tall, ramp, tone)
            self.fill(0, y + 3, self.width, 1, ramp, 5)
            self.grain(0, y + 7, self.width, 14, ramp, 2)

    # Windows

    def window(self, o: Opening, frame: Ramp, cloth: Ramp | None, bars: int = 2, rows=2) -> None:
        """A deep wooden frame, glazing bars and a wide sill, with curtains."""
        self.fill(o.left - 15, o.top - 15, o.width + 33, o.height + 30, frame, 0)
        self.fill(o.left - 14, o.top - 14, o.width + 28, o.height + 14, frame, 3)
        self.fill(o.left - 14, o.top - 14, o.width + 28, 2, frame, 5)
        self.fill(o.left - 14, o.top - 14, 2, o.height + 14, frame, 4)
        self.fill(o.left - 7, o.top - 7, o.width + 14, o.height + 7, frame, 1)
        self.fill(o.left - 5, o.top - 5, o.width + 10, o.height + 5, frame, 4)
        self.fill(o.left - 1, o.top - 1, o.width + 2, o.height + 1, frame, 1)
        xs = [o.left + o.width * i // bars for i in range(bars + 1)]
        ys = [o.top + o.height * i // rows for i in range(rows + 1)]
        self.fill(o.left, o.top, o.width, o.height, frame, 4)
        for left, right in zip(xs, xs[1:], strict=False):
            for top, bottom in zip(ys, ys[1:], strict=False):
                pane = QRect(left + 3, top + 3, right - left - 6, bottom - top - 6)
                if left == xs[0]:
                    pane.setLeft(left + 1)
                if right == xs[-1]:
                    pane.setRight(right - 2)
                self.fill(pane.x() - 1, pane.y() - 1, pane.width() + 2, pane.height() + 2, frame, 1)
                self.panes.append(pane)
        y = o.sill - 5
        self.fill(o.left - 21, y, o.width + 42, 11, frame, 0)
        self.fill(o.left - 20, y, o.width + 40, 9, frame, 3)
        self.fill(o.left - 20, y, o.width + 40, 3, frame, 5)
        self.fill(o.left - 14, y + 11, o.width + 28, 5, frame, 1)
        if cloth and self.curtained:
            self.curtains(o, frame, cloth)

    def curtains(self, o: Opening, frame: Ramp, cloth: Ramp) -> None:
        rod, bottom = o.top - 27, self.floor - 22
        long, reach = bottom - rod, 52
        self.fill(o.left - reach - 8, rod - 1, o.width + 2 * reach + 16, 6, frame, 0)
        self.fill(o.left - reach - 7, rod, o.width + 2 * reach + 14, 4, frame, 3)
        self.fill(o.left - reach - 7, rod, o.width + 2 * reach + 14, 1, frame, 5)
        for x in (o.left - reach - 10, o.left + o.width + reach + 9):
            self.disc(x, rod + 2, 5, 5, frame, 0)
            self.disc(x, rod + 2, 4, 4, frame, 3)
            self.disc(x - 1, rod, 1, 1, frame, 5)
        for side in (-1, 1):
            outer = o.left - reach if side < 0 else o.left + o.width + reach - 1
            for row in range(long):
                t = row / long
                tied = math.exp(-(((t - 0.6) / (0.24 if t < 0.6 else 0.13)) ** 2))
                wide = round(62 - 38 * tied - 14 * max(0, t - 0.6))
                tones = []
                for k in range(wide):
                    # Five folds that run together at the tie
                    fold = math.sin(k / wide * 5 * math.tau + 0.9 * math.sin(t * 5))
                    shut = 0.45 + 0.5 * tied  # less light gets into tight folds
                    tone = 4 if fold > shut else 2 if fold < 0.55 * tied - 0.5 else 3
                    if k in (0, wide - 1) or row > long - 2 - (fold < 0):
                        tone = 1
                    elif row < 5:
                        tone -= 1
                    tones.append(tone)
                start = 0
                for tone, run in groupby(tones):
                    count = len(list(run))
                    x = outer + start if side < 0 else outer - start - count + 1
                    self.fill(x, rod + 4 + row, count, 1, cloth, tone)
                    start += count
            for k in range(6, 62, 12):
                self.fill(outer - side * k - 1, rod - 2, 3, 8, frame, 4)
            y = rod + 4 + round(long * 0.6)
            for dy, tone in ((-4, 0), (-3, 4), (-2, 4), (-1, 3), (0, 3), (1, 2), (2, 0)):
                x = outer - 2 if side < 0 else outer - 24
                self.fill(x, y + dy, 27, 1, HONEY, tone)


# Outside


def _view(p: Scene, panes: list[QRect], sky: str) -> None:
    """What is outside. Drawn once for the whole wall and only seen through the glass, so
    there is one sun or moon."""
    colors, land = SKIES[sky]
    region = QRegion()
    for pane in panes:
        region += pane
    p.painter.setClipRegion(region)
    top, bottom = region.boundingRect().top(), region.boundingRect().bottom()
    tall = bottom - top
    step = tall * 0.68 / len(colors)
    for i, color in enumerate(colors):
        p.fill(0, top + i * step, p.width, tall, color)
        if i:
            for k, dither in enumerate(DITHERS):
                area = QRect(0, round(top + i * step) - 12 + 4 * k, p.width, 4)
                p.painter.fillRect(area, QBrush(palette.color(color), dither))
    x, y = panes[0].center().x(), top + tall * 0.2
    if sky == "night":
        for _ in range(p.width // 6):
            star = p.rng.randrange(p.width), top + p.rng.randrange(max(1, round(tall * 0.5)))
            p.fill(*star, 1, 1, p.rng.choice(["#e7d5b3", "#819796", "#4f8fba"]))
        p.disc(x, y, 13, 13, "#253a5e")
        p.disc(x, y, 10, 10, "#e7d5b3")
        p.disc(x + 5, y - 2, 9, 9, "#253a5e")
    elif sky != "day":
        low = y + tall * 0.24
        p.disc(x, low, 19, 19, colors[3])
        p.disc(x, low, 14, 14, "#e8c170" if sky == "dusk" else "#ebede9")
    if sky in ("day", "dawn"):
        for k in range(p.width // 120 + 1):
            _cloud(p, k * 120 + p.rng.randrange(40), top + tall * (0.16 + 0.13 * (k * 2 % 3)))
    for i, color in enumerate(land):
        base = top + tall * (0.6 + 0.12 * i)
        a, b = p.rng.uniform(0, 6), p.rng.uniform(0, 6)
        for x in range(p.width):
            wave = math.sin(x / (70 - 14 * i) + a) * 9 + math.sin(x / (27 - 4 * i) + b) * 3
            p.fill(x, base + wave, 1, tall, color)
        if i:
            _trees(p, base + 6, tall * (0.1 + 0.09 * i), color, p.width // (13 + 5 * i))
    p.painter.setClipping(False)


def _cloud(p: Scene, x: float, y: float) -> None:
    puffs = ((-20, 2, 11, 6), (-7, -3, 13, 9), (9, -1, 12, 8), (22, 3, 9, 5))
    for dx, dy, wide, tall in puffs:
        p.disc(x + dx, y + dy + 2, wide + 1, tall, "#a4dddb")
    for dx, dy, wide, tall in puffs:
        p.disc(x + dx - 1, y + dy - 1, wide - 1, tall - 1, "#ebede9")
    p.fill(x - 27, y + 7, 54, 2, "#a4dddb")


def _trees(p: Scene, base: float, tall: float, color: str, count: int) -> None:
    """Firs and round trees, as silhouettes."""
    for _ in range(count):
        x, high = p.rng.randrange(p.width), p.rng.uniform(0.55, 1) * tall
        if p.rng.random() < 0.6:
            for i in range(int(high)):
                half = (i % 7 + i * 0.7) * 0.36
                p.fill(x - half, base - high + i, 2 * half + 1, 1, color)
        else:
            for dx, dy, size in ((0, 0.7, 0.3), (-0.2, 0.5, 0.26), (0.22, 0.48, 0.28)):
                p.disc(x + dx * high, base - dy * high, size * high, size * high, color)
        p.fill(x - 1, base - high * 0.4, 3, high * 0.4 + 12, color)


# Rooms


def openings(name: str, width: int, floor: int) -> list[Opening]:
    """Where a room has windows, so that plants and the cat can use the sills."""
    tall = min(190, round(floor * 0.42))
    sill = floor - min(170, round(floor * 0.42))
    top = sill - 5 - tall
    if name == "greenhouse":
        knee = floor - 92
        return [Opening(0, 0, width, knee - 5)]
    if name in ("morning", "night"):
        return [Opening(round(width * 0.14), top, round(width * 0.36), tall)]
    if name == "brick":
        spots, wide = (0.1, 0.56), 190
    else:
        spots, wide = (0.14, 0.62), 132
    wide = min(wide, round(width * 0.26))
    return [Opening(round(width * x), top, wide, tall) for x in spots]


def _living(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, SAND, 4)
    s.motif(SPRIG, 36, s.floor - 134, SAND, 3)
    s.beam(0, 22, WOOD)
    s.panels(132, WOOD)
    s.planks(HONEY)
    for o in openings("plaster", s.width, s.floor):
        s.window(o, WOOD, WINE)


def _reading(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, SLATE, 5)
    s.motif(DIAMOND, 36, s.floor - 134, SLATE, 4)
    s.beam(0, 22, WOOD)
    s.panels(132, WOOD)
    s.planks(WOOD)
    for o in openings("striped", s.width, s.floor):
        s.window(o, WOOD, CREAM)


def _loft(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, SAND, 5)
    s.bricks(0, s.floor, SAND)
    s.beam(0, 16, IRON)
    s.skirting(WOOD)
    s.planks(WOOD)
    for o in openings("brick", s.width, s.floor):
        s.window(o, IRON, None, bars=4, rows=3)


def _greenhouse(s: Scene) -> None:
    glass = openings("greenhouse", s.width, s.floor)[0]
    s.fill(0, 0, s.width, s.floor, SAND, 5)
    s.bricks(glass.sill, s.floor, SAND)
    s.window(glass, SLATE, None, bars=max(2, s.width // 116), rows=3)
    s.fill(0, s.floor - 5, s.width, 5, WOOD, 1)
    for row, y in enumerate(range(s.floor, s.height, 15)):  # stone slabs
        s.fill(0, y, s.width, 15, SLATE, 2)
        for x in range(-34 * (row % 2), s.width, 68):
            tone = s.rng.choice((4, 4, 5))
            s.fill(x + 1, y + 1, 66, 13, SLATE, tone)
            s.fill(x + 2, y + 1, 64, 1, SLATE, tone + 1)
            s.fill(x + 1, y + 13, 66, 1, SLATE, 3)


def _cabin(s: Scene) -> None:
    s.logs(SAND)
    s.beam(0, 22, WOOD)
    s.planks(HONEY)
    for o in openings("morning", s.width, s.floor):
        s.window(o, HONEY, CREAM, bars=3)


def _den(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, BLUE, 4)
    s.motif(STAR, 36, s.floor - 134, BLUE, 5)
    s.beam(0, 22, WOOD)
    s.panels(132, WOOD)
    s.planks(WOOD)
    for o in openings("night", s.width, s.floor):
        s.window(o, WOOD, HONEY, bars=3)


SCENES: dict[str, tuple[str, Callable[[Scene], None]]] = {
    "plaster": ("Living room", _living),
    "striped": ("Reading room", _reading),
    "brick": ("Brick loft", _loft),
    "greenhouse": ("Greenhouse", _greenhouse),
    "morning": ("Forest cabin", _cabin),
    "night": ("Snug den", _den),
}


def _mask(scene: Scene, ovals: list[tuple], patches: list[QPolygon]) -> QImage:
    """Where a light level shows: ovals (x, y, half width, half height) with edges that fade in
    dithered rings, and sharp patches of sunlight."""
    mask = QImage(scene.width, scene.height, QImage.Format.Format_ARGB32_Premultiplied)
    mask.fill(0)
    painter = QPainter(mask)
    painter.setPen(Qt.PenStyle.NoPen)
    rings = zip((1.12, 1.08, 1.04, 1), (*DITHERS, Qt.BrushStyle.SolidPattern), strict=True)
    for grow, style in rings:
        painter.setBrush(QBrush(Qt.GlobalColor.black, style))
        for x, y, wide, tall in ovals:
            wide, tall = wide * grow, tall * grow
            painter.drawEllipse(QRectF(x - wide, y - tall, 2 * wide, 2 * tall))
    for patch in patches:
        painter.drawPolygon(patch)
    painter.end()
    return mask


def _glow(scene: Scene, lights: tuple[Light, ...]) -> QImage:
    """How strongly lamps light each spot: soft, without an edge, and never at full strength."""
    mask = QImage(scene.width, scene.height, QImage.Format.Format_ARGB32_Premultiplied)
    mask.fill(0)
    painter = QPainter(mask)
    for lamp in lights:
        fade = QRadialGradient(lamp.x, lamp.y, lamp.reach)
        for i in range(11):
            strength = GLOW * (1 - (i / 10) ** 2) ** 2
            fade.setColorAt(i / 10, QColor.fromRgbF(0, 0, 0, strength))
        size = 2 * lamp.reach
        painter.fillRect(QRectF(lamp.x - lamp.reach, lamp.y - lamp.reach, size, size), fade)
    painter.end()
    return mask


def _sunlight(glass: list[Opening], floor: int, height: int) -> list[QPolygon]:
    """The panes, as the sun throws them on the floor."""
    patches = []
    for o in glass:
        count = max(2, o.width // 66)
        for i in range(count):
            left, right = (o.left + o.width * k // count + 24 for k in (i, i + 1))
            deep = min(height, floor + 38)
            lean = deep - floor - 5
            corners = ((left, floor + 5), (right - 5, floor + 5))
            corners += ((right - 5 + lean, deep), (left + lean, deep))
            patches.append(QPolygon([QPoint(x, y) for x, y in corners]))
    return patches


def draw(
    name: str,
    width: int,
    height: int,
    floor: int,
    sky: str = "day",
    lights: tuple[Light, ...] = (),
    curtains: bool = False,
) -> QImage:
    """`floor` is the height, from the top, where the wall meets the floor."""
    below_ceiling = (width / 2, floor, width * 9, floor - 78)
    base = {"dawn": 0, "day": 0, "dusk": -1, "night": -2}[sky]
    # Each step is a light level, and the ovals and patches it reaches
    steps = [(base - 1, [], []), (base, [below_ceiling], [])]
    if sky in ("dawn", "day"):
        steps.append((1, [], _sunlight(openings(name, width, floor), floor, height)))
    result = None
    for level, ovals, patches in steps:
        if result and not ovals and not patches:
            continue
        scene = Scene(width, height, floor, level, curtains)
        SCENES[name][1](scene)
        if result is None:
            result = scene
            continue
        scene.painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        scene.painter.drawImage(0, 0, _mask(scene, ovals, patches))
        scene.painter.end()
        result.painter.drawImage(0, 0, scene.image)
    if lights and sky in ("dusk", "night"):
        lit = Scene(width, height, floor, base + 2, curtains)
        SCENES[name][1](lit)
        lit.painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        lit.painter.drawImage(0, 0, _glow(lit, lights))
        lit.painter.end()
        result.painter.drawImage(0, 0, lit.image)
    _view(result, result.panes, sky)
    result.painter.end()
    return result.image.convertToFormat(QImage.Format.Format_RGB32)


def current_wallpaper() -> str:
    import ctypes

    buffer = ctypes.create_unicode_buffer(520)
    ctypes.windll.user32.SystemParametersInfoW(0x0073, len(buffer), buffer, 0)
    return buffer.value


def set_wallpaper(path: str) -> bool:
    """An empty path shows the plain desktop color."""
    import ctypes

    return bool(ctypes.windll.user32.SystemParametersInfoW(0x0014, 0, path, 0x01 | 0x02))


def is_ours(wallpaper: str, folder: Path) -> bool:
    return bool(wallpaper) and Path(wallpaper).resolve() == (folder / FILE_NAME).resolve()


def floor_line(height: int, covered: int, pixel: int) -> int:
    """Where the wall meets the floor, in art pixels. The taskbar hides `covered` pixels."""
    return round((height - covered) / pixel) - FLOOR


def show(
    name: str, folder: Path, width: int, height: int, pixel: int, covered: int, sky: str,
    lights: tuple[Light, ...] = (),
    curtains: bool = False,
) -> bool:  # fmt: skip
    """Draw a room for a screen of this many real pixels and make it the wallpaper."""
    floor = floor_line(height, covered, pixel)
    small = draw(
        name, math.ceil(width / pixel), math.ceil(height / pixel), floor, sky, lights, curtains
    )
    path = (folder / FILE_NAME).resolve()
    image = small.scaled(small.width() * pixel, small.height() * pixel).copy(0, 0, width, height)
    return image.save(str(path)) and set_wallpaper(str(path))

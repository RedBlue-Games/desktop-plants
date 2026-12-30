"""What is seen through the windows: sky, land and a place that belongs to the room.

Painted from far to near. Things further away are paler and closer to the color of the sky, and
everything near has three tones, lit from the upper left. It is one picture behind the whole
wall, so there is one sun or moon and the land continues from window to window.
"""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QImage, QPainter, QPolygon

from desktop_plants import palette

Tones = tuple[str, str, str]  # shadow, middle, light
SPARSE, HALF, DENSE = (
    Qt.BrushStyle.Dense6Pattern,
    Qt.BrushStyle.Dense4Pattern,
    Qt.BrushStyle.Dense2Pattern,
)


@dataclass(frozen=True)
class Light:
    """The colors of one time of day."""

    sky: tuple[str, ...]  # from top to horizon
    cloud: Tones
    peak: Tones
    snow: Tones
    hill: Tones
    wood: Tones  # a forest in the distance
    tree: Tones  # trees close by
    meadow: Tones
    wall: Tones
    roof: Tones
    slate: Tones
    pane: str
    lit: float  # share of the windows with a lamp on


TIMES = {
    "dawn": Light(
        ("#4f8fba", "#73bed3", "#a4dddb", "#e7d5b3", "#e8c170"),
        ("#d7b594", "#e7d5b3", "#ebede9"), ("#577277", "#819796", "#d7b594"),
        ("#a8b5b2", "#c7cfcc", "#ebede9"), ("#577277", "#819796", "#a8b5b2"),
        ("#394a50", "#577277", "#819796"), ("#19332d", "#25562e", "#468232"),
        ("#25562e", "#468232", "#75a743"), ("#ad7757", "#d7b594", "#e7d5b3"),
        ("#4d2b32", "#884b2b", "#ad7757"), ("#394a50", "#577277", "#819796"), "#394a50", 0.35,
    ),
    "day": Light(
        ("#4f8fba", "#4f8fba", "#73bed3", "#73bed3", "#a4dddb"),
        ("#a4dddb", "#c7cfcc", "#ebede9"), ("#4f8fba", "#819796", "#a8b5b2"),
        ("#a4dddb", "#c7cfcc", "#ebede9"), ("#577277", "#819796", "#a8b5b2"),
        ("#394a50", "#577277", "#819796"), ("#19332d", "#25562e", "#468232"),
        ("#25562e", "#468232", "#75a743"), ("#c09473", "#e7d5b3", "#ebede9"),
        ("#602c2c", "#884b2b", "#ad7757"), ("#394a50", "#577277", "#819796"), "#394a50", 0,
    ),
    "dusk": Light(
        ("#1e1d39", "#402751", "#752438", "#cf573c", "#de9e41"),
        ("#752438", "#a53030", "#da863e"), ("#402751", "#752438", "#a53030"),
        ("#752438", "#cf573c", "#e8c170"), ("#241527", "#402751", "#752438"),
        ("#241527", "#341c27", "#4d2b32"), ("#10141f", "#241527", "#4d2b32"),
        ("#151d28", "#19332d", "#4d2b32"), ("#341c27", "#4d2b32", "#7a4841"),
        ("#241527", "#411d31", "#602c2c"), ("#1e1d39", "#241527", "#402751"), "#241527", 0.6,
    ),
    "night": Light(
        ("#10141f", "#172038", "#172038", "#253a5e", "#3c5e8b"),
        ("#172038", "#253a5e", "#3c5e8b"), ("#172038", "#253a5e", "#3c5e8b"),
        ("#253a5e", "#3c5e8b", "#4f8fba"), ("#172038", "#202e37", "#253a5e"),
        ("#10141f", "#151d28", "#202e37"), ("#090a14", "#10141f", "#19332d"),
        ("#10141f", "#151d28", "#19332d"), ("#151d28", "#202e37", "#394a50"),
        ("#10141f", "#172038", "#253a5e"), ("#10141f", "#172038", "#253a5e"), "#090a14", 0.55,
    ),
}  # fmt: skip


# A veil over the view, so that it stays behind the plants on the sill
HAZE = {
    "dawn": ("#e7d5b3", 0.38),
    "day": ("#c7cfcc", 0.42),
    "dusk": ("#7a4841", 0.45),
    "night": ("#253a5e", 0.3),
}


class Outside:
    def __init__(self, width: int, height: int, sky: str, seed: str):
        self.width, self.height, self.sky = width, height, sky
        self.light = TIMES[sky]
        self.rng = random.Random(seed)
        self.land = random.Random(seed + " land")  # the same at any time of day
        self.glints = random.Random(seed + " glints")
        self.image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        self.painter = QPainter(self.image)
        self.painter.setPen(Qt.PenStyle.NoPen)

    # Marks

    def fill(self, x: float, y: float, wide: float, tall: float, color: str) -> None:
        spot = round(x), round(y), max(1, round(wide)), max(1, round(tall))
        self.painter.fillRect(*spot, palette.color(color))

    def disc(self, x: float, y: float, wide: float, tall: float, color: str, dither=None) -> None:
        paint = QBrush(palette.color(color), dither or Qt.BrushStyle.SolidPattern)
        self.painter.setBrush(paint)
        self.painter.drawEllipse(QRectF(x - wide, y - tall, 2 * wide, 2 * tall))

    def shape(self, color: str, *corners: tuple[float, float]) -> None:
        self.painter.setBrush(palette.color(color))
        points = [QPoint(round(x), round(y)) for x, y in corners]
        self.painter.drawPolygon(QPolygon(points))

    def ridge(self, base: float, *waves: tuple[float, float]) -> Callable[[float], float]:
        """A line of land made of (length, height) waves."""
        starts = [self.rng.uniform(0, math.tau) for _ in waves]

        def line(x: float) -> float:
            sums = (math.sin(x / a + s) * b for (a, b), s in zip(waves, starts, strict=True))
            return base + sum(sums)

        return line

    # Sky

    def paint_sky(self, horizon: float) -> None:
        colors = self.light.sky
        step = horizon / (len(colors) - 0.4)
        for i, color in enumerate(colors):
            self.fill(0, i * step, self.width, self.height, color)
            if i and color != colors[i - 1]:
                for k, dither in enumerate((SPARSE, HALF, DENSE)):
                    band = QRect(0, round(i * step - step * 0.45 + k * step * 0.15), self.width, 99)
                    band.setBottom(round(i * step - step * 0.45 + (k + 1) * step * 0.15))
                    self.painter.fillRect(band, QBrush(palette.color(color), dither))

    def stars(self, horizon: float) -> None:
        for _ in range(self.width * self.height // 1500):
            x, y = self.rng.randrange(self.width), self.rng.random() ** 1.4 * horizon * 0.85
            self.fill(x, y, 1, 1, self.rng.choice(("#a8b5b2", "#4f8fba", "#e7d5b3", "#3c5e8b")))
            if self.rng.random() < 0.07:  # a bright one
                self.fill(x - 1, y, 3, 1, "#e8c170")
                self.fill(x, y - 1, 1, 3, "#e8c170")
                self.fill(x, y, 1, 1, "#ebede9")

    def moon(self, x: float, y: float) -> None:
        for size, color, dither in (
            (40, "#253a5e", SPARSE), (33, "#253a5e", HALF), (26, "#253a5e", DENSE),
            (21, "#3c5e8b", HALF), (16, "#3c5e8b", None),
        ):  # fmt: skip
            self.disc(x, y, size, size, color, dither)
        self.disc(x, y, 12, 12, "#e8c170")
        self.disc(x - 1, y - 1, 11, 11, "#e7d5b3")
        self.disc(x + 5, y - 3, 10.5, 10.5, "#3c5e8b")

    def sun(self, x: float, y: float) -> None:
        warm = "#da863e" if self.sky == "dusk" else "#e8c170"
        for size, dither in ((44, SPARSE), (35, HALF), (27, DENSE)):
            self.disc(x, y, size, size * 0.8, warm, dither)
        self.disc(x, y, 17, 17, "#e8c170" if self.sky == "dusk" else "#e7d5b3")
        self.disc(x, y, 14, 14, "#e7d5b3" if self.sky == "dusk" else "#ebede9")

    def cloud(self, x: float, y: float, size: float) -> None:
        """A heap with a flat base, lit on its upper left."""
        shade, middle, bright = self.light.cloud
        puffs = []
        for i in range(7):
            at = i / 6 * 2 - 1
            tall = (1 - at * at) * 0.62 + 0.2 + self.rng.uniform(-0.1, 0.12)
            puffs.append((x + at * size, y - tall * size * 0.32, tall * size * 0.52))
        clip = QRect(0, 0, self.width, round(y + 2))
        self.painter.save()
        self.painter.setClipRect(clip)
        for px, py, r in puffs:
            self.disc(px, py, r * 1.12, r, shade)
        for px, py, r in puffs:
            self.disc(px - r * 0.12, py - r * 0.16, r * 0.95, r * 0.8, middle)
        for px, py, r in puffs:
            self.disc(px - r * 0.25, py - r * 0.32, r * 0.66, r * 0.52, bright)
        self.painter.restore()
        for _ in range(4):  # wisps under it
            wide = size * self.rng.uniform(0.3, 0.8)
            at = x + self.rng.uniform(-1, 0.6) * size
            self.fill(at, y + 1 + self.rng.randrange(4), wide, 1, shade)

    def streak(self, x: float, y: float, size: float) -> None:
        """A thin, long cloud."""
        shade, middle, _ = self.light.cloud
        for i in range(5):
            wide = size * (1 - abs(i - 2) * 0.28)
            left = x - wide / 2 + self.rng.uniform(-0.12, 0.12) * size
            self.fill(left, y + i, wide, 1, middle if i < 2 else shade)

    # Land

    def mountains(self, base: float, tall: float) -> None:
        """Ragged peaks with a lit and a shaded side, and snow on the highest."""
        dark, middle, bright = self.light.peak
        x, peaks = -40.0, []
        while x < self.width + 60:
            high = tall * self.rng.uniform(0.45, 1)
            peaks.append((x, high))
            x += high * self.rng.uniform(0.7, 1.5)
        for px, high in sorted(peaks, key=lambda peak: peak[1]):
            left = right = split = px
            slopes, lean = [1.0, 1.0], self.rng.uniform(-0.3, 0.5)
            sides = []
            for row in range(round(high) + 14):
                if row % 6 == 0:  # each stretch falls at its own angle
                    slopes = [self.rng.uniform(0.45, 1.9) for _ in range(2)]
                left, right = left - slopes[0], right + slopes[1]
                split += lean + self.rng.uniform(-1, 1)
                split = min(max(split, left + 1), right - 1)
                sides.append((left, split, right))
            for row, (left, split, right) in enumerate(sides):
                y = base - high + row
                self.fill(left, y, split - left, 1, middle)
                self.fill(split, y, right - split, 1, dark)
                cover = high * 0.36 - row
                if high > tall * 0.66:
                    drip = 5 * math.sin(row * 0.9 + px)
                    if cover + drip > 0:
                        self.fill(left, y, split - left, 1, self.light.snow[2])
                    if cover - drip > 0:
                        self.fill(split, y, right - split, 1, self.light.snow[0])
            for _ in range(round(high / 9)):  # ridges run down from the crest
                row = self.rng.randrange(round(high * 0.3), round(high))
                at, y = sides[row][1] - self.rng.uniform(2, 10), base - high + row
                for k in range(self.rng.randrange(5, 14)):
                    self.fill(at - k * 0.7, y + k, 2, 1, bright)
                    self.fill(at - k * 0.7 + 2, y + k, 2, 1, dark)

    def hill(self, line: Callable[[float], float], tones: Tones) -> None:
        for x in range(self.width):
            y = line(x)
            rising = line(x + 4) < line(x - 4)
            self.fill(x, y, 1, self.height, tones[1])
            self.fill(x, y, 1, 2 if rising else 1, tones[2 if rising else 1])

    def tufts(self, line: Callable[[float], float], deep: float, tones: Tones) -> None:
        """Grass and furrows, thinner toward the back."""
        for _ in range(round(self.width * deep / 26)):
            x, t = self.rng.randrange(self.width), self.rng.random()
            y = line(x) + 3 + t * deep
            self.fill(x, y, 2 + 5 * t, 1, tones[0 if self.rng.random() < 0.6 else 2])

    def crown(self, x: float, y: float, size: float, tones: Tones) -> None:
        """A round tree top: clumps of leaves, light on the upper left."""
        self.disc(x, y, size, size * 0.86, tones[0])
        for _ in range(max(3, round(size * 0.9))):
            turn, far = self.rng.uniform(0, math.tau), self.rng.uniform(0, 0.7)
            px, py = x + math.cos(turn) * far * size, y + math.sin(turn) * far * size * 0.8
            r = size * self.rng.uniform(0.2, 0.34)
            self.disc(px, py, r, r * 0.8, tones[1])
            if px + py * 1.3 < x + y * 1.3:
                self.disc(px - r * 0.3, py - r * 0.35, r * 0.55, r * 0.4, tones[2])

    def forest(self, line: Callable[[float], float], size: float, rows: int, tones: Tones) -> None:
        for row in range(rows):
            x = -size
            while x < self.width + size:
                r = size * self.rng.uniform(0.7, 1.15)
                y = line(x) + row * size * 0.75
                if self.rng.random() < 0.35:
                    self.fir(x, y + size * 0.6, r * 2.6, tones)
                else:
                    self.crown(x, y - r * 0.3, r, tones)
                x += size * self.rng.uniform(0.8, 1.3)

    def fir(self, x: float, base: float, tall: float, tones: Tones) -> None:
        """Layers of drooping branches."""
        self.fill(x - tall * 0.03, base - tall * 0.14, tall * 0.06 + 1, tall * 0.14 + 1, tones[0])
        layers = max(3, round(tall / 7))
        for i in range(layers):
            top = base - tall + tall * 0.9 * i / layers
            deep = tall * 1.35 / layers
            half = tall * 0.24 * (i + 1.4) / layers
            for row in range(round(deep)):
                wide = half * (row + 1) / deep
                self.fill(x - wide, top + row, 2 * wide + 1, 1, tones[1])
                self.fill(x, top + row, wide + 1, 1, tones[0])
            self.fill(x - half, top + deep - 1, half * 0.7, 1, tones[2])

    # Buildings

    def window(self, x: float, y: float, wide: int, tall: int) -> None:
        glow = self.rng.random() < self.light.lit
        self.fill(x, y, wide, tall, "#e8c170" if glow else self.light.pane)
        if glow:
            self.fill(x, y + tall // 2 + 1, wide, tall // 2, "#de9e41")
        if wide > 3:
            self.fill(x + wide // 2, y, 1, tall, self.light.wall[0])

    def smoke(self, x: float, y: float) -> None:
        for i in range(5):
            r = 1.4 + i * 0.8
            drift = x + 3 * math.sin(i * 1.1) + i * 1.5
            self.disc(drift, y - i * 5, r, r * 0.8, self.light.cloud[1], HALF if i > 2 else None)

    def house(self, x: float, base: float, wide: int, tall: int, tones: Tones) -> None:
        """Seen from the long side, with the end wall in shadow."""
        wall, end = self.light.wall, round(wide * 0.3)
        top, high = base - tall, round(tall * 0.85)
        self.fill(x, top, wide, tall + 6, wall[1])
        self.fill(x, top, wide, 2, wall[0])  # under the eaves
        self.fill(x + wide, top, end, tall + 6, wall[0])
        middle = x + wide + end / 2
        self.shape(wall[0], (x + wide, top), (middle, top - high), (x + wide + end, top))
        self.fill(x + wide * 0.22, top - high - 3, 4, high, tones[0])  # chimney
        self.fill(x + wide * 0.22, top - high - 3, 2, high, tones[1])
        for row in range(high + 1):  # rows of tiles
            slant = (high - row) * (end / 2 / high)
            y = top - high + row
            tone = tones[2] if row == 0 else tones[0] if row % 4 == 3 else tones[1]
            self.fill(x - 2 + slant, y, wide + 2, 1, tone)
            if row % 4 != 3 and row:
                for k in range(3):
                    at = x + slant + (k * 11 + row // 4 * 5) % wide
                    self.fill(at, y, 1, 1, tones[0 if k else 2])
            self.fill(x + wide + slant, y, 1, 1, tones[0])
            self.fill(x + wide + end - slant, y, 2, 1, tones[0])
        size = max(3, tall // 4)
        for k in range(max(2, wide // 13)):
            self.window(x + 4 + k * 12, top + tall * 0.3, size + 1, size + 1)
        if self.rng.random() < 0.6:
            self.smoke(x + wide * 0.22 + 2, top - high - 7)

    def church(self, x: float, base: float, tall: int) -> None:
        wall, roof = self.light.wall, self.light.slate
        self.house(x + 12, base, 26, round(tall * 0.34), self.light.roof)
        self.fill(x, base - tall * 0.6, 13, tall * 0.6 + 6, wall[1])
        self.fill(x + 9, base - tall * 0.6, 4, tall * 0.6 + 6, wall[0])
        for row in range(round(tall * 0.42)):
            half = 8 * row / (tall * 0.42)
            self.fill(x + 6.5 - half, base - tall + row, 2 * half + 1, 1, roof[1])
            self.fill(x + 7, base - tall + row, half + 1, 1, roof[0])
        self.fill(x + 6, base - tall - 5, 1, 6, roof[0])
        self.fill(x + 5, base - tall - 4, 3, 1, roof[0])
        self.window(x + 4, base - tall * 0.5, 3, 5)

    def block(self, x: float, base: float, wide: int, tall: int) -> None:
        """A town house with a flat roof and rows of windows."""
        tones = self.rng.choice((self.light.wall, self.light.roof, self.light.slate))
        top = base - tall
        self.fill(x, top, wide, self.height, tones[1])
        self.fill(x + wide - 5, top, 5, self.height, tones[0])
        self.fill(x, top, 1, self.height, tones[2])
        self.fill(x - 2, top - 3, wide + 4, 4, tones[0])
        self.fill(x - 2, top - 3, wide + 4, 1, tones[2])
        for y in range(round(top) + 8, self.height, 15):
            for at in range(6, wide - 9, 11):
                self.window(x + at, y, 5, 8)
                self.fill(x + at - 1, y + 8, 7, 1, tones[2])
        extra = self.rng.random()
        if extra < 0.3:  # a water tank
            self.fill(x + 8, top - 10, 1, 8, self.light.slate[0])
            self.fill(x + 20, top - 10, 1, 8, self.light.slate[0])
            self.fill(x + 6, top - 24, 17, 14, self.light.roof[1])
            self.fill(x + 17, top - 24, 6, 14, self.light.roof[0])
            self.shape(
                self.light.roof[0], (x + 4, top - 24), (x + 14, top - 31), (x + 25, top - 24)
            )
        elif extra < 0.65:
            self.fill(x + wide * 0.6, top - 12, 7, 10, tones[0])
            self.fill(x + wide * 0.6 - 1, top - 13, 9, 2, tones[1])
            self.smoke(x + wide * 0.6 + 3, top - 17)
        else:
            self.fill(x + wide * 0.4, top - 18, 1, 16, self.light.slate[0])
            self.fill(x + wide * 0.4 - 4, top - 16, 9, 1, self.light.slate[0])
            self.fill(x + wide * 0.4 - 3, top - 12, 7, 1, self.light.slate[0])

    def fence(self, y: float) -> None:
        wall = self.light.wall
        self.fill(0, y + 4, self.width, 2, wall[1])
        self.fill(0, y + 11, self.width, 2, wall[0])
        for x in range(2, self.width, 9):
            self.fill(x, y, 4, 40, wall[1])
            self.fill(x + 3, y, 1, 40, wall[0])
            self.fill(x + 1, y - 1, 2, 1, wall[2])

    def branch(self, x: float, y: float, way: int) -> None:
        """Leaves that hang into the view from a tree beside the window."""
        tones = self.light.tree
        for i in range(46):
            self.fill(x + way * i, y + i * 0.22 + 2 * math.sin(i / 7), 1, 2, self.light.roof[0])
        for i in range(120):
            far = self.rng.random()
            px = x + way * far * 58 + self.rng.gauss(0, 4)
            py = y + far * 12 + self.rng.gauss(4, 6 * (1 - far * 0.5))
            tone = tones[min(2, i // 45)]
            self.fill(px, py, 4, 2, tone)
            self.fill(px + 1, py + (2 if i % 2 else -1), 2, 1, tone)


# Places


def _backdrop(o: Outside, horizon: float, spots: list[float]) -> None:
    o.paint_sky(horizon)
    first = spots[0]
    if o.sky == "night":
        o.stars(horizon)
        o.moon(first, horizon * 0.3)
    elif o.sky != "day":
        o.sun(first, horizon * 0.72)
    for i in range(o.width // 150 + 1):
        x = i * 150 + o.rng.randrange(70)
        o.streak(x + 60, horizon * o.rng.uniform(0.5, 0.75), o.rng.uniform(50, 100))
        size = o.rng.uniform(22, 44)
        y = horizon * o.rng.uniform(0.28, 0.62)
        if o.sky == "day" or abs(x - first) > size + 34:  # the sun and moon stay clear
            o.cloud(x, y, size)
    o.rng = o.land


def _village(o: Outside, spots: list[float]) -> None:
    tall = o.height
    horizon = tall * 0.66
    _backdrop(o, horizon, spots)
    o.mountains(horizon + 6, tall * 0.26)
    far = o.ridge(horizon, (60, 5), (23, 2))
    o.hill(far, o.light.hill)
    o.forest(far, 5, 2, o.light.wood)
    green = o.ridge(horizon + tall * 0.09, (80, 5), (31, 2))
    o.hill(green, o.light.meadow)
    o.tufts(green, tall * 0.12, o.light.meadow)
    for i, x in enumerate(spots):
        base = green(x) + tall * 0.07
        o.crown(x - 52, base - 9, 11, o.light.tree)
        if i % 2:
            o.church(x - 34, base, round(tall * 0.32))
            o.house(x + 24, base + 8, 26, 15, o.light.roof)
        else:
            o.house(x - 40, base, 30, 17, o.light.roof)
            o.fir(x + 6, base + 5, 34, o.light.tree)
            o.house(x + 16, base + 8, 34, 19, o.light.slate)
        o.crown(x + 62, base - 4, 13, o.light.tree)
    near = o.ridge(tall * 0.93, (40, 3), (17, 2))
    o.forest(near, 9, 3, o.light.tree)


def _wild(o: Outside, spots: list[float]) -> None:
    """A lake between forest and mountains."""
    tall = o.height
    horizon = tall * 0.6
    _backdrop(o, horizon, spots)
    o.mountains(horizon + 4, tall * 0.4)
    shore = o.ridge(horizon, (70, 3), (29, 2))
    o.hill(shore, o.light.wood)
    o.forest(shore, 6, 2, o.light.wood)
    water, colors = horizon + 13, o.light.sky
    o.fill(0, water, o.width, tall, colors[2])
    o.fill(0, water, o.width, 3, o.light.wood[0])
    for _ in range(o.width):  # ripples: the sky, and dark ones under the far shore
        t = o.rng.random()
        color = o.light.wood[1] if t < 0.3 else o.rng.choice((colors[1], colors[4], colors[3]))
        wide = 4 + 12 * t
        o.fill(o.rng.randrange(-9, o.width), water + 2 + t * tall * 0.24, wide, 1, color)
    if o.sky != "day":  # the moon or sun on the water
        glow = "#e8c170" if o.sky != "dawn" else "#ebede9"
        for i in range(12):
            wide = o.glints.uniform(3, 8) + i * 0.6
            o.fill(spots[0] - wide / 2 + o.glints.uniform(-3, 3), water + 3 + i * 3, wide, 1, glow)
    near = o.ridge(tall * 0.88, (50, 5), (21, 3))
    o.hill(near, o.light.meadow)
    o.tufts(near, tall * 0.12, o.light.meadow)
    x = -10.0
    while x < o.width + 20:
        high = tall * o.rng.uniform(0.3, 0.62)
        o.fir(x, near(x) + 8, high, o.light.tree)
        x += high * o.rng.uniform(0.35, 1.1)
    o.forest(o.ridge(tall * 0.98, (30, 2)), 7, 2, o.light.tree)


def _town(o: Outside, spots: list[float]) -> None:
    tall = o.height
    horizon = tall * 0.7
    _backdrop(o, horizon, spots)
    for color, share, low in ((o.light.hill[1], 0.42, 14), (o.light.hill[0], 0.32, 18)):
        x = -5
        while x < o.width:  # towers in the haze
            wide, high = o.rng.randrange(low, 34), tall * share * o.rng.uniform(0.4, 1)
            o.fill(x, horizon - high * 0.8, wide, tall, color)
            for _ in range(round(high * wide / 90)):
                if o.glints.random() < 0.3 + o.light.lit:
                    up = o.glints.random() * high * 0.7
                    spot = x + 2 + o.glints.randrange(wide - 4), horizon - up
                    o.fill(*spot, 1, 2, "#e8c170" if o.light.lit else o.light.hill[2])
            x += wide + o.rng.randrange(-3, 5)
    x = -12
    while x < o.width:
        wide = o.rng.choice((39, 50, 61))
        o.block(x, tall, wide, round(tall * o.rng.uniform(0.2, 0.46)))
        x += wide + o.rng.choice((-2, 1, 1))
    o.forest(o.ridge(tall * 0.97, (30, 2)), 8, 2, o.light.tree)


def _garden(o: Outside, spots: list[float]) -> None:
    tall = o.height
    horizon = tall * 0.6
    _backdrop(o, horizon, spots)
    o.mountains(horizon + 6, tall * 0.2)
    far = o.ridge(horizon, (90, 9), (37, 4))
    o.hill(far, o.light.hill)
    o.forest(far, 8, 2, o.light.wood)
    green = o.ridge(horizon + tall * 0.1, (110, 8), (41, 3))
    o.hill(green, o.light.meadow)
    o.tufts(green, tall * 0.3, o.light.meadow)
    for i, spot in enumerate(spots):
        x = spot - 24
        base = green(x) + tall * 0.05
        if i == 1:
            o.church(x, base, round(tall * 0.2))
        else:
            o.house(x, base, 38, 21, (o.light.roof, o.light.slate)[i // 2])
        o.crown(x - 16, base - 10, 15, o.light.tree)
        o.fir(x + 62, base + 4, 48, o.light.tree)
    hedge = o.ridge(tall * 0.88, (60, 4), (23, 3))
    o.forest(hedge, 13, 2, o.light.tree)
    o.fence(tall * 0.92)
    o.forest(o.ridge(tall * 1.0, (30, 2)), 9, 1, o.light.tree)


PLACES = {
    "plaster": _village,
    "striped": _village,
    "brick": _town,
    "greenhouse": _garden,
    "morning": _wild,
    "night": _wild,
}


@lru_cache(maxsize=2)
def view(room: str, width: int, top: int, bottom: int, sky: str, spots: tuple[int, ...]) -> QImage:
    """The picture behind the wall from `top` to `bottom`. `spots` are the window centers."""
    o = Outside(width, bottom - top, sky, room)
    PLACES[room](o, list(spots))
    if room in ("plaster", "striped"):
        for i, x in enumerate(spots):
            way = 1 if i % 2 == 0 else -1
            o.branch(x - way * 70, 6, way)
    o.painter.end()
    return o.image

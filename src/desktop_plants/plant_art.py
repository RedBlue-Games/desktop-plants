"""Draws plants leaf by leaf, following how each species really grows (docs/botany.md).

Everything is derived from the plant's id and growth, so a leaf keeps its look forever.
"""

import math
import random
from dataclasses import dataclass

from PySide6.QtGui import QColor, QImage

from desktop_plants.garden import Plant

INK = "#17301f"
GREENS = ["#1f4a2c", "#2f6b35", "#469040", "#6cb24a", "#a5cf5c"]
TIRED = ["#4a4a26", "#6f6f30", "#94913d", "#b5ab50", "#cfc673"]
CREAM = "#e6dc82"
STEM = ["#3c6b30", "#7fa548"]
POT = ["#5e2a26", "#8f4030", "#b9573c", "#d97a50", "#f0a06e"]
DRY_SOIL, WET_SOIL = ["#46302a", "#7a5a49"], ["#241613", "#3a2520"]

WIDTH, HEIGHT = 112, 120
CENTER, SOIL_Y = 56, 62
FOOT = (CENTER, SOIL_Y + 27)  # where the pot stands, in art pixels

# Epipremnum aureum
VINES = 3  # nurseries root several cuttings per pot
DAYS_PER_LEAF = 3.0  # per vine, in growth days
EXPANSION_DAYS = 5.0  # from furled to full size
MAX_NODES = 11


@dataclass(frozen=True)
class Look:
    """The visible state. The plant is only redrawn when this changes."""

    plant_id: str
    growth: float
    wilt: int  # 0 fresh .. 3 badly wilted
    wet: bool


def look(plant: Plant) -> Look:
    wilt = min(3, int((1 - plant.health) / 0.2 + 1e-6))
    return Look(plant.id, round(plant.growth_days, 1), wilt, plant.moisture > 0.45)


def pothos_leaf_ages(plant_id: str, growth: float) -> list[list[float]]:
    """Age in growth days of every leaf, per vine. Each node carries exactly one leaf."""
    vines = []
    for vine in range(VINES):
        first = 6 + DAYS_PER_LEAF * vine / VINES  # a cutting starts with one grown leaf
        rate = random.Random(f"{plant_id}/{vine}").uniform(0.9, 1.1)
        ages = [growth + first]
        ages += [(growth + first - 6) * rate - DAYS_PER_LEAF * k for k in range(MAX_NODES - 1)]
        vines.append([age for age in ages if age > 0])
    return vines


def draw_pothos(state: Look) -> QImage:
    canvas: dict[tuple[int, int], str] = {}
    _pot(canvas, state.wet)
    leaves = []
    outward = 1 if random.Random(state.plant_id).random() < 0.5 else -1
    # base offset, side, starting angle above horizontal, bend per node
    habits = [(-7, -1, 66, 27), (7, 1, 66, 27), (0, outward, 84, 19)]
    for vine, ages in enumerate(pothos_leaf_ages(state.plant_id, state.growth)):
        base, side, angle, bend = habits[vine]
        x, y = CENTER + base, SOIL_Y + 1
        for node, age in enumerate(ages):
            rng = random.Random(f"{state.plant_id}/{vine}/{node}")
            size = min(1.0, 0.25 + 0.75 * age / EXPANSION_DAYS)
            # Unsupported vines arch over and then hang
            heading = math.radians(max(-88, angle - bend * node + rng.uniform(-7, 7)))
            length = (5 + rng.random() * 2) * min(1.0, 0.4 + size)
            nx, ny = x + side * math.cos(heading) * length, y - math.sin(heading) * length
            _line(canvas, (x, y), (nx, ny), thick=True)
            x, y = nx, ny
            # Alternate leaves: petiole shorter than the blade, blade tip drooping
            turn = 1 if (node + vine) % 2 else -1
            hanging = heading < -0.6
            blade = (12.5 if hanging else 15.5) * size * rng.uniform(0.92, 1.08)
            lift = 12 if hanging else 58 - 4 * node
            lift = math.radians(lift + rng.uniform(-10, 10) - 28 * state.wilt)
            px = x + turn * math.cos(lift) * blade * 0.62
            py = y - math.sin(lift) * blade * 0.62
            droop = (62 if hanging else 34) + rng.uniform(-14, 14) + 16 * state.wilt
            droop = min(droop, 88)
            leaves.append(((x, y), (px, py), turn, droop, blade, size, rng))
    for start, end, *_ in leaves:
        _line(canvas, start, end)
    for _, (px, py), turn, droop, blade, size, rng in leaves:
        _heart_leaf(canvas, round(px), round(py), turn, droop, blade, size, state.wilt, rng)

    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0)
    for (x, y), color in canvas.items():
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            image.setPixelColor(x, y, QColor(color))
    return image


def _heart_leaf(canvas, x, y, turn, droop, blade, size, wilt, rng) -> None:
    """Cordate base, entire margin, pointed tip. New leaves are furled and paler."""
    angle = math.radians(droop)
    along = (turn * math.cos(angle), math.sin(angle))
    half = blade * 0.44 * (0.35 + 0.65 * size) * (1 - 0.13 * wilt)
    palette = TIRED if wilt >= 2 and rng.random() < 0.3 * wilt - 0.2 else GREENS
    phase, marbled = rng.uniform(0, 9), rng.random() < 0.7
    reach, body = int(blade) + 4, {}
    for py in range(-reach, reach + 1):
        for px in range(-reach, reach + 1):
            u = px * along[0] + py * along[1]
            v = (-px * along[1] + py * along[0]) * turn  # negative = upper half
            t = (u + blade * 0.14) / (blade * 1.14)
            notch = t < 0.14 and abs(v) < half * 0.22
            if 0 <= t <= 1 and not notch and abs(v) <= half * _heart(t):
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


def _heart(t: float) -> float:
    """Half-width along the leaf: widest a third of the way, tapering to a point."""
    if t < 0.3:
        return math.sqrt(max(0.0, 1 - ((0.3 - t) / 0.34) ** 2))
    s = (t - 0.3) / 0.7
    return (1 - s**1.7) * (1 - 0.15 * s)


def _line(canvas, start, end, thick=False) -> None:
    steps = int(max(abs(end[0] - start[0]), abs(end[1] - start[1]))) + 1
    for i in range(steps + 1):
        x = round(start[0] + (end[0] - start[0]) * i / steps)
        y = round(start[1] + (end[1] - start[1]) * i / steps)
        if thick:
            canvas[x + 1, y] = STEM[0]
            canvas[x, y + 1] = STEM[0]
        canvas[x, y] = STEM[1]


def _pot(canvas, wet: bool) -> None:
    def shade(f: float) -> int:
        return 4 if 0.13 < f < 0.24 else 3 if f < 0.52 else 2 if f < 0.81 else 1

    for y in range(6):
        for x in range(-17, 18):
            edge = abs(x) == 17 or y in (0, 5)
            if abs(x) == 17 and y in (0, 5):
                continue
            canvas[CENTER + x, SOIL_Y + y] = POT[0 if edge else shade((x + 17) / 34)]
    soil = WET_SOIL if wet else DRY_SOIL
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
            canvas[CENTER + x, SOIL_Y + y] = POT[0 if edge else tone]


DRAWERS = {"pothos": draw_pothos}

"""Things to put plants on. Each kind has a drawing and the surfaces pots can stand on.

Sizes are real: 2 art pixels are 1 cm.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtGui import QImage

from desktop_plants import palette

WOODS = {  # outline, dark, middle, light, highlight
    "oak": ["#4d2b32", "#ad7757", "#c09473", "#d7b594", "#e7d5b3"],
    "walnut": ["#2f1d15", "#54352a", "#70493a", "#8c6049", "#ab7f63"],
    "white": ["#6d6a66", "#b5b1aa", "#d8d4cb", "#ece9e1", "#fbfaf5"],
    "sage": ["#2f4a40", "#53776a", "#74998a", "#98b9a9", "#c0d8ca"],
}
ROPE = ["#8a744f", "#d9c79c"]
SKIES = {  # top to bottom
    "dawn": ["#8fa6cf", "#c3b3cf", "#f0c3b0", "#f9dcae"],
    "day": ["#7db7e0", "#96c7e8", "#b2d7ee", "#cfe7f3"],
    "dusk": ["#5a5b92", "#96689a", "#d98080", "#f3b178"],
    "night": ["#141b38", "#1b2547", "#243157", "#2f3d66"],
}


@dataclass
class Furniture:
    kind: str
    wood: str = "oak"
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


@dataclass(frozen=True)
class Surface:
    left: int
    right: int
    y: int


@dataclass(frozen=True)
class Kind:
    name: str
    width: int
    height: int
    surfaces: tuple[Surface, ...]
    draw: Callable[["Painter"], None]
    on_wall: bool = False


class Painter:
    def __init__(self, width: int, height: int, wood: str, sky: str):
        self.width, self.height = width, height
        self.wood, self.sky = WOODS[wood], sky
        self.image = QImage(width, height, QImage.Format.Format_ARGB32)
        self.image.fill(0)

    def dot(self, x: float, y: float, color: str) -> None:
        x, y = round(x), round(y)
        if 0 <= x < self.width and 0 <= y < self.height:
            self.image.setPixel(x, y, palette.argb(color))

    def plank(self, x: int, y: int, width: int, height: int) -> None:
        """A horizontal board: lit from above, with a little grain."""
        for dy in range(height):
            for dx in range(width):
                edge = dy == height - 1 or dx in (0, width - 1)
                tone = 4 if dy == 0 else 3 if dy == 1 else 2
                if tone == 2 and (dx // 5 * 7 + dy * 11) % 9 < 3:
                    tone = 1
                self.dot(x + dx, y + dy, self.wood[0 if edge else tone])

    def leg(self, top: tuple[float, float], foot: tuple[float, float], thick: int = 3) -> None:
        steps = round(foot[1] - top[1])
        for i in range(steps + 1):
            x = round(top[0] + (foot[0] - top[0]) * i / steps)
            for dx in range(thick + 2):
                edge = dx in (0, thick + 1) or i == steps
                self.dot(x + dx, top[1] + i, self.wood[0 if edge else 3 if dx == 1 else 2])

    def rope(self, start: tuple[float, float], end: tuple[float, float]) -> None:
        steps = round(max(abs(end[0] - start[0]), abs(end[1] - start[1])))
        for i in range(steps + 1):
            x = start[0] + (end[0] - start[0]) * i / steps
            y = start[1] + (end[1] - start[1]) * i / steps
            self.dot(x + 1, y, ROPE[0])
            self.dot(x, y, ROPE[i % 4 > 0])


def _wall_shelf(p: Painter) -> None:
    for x in (10, p.width - 15):
        for i in range(8):
            for dx in range(i, 5):
                p.dot(x + (dx if x < p.width / 2 else 4 - dx), 5 + i, p.wood[0])
    p.plank(0, 0, p.width, 6)


def _stand(p: Painter) -> None:
    p.leg((20, 5), (20, p.height - 7))
    p.leg((8, 5), (2, p.height - 1))
    p.leg((p.width - 13, 5), (p.width - 7, p.height - 1))
    p.plank(7, p.height // 2, p.width - 14, 4)
    p.plank(0, 0, p.width, 6)


def _table(p: Painter) -> None:
    p.leg((14, 10), (12, p.height - 4))
    p.leg((p.width - 19, 10), (p.width - 17, p.height - 4))
    p.leg((5, 10), (3, p.height - 1))
    p.leg((p.width - 10, 10), (p.width - 8, p.height - 1))
    p.plank(6, 6, p.width - 12, 9)
    for x in (p.width // 2 - 2, p.width // 2 - 1, p.width // 2, p.width // 2 + 1):
        p.dot(x, 10, p.wood[0])
        p.dot(x, 9, p.wood[4])
    p.plank(0, 0, p.width, 6)


def _ladder(p: Painter) -> None:
    for x in (3, p.width - 8):
        p.leg((x, 0), (x, p.height - 1))
    for surface in LADDER_SURFACES:
        p.plank(0, surface.y, p.width, 6)


def _stool(p: Painter) -> None:
    p.leg((7, 5), (4, p.height - 1))
    p.leg((p.width - 12, 5), (p.width - 9, p.height - 1))
    p.plank(9, p.height - 16, p.width - 18, 4)
    p.plank(0, 0, p.width, 6)


def _hanger(p: Painter) -> None:
    middle = p.width // 2
    for x, y in ((0, 0), (1, 0), (-1, 1), (2, 1), (-1, 2), (2, 2), (0, 3), (1, 3)):
        p.dot(middle + x, y, p.wood[0])
    y = p.height - 10
    p.rope((middle, 4), (middle, 12))
    p.rope((middle, 12), (2, y))
    p.rope((middle, 12), (p.width - 4, y))
    p.plank(0, y, p.width, 5)
    for x in (middle - 2, middle, middle + 2):
        for i in range(5):
            p.dot(x, y + 5 + i, ROPE[i % 2])


def _window(p: Painter) -> None:
    left, right, sill = 6, p.width - 7, p.height - 8
    colors = SKIES[p.sky]
    for y in range(sill):
        for x in range(left, right + 1):
            band = y * len(colors) / sill
            index = int(band)
            # A dithered step between bands of sky
            if band - index > 0.75 and (x + y) % 2 and index + 1 < len(colors):
                index += 1
            p.dot(x, y, colors[index])
    if p.sky == "night":
        for i in range(14):
            p.dot(left + 8 + i * 37 % (right - left - 14), 7 + i * 23 % (sill - 30), "#f4efc8")
        for x in range(-5, 6):
            for y in range(-5, 6):
                if x * x + y * y < 27 and (x + 3) ** 2 + (y + 1) ** 2 > 20:
                    p.dot(right - 18 + x, 18 + y, "#f4efc8")
    else:
        for x, y, size in ((24, 22, 9), (32, 19, 7), (78, 38, 8), (87, 36, 6)):
            for dx in range(-size, size + 1):
                for dy in range(-size // 2, 1):
                    if (dx / size) ** 2 + (dy / (size / 2)) ** 2 <= 1:
                        p.dot(x + dx, y + dy, "#fdf8f0")
    frame = [(left, 0, 4, sill), (right - 3, 0, 4, sill), (left, 0, right - left + 1, 4)]
    frame += [(p.width // 2 - 1, 0, 3, sill), (left, sill // 2 - 6, right - left + 1, 3)]
    for x, y, width, height in frame:
        for dx in range(width):
            for dy in range(height):
                lit = dx == 0 or dy == 0
                dark = dx == width - 1 or dy == height - 1
                p.dot(x + dx, y + dy, p.wood[4 if lit else 1 if dark else 3])
    p.plank(0, sill, p.width, 8)


LADDER_SURFACES = (Surface(8, 92, 8), Surface(8, 92, 84), Surface(8, 92, 160))
KINDS = {
    "shelf": Kind("Wall shelf", 96, 13, (Surface(0, 96, 0),), _wall_shelf, True),
    "long_shelf": Kind("Long wall shelf", 160, 13, (Surface(0, 160, 0),), _wall_shelf, True),
    "hanger": Kind("Hanging planter", 44, 104, (Surface(0, 44, 94),), _hanger, True),
    "window": Kind("Window", 140, 150, (Surface(0, 140, 142),), _window, True),
    "stand": Kind("Plant stand", 44, 84, (Surface(0, 44, 0),), _stand),
    "stool": Kind("Low stool", 52, 48, (Surface(0, 52, 0),), _stool),
    "table": Kind("Side table", 104, 92, (Surface(0, 104, 0),), _table),
    "ladder": Kind("Ladder shelf", 100, 186, LADDER_SURFACES, _ladder),
}


def sky_at(hour: int) -> str:
    if 6 <= hour < 8:
        return "dawn"
    if 8 <= hour < 17:
        return "day"
    return "dusk" if 17 <= hour < 20 else "night"


def draw(kind: str, wood: str, sky: str = "day") -> QImage:
    shape = KINDS[kind]
    painter = Painter(shape.width, shape.height, wood, sky)
    shape.draw(painter)
    if shape.on_wall:
        return painter.image
    image = painter.image.copy(0, 0, shape.width, shape.height + 2)
    palette.cast_shadow(image, shape.height, 0, shape.width - 1)
    return image

"""Things to put plants on. Each kind has a drawing and the surfaces pots can stand on.

Sizes are real: 2 art pixels are 1 cm.
"""

import math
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
PLUSH = ["#7a4841", "#c09473", "#d7b594", "#e7d5b3", "#ebede9"]
CARD = ["#4d2b32", "#884b2b", "#ad7757", "#c09473", "#d7b594"]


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
class Perch:
    """A place for the cat."""

    x: int
    y: int
    sink: int = 0  # how much of it the front edge hides


@dataclass(frozen=True)
class Kind:
    name: str
    width: int
    height: int
    surfaces: tuple[Surface, ...]
    draw: Callable[["Painter"], None]
    on_wall: bool = False
    perches: tuple[Perch, ...] = ()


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


def _bookcase(p: Painter) -> None:
    for x in (0, p.width - 6):
        for y in range(p.height):
            for dx in range(6):
                p.dot(x + dx, y, p.wood[0 if dx in (0, 5) or y == p.height - 1 else 3 - (dx > 2)])
    for y in range(6, p.height - 6):
        for x in range(6, p.width - 6):
            p.dot(x, y, p.wood[0])
    covers = ["#a53030", "#468232", "#3c5e8b", "#de9e41", "#e7d5b3", "#577277", "#752438"]
    for row, shelf in enumerate((50, 96, p.height - 8)):
        x, i = 9, row * 5
        while x < p.width - 16:
            wide, tall = 4 + i * 7 % 4, 26 + i * 11 % 9
            if i % 6 == 4:  # a gap, so that it looks used
                x, i = x + 9, i + 1
                continue
            for dx in range(wide):
                for dy in range(tall):
                    color = covers[i * 3 % 7]
                    if dx == wide - 1:
                        color = "#241527"
                    elif dy in (4, 5, tall - 5):
                        color = "#e8c170" if color != "#e7d5b3" else "#ad7757"
                    p.dot(x + dx, shelf - tall + dy, color)
            x, i = x + wide, i + 1
        p.plank(5, shelf, p.width - 10, 5)
    p.plank(0, 0, p.width, 6)


def _lamp(p: Painter) -> None:
    middle, lit = p.width // 2, p.sky in ("dusk", "night")
    p.leg((middle - 2, 36), (middle - 2, p.height - 4), 2)
    p.plank(middle - 13, p.height - 5, 26, 5)
    shade = ["#884b2b", "#de9e41", "#e8c170", "#ebede9"] if lit else PLUSH
    for y in range(38):
        half = 11 + y * 0.27
        for x in range(-22, 23):
            if abs(x) <= half:
                f = (x + half) / (2 * half)
                edge = abs(x) > half - 1 or y in (0, 37)
                tone = 0 if edge else 1 if f > 0.8 else 3 if 0.2 < f < 0.45 else 2
                p.dot(middle + x, y, shade[tone])


def _sisal(p: Painter, x: int, top: int, bottom: int, wide: int = 10) -> None:
    """A post wound with rope."""
    for y in range(top, bottom):
        for dx in range(wide):
            edge = dx in (0, wide - 1)
            tone = 1 if (y + dx // 3) % 4 == 0 else 3 if dx < wide // 2 else 2
            p.dot(x + dx, y, CARD[0] if edge else PLUSH[tone])


def _pad(p: Painter, x: int, y: int, wide: int, tall: int) -> None:
    """A carpeted board or cushion with rounded ends."""
    for dy in range(tall):
        inset = 2 if dy in (0, tall - 1) else 1 if dy in (1, tall - 2) else 0
        for dx in range(inset, wide - inset):
            edge = dy in (0, tall - 1) or dx in (inset, wide - inset - 1)
            tone = 4 if dy <= 2 else 3 if dy < tall * 0.6 else 2
            p.dot(x + dx, y + dy, PLUSH[0 if edge else tone])


def _cat_tree(p: Painter) -> None:
    _sisal(p, 66, 26, p.height - 8, 12)
    _sisal(p, 24, 112, p.height - 8)
    p.plank(0, p.height - 9, p.width, 9)
    _pad(p, 4, 104, 56, 11)
    _pad(p, 38, 16, 66, 16)


def _shape(p: Painter, body: set[tuple[int, int]], tone) -> None:
    """Fill a shape in plush, with an outline all around."""
    for x, y in body:
        edge = any(spot not in body for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
        p.dot(x, y, PLUSH[0 if edge else tone(x, y)])


def _cat_house(p: Painter) -> None:
    """A round felt cave with ears."""
    middle, bottom = p.width // 2, p.height

    def dome(x: int, y: int) -> bool:
        high = (bottom - y) / (bottom - 8)
        return high <= 1 and abs(x - middle) <= (middle - 1) * (1 - high**2.3) ** 0.5

    body = {(x, y) for x in range(p.width) for y in range(8, bottom) if dome(x, y)}
    for side in (-1, 1):
        body |= {
            (middle + side * (30 + dx), y)
            for y in range(26)
            for dx in range(-(y * 2 // 3) - 1, y // 3 + 1)
        }

    def tone(x: int, y: int) -> int:
        seam = abs(x - middle) == 26 + (y - 8) // 4 and y > 26 and y % 4 < 2
        if seam:
            return 1
        lit = x < middle - 12 and y < bottom * 0.55
        return 4 if lit else 3 if x < middle + 24 else 2

    _shape(p, body, tone)
    for x in range(p.width):
        for y in range(bottom - 4):
            dx, dy = x - middle, y - (bottom - 8)
            if (dx / 34) ** 2 + (dy / 42) ** 2 < 1:
                p.dot(x, y, "#341c27" if dy > -34 or abs(dx) > 14 else "#241527")
            elif (dx / 37) ** 2 + (dy / 46) ** 2 < 1:
                p.dot(x, y, PLUSH[1])
    for x in range(middle - 28, middle + 29):  # a cushion inside
        for y in range(bottom - 13 + (x - middle) ** 2 // 200, bottom - 4):
            p.dot(x, y, "#752438" if y > bottom - 9 else "#a53030")


def _cat_bed(p: Painter) -> None:
    """A round bed: a raised rim at the back, the cushion, and a soft front."""
    middle = p.width / 2 - 0.5

    def oval(x: int, y: int, cy: float, wide: float, tall: float) -> bool:
        return abs((x - middle) / wide) ** 2.6 + abs((y - cy) / tall) ** 2.6 <= 1

    spots = [(x, y) for x in range(p.width) for y in range(p.height)]
    _shape(p, {s for s in spots if oval(*s, 8, 41, 8)}, lambda x, y: 2 if y > 4 else 3)
    for x, y in spots:
        if oval(x, y, 9, 35, 5.5):
            p.dot(x, y, "#752438" if y < 7 else "#a53030")
    front = {s for s in spots if oval(*s, 15, 42, 7) and s[1] > 11}
    _shape(p, front, lambda x, y: 4 if y < 14 and x < middle else 3 if y < 18 else 2)


def _cat_step(p: Painter) -> None:
    for x in (12, p.width - 17):
        for i in range(7):
            for dx in range(i, 5):
                p.dot(x + (dx if x < p.width / 2 else 4 - dx), 8 + i, p.wood[0])
    p.plank(0, 4, p.width, 5)
    _pad(p, 2, 0, p.width - 4, 6)


def _scratcher(p: Painter) -> None:
    _sisal(p, p.width // 2 - 7, 6, p.height - 8, 14)
    _pad(p, p.width // 2 - 11, 0, 22, 9)
    p.plank(0, p.height - 8, p.width, 8)


def _box(p: Painter) -> None:
    for y in range(8, p.height):
        for x in range(6, p.width - 6):
            edge = x in (6, p.width - 7) or y in (8, p.height - 1)
            tape = abs(x - p.width // 2) < 6 and y < 20
            p.dot(x, y, CARD[0 if edge else 4 if tape else 2 if x > p.width * 0.75 else 3])
    for i in range(12):  # open flaps
        for dy in range(3):
            p.dot(6 - i // 2, 8 + i // 2 + dy, CARD[0 if dy == 2 else 4])
            p.dot(p.width - 7 + i // 2, 8 + i // 2 + dy, CARD[0 if dy == 2 else 2])


def draw_ball(wood: str, turned: float = 0) -> QImage:
    """A felt ball with a stripe that shows how far it has rolled, in art pixels."""
    p = Painter(14, 14, wood, "day")
    angle = turned / 6.5
    for y in range(14):
        for x in range(14):
            dx, dy = x - 6.5, y - 6.5
            far = math.hypot(dx, dy)
            if far <= 6.9:
                stripe = abs(dx * math.cos(angle) + dy * math.sin(angle)) < 1.8
                light = dx + dy < -3
                color = "#e7d5b3" if stripe else "#cf573c" if light else "#a53030"
                p.dot(x, y, "#411d31" if far > 5.9 else color)
    return p.image


def _ball(p: Painter) -> None:
    p.image = draw_ball("oak")


LADDER_SURFACES = (Surface(8, 92, 8), Surface(8, 92, 84), Surface(8, 92, 160))
KINDS = {
    "shelf": Kind("Wall shelf", 96, 13, (Surface(0, 96, 0),), _wall_shelf, True),
    "long_shelf": Kind("Long wall shelf", 160, 13, (Surface(0, 160, 0),), _wall_shelf, True),
    "hanger": Kind("Hanging planter", 44, 104, (Surface(0, 44, 94),), _hanger, True),
    "stand": Kind("Plant stand", 44, 84, (Surface(0, 44, 0),), _stand),
    "stool": Kind("Low stool", 52, 48, (Surface(0, 52, 0),), _stool),
    "table": Kind("Side table", 104, 92, (Surface(0, 104, 0),), _table),
    "ladder": Kind("Ladder shelf", 100, 186, LADDER_SURFACES, _ladder),
    "bookcase": Kind("Bookcase", 110, 150, (Surface(0, 110, 0),), _bookcase),
    "lamp": Kind("Floor lamp", 46, 160, (), _lamp),
    "cat_tree": Kind(
        "Cat tree", 108, 200, (), _cat_tree, perches=(Perch(32, 105), Perch(71, 26, 9))
    ),
    "cat_house": Kind("Cat house", 104, 76, (), _cat_house, perches=(Perch(52, 71, 2),)),
    "cat_bed": Kind("Cat bed", 84, 22, (), _cat_bed, perches=(Perch(42, 13, 9),)),
    "cat_step": Kind("Cat step", 76, 16, (), _cat_step, True, (Perch(38, 1),)),
    "scratcher": Kind("Scratcher", 48, 116, (), _scratcher),
    "box": Kind("Cardboard box", 88, 46, (), _box, perches=(Perch(44, 36, 28),)),
    "ball": Kind("Ball", 14, 14, (), _ball),
}


def draw(kind: str, wood: str, sky: str = "day") -> QImage:
    shape = KINDS[kind]
    painter = Painter(shape.width, shape.height, wood, sky)
    shape.draw(painter)
    if shape.on_wall:
        return painter.image
    image = painter.image.copy(0, 0, shape.width, shape.height + 2)
    palette.cast_shadow(image, shape.height, 0, shape.width - 1)
    return image

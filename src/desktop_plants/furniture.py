"""Things to put in a room. Each kind has a drawing and the surfaces pots can stand on.

Sizes are real: 2 art pixels are 1 cm. Everything is made the way the plants are: solid, rounded
shapes in four tones, lit from the upper left, with a dark outline in their own color.
"""

import math
import random
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from PySide6.QtGui import QImage

from desktop_plants import craft, palette

WOODS = {  # outline, dark, middle, light, highlight
    "oak": ["#341c27", "#884b2b", "#ad7757", "#c09473", "#e7d5b3"],
    "walnut": ["#241527", "#4d2b32", "#7a4841", "#ad7757", "#c09473"],
    "honey": ["#4d2b32", "#884b2b", "#be772b", "#de9e41", "#e8c170"],
    "white": ["#394a50", "#a8b5b2", "#c7cfcc", "#ebede9", "#ebede9"],
    "sage": ["#202e37", "#394a50", "#577277", "#819796", "#a8b5b2"],
}
CLOTHS = {
    "red": ["#241527", "#411d31", "#752438", "#a53030", "#cf573c"],
    "blue": ["#10141f", "#172038", "#253a5e", "#3c5e8b", "#4f8fba"],
    "green": ["#10141f", "#151d28", "#19332d", "#25562e", "#468232"],
    "ochre": ["#341c27", "#602c2c", "#884b2b", "#be772b", "#de9e41"],
    "grey": ["#151d28", "#202e37", "#394a50", "#577277", "#819796"],
}
ROPE = ["#4d2b32", "#7a4841", "#ad7757", "#c09473", "#d7b594"]
LINEN = ["#4d2b32", "#ad7757", "#c09473", "#d7b594", "#e7d5b3"]
FELT = CLOTHS["grey"]
BRASS = WOODS["honey"]
CARD = WOODS["oak"]
DARK = "#241527"
Spots = Iterable[tuple[int, int]]


@dataclass
class Furniture:
    kind: str
    wood: str = "oak"  # a name in the finishes of its kind
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    on: bool | None = None  # a lamp that the player switched; otherwise it follows the sun

    def is_lit(self, sky: str) -> bool:
        if not KINDS[self.kind].glow:
            return False
        return sky in ("dusk", "night") if self.on is None else self.on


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
    draw: Callable[["Painter"], None]
    surfaces: tuple[Surface, ...] = ()
    on_wall: bool = False
    flat: bool = False  # lies on the floor, under everything
    perches: tuple[Perch, ...] = ()
    glow: tuple[tuple[int, int, int], ...] = ()  # lamps: x, y, and how far they shine
    finishes: dict[str, list[str]] = field(default_factory=lambda: WOODS)


class Painter:
    def __init__(self, width: int, height: int, ramp: list[str], lit: bool = False):
        self.width, self.height, self.wood = width, height, ramp
        self.lit = lit
        self.pixels: dict[tuple[int, int], str] = {}
        self.edges: dict[tuple[int, int], str] = {}  # which outline belongs to a pixel
        self.rng = random.Random(width * 31 + height)

    def dot(self, x: float, y: float, color: str, edge: str | None = None) -> None:
        spot = round(x), round(y)
        if 0 <= spot[0] < self.width and 0 <= spot[1] < self.height:
            self.pixels[spot] = color
            if edge:
                self.edges[spot] = edge

    def bar(self, x: int, y: int, wide: int, tall: int, color: str) -> None:
        for dy in range(tall):
            for dx in range(wide):
                self.dot(x + dx, y + dy, color)

    def part(
        self, spots: Spots, ramp: list[str], tone: Callable[[int, int], int] | None = None
    ) -> None:
        """A solid piece in front of what is there: its own outline, and light from the upper
        left unless `tone` says otherwise."""
        body = set(spots)
        for spot in craft.outline(body, "", ""):
            if spot in self.pixels:
                self.pixels[spot] = ramp[0]
        for x, y in body:
            if tone:
                shade = tone(x, y)
            elif (x, y + 2) not in body or (x + 2, y) not in body:
                shade = 1
            elif (x, y - 2) not in body or (x - 2, y) not in body:
                shade = 4 if (x, y - 1) not in body else 3
            else:
                shade = 2
            self.dot(x, y, ramp[shade], ramp[0])

    def board(self, x: int, y: int, wide: int, tall: int, ramp: list[str] | None = None) -> None:
        """A thick horizontal board with worn corners and long grain."""
        ramp = ramp or self.wood
        body = _block(x, y, wide, tall)
        self.part(
            body,
            ramp,
            lambda _, sy: 4 if sy == y else 3 if sy == y + 1 else 1 if sy > y + tall - 3 else 2,
        )
        for _ in range(wide * tall // 130):
            long = self.rng.randrange(5, 16)
            if long + 6 < wide and tall > 5:
                gx, gy = (
                    x + 3 + self.rng.randrange(wide - long - 5),
                    y + self.rng.randrange(2, tall - 2),
                )
                self.bar(gx, gy, long, 1, ramp[1] if gy > y + 2 else ramp[2])

    def post(
        self,
        x: float,
        top: int,
        bottom: int,
        wide: Callable[[int], float] | int,
        foot_x: float | None = None,
        ramp: list[str] | None = None,
    ) -> None:
        """An upright, round piece of wood. `wide` may change along the way, like a turned leg."""
        ramp, body = ramp or self.wood, {}
        for y in range(top, bottom):
            t = (y - top) / max(1, bottom - top - 1)
            middle = x + ((foot_x if foot_x is not None else x) - x) * t
            w = wide if isinstance(wide, int) else max(2, round(wide(y)))
            left = round(middle - w / 2)
            for i in range(w):
                f = (i + 0.5) / w
                body[left + i, y] = 3 if f < 0.34 else 2 if f < 0.7 else 1
        self.part(body, ramp, lambda sx, sy: body[sx, sy])

    def image(self) -> QImage:
        image = QImage(self.width, self.height, QImage.Format.Format_ARGB32)
        image.fill(0)
        for (x, y), color in self.pixels.items():
            image.setPixel(x, y, palette.argb(color))
            for dx, dy in craft.AROUND:
                spot = x + dx, y + dy
                if (
                    spot not in self.pixels
                    and image.rect().contains(*spot)
                    and (x, y) in self.edges
                ):
                    image.setPixel(*spot, palette.argb(self.edges[x, y]))
        return image


def _block(x: int, y: int, wide: int, tall: int, round_: int = 1) -> set[tuple[int, int]]:
    """A box with rounded corners."""
    found = set()
    for dy in range(tall):
        near = min(dy, tall - 1 - dy)
        inset = (
            round_ - round(math.sqrt(max(0, round_**2 - (round_ - near) ** 2)))
            if near < round_
            else 0
        )
        found |= {(x + dx, y + dy) for dx in range(inset, wide - inset)}
    return found


def _oval(x: float, y: float, wide: float, tall: float) -> set[tuple[int, int]]:
    return {
        (px, py)
        for px in range(math.floor(x - wide), math.ceil(x + wide) + 1)
        for py in range(math.floor(y - tall), math.ceil(y + tall) + 1)
        if ((px - x) / wide) ** 2 + ((py - y) / tall) ** 2 <= 1
    }


# Shelves and tables


def _turned(top: int, bottom: int, wide: float) -> Callable[[int], float]:
    """The outline of a leg from the lathe: a square top, a ring, a belly and a slim foot."""

    def at(y: int) -> float:
        t = (y - top) / (bottom - top)
        if t < 0.14:
            return wide
        if t < 0.2:
            return wide * 0.55
        if t < 0.25:
            return wide * 1.05
        if t > 0.93:
            return wide * 0.8
        return wide * (0.55 + 0.42 * math.sin(math.pi * min(1, (t - 0.25) / 0.72)) ** 1.5)

    return at


def _wall_shelf(p: Painter) -> None:
    for side in (0, 1):
        body = set()
        for i in range(17):  # a curved bracket
            reach = round(13 * math.sqrt(1 - (i / 17) ** 2))
            for dx in range(max(4, reach)):
                if not (4 < dx and i < 1):
                    body.add((14 + dx if side == 0 else p.width - 15 - dx, 8 + i))
        p.part(body, p.wood)
    p.board(1, 1, p.width - 2, 8)


def _stand(p: Painter) -> None:
    middle = p.width / 2
    p.post(middle, 9, p.height - 5, 4)
    p.board(8, p.height * 3 // 5, p.width - 16, 5)
    p.post(8, 8, p.height - 1, lambda y: 7 - 3 * y / p.height, 4)
    p.post(p.width - 8, 8, p.height - 1, lambda y: 7 - 3 * y / p.height, p.width - 4)
    p.board(1, 1, p.width - 2, 8)


def _stool(p: Painter) -> None:
    p.post(p.width / 2, 9, p.height - 4, 5)
    p.board(9, p.height - 18, p.width - 18, 5)
    p.post(9, 8, p.height - 1, 7, 6)
    p.post(p.width - 9, 8, p.height - 1, 7, p.width - 6)
    p.board(1, 1, p.width - 2, 9)


def _table(p: Painter) -> None:
    floor = p.height - 1
    for x in (20, p.width - 20):
        p.post(x, 18, floor - 3, _turned(18, floor - 3, 6))
    p.board(7, floor - 20, p.width - 14, 6)
    for i, (wide, color) in enumerate(((34, "red"), (28, "blue"), (31, "ochre"))):  # books
        ramp, y = CLOTHS[color], floor - 26 - 6 * i
        p.part(_block(24 + i * 2, y, wide, 5), ramp, lambda x, sy, y=y: 3 if sy == y else 2)
        p.bar(24 + i * 2 + wide - 3, y + 1, 3, 3, "#e7d5b3")
        p.bar(29 + i * 2, y, 2, 5, "#de9e41")
    for x in (9, p.width - 9):
        p.post(x, 18, floor, _turned(18, floor, 9))
    p.part(_block(5, 9, p.width - 10, 13), p.wood, lambda x, y: 1 if y < 11 or y > 20 else 2)
    left, wide = p.width // 2 - 22, 44
    p.bar(left, 11, wide, 9, p.wood[0])
    p.bar(left + 1, 12, wide - 2, 7, p.wood[2])
    p.bar(left + 1, 12, wide - 2, 1, p.wood[3])
    p.part(_oval(p.width / 2 - 0.5, 15.5, 2.2, 2.2), BRASS)
    p.board(1, 1, p.width - 2, 8)


def _ladder(p: Painter) -> None:
    for x in (7, p.width - 7):
        p.post(x, 1, p.height - 1, 8)
    for surface in LADDER_SURFACES:
        p.board(1, surface.y + 1, p.width - 2, 8)


def _bookcase(p: Painter) -> None:
    wide, tall = p.width, p.height
    p.part(
        _block(3, 8, wide - 6, tall - 9),
        p.wood,
        lambda x, y: 3 if x < 6 else 1 if x > wide - 7 else 2,
    )
    shelves = (54, 100, tall - 12)
    for shelf, top in zip(shelves, (12, 60, 106), strict=True):
        p.bar(10, top, wide - 20, shelf - top, DARK)
        p.bar(10, top, wide - 20, 5, "#10141f")
        p.bar(11, top + 5, wide - 22, 1, p.wood[0])
    names = ["red", "green", "blue", "ochre", "grey", "red", "blue"]
    for row, shelf in enumerate(shelves):
        x, i = 12, row * 5
        while x < wide - 20:
            if i % 6 == 4:
                if row == 0:  # a small jar
                    p.part(_oval(x + 7, shelf - 7, 6, 6), LINEN)
                    p.bar(x + 4, shelf - 15, 7, 3, LINEN[3])
                x, i = x + 16, i + 1
                continue
            thick, high = 5 + i * 7 % 4, 25 + i * 11 % 9
            ramp = CLOTHS[names[i * 3 % 7]] if i % 5 != 2 else LINEN
            for dx in range(thick):
                tone = 3 if dx == 0 else 1 if dx == thick - 1 else 2
                p.bar(x + dx, shelf - high, 1, high, ramp[tone])
            band = "#de9e41" if ramp is not LINEN else "#a53030"
            p.bar(x, shelf - high + 4, thick, 1, band)
            p.bar(x, shelf - 7, thick, 2, band)
            x, i = x + thick, i + 1
        p.board(9, shelf, wide - 18, 5)
    p.board(1, 1, wide - 2, 9)
    p.bar(4, tall - 5, wide - 8, 4, p.wood[1])


def _hanger(p: Painter) -> None:
    middle, y = p.width // 2, p.height - 10
    p.part(_oval(middle, 3, 3, 3) - _oval(middle, 3, 1.4, 1.4), BRASS)
    for end in (3, p.width - 4):
        for i, (x, sy) in enumerate(craft.line((middle, 14), (end, y))):
            p.dot(x, sy, ROPE[4 if i % 4 < 2 else 3], ROPE[0])
            p.dot(x + 1, sy, ROPE[2], ROPE[0])
    for sy in range(6, 16):
        for dx in (-1, 0, 1):
            p.dot(middle + dx, sy, ROPE[3 if (sy + dx) % 3 else 1], ROPE[0])
    p.board(1, y, p.width - 2, 6)
    for x in range(middle - 5, middle + 6, 2):  # tassel
        for i in range(4):
            p.dot(x, y + 6 + i, ROPE[2 + i % 2])


# Seats and floor


def _armchair(p: Painter) -> None:
    wide, floor = p.width, p.height - 1
    for x in (17, wide - 17):
        p.post(x, floor - 12, floor, lambda y: 8 - 3 * (y - floor + 12) / 12, ramp=WOODS["walnut"])
    back = _block(15, 1, wide - 30, 74, 20)
    p.part(
        back,
        p.wood,
        lambda x, y: (
            4 if y < 4 and x < wide * 0.7 else 3 if y < 9 or x < 21 else 1 if x > wide - 23 else 2
        ),
    )
    for x in (wide // 2 - 20, wide // 2, wide // 2 + 20):  # buttons and the folds they pull
        for y in (22, 42):
            p.bar(x - 1, y, 2, 2, p.wood[0])
            p.bar(x - 4, y - 2, 3, 1, p.wood[1])
            p.bar(x + 1, y - 2, 3, 1, p.wood[1])
            p.bar(x - 3, y + 3, 6, 1, p.wood[3])
    p.part(
        _block(10, 76, wide - 20, floor - 86, 3), p.wood, lambda x, y: 1 if y > floor - 14 else 2
    )
    seat = _block(22, 60, wide - 44, 20, 6)
    p.part(
        seat,
        p.wood,
        lambda x, y: 4 if y < 62 and x < wide * 0.6 else 3 if y < 67 else 1 if y > 76 else 2,
    )
    for x in (2, wide - 26):
        arm = _block(x, 44, 24, 18, 9) | _block(x + 3, 54, 18, floor - 64, 2)
        p.part(
            arm,
            p.wood,
            lambda sx, y, x=x: (
                4
                if y < 46
                else 3
                if y < 50 or sx < x + 6
                else 1
                if sx > x + 18 or y > floor - 13
                else 2
            ),
        )
        p.part(_oval(x + 11.5, 53, 5, 5), p.wood)
    plaid = LINEN if p.wood[2] != LINEN[2] else FELT  # a blanket over one arm
    body = {(x, y) for x in range(3, 25) for y in range(43, 80 + (x % 3 == 0) * 3)}
    p.part(body, plaid, lambda x, y: 1 if x % 8 == 5 or y % 9 == 4 else 4 if y < 45 else 3)


def _rug(p: Painter) -> None:
    wide, tall = p.width, p.height
    for y in range(1, tall - 1):
        for x in range(5, wide - 5):
            side = min(x - 5, wide - 6 - x)
            edge = min(side // 2, y - 1, tall - 2 - y)
            tone = 1 if edge == 0 else 3 if edge < 3 else 2
            color = p.wood[tone]
            if edge == 3:
                color = "#de9e41"
            if edge > 4:
                k = abs((x - wide // 2 + 14) % 28 - 14) / 2 + abs(y - tall / 2 + 0.5)
                if 4 < k < 5.6:
                    color = "#d7b594"
                elif k < 1.6:
                    color = "#de9e41"
            p.dot(x, y, color)
        if y % 2:
            for x in (*range(1, 5), *range(wide - 5, wide - 1)):
                p.dot(x, y, LINEN[4 if y < tall // 2 else 3])


# Light


def _shade(p: Painter, middle: float, top: int, tall: int, narrow: float, wide: float) -> None:
    """A pleated cloth shade with a trimmed edge."""
    ramp = ["#602c2c", "#de9e41", "#e8c170", "#e7d5b3", "#ebede9"] if p.lit else LINEN
    body = {}
    for y in range(tall):
        half = narrow + (wide - narrow) * (y / (tall - 1)) ** 1.25
        for x in range(math.ceil(middle - half), math.floor(middle + half) + 1):
            f = (x - middle) / half
            pleat = round((f + 1) * 7) % 2 == 0
            tone = 4 if -0.65 < f < -0.3 else 1 if f > 0.62 else 3 if f < 0.2 else 2
            body[x, top + y] = max(1, tone - (pleat and tone < 4 and y > 2))
    p.part(body, ramp, lambda x, y: 1 if y in (top, top + tall - 1) else body[x, y])


def _lamp(p: Painter) -> None:
    middle, floor = p.width / 2 - 0.5, p.height - 1
    p.post(
        middle + 0.5,
        40,
        floor - 4,
        lambda y: 7 if y in range(84, 90) or y in range(120, 123) else 4,
    )
    p.part(_oval(middle, floor - 3, 13, 3), p.wood)
    p.part(_block(round(middle) - 5, floor - 10, 11, 5, 2), p.wood)
    _shade(p, middle, 2, 40, 11, 21)


def _sconce(p: Painter) -> None:
    middle = p.width / 2 - 0.5
    p.part(_block(round(middle) - 4, 24, 9, 16, 4), BRASS)
    p.post(middle + 0.5, 20, 34, 4, ramp=BRASS)
    _shade(p, middle, 2, 21, 6, 12)


def _fairy_lights(p: Painter) -> None:
    half = p.width / 4
    for x in range(1, p.width - 1):
        u = (x % (2 * half) - half) / half
        y = 4 + 22 * (1 - u * u)
        p.dot(x, y, "#341c27")
        if abs(u) > 0.02:
            slope = 22 * 2 * abs(u) / half
            for k in range(1, math.ceil(slope)):
                p.dot(x, y + k * (1 if u < 0 else -1) * 0.5, "#341c27")
        if x % 18 == 9:
            bulb = BRASS if p.lit else LINEN
            p.bar(x - 1, round(y) + 1, 3, 2, "#4d2b32")
            p.part(_oval(x, round(y) + 6, 2.3, 3.2), bulb)
            p.dot(x - 1, y + 5, "#ebede9")
    for x in (2, p.width // 2, p.width - 3):
        p.part(_oval(x, 3, 1.5, 1.5), BRASS)


# Pictures


def _frame(p: Painter) -> tuple[int, int, int, int]:
    """A wooden frame with a mount. Returns the area for the picture."""
    wide, tall = p.width - 2, p.height - 2

    def tone(x: int, y: int) -> int:
        inner = min(x - 1, y - 1, wide - x, tall - y)
        if inner >= 4:
            return 0
        light = x - 1 == inner or y - 1 == inner
        return (4 if inner == 0 else 2 if inner == 3 else 3) if light else (3 if inner == 3 else 1)

    p.part(_block(1, 1, wide, tall), p.wood, tone)
    p.bar(6, 6, p.width - 12, p.height - 12, "#d7b594")
    p.bar(7, 7, p.width - 13, p.height - 13, "#e7d5b3")
    return 10, 10, p.width - 20, p.height - 20


def _fern(p: Painter) -> None:
    left, top, wide, tall = _frame(p)
    middle = left + wide // 2
    for row in range(tall):
        p.dot(middle + 2 * math.sin(row / 12), top + row, "#19332d")
    for row in range(2, tall - 6, 4):
        reach = round(2 + (wide / 2 - 2) * math.sin(math.pi * (row / tall) ** 0.7))
        x = middle + 2 * math.sin(row / 12)
        for k in range(1, reach):
            y = top + row + 3 - k // 2
            for side, colors in ((-1, ("#468232", "#25562e")), (1, ("#25562e", "#19332d"))):
                p.dot(x + side * k, y, colors[0])
                p.dot(x + side * k, y + 1, colors[1] if k < reach - 1 else colors[0])


def _hills(p: Painter) -> None:
    left, top, wide, tall = _frame(p)
    p.bar(left - 1, top - 1, wide + 2, tall + 2, "#4d2b32")
    for y in range(tall):
        for x in range(wide):
            far = tall * 0.5 + 4 * math.sin(x / 9 + 1)
            near = tall * 0.68 + 3 * math.sin(x / 13 + 4)
            sun = (x - wide * 0.66) ** 2 + (y - tall * 0.34) ** 2 < (tall * 0.17) ** 2
            color = "#e8c170" if y > tall * 0.28 else "#da863e"
            if sun:
                color = "#ebede9"
            if y > far:
                color = "#ad7757" if y < far + 1.5 else "#7a4841"
            if y > near:
                color = "#577277" if y < near + 1.5 else "#394a50"
            p.dot(left + x, top + y, color)


def _ship(p: Painter) -> None:
    """A sailing ship on a calm sea."""
    left, top, wide, tall = _frame(p)
    p.bar(left - 1, top - 1, wide + 2, tall + 2, "#4d2b32")
    sea = round(tall * 0.68)
    p.bar(left, top, wide, sea, "#a4dddb")
    p.bar(left, top, wide, sea // 3, "#73bed3")
    p.bar(left, top + sea, wide, tall - sea, "#3c5e8b")
    for i in range(7):
        p.bar(
            left + 3 + i * 23 % (wide - 14),
            top + sea + 2 + i * 3 % (tall - sea - 2),
            8,
            1,
            "#4f8fba",
        )
    x, y = left + wide // 2, top + sea
    for i in range(6):
        p.bar(x - 15 + i, y - 4 + i, 30 - 2 * i, 1, "#7a4841" if i == 0 else "#4d2b32")
    for mast, high in ((-7, 24), (4, 29)):
        p.bar(x + mast, y - 4 - high, 1, high, "#341c27")
        for i in range(high - 7):
            bulge = round(8 * math.sin(math.pi * (0.25 + 0.6 * i / (high - 7))))
            p.bar(x + mast + 1, y - high - 1 + i, bulge, 1, "#ebede9" if i % 9 else "#c7cfcc")


# The cat's things: plain wood, rope and wool


def _sisal(p: Painter, x: int, top: int, bottom: int, wide: int = 10) -> None:
    """A post wound with rope."""

    def tone(sx: int, y: int) -> int:
        turn = (y * 2 + (sx - x) // 2) % 8
        side = 0 if sx - x < wide * 0.6 else 1
        return (4 if turn < 2 else 3 if turn < 6 else 1) - side if turn < 6 else 1

    p.part({(x + dx, y) for dx in range(wide) for y in range(top, bottom)}, ROPE, tone)


def _pad(p: Painter, x: int, y: int, wide: int, tall: int) -> None:
    """A thick wool cushion."""
    p.part(
        _block(x, y, wide, tall, min(4, tall // 2)),
        FELT,
        lambda sx, sy: 4 if sy == y else 3 if sy < y + 3 else 1 if sy > y + tall - 3 else 2,
    )


def _cat_tree(p: Painter) -> None:
    floor = p.height - 1
    _sisal(p, 65, 32, floor - 8, 14)
    _sisal(p, 24, 114, floor - 8, 12)
    p.board(2, floor - 9, p.width - 4, 9)
    p.board(3, 109, 58, 7)
    _pad(p, 6, 104, 52, 6)
    p.board(37, 27, 69, 8)
    p.part(_block(37, 15, 69, 13, 3), p.wood, lambda x, y: 4 if y < 17 else 1 if y > 25 else 2)


def _cat_house(p: Painter) -> None:
    """A little wooden cabin with a pitched roof."""
    wide, floor, middle = p.width, p.height - 1, p.width // 2
    p.part(
        _block(10, 32, wide - 20, floor - 32),
        p.wood,
        lambda x, y: 1 if (y - 32) % 9 == 8 else 3 if (y - 32) % 9 == 0 else 2,
    )
    gable = {(x, y) for y in range(8, 34) for x in range(wide) if abs(x - middle) < (y - 6) * 1.55}
    p.part(gable, p.wood, lambda x, y: 1 if (y - 32) % 9 == 8 else 2)
    door = {(x, y) for x in range(middle - 21, middle + 22) for y in range(44, floor)}
    door = {(x, y) for x, y in door if y > 58 or (x - middle) ** 2 / 441 + (y - 58) ** 2 / 196 < 1}
    p.part(door, [p.wood[0], DARK, DARK, DARK, DARK])
    for x, y in door:
        if (x, y - 3) not in door:
            p.dot(x, y, "#10141f")
        if y > floor - 8 + (x - middle) ** 2 // 180:
            p.dot(x, y, FELT[3] if y < floor - 5 else FELT[2])
    for side in (-1, 1):  # roof boards
        for x in range(0, middle + 1):
            for dy in range(9):
                y = 2 + round((middle - 1 - x) * 0.645) + dy if x < middle else 2 + dy
                px = middle + side * (middle - 1 - x) if x < middle else middle
                tone = 4 if dy == 0 else 3 if dy < 3 else 1 if dy > 6 else 2
                p.dot(px, y, WOODS["walnut"][tone if side < 0 else max(1, tone - 1)], DARK)
    for x, y in list(p.pixels):
        above = p.edges.get((x, y - 1))
        if above == DARK and p.edges.get((x, y)) != DARK and y < 40:
            p.pixels[x, y] = DARK


def _cat_bed(p: Painter) -> None:
    """A low woven basket with a wool blanket."""
    middle, floor = p.width / 2 - 0.5, p.height - 1
    p.part(_oval(middle, 7, middle - 2, 5.5), ROPE, lambda x, y: 1)
    p.part(_oval(middle, 8, middle - 7, 4.5), FELT, lambda x, y: 2 if y < 8 else 3)
    front = {(x, y) for x, y in _oval(middle, 8, middle - 1, 14) if y >= 10 and y < floor}

    def weave(x: int, y: int) -> int:
        if y < 12:
            return 4 if x < middle else 3
        return (3 if (x // 4 + y // 3) % 2 else 1) if x % 4 else 2

    p.part(front, ROPE, weave)


def _cat_step(p: Painter) -> None:
    for x in (16, p.width - 16):
        p.part({(x + dx, 10 + i) for i in range(10) for dx in range(-4, 5 - i // 3)}, p.wood)
    p.board(1, 5, p.width - 2, 7)
    _pad(p, 5, 1, p.width - 10, 5)


def _scratcher(p: Painter) -> None:
    floor = p.height - 1
    _sisal(p, p.width // 2 - 8, 8, floor - 8, 16)
    p.board(p.width // 2 - 12, 1, 24, 8)
    p.board(1, floor - 9, p.width - 2, 9)


def _box(p: Painter) -> None:
    floor = p.height - 1
    p.part(
        _block(8, 9, p.width - 16, floor - 9, 0),
        CARD,
        lambda x, y: 1 if y < 12 or x > p.width - 14 else 3 if x < 14 else 2,
    )
    p.bar(p.width // 2 - 5, 9, 10, 13, CARD[3])
    p.bar(p.width // 2 - 5, 21, 10, 1, CARD[1])
    for i, x in enumerate((18, 24, 30)):  # printed arrows
        p.bar(x, floor - 17, 2, 9, CARD[0] if i != 1 else CARD[2])
    for side in (0, 1):  # open flaps
        flap = set()
        for i in range(17):
            x = 9 - i // 2 if side == 0 else p.width - 10 + i // 2
            flap |= {(x + (k if side == 0 else -k), 5 + i) for k in range(4)}
        p.part({s for s in flap if s[1] < 22}, CARD, lambda x, y, side=side: 4 if side == 0 else 1)


def draw_ball(wood: str, turned: float = 0) -> QImage:
    """A ball of rubber with a stripe that shows how far it has rolled, in art pixels."""
    ramp = CLOTHS.get(wood, CLOTHS["blue"])
    p = Painter(14, 14, ramp)
    angle = turned / 6.5

    def tone(x: int, y: int) -> int:
        dx, dy = x - 6.5, y - 6.5
        return 4 if dx + dy < -5 else 3 if dx + dy < 1 else 2

    p.part(_oval(6.5, 6.5, 5.9, 5.9), ramp, tone)
    for x, y in list(p.pixels):
        if abs((x - 6.5) * math.cos(angle) + (y - 6.5) * math.sin(angle)) < 1.4:
            p.pixels[x, y] = LINEN[4 if tone(x, y) > 2 else 3]
    return p.image()


LADDER_SURFACES = (Surface(8, 92, 8), Surface(8, 92, 84), Surface(8, 92, 160))
KINDS = {
    "shelf": Kind("Wall shelf", 96, 26, _wall_shelf, (Surface(0, 96, 0),), True),
    "long_shelf": Kind("Long wall shelf", 160, 26, _wall_shelf, (Surface(0, 160, 0),), True),
    "hanger": Kind("Hanging planter", 44, 104, _hanger, (Surface(0, 44, 94),), True),
    "stand": Kind("Plant stand", 44, 84, _stand, (Surface(0, 44, 0),)),
    "stool": Kind("Low stool", 52, 48, _stool, (Surface(0, 52, 0),)),
    "table": Kind("Side table", 104, 92, _table, (Surface(0, 104, 0),)),
    "ladder": Kind("Ladder shelf", 100, 186, _ladder, LADDER_SURFACES),
    "bookcase": Kind("Bookcase", 110, 152, _bookcase, (Surface(0, 110, 0),)),
    "armchair": Kind("Armchair", 138, 122, _armchair, perches=(Perch(69, 62),), finishes=CLOTHS),
    "rug": Kind("Rug", 250, 26, _rug, flat=True, finishes=CLOTHS),
    "lamp": Kind("Floor lamp", 46, 160, _lamp, glow=((23, 26, 190),)),
    "sconce": Kind("Wall lamp", 28, 42, _sconce, on_wall=True, glow=((14, 14, 160),), finishes={}),
    "fairy_lights": Kind(
        "String of lights",
        236,
        40,
        _fairy_lights,
        on_wall=True,
        glow=tuple((x, 24, 80) for x in (40, 118, 196)),
        finishes={},
    ),
    "fern_print": Kind("Pressed fern", 52, 66, _fern, on_wall=True),
    "hills_picture": Kind("Evening hills", 78, 56, _hills, on_wall=True),
    "ship_picture": Kind("Sailing ship", 70, 70, _ship, on_wall=True),
    "cat_tree": Kind("Cat tree", 108, 200, _cat_tree, perches=(Perch(32, 105), Perch(71, 26, 9))),
    "cat_house": Kind("Cat cabin", 104, 84, _cat_house, perches=(Perch(52, 79, 2),)),
    "cat_bed": Kind("Cat basket", 84, 24, _cat_bed, perches=(Perch(42, 13, 9),), finishes={}),
    "cat_step": Kind("Cat step", 76, 21, _cat_step, on_wall=True, perches=(Perch(38, 1),)),
    "scratcher": Kind("Scratching post", 48, 116, _scratcher),
    "box": Kind("Cardboard box", 88, 46, _box, perches=(Perch(44, 36, 28),), finishes={}),
    "ball": Kind("Ball", 14, 14, lambda p: None, finishes=CLOTHS),
}


def finish(kind: str, wood: str) -> str:
    """The finish if this kind comes in it, or else its first one."""
    finishes = KINDS[kind].finishes
    return wood if wood in finishes or not finishes else next(iter(finishes))


def draw(kind: str, wood: str, lit: bool = False) -> QImage:
    shape, wood = KINDS[kind], finish(kind, wood)
    if kind == "ball":
        image = draw_ball(wood)
    else:
        painter = Painter(shape.width, shape.height, shape.finishes.get(wood, WOODS["oak"]), lit)
        shape.draw(painter)
        image = painter.image()
    if shape.on_wall or shape.flat:
        return image
    image = image.copy(0, 0, shape.width, shape.height + 2)
    palette.cast_shadow(image, shape.height, 0, shape.width - 1)
    return image

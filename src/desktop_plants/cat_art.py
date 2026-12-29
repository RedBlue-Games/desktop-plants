"""The cat, drawn from smooth body shapes that are turned into clean pixels.

A cat sits about 38 cm tall at the shared scale of 2 pixels per cm. All poses face right.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

from desktop_plants import craft, palette

WIDTH, HEIGHT = 125, 104
FOOT = (62, 98)
COATS = {  # outline, shadow, base, light
    "ginger": ["#602c2c", "#be772b", "#de9e41", "#e8c170"],
    "cream": ["#7a4841", "#c09473", "#d7b594", "#e7d5b3"],
    "brown": ["#241527", "#4d2b32", "#7a4841", "#ad7757"],
    "grey": ["#202e37", "#577277", "#819796", "#a8b5b2"],
    "black": ["#090a14", "#151d28", "#202e37", "#394a50"],
    "white": ["#577277", "#a8b5b2", "#c7cfcc", "#ebede9"],
}
WHITE = ["#577277", "#c7cfcc", "#ebede9", "#ebede9"]
DARK = ["#241527", "#341c27", "#4d2b32", "#7a4841"]
GINGER = ["#602c2c", "#be772b", "#de9e41", "#de9e41"]
SOOT = ["#10141f", "#202e37", "#394a50", "#394a50"]
MARKINGS = {
    "plain": "Plain",
    "tabby": "Tabby",
    "socks": "Bib and socks",
    "points": "Dark points",
    "patches": "Patches",
}
EYES = {"green": "#a8ca58", "gold": "#e8c170", "blue": "#73bed3", "copper": "#da863e"}
COLLARS = {"none": "", "red": "#a53030", "blue": "#4f8fba", "green": "#468232", "pink": "#c65197"}
NOSE, INNER_EAR, PUPIL, BELL = "#cf573c", "#df84a5", "#10141f", "#e8c170"

Points = list[tuple[float, float]]


@dataclass(frozen=True)
class CatLook:
    coat: str = "ginger"
    marking: str = "tabby"
    eyes: str = "green"
    collar: str = "red"


@dataclass(frozen=True)
class Pose:
    name: str
    frame: int = 0
    eyes: str = "open"  # open, wide, closed, happy
    gaze: int = 0  # -1, 0, 1: where the pupils point
    ear: bool = False  # one ear twitches


FRAMES = {"walk": 8, "sit": 4, "sleep": 2, "groom": 2, "play": 2, "scratch": 2}


def _curve(points: Points, closed: bool) -> list[tuple[float, float]]:
    """A smooth line through all points."""
    count, found = len(points), []
    for i in range(count if closed else count - 1):
        a, b, c, d = (
            points[k % count] if closed else points[min(max(k, 0), count - 1)]
            for k in (i - 1, i, i + 1, i + 2)
        )
        for step in range(12):
            t = step / 12
            found.append(
                tuple(
                    0.5
                    * (
                        2 * b[k]
                        + (c[k] - a[k]) * t
                        + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
                        + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3
                    )
                    for k in (0, 1)
                )
            )
    return found if closed else [*found, points[-1]]


def _fill(outline: list[tuple[float, float]]) -> set[craft.Spot]:
    """The pixels that a shape covers by at least half."""
    path = QPainterPath(QPointF(outline[0][0] + FOOT[0], outline[0][1] + FOOT[1]))
    for x, y in outline[1:]:
        path.lineTo(x + FOOT[0], y + FOOT[1])
    path.closeSubpath()
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("black"))
    painter.drawPath(path)
    painter.end()
    data = bytes(image.constBits())[3::4]
    return craft.smooth({(i % WIDTH, i // WIDTH) for i, a in enumerate(data) if a >= 128})


def _blob(*points: tuple[float, float]) -> set[craft.Spot]:
    return _fill(_curve(list(points), closed=True))


def _oval(x: float, y: float, wide: float, tall: float) -> set[craft.Spot]:
    turns = [i * math.tau / 32 for i in range(32)]
    return _fill([(x + wide * math.cos(a), y + tall * math.sin(a)) for a in turns])


def _limb(points: Points, start: float, end: float) -> dict[craft.Spot, float]:
    """A tapering tube. Remembers how far along each pixel is, from 0 to 1."""
    path = _curve(points, closed=False)
    lefts, rights = [], []
    for i, (x, y) in enumerate(path):
        nx, ny = path[min(i + 1, len(path) - 1)]
        px, py = path[max(i - 1, 0)]
        length = math.hypot(nx - px, ny - py) or 1
        half = start + (end - start) * i / (len(path) - 1)
        ox, oy = -(ny - py) / length * half, (nx - px) / length * half
        lefts.append((x + ox, y + oy))
        rights.append((x - ox, y - oy))
    body = _fill([*lefts, *reversed(rights)]) | _oval(*path[-1], end, end)
    body |= _oval(*path[0], start, start)
    found = {}
    for x, y in body:
        near = min(
            range(len(path)),
            key=lambda i: (path[i][0] + FOOT[0] - x) ** 2 + (path[i][1] + FOOT[1] - y) ** 2,
        )
        found[x, y] = near / (len(path) - 1)
    return found


class _Drawing:
    def __init__(self, look: CatLook, pose: Pose):
        self.look, self.pose = look, pose
        self.ramp = COATS[look.coat]
        self.pixels: dict[craft.Spot, str] = {}

    def fur(self, zone: str, x: int, y: int, along: float) -> tuple[list[str], int]:
        """The ramp for a spot of fur, and how much darker its marking makes it."""
        ramp, marking = self.ramp, self.look.marking
        if marking == "tabby":
            if zone == "body":
                wave = 2 * math.sin(y * 0.25)
                return ramp, int((x + wave) % 9 < 3 and along < 0.55)
            if zone in ("tail", "leg"):
                return ramp, int(along * (6 if zone == "tail" else 4) % 1 < 0.36 and along < 0.9)
        if marking == "socks" and (
            zone in ("bib", "muzzle")
            or (zone == "leg" and along > 0.62)
            or (zone == "tail" and along > 0.86)
        ):
            return WHITE, 0
        if marking == "points" and (
            zone in ("ear", "tail", "muzzle") or (zone == "leg" and along > 0.35)
        ):
            return DARK, 0
        if marking == "patches":
            field = math.sin(x * 0.13 + 1.2) + math.sin(y * 0.17 + x * 0.05)
            if zone in ("ear", "tail"):
                return (GINGER if along < 0.5 else SOOT), 0
            if zone in ("body", "head"):
                return (GINGER, 0) if field > 0.75 else (SOOT, 0) if field < -0.95 else (WHITE, 0)
            return WHITE, 0
        return ramp, 0

    def part(self, spots, zone: str, far: bool = False, line: bool = True) -> None:
        """Paint one body part over what is there, lit from the upper left."""
        body = set(spots)
        if line:  # one soft dark line where it overlaps another part
            for spot in craft.outline(body, "", ""):
                if spot in self.pixels:
                    self.pixels[spot] = self.ramp[0] if self.look.coat == "black" else self.ramp[1]
        top = min(y for _, y in body)
        tall = max(y for _, y in body) - top + 1
        for x, y in body:
            along = spots[x, y] if isinstance(spots, dict) else (y - top) / tall
            ramp, darker = self.fur(zone, x, y, along)
            tone = 2
            if (x, y + 3) not in body or (x + 2, y + 2) not in body:
                tone = 1
            elif (x, y - 3) not in body or (x - 2, y - 2) not in body:
                tone = 3
            self.pixels[x, y] = ramp[max(1, tone - darker - far)]

    def dots(self, color: str, *spots: tuple[int, int]) -> None:
        for x, y in spots:
            self.pixels[x + FOOT[0], y + FOOT[1]] = color

    def head(self, x: int, y: int) -> None:
        """Turned a little toward the viewer, whatever the body does."""
        pose = self.pose
        if self.look.collar != "none" and pose.name != "sleep":
            band = _limb([(x - 9, y + 9), (x, y + 13), (x + 8, y + 9)], 1.6, 1.6)
            for spot in band:
                self.pixels[spot] = COLLARS[self.look.collar]
            self.dots(BELL, (x, y + 14), (x + 1, y + 14), (x, y + 15), (x + 1, y + 15))
        flick = 3 if pose.ear else 0
        ears = (
            [(x - 14, y - 3), (x - 13 - flick, y - 17 + flick), (x - 3, y - 10)],
            [(x + 3, y - 10), (x + 12, y - 17), (x + 14, y - 3)],
        )
        for ear in ears:
            self.part(_fill(ear), "ear", line=False)
            middle = [sum(p[k] for p in ear) / 3 for k in (0, 1)]
            inner = [
                (middle[0] + (px - middle[0]) * 0.45, middle[1] + (py - middle[1]) * 0.45)
                for px, py in ear
            ]
            for spot in _fill(inner):
                self.pixels[spot] = INNER_EAR
        face = _blob(
            (x - 9, y - 10), (x, y - 11), (x + 9, y - 10), (x + 15, y - 1), (x + 13, y + 7),
            (x + 5, y + 11), (x - 5, y + 11), (x - 13, y + 7), (x - 15, y - 1),
        )  # fmt: skip
        self.part(face, "head", line=False)
        body = set(face)
        for spot in craft.outline(body, "", ""):
            if spot in self.pixels and spot[1] > y + FOOT[1]:
                self.pixels[spot] = self.ramp[0]
        for spot in _oval(x + 1, y + 6, 7, 4.5) & body:
            ramp, _ = self.fur("muzzle", *spot, 0)
            self.pixels[spot] = ramp[3] if self.look.marking != "points" else ramp[2]
        if self.look.marking == "tabby":  # the M on the forehead
            dark = self.ramp[1]
            for dx in (-5, 1, 7):
                self.dots(dark, *((x + dx, y - 10 + i) for i in range(4)))
            self.dots(dark, *((x + s * 13, y + dy) for s in (-1, 1) for dy in (1, 2)))
            self.dots(dark, *((x + s * 12, y + dy) for s in (-1, 1) for dy in (2, 5)))
        self._eyes(x + 1, y)
        self.dots(NOSE, (x, y + 4), (x + 1, y + 4), (x + 2, y + 4), (x + 1, y + 5))
        mouth = self.ramp[0]
        self.dots(mouth, (x + 1, y + 6), (x, y + 7), (x + 2, y + 7), (x - 1, y + 7), (x + 3, y + 7))

    def _eyes(self, x: int, y: int) -> None:
        light = self.look.coat == "black" and self.look.marking != "points"
        lid = self.ramp[0] if not light else "#577277"
        for left in (x - 8, x + 4):
            if self.pose.eyes == "closed":
                row = ((0, 1), (1, 2), (2, 2), (3, 2), (4, 1))
                self.dots(lid, *((left + dx, y + dy) for dx, dy in row))
                continue
            if self.pose.eyes == "happy":
                row = ((0, 2), (1, 1), (2, 0), (3, 1), (4, 2))
                self.dots(lid, *((left + dx, y + dy) for dx, dy in row))
                continue
            iris = EYES[self.look.eyes]
            self.dots(lid, *((left + dx, y - 2) for dx in range(5)), (left, y - 1))
            self.dots(lid, (left + 4, y - 1))
            self.dots(iris, *((left + dx, y + dy) for dx in range(5) for dy in range(3)))
            self.dots(iris, *((left + dx, y - 1) for dx in (1, 2, 3)))
            self.dots(lid, *((left + dx, y + 3) for dx in (1, 2, 3)))
            middle = left + 2 + self.pose.gaze
            wide = (-1, 0, 1) if self.pose.eyes == "wide" else (0,)
            for dx in wide:
                self.dots(PUPIL, *((middle + dx, y + dy) for dy in (-1, 0, 1, 2)))
            if self.pose.eyes != "wide":
                self.dots(PUPIL, *((middle + 1, y + dy) for dy in (0, 1)))
            self.dots("#ebede9", (middle - (1 if self.pose.eyes == "wide" else 0), y - 1))

    def image(self) -> QImage:
        body = set(self.pixels)
        edge = craft.outline(body, self.ramp[0], self.ramp[0])
        image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
        image.fill(0)
        for (x, y), color in {**edge, **self.pixels}.items():
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                image.setPixel(x, y, palette.argb(color))
        return image


# Poses. Coordinates are relative to the point where the cat stands; up is negative.


def _sit(d: _Drawing, reaching: bool = False) -> None:
    sway = (0, 3, 5, 3)[d.pose.frame % 4]
    tail = [(-18, -5), (-31, -4), (-38, -12 - sway), (-34 - sway, -23 - sway)]
    d.part(_limb(tail, 3.6, 2.8), "tail")
    d.part(
        _blob((-3, -47), (9, -44), (14, -28), (14, -8), (10, -1), (-10, 0), (-22, -1),
              (-25, -11), (-21, -25), (-12, -38)),
        "body",
    )  # fmt: skip
    d.part(_oval(-11, -11, 12, 11), "body")
    d.part(_oval(7, -27, 6, 12), "bib", line=False)
    d.part(_limb([(3, -24), (3, -12), (4, -2)], 4, 3.4), "leg")
    d.part(_oval(-4, -2.5, 8, 2.8), "bib")
    if reaching:
        lift = 3 * (d.pose.frame % 2)
        d.head(3, -51 + lift)
        d.part(_limb([(11, -26), (19, -34), (11, -42 + lift)], 4, 3.4), "leg")
        d.dots("#df84a5", (4, -42 + lift), (5, -42 + lift), (4, -41 + lift), (5, -41 + lift))
        return
    d.part(_limb([(11, -24), (11, -12), (12, -2)], 4, 3.6), "leg")
    d.head(5, -56)


def _groom(d: _Drawing) -> None:
    _sit(d, reaching=True)


def _loaf(d: _Drawing) -> None:
    d.part(
        _blob((-28, -2), (-31, -13), (-24, -25), (-6, -30), (14, -27), (26, -14), (25, -2), (0, 0)),
        "body",
    )
    d.part(_oval(-15, -10, 12, 9), "body")
    d.part(_limb([(-28, -4), (-14, -2), (0, -2)], 3.2, 2.8), "tail")
    d.part(_oval(17, -12, 8, 9), "bib", line=False)
    d.part(_oval(17, -2.5, 7, 2.6), "bib")
    d.head(18, -30)


def _sleep(d: _Drawing) -> None:
    breath = d.pose.frame % 2
    d.part(
        _blob((-30, -9), (-25, -21 - breath), (-6, -28 - breath), (14, -24 - breath), (28, -12),
              (24, -2), (0, 0), (-24, -1)),
        "body",
    )  # fmt: skip
    d.part(_oval(-14, -11, 13, 9), "body")
    d.head(15, -13)
    d.part(_limb([(-27, -5), (-14, -1.5), (4, -2.5), (13, -3)], 3.6, 2.8), "tail")


def _walk(d: _Drawing) -> None:
    phase = d.pose.frame / 8
    bob = (0, 1, 1, 0)[d.pose.frame % 4]

    def leg(hip: float, offset: float, bend: float) -> dict[craft.Spot, float]:
        # Lateral sequence: hind, then the front foot on the same side
        t = (phase + offset) % 1
        if t < 0.62:
            x, lift = 9 - 18 * t / 0.62, 0
        else:
            s = (t - 0.62) / 0.38
            x, lift = -9 + 18 * s, 6 * math.sin(math.pi * s)
        knee = (hip + x * 0.4 + bend, -14 - lift * 0.6)
        return _limb([(hip, -28), knee, (hip + x, -2.5 - lift)], 5, 2.8)

    d.part(leg(-17, 0.5, -3), "leg", far=True)
    d.part(leg(17, 0.25, 1), "leg", far=True)
    sway = (0, 2, 3, 2, 0, -2, -3, -2)[d.pose.frame % 8]
    d.part(_limb([(-26, -35), (-38, -42), (-41 + sway, -56), (-34 + sway, -64)], 3.4, 2.6), "tail")
    d.part(
        _blob((-28, -34), (-18, -41 + bob), (0, -39), (18, -42 + bob), (27, -34), (20, -23),
              (2, -21), (-14, -22), (-26, -25)),
        "body",
    )  # fmt: skip
    d.part(leg(-20, 0.0, -3), "leg", line=False)
    d.part(leg(20, 0.75, 1), "leg", line=False)
    d.head(29, -47 + bob)


def _stretch(d: _Drawing) -> None:
    d.part(_limb([(-27, -36), (-37, -46), (-33, -62), (-26, -66)], 3.4, 2.6), "tail")
    d.part(_limb([(-18, -28), (-22, -14), (-17, -2.5)], 5, 3), "leg", far=True)
    d.part(
        _blob((-31, -33), (-22, -43), (-8, -38), (10, -23), (24, -15), (24, -5), (8, -6),
              (-8, -17), (-18, -24), (-28, -23)),
        "body",
    )  # fmt: skip
    d.part(_limb([(-23, -30), (-28, -14), (-23, -2.5)], 6, 3), "leg", line=False)
    d.part(_limb([(16, -9), (28, -4), (42, -2.5)], 4, 3), "leg")
    d.head(26, -20)


def _play(d: _Drawing) -> None:
    up = d.pose.frame % 2
    d.part(_limb([(-27, -22), (-40, -24), (-46, -34 - 5 * up)], 3.4, 2.6), "tail")
    d.part(
        _blob((-30, -20), (-22, -31), (-6, -29), (12, -24), (24, -14), (20, -2), (0, -1),
              (-20, -1), (-30, -6)),
        "body",
    )  # fmt: skip
    d.part(_oval(-17, -13, 12, 12), "body")
    d.part(_limb([(10, -10), (17, -5), (25, -2.5)], 4, 3), "leg")
    d.head(20, -27)
    paw = [(16, -13), (30, -14), (36, -21)] if up else [(16, -12), (28, -8), (38, -3)]
    d.part(_limb(paw, 4, 3.2), "leg")


def _scratch(d: _Drawing) -> None:
    up = d.pose.frame % 2
    d.part(_limb([(-12, -6), (-24, -2), (-34, -8)], 3.4, 2.6), "tail")
    d.part(_limb([(14, -50), (22, -58), (28, -62 + 8 * up)], 4, 3), "leg", far=True)
    d.part(
        _blob((-14, -6), (-15, -20), (-6, -42), (4, -56), (15, -54), (16, -38), (9, -16), (4, -2)),
        "body",
    )
    d.part(_oval(-5, -11, 10, 11), "body")
    d.part(_oval(-1, -2.5, 9, 2.8), "bib")
    d.part(_limb([(13, -46), (22, -50), (28, -54 - 8 * up)], 4, 3), "leg")
    d.head(5, -66)


def _jump(d: _Drawing) -> None:
    d.part(_limb([(-24, -28), (-38, -30), (-50, -24)], 3.4, 2.6), "tail")
    d.part(_limb([(-16, -26), (-28, -18), (-38, -16)], 5, 3), "leg", far=True)
    d.part(
        _blob((-28, -28), (-14, -37), (8, -42), (24, -44), (28, -34), (12, -26), (-10, -19),
              (-25, -20)),
        "body",
    )  # fmt: skip
    d.part(_limb([(-19, -25), (-30, -14), (-40, -9)], 6, 3), "leg", line=False)
    d.part(_limb([(20, -34), (32, -36), (42, -42)], 4, 3), "leg", line=False)
    d.head(28, -50)


POSES: dict[str, Callable[[_Drawing], None]] = {
    "sit": _sit,
    "groom": _groom,
    "loaf": _loaf,
    "sleep": _sleep,
    "walk": _walk,
    "stretch": _stretch,
    "play": _play,
    "scratch": _scratch,
    "jump": _jump,
}


@lru_cache(maxsize=200)
def draw(look: CatLook, pose: Pose) -> QImage:
    drawing = _Drawing(look, pose)
    POSES[pose.name](drawing)
    return drawing.image()

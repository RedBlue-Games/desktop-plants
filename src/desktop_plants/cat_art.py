"""The cat, posed on a simple skeleton and turned into clean pixels.

Every pose says where the same joints are, so the cat can move smoothly from any pose to any
other. Proportions follow a real house cat at the shared scale of 2 pixels per cm: about 25 cm
to the shoulder, with a head a quarter as long as its body. All poses face right.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from desktop_plants import craft, palette

WIDTH, HEIGHT = 156, 106
FOOT = (76, 100)
COATS = {  # outline, deep shadow, shadow, base, light
    "ginger": ["#602c2c", "#884b2b", "#be772b", "#de9e41", "#e8c170"],
    "cream": ["#4d2b32", "#ad7757", "#c09473", "#d7b594", "#e7d5b3"],
    "brown": ["#241527", "#4d2b32", "#7a4841", "#ad7757", "#c09473"],
    "grey": ["#202e37", "#394a50", "#577277", "#819796", "#a8b5b2"],
    "black": ["#090a14", "#10141f", "#151d28", "#202e37", "#394a50"],
    "white": ["#577277", "#819796", "#a8b5b2", "#c7cfcc", "#ebede9"],
}
WHITE = ["#577277", "#a8b5b2", "#c7cfcc", "#ebede9", "#ebede9"]
DARK = ["#241527", "#341c27", "#4d2b32", "#7a4841", "#7a4841"]
GINGER = COATS["ginger"]
SOOT = ["#10141f", "#151d28", "#202e37", "#394a50", "#577277"]
MARKINGS = {
    "plain": "Plain",
    "tabby": "Tabby",
    "socks": "Bib and socks",
    "points": "Dark points",
    "patches": "Patches",
}
EYES = {  # light, and the shade of the lid
    "green": ("#a8ca58", "#75a743"),
    "gold": ("#e8c170", "#de9e41"),
    "blue": ("#73bed3", "#4f8fba"),
    "copper": ("#da863e", "#cf573c"),
}
COLLARS = {"none": "", "red": "#a53030", "blue": "#4f8fba", "green": "#468232"}
NOSE, INNER_EAR, PUPIL, TAG = "#7a4841", "#ad7757", "#10141f", "#de9e41"

Point = tuple[float, float]


@dataclass(frozen=True)
class CatLook:
    coat: str = "grey"
    marking: str = "tabby"
    eyes: str = "green"
    collar: str = "none"


@dataclass(frozen=True)
class Pose:
    name: str
    frame: int = 0
    eyes: str = "open"  # open, wide, closed, happy
    gaze: int = 0  # -1, 0, 1: where the pupils point
    ear: bool = False  # one ear twitches
    breath: bool = False  # chest a little fuller
    before: tuple[str, int] | None = None  # moving here from this pose and frame
    step: int = 0  # how far, out of TWEENS


FRAMES = {"walk": 16, "sit": 16, "groom": 8, "play": 8, "scratch": 8, "jump": 12, "crouch": 6}
TWEENS = 6


@dataclass(frozen=True)
class Rig:
    """Where the joints are, relative to the point where the cat stands; up is negative."""

    spine: tuple[Point, ...]  # rump, hips, back, shoulders
    girth: tuple[float, ...]
    head: Point
    hind: tuple[Point, ...]  # hip, knee, heel, paw
    fore: tuple[Point, ...]  # shoulder, elbow, paw
    hind_far: tuple[Point, ...]
    fore_far: tuple[Point, ...]
    tail: tuple[Point, ...]
    turn: float = 0.5  # of the head: 0 faces the viewer, 1 looks ahead
    tail_front: float = 0.0  # 1 if the tail lies in front


def _mix(a, b, t: float):
    if isinstance(a, tuple):
        return tuple(_mix(x, y, t) for x, y in zip(a, b, strict=True))
    return a + (b - a) * t


def _between(a: Rig, b: Rig, t: float) -> Rig:
    return Rig(*(_mix(x, y, t) for x, y in zip(vars(a).values(), vars(b).values(), strict=True)))


def _change(rig: Rig, **joints) -> Rig:
    return Rig(**{**vars(rig), **joints})


def _ease(t: float) -> float:
    return t * t * (3 - 2 * t)


SIT = Rig(
    ((-12, -13), (-11, -23), (-4, -33), (4, -40)), (14, 13.5, 12, 10.5), (9, -54),
    ((-13, -14), (2, -15), (-9, -4), (3, -2.5)), ((6, -32), (6, -16), (8, -2.5)),
    ((-8, -14), (5, -14), (-4, -4), (7, -2.5)), ((11, -32), (12, -16), (14, -2.5)),
    ((-25, -6), (-18, -3), (-1, -3), (16, -3.5)), 0.35, 1,
)  # fmt: skip
STAND = Rig(
    ((-28, -32), (-18, -34), (0, -33.5), (19, -34.5)), (10.5, 12, 11, 12.5), (38, -48),
    ((-26, -34), (-20, -22), (-31, -12), (-27, -2.5)), ((22, -33), (19, -18), (22, -2.5)),
    ((-22, -34), (-16, -22), (-27, -12), (-23, -2.5)), ((26, -33), (23, -18), (26, -2.5)),
    ((-34, -36), (-45, -37), (-55, -45), (-58, -58)), 0.9,
)  # fmt: skip
LOAF = Rig(
    ((-21, -13), (-10, -16), (4, -17), (15, -17)), (13, 15.5, 15, 13), (23, -32),
    ((-20, -13), (-9, -11), (-19, -4), (-7, -3)), ((15, -10), (17, -4), (25, -3)),
    ((-16, -13), (-5, -11), (-15, -4), (-3, -3)), ((19, -10), (21, -4), (29, -3)),
    ((-31, -6), (-24, -2.5), (-10, -2.5), (3, -2.5)), 0.35, 1,
)  # fmt: skip
SLEEP = Rig(
    ((-19, -11), (-9, -15), (4, -15), (14, -12)), (12, 13.5, 13.5, 11.5), (21, -11),
    ((-18, -12), (-7, -9), (-17, -4), (-5, -3)), ((13, -8), (15, -4), (24, -3)),
    ((-14, -12), (-3, -9), (-13, -4), (-1, -3)), ((16, -8), (18, -4), (27, -3)),
    ((-29, -6), (-18, -2.5), (-1, -2.5), (13, -3)), 0.5, 1,
)  # fmt: skip
CROUCH = Rig(
    ((-24, -20), (-13, -20), (3, -16), (16, -16)), (11.5, 12.5, 11.5, 12), (30, -24),
    ((-22, -18), (-11, -13), (-24, -7), (-14, -2.5)), ((16, -11), (18, -5), (27, -2.5)),
    ((-18, -18), (-7, -13), (-20, -7), (-10, -2.5)), ((20, -11), (22, -5), (32, -2.5)),
    ((-32, -19), (-43, -12), (-53, -11), (-61, -17)), 0.8,
)  # fmt: skip
STRETCH = Rig(
    ((-26, -36), (-16, -34), (0, -23), (15, -14)), (11, 11.5, 10.5, 10.5), (31, -20),
    ((-24, -36), (-18, -23), (-30, -12), (-26, -2.5)), ((16, -11), (26, -4), (42, -2.5)),
    ((-20, -36), (-14, -23), (-26, -12), (-22, -2.5)), ((20, -11), (30, -4), (47, -2.5)),
    ((-32, -44), (-42, -52), (-42, -64), (-35, -73)), 0.6,
)  # fmt: skip
UPRIGHT = Rig(
    ((-11, -13), (-7, -25), (0, -38), (5, -49)), (13.5, 13, 11, 10), (11, -65),
    ((-10, -14), (3, -13), (-9, -5), (2, -2.5)), ((8, -48), (19, -50), (27, -56)),
    ((-6, -14), (7, -13), (-5, -5), (6, -2.5)), ((11, -48), (21, -52), (28, -58)),
    ((-20, -5), (-31, -3), (-41, -5), (-48, -11)), 0.8,
)  # fmt: skip
LEAP = _change(
    STAND, spine=((-24, -24), (-13, -30), (3, -36), (17, -43)), girth=(10.5, 11.5, 10.5, 11.5),
    head=(32, -57),
    hind=((-22, -24), (-27, -15), (-39, -12), (-47, -5)),
    hind_far=((-18, -24), (-23, -15), (-35, -12), (-42, -5)),
    fore=((19, -40), (27, -33), (35, -35)), fore_far=((22, -40), (31, -34), (39, -37)),
    tail=((-31, -24), (-42, -21), (-53, -22), (-62, -28)),
)  # fmt: skip
REACH = _change(
    LEAP, spine=((-25, -37), (-14, -39), (3, -36), (19, -35)), head=(36, -45),
    hind=((-24, -37), (-13, -30), (-25, -23), (-16, -17)),
    hind_far=((-20, -37), (-9, -30), (-21, -23), (-11, -17)),
    fore=((20, -31), (32, -25), (42, -16)), fore_far=((23, -31), (36, -26), (47, -18)),
    tail=((-33, -43), (-44, -49), (-53, -58), (-56, -68)),
)  # fmt: skip


def _sway(rig: Rig, turn: float, far: float) -> Rig:
    """The tail swings like a whip: the tip follows the root."""
    tail = tuple(
        (
            x + far * 0.3 * i * math.sin(turn - i * 0.7),
            y - far * i * (0.5 + 0.5 * math.sin(turn - i * 0.7)),
        )
        for i, (x, y) in enumerate(rig.tail)
    )
    return _change(rig, tail=tail)


def _sit(frame: int) -> Rig:
    return _sway(SIT, frame / 16 * math.tau - math.pi / 2, 3.2) if frame else SIT


def _groom(frame: int) -> Rig:
    lick = math.sin(frame / 8 * math.tau)
    return _change(
        SIT, head=(10, -50 + 1.6 * lick), fore=((7, -32), (19, -30), (16, -42 - 2.4 * lick))
    )


STANCE = 0.62  # share of a step during which a paw is on the floor
REACHES = 13  # how far a paw goes to the front and back


def _walk(frame: int) -> Rig:
    phase = frame / 16

    def paw(offset: float) -> tuple[float, float]:
        t = (phase + offset) % 1
        if t < STANCE:
            return REACHES - 2 * REACHES * t / STANCE, 0
        s = (t - STANCE) / (1 - STANCE)
        return -REACHES + 2 * REACHES * _ease(s), 6.5 * math.sin(math.pi * s)

    def hind(x: float, offset: float) -> tuple[Point, ...]:
        dx, lift = paw(offset)
        hip = (x, -34 + math.sin((phase + offset) * math.tau))
        return hip, (x + 5 + dx * 0.4, -22 - lift * 0.5), (x - 6 + dx * 0.85, -11 - lift), (
            x + dx, -2.5 - lift * 0.8,
        )  # fmt: skip

    def fore(x: float, offset: float) -> tuple[Point, ...]:
        dx, lift = paw(offset)
        shoulder = (x, -33 + math.sin((phase + offset) * math.tau))
        return shoulder, (x - 3 + dx * 0.45 + lift * 0.5, -18 - lift * 0.7), (x + dx, -2.5 - lift)

    # A cat's order: hind foot, then the front foot on the same side
    bob = math.sin(2 * phase * math.tau)
    rig = _change(
        STAND,
        spine=((-28, -32 + 0.6 * bob), (-18, -34 + 0.8 * bob), (0, -33.5), (19, -34.5 - 0.8 * bob)),
        head=(38 + 0.7 * bob, -47 - 0.7 * bob),
        hind=hind(-26, 0), fore=fore(22, 0.75),
        hind_far=hind(-22, 0.5), fore_far=fore(26, 0.25),
    )  # fmt: skip
    return _sway(rig, phase * math.tau, 1.6)


def _crouch(frame: int) -> Rig:
    """Aiming: the hips wiggle."""
    side = math.sin(frame / 6 * math.tau)
    (x, y), *rest = CROUCH.spine
    return _sway(_change(CROUCH, spine=((x, y - 1.5 * side), *rest)), frame / 6 * math.tau, 2)


def _play(frame: int) -> Rig:
    """A paw goes up, forward and down."""
    turn = frame / 8 * math.tau
    paw = (35 - 8 * math.cos(turn), -12 - 10 * math.sin(turn + 0.6))
    paw = (paw[0], min(-2.5, paw[1]))
    return _sway(_change(CROUCH, fore=((16, -12), (26, -10), paw)), turn, 2.5)


def _scratch(frame: int) -> Rig:
    pull = 7 * math.sin(frame / 8 * math.tau)
    return _change(
        UPRIGHT,
        fore=((8, -48), (18, -51 + pull / 2), (27, -57 + pull)),
        fore_far=((11, -48), (20, -51 - pull / 2), (28, -57 - pull)),
        head=(11, -65 + pull * 0.12),
    )


def _jump(frame: int) -> Rig:
    t = frame / (FRAMES["jump"] - 1)
    if t < 0.25:
        return _between(CROUCH, LEAP, _ease(t / 0.25))
    if t < 0.7:
        return _between(LEAP, REACH, _ease((t - 0.25) / 0.45))
    return _between(REACH, CROUCH, _ease((t - 0.7) / 0.3))


POSES: dict[str, Callable[[int], Rig]] = {
    "sit": _sit,
    "groom": _groom,
    "loaf": lambda frame: LOAF,
    "sleep": lambda frame: SLEEP,
    "walk": _walk,
    "stretch": lambda frame: STRETCH,
    "crouch": _crouch,
    "play": _play,
    "scratch": _scratch,
    "jump": _jump,
}


def rig(pose: Pose) -> Rig:
    found = POSES[pose.name](pose.frame)
    if pose.before:
        name, frame = pose.before
        found = _between(POSES[name](frame), found, _ease(pose.step / TWEENS))
    if pose.breath:
        rump, hips, back, shoulders = found.girth
        found = _change(found, girth=(rump, hips + 0.4, back + 0.8, shoulders + 0.4))
    return found


# Drawing


def _curve(points: tuple[Point, ...], count: int) -> list[Point]:
    """`count` spots on a smooth line through all points."""
    found, last = [], len(points) - 1
    for i in range(count):
        at = i / (count - 1) * last
        k = min(int(at), last - 1)
        t = at - k
        near = [points[min(max(n, 0), last)] for n in (k - 1, k, k + 1, k + 2)]
        spot = []
        for a, b, c, d in zip(*near, strict=True):
            turn = (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
            spot.append(b + 0.5 * (turn + (3 * b - a - 3 * c + d) * t**3))
        found.append((spot[0], spot[1]))
    return found


Spots = dict[craft.Spot, tuple[float, float]]  # how far along the part, and how much light, 0 to 1
LEVELS = 6


def _tube(points: tuple[Point, ...], girth: tuple[float, ...]) -> Spots:
    """A round shape along a line, lit from the upper left. The light is painted as smaller and
    smaller discs that move toward it."""
    count = 12 * (len(points) - 1)
    path = _curve(points, count)
    sizes = [size for size, _ in _curve(tuple((g, 0) for g in girth), count)]
    shape, light = (QImage(WIDTH, HEIGHT, QImage.Format.Format_Grayscale8) for _ in range(2))
    shape.fill(0)
    light.fill(0)
    painter = QPainter(shape)
    painter.setPen(Qt.PenStyle.NoPen)
    for i, ((x, y), size) in enumerate(zip(path, sizes, strict=True)):
        painter.setBrush(QColor(i + 1, i + 1, i + 1))
        x, y = x + FOOT[0] - size, y + FOOT[1] - size
        painter.drawEllipse(QRectF(x, y, 2 * size, 2 * size))
    painter.end()
    painter = QPainter(light)
    painter.setPen(Qt.PenStyle.NoPen)
    for level in range(1, LEVELS + 1):
        painter.setBrush(QColor(level, level, level))
        share = 1 - level / (LEVELS + 1)
        for (x, y), size in zip(path[::2], sizes[::2], strict=True):
            x += FOOT[0] - 0.42 * (1 - share) * size - share * size
            y += FOOT[1] - 0.62 * (1 - share) * size - share * size
            painter.drawEllipse(QRectF(x, y, 2 * share * size, 2 * share * size))
    painter.end()
    data, lit, line = bytes(shape.constBits()), bytes(light.constBits()), shape.bytesPerLine()
    found = {
        (x, y): ((data[y * line + x] - 1) / count, lit[y * line + x] / LEVELS)
        for y in range(HEIGHT)
        if any(data[y * line : y * line + WIDTH])
        for x in range(WIDTH)
        if data[y * line + x]
    }
    clean = craft.smooth(set(found))
    return {spot: found.get(spot, (0.5, 0.0)) for spot in clean}


def _oval(x: float, y: float, wide: float, tall: float) -> set[craft.Spot]:
    return {
        (px + FOOT[0], py + FOOT[1])
        for px in range(math.floor(x - wide), math.ceil(x + wide) + 1)
        for py in range(math.floor(y - tall), math.ceil(y + tall) + 1)
        if ((px - x) / wide) ** 2 + ((py - y) / tall) ** 2 <= 1
    }


def _tone(light: float, x: int, y: int) -> int:
    """From light to a step on the ramp. The steps mix in a checkerboard where they meet."""
    light += 0.05 if (x + y) % 2 else -0.05
    return 1 if light < 0.1 else 2 if light < 0.3 else 3 if light < 0.8 else 4


class _Drawing:
    def __init__(self, look: CatLook, pose: Pose):
        self.look, self.pose = look, pose
        self.ramp = COATS[look.coat]
        self.pixels: dict[craft.Spot, str] = {}
        self.middle = 0  # of the face

    def fur(self, zone: str, x: int, y: int, along: float, upper: bool) -> tuple[list[str], int]:
        """The ramp for a spot of fur, and how much darker its marking makes it."""
        ramp, marking = self.ramp, self.look.marking
        if marking == "tabby":
            if zone == "body":
                return ramp, int(upper and (along * 9 + 0.12 * math.sin(y * 0.5)) % 1 < 0.3)
            if zone in ("tail", "leg"):
                rings = 6 if zone == "tail" else 5
                return ramp, int(along * rings % 1 < 0.38 and 0.2 < along < 0.93)
        if marking == "socks" and (
            zone == "muzzle"
            or (zone == "body" and along > 0.8 and not upper)
            or (zone == "leg" and along > 0.72)
            or (zone == "tail" and along > 0.88)
        ):
            return WHITE, 0
        if marking == "points" and (
            zone in ("ear", "muzzle")
            or (zone == "tail" and along > 0.45)
            or (zone == "leg" and along > 0.7)
        ):
            return DARK, 0
        if marking == "patches":
            field = math.sin(along * 9 + 1.2) + (0.6 if upper else -0.5)
            if zone in ("ear", "tail"):
                return (GINGER if along < 0.5 else SOOT), 0
            if zone == "head":  # one eye in a patch
                return (GINGER if upper and x < self.middle else WHITE), 0
            if zone == "body":
                return (GINGER, 0) if field > 0.9 else (SOOT, 0) if field < -1.1 else (WHITE, 0)
            return WHITE, 0
        return ramp, 0

    def part(self, spots: Spots, zone: str, far: bool = False, join: bool = False) -> None:
        """Paint a body part over what is there. A part that joins the body has no line where the
        two meet at its root, and shares the light there."""
        for spot in craft.outline(set(spots), "", ""):
            if spot in self.pixels:
                around = ((spot[0] + dx, spot[1] + dy) for dx, dy in craft.AROUND)
                close = min(spots.get(near, (1.0, 0))[0] for near in around)
                if not (join and close < 0.25):
                    self.pixels[spot] = self.ramp[0 if self.look.coat == "black" else 1]
        for (x, y), (along, light) in spots.items():
            if join and along < 0.2 and (x, y) in self.pixels:
                continue
            ramp, darker = self.fur(zone, x, y, along, (x, y - 15) not in spots)
            tone = _tone(light - 0.3 * far, x, y)
            if zone == "body" and self.look.marking == "tabby":
                tone = min(tone, 3)  # stripes and highlights together would look like ribs
            self.pixels[x, y] = ramp[max(1, tone - darker)]

    def dots(self, color: str, *spots: tuple[float, float]) -> None:
        for x, y in spots:
            self.pixels[round(x) + FOOT[0], round(y) + FOOT[1]] = color

    def head(self, at: Point, turn: float) -> None:
        """A broad face with round cheeks, and ears that continue its sides."""
        pose, (x, y) = self.pose, (round(at[0]), round(at[1]))
        self.middle = x + FOOT[0]
        black = self.look.coat == "black"
        side = round(turn * 5)  # how far the face points ahead
        flick = 2 if pose.ear else 0
        ears = (
            ((x + 9.5, y - 14.5), (x + 6.5, y - 5), 6.4),
            ((x - 9.5 - flick, y - 14.5 + flick), (x - 6.5, y - 5), 6.8),
        )
        for tip, root, wide in ears:
            ear = _tube((root, tip), (wide, 0.8))
            self.part(ear, "ear")
            for spot, (along, _) in ear.items():
                inside = all(
                    (spot[0] + dx, spot[1] + dy) in ear for dx, dy in ((2, 0), (-2, 0), (0, -4))
                )
                if inside and along > 0.1:
                    self.pixels[spot] = "#4d2b32" if black else INNER_EAR
        face = _oval(x, y, 13, 10.4) | _oval(x + side * 0.7, y + 4, 10.4, 7)
        shaded = {}
        for px, py in craft.smooth(face):
            across, down = (px - FOOT[0] - x) / 13, (py - FOOT[1] - y) / 11
            shaded[px, py] = 0.3, 0.56 - 0.24 * across - 0.42 * down
        self.part(shaded, "head")
        x += side
        self._markings(x, y, set(shaded))
        muzzle = _oval(x + turn * 2, y + 5, 5.6, 3.6)
        for spot in muzzle:
            ramp, _ = self.fur("muzzle", *spot, 0, False)
            low = (spot[0], spot[1] + 1) not in muzzle
            self.pixels[spot] = ramp[(3 if ramp is DARK or black else 4) - low]
        self._eye(x - 8, y - 2, 5)
        self._eye(x + 3, y - 2, 5 if turn < 0.7 else 4)
        nose = x + round(turn * 2)
        soft = "#4d2b32" if black or self.look.marking == "points" else NOSE
        self.dots(soft, *((nose + dx, y + 3) for dx in (-1, 0, 1)), (nose, y + 4))
        mouth = ((0, 5), (-1, 6), (-2, 6), (1, 6), (2, 6))
        self.dots(self.ramp[0], *((nose + dx, y + dy) for dx, dy in mouth))

    def _markings(self, x: int, y: int, face: set[craft.Spot]) -> None:
        if self.look.marking == "tabby":  # the M on the forehead, and stripes on the cheeks
            dark = self.ramp[2 if self.look.coat != "grey" else 1]
            for dx, long in ((-5, 3), (-2, 4), (1, 4), (4, 3)):
                self.dots(dark, *((x + dx, y - 9 + i) for i in range(long)))
            for low, start, long in ((2, -12, 4), (5, -11, 3), (2, 11, 3), (5, 10, 2)):
                spots = [(x + start + i, y + low) for i in range(long)]
                self.dots(dark, *(p for p in spots if (p[0] + FOOT[0], p[1] + FOOT[1]) in face))
        elif self.look.marking == "points":  # a dark mask that thins out toward the cheeks
            for px, py in _oval(x, y + 1.5, 9.5, 7.5) & face:
                core = ((px - FOOT[0] - x) / 7.5) ** 2 + ((py - FOOT[1] - y - 2) / 6) ** 2 < 1
                if core or (px + py) % 2:
                    self.pixels[px, py] = DARK[3 if py - FOOT[1] < y else 2]

    def _eye(self, x: int, y: int, wide: int) -> None:
        """An almond with a dark rim, a lighter lower half and a glint."""
        dark = self.look.coat == "black" or self.look.marking == "points"
        rim = "#090a14" if dark else self.ramp[0]
        shut = self.pose.eyes in ("closed", "happy")
        if shut:
            up = self.pose.eyes == "happy"
            lid = "#577277" if self.look.coat == "black" else rim
            row = [(i, 2 if (i in (0, wide - 1)) == up else 1 if up else 3) for i in range(wide)]
            self.dots(lid, *((x + dx, y + dy) for dx, dy in row))
            return
        iris, deep = EYES[self.look.eyes]
        self.dots(rim, *((x + i, y - 1) for i in range(wide)), (x - 1, y), (x + wide, y))
        self.dots(rim, (x - 1, y + 1), (x + wide, y + 1), *((x + i, y + 3) for i in range(1, wide)))
        for dy, first, last in ((0, 0, wide), (1, 0, wide), (2, 1, wide - 1)):
            self.dots(deep if dy == 0 else iris, *((x + i, y + dy) for i in range(first, last)))
        gaze = self.pose.gaze
        middle = x + wide // 2 + gaze
        self.dots(PUPIL, *((middle, y + dy) for dy in range(3)))
        if self.pose.eyes == "wide":
            self.dots(PUPIL, *((middle + d, y + dy) for d in (-1, 1) for dy in range(2)))
        self.dots("#ebede9", (middle - 1, y))

    def cat(self, r: Rig) -> None:
        legs = {"hind": (8, 7, 3.9, 3.6), "fore": (6.5, 4.9, 3.8)}
        tail = _tube(r.tail, (4.2, 4.2, 3.9, 3))
        self.part(_tube(r.fore_far, legs["fore"]), "leg", far=True)
        self.part(_tube(r.hind_far, legs["hind"]), "leg", far=True)
        if r.tail_front < 0.5:
            self.part(tail, "tail")
        chest, head = r.spine[-1], r.head
        neck = _mix(chest, head, 0.55)
        body = _tube((*r.spine, neck, head), (*r.girth, 9.5, 8.5))
        self.part(body, "body")
        self.part(_tube(r.hind, (10.5, *legs["hind"][1:])), "leg", join=True)
        self.part(_tube(r.fore, legs["fore"]), "leg", join=True)
        if r.tail_front >= 0.5:
            self.part(tail, "tail")
        if self.look.collar != "none":
            x, y = neck
            band = ((x - 9, y - 1), (x + 1, y + 4), (x + 9, y + 1))
            across = _tube(band, (1.4, 1.4, 1.4))
            for spot in across:
                if spot in body:
                    self.pixels[spot] = COLLARS[self.look.collar]
            self.dots(TAG, *((neck[0] + 1 + i, neck[1] + 6 + k) for i in (0, 1) for k in (0, 1)))
        self.head(head, r.turn)

    def image(self) -> QImage:
        image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
        image.fill(0)
        edge = craft.outline(set(self.pixels), self.ramp[0], self.ramp[0])
        for (x, y), color in {**edge, **self.pixels}.items():
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                image.setPixel(x, y, palette.argb(color))
        return image


@lru_cache(maxsize=300)
def draw(look: CatLook, pose: Pose) -> QImage:
    drawing = _Drawing(look, pose)
    drawing.cat(rig(pose))
    return drawing.image()

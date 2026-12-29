"""Room backgrounds, shown as the Windows wallpaper so desktop icons stay usable.

Rooms use the same scale as everything else (2 art pixels are 1 cm) and all have a floor,
so furniture and pots have something to stand on. They keep to calm, low-contrast colors.
Windows are part of a room. They all look out on the same view, so there is one sun or moon,
and the light in the room follows the time of day.
"""

import math
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter, QRegion

from desktop_plants import palette

SUPPORTED = sys.platform == "win32"
FILE_NAME = "background.png"
FLOOR = 44  # art pixels of floor that stay visible above the taskbar
SKIRTING = 16


SKIES = {  # top to bottom, then hills from far to near
    "dawn": (["#a4dddb", "#c7cfcc", "#e7d5b3", "#e8c170"], ["#a8b5b2", "#819796", "#577277"]),
    "day": (["#73bed3", "#a4dddb", "#a4dddb", "#c7cfcc"], ["#a8b5b2", "#819796", "#577277"]),
    "dusk": (["#3c5e8b", "#ad7757", "#da863e", "#e8c170"], ["#7a4841", "#4d2b32", "#341c27"]),
    "night": (["#172038", "#172038", "#253a5e", "#253a5e"], ["#202e37", "#151d28", "#10141f"]),
}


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


class Scene:
    def __init__(self, width: int, height: int, floor: int, sky: str):
        self.width, self.height, self.floor, self.sky = width, height, floor, sky
        self.evening = sky in ("dusk", "night")
        self.image = QImage(width, height, QImage.Format.Format_RGB32)
        self.painter = QPainter(self.image)
        self.rng = random.Random(11)

    def fill(self, x: float, y: float, width: float, height: float, color: str) -> None:
        area = (round(x), round(y), round(width), round(height))
        self.painter.fillRect(*area, palette.color(color))

    def disc(self, x: float, y: float, wide: float, tall: float, color: str) -> None:
        for dy in range(-int(tall), int(tall) + 1):
            half = round(wide * math.sqrt(max(0, 1 - (dy / (tall + 0.5)) ** 2)))
            self.fill(round(x) - half, y + dy, 2 * half + 1, 1, color)

    def wall(self, shades: list[str], lamps: list[tuple[float, float]]) -> None:
        """Shades from bright to dark. After sunset the lamps leave pools of light."""
        self.fill(0, 0, self.width, self.floor, shades[2 if self.evening else 0])
        if self.evening:
            for grow, color in ((1.0, shades[1]), (0.6, shades[0])):
                for x, y in lamps:
                    self.disc(x, y + 12, 120 * grow, 96 * grow, color)

    def sconce(self, x: float, y: float) -> None:
        """A small wall lamp."""
        glow = "#e8c170" if self.evening else "#e7d5b3"
        x, y = round(x), round(y)
        self.fill(x - 1, y + 2, 3, 18, "#ad7757")
        self.fill(x - 4, y + 19, 9, 3, "#7a4841")
        for row in range(15):
            half = 5 + row // 3
            self.fill(x - half - 1, y - 12 + row, 2 * half + 3, 1, "#7a4841")
            self.fill(x - half, y - 12 + row, 2 * half + 1, 1, glow)
            self.fill(x - half, y - 12 + row, 3, 1, "#ebede9")
        self.fill(x - 10, y + 3, 21, 1, "#7a4841")

    def fairy_lights(self, y: int) -> None:
        """A string of small lights along the top of the wall."""
        span = 118
        for i, left in enumerate(range(-20, self.width, span)):
            for x in range(span):
                sag = 20 * (1 - ((x - span / 2) / (span / 2)) ** 2)
                self.fill(left + x, y + sag, 1, 1, "#4d2b32")
                if x % 20 == 10:
                    bulb = ("#e8c170", "#da863e", "#e7d5b3")[(i + x // 20) % 3]
                    if self.evening:
                        self.disc(left + x, y + sag + 4, 5, 5, "#c09473")
                    self.fill(left + x - 1, y + sag + 1, 3, 1, "#4d2b32")
                    self.fill(left + x - 1, y + sag + 2, 3, 4, bulb)
                    self.fill(left + x - 1, y + sag + 2, 1, 2, "#ebede9")

    def picture(self, x: float, y: float, wide: int, tall: int, plant: bool) -> None:
        """A framed print: a pressed fern, or hills."""
        x, y = round(x), round(y)
        self.fill(x, y, wide, tall, "#4d2b32")
        self.fill(x + 1, y + 1, wide - 2, tall - 2, "#ad7757")
        self.fill(x + 3, y + 3, wide - 6, tall - 6, "#e7d5b3")
        middle = x + wide // 2
        if plant:
            self.fill(middle, y + 8, 1, tall - 16, "#577277")
            for row in range(0, tall - 20, 4):
                reach = round(2 + 8 * math.sin(math.pi * (row + 5) / (tall - 10)))
                for k in range(reach):
                    self.fill(middle + 1 + k, y + 11 + row - k // 2, 1, 2, "#577277")
                    self.fill(middle - 1 - k, y + 11 + row - k // 2, 1, 2, "#819796")
        else:
            self.fill(x + 5, y + 5, wide - 10, tall - 10, "#c7cfcc")
            self.disc(x + wide * 0.65, y + tall * 0.36, 4, 4, "#de9e41")
            for k in range(wide - 10):
                self.fill(
                    x + 5 + k, y + tall * 0.62 + 3 * math.sin(k / 6), 1, tall * 0.2, "#819796"
                )
                self.fill(x + 5 + k, y + tall * 0.74 + 2 * math.sin(k / 5 + 2), 1, 6, "#577277")
            self.fill(x + 5, y + tall - 6, wide - 10, 1, "#e7d5b3")

    def rug(self, x: float, wide: int, colors: list[str]) -> None:
        """Lies on the floor, drawn in perspective: wider toward the front."""
        top = self.floor + 14
        for row in range(20):
            half = wide / 2 + row * 0.9
            color = colors[1] if row in (3, 4, 15, 16) else colors[0]
            self.fill(x - half, top + row, 2 * half, 1, color)
            for k in range(-wide // 2 + 12, wide // 2 - 6, 14):  # small diamonds
                size = 3 - abs(row - 10)
                if size > 0:
                    self.fill(x + k - size + 1, top + row, 2 * size, 1, colors[1])
            if row % 2:
                self.fill(x - half - 3, top + row, 3, 1, "#e7d5b3")
                self.fill(x + half, top + row, 3, 1, "#e7d5b3")
        half = wide / 2 + 18
        self.fill(x - half, top + 20, 2 * half, 1, colors[2])

    def view(self, openings: list[Opening], bars: int = 2, leafy: bool = False) -> None:
        """What is outside. Drawn once for the whole wall and only seen through the glass."""
        colors, ridges = SKIES[self.sky]
        region = QRegion()
        for o in openings:
            region += QRect(o.left, o.top, o.width, o.height)
        self.painter.setClipRegion(region)
        top = min(o.top for o in openings)
        tall = max(o.top + o.height for o in openings) - top
        for i, color in enumerate(colors):
            self.fill(0, top + i * tall * 0.62 / len(colors), self.width, tall, color)
        # Sun or moon in the upper part of the first window, clear of its bars
        first = openings[0]
        # (the middle of a pane)
        x = first.left + first.width * (0.5 + (bars > 2)) / bars
        y = first.top + first.height * 0.2
        if self.sky == "night":
            for _ in range(self.width // 5):
                star = self.rng.randrange(self.width), top + self.rng.randrange(tall // 2)
                self.fill(*star, 1, 1, self.rng.choice(["#e7d5b3", "#819796"]))
            self.disc(x, y, 9, 9, "#e7d5b3")
            self.disc(x + 4, y - 2, 8, 8, colors[0])
        elif self.sky == "day":
            for k in range(self.width // 110 + 1):  # soft clouds
                cx, cy = k * 110 + 20, top + tall * (0.14 + 0.1 * (k % 3))
                for dx, wide in ((0, 16), (14, 13), (-13, 10)):
                    self.disc(cx + dx, cy - (4 if dx == 0 else 0), wide, 6, "#ebede9")
        else:
            self.disc(x, y + tall * 0.2, 11, 11, "#ebede9" if self.sky == "dawn" else "#e8c170")
        for i, color in enumerate(ridges):
            base = top + tall * (0.52 + 0.13 * i)
            a, b = self.rng.uniform(0, 6), self.rng.uniform(0, 6)
            for x in range(self.width):
                wave = math.sin(x / (64 - 9 * i) + a) * 8 + math.sin(x / (23 - 3 * i) + b) * 3
                self.fill(x, base + wave, 1, tall, color)
        if leafy:
            for base, high, color in ((1.0, 0.5, ridges[1]), (1.02, 0.3, ridges[2])):
                _foliage(self, top + tall * base, tall * high, color, self.width // 18)
        self.painter.setClipping(False)

    def window(self, o: Opening, frame: list[str], curtain: list[str], bars: int = 2) -> None:
        """Frame, glazing bars, a sill to put plants on, and curtains."""
        light, dark = frame
        for edge, color in ((6, dark), (5, light)):
            for x, y, wide, tall in (
                (o.left - edge, o.top - edge, o.width + 2 * edge, edge),
                (o.left - edge, o.top, edge, o.height),
                (o.left + o.width, o.top, edge, o.height),
            ):
                self.fill(x, y, wide, tall, color)
        for i in range(1, bars):
            x = o.left + o.width * i // bars
            self.fill(x - 2, o.top, 4, o.height, light)
            self.fill(x + 2, o.top, 1, o.height, dark)
        y = o.top + o.height * 2 // 5
        self.fill(o.left, y, o.width, 3, light)
        self.fill(o.left, y + 3, o.width, 1, dark)
        self.fill(o.left - 14, o.sill - 5, o.width + 28, 9, dark)
        self.fill(o.left - 13, o.sill - 5, o.width + 26, 7, light)
        self.fill(o.left - 13, o.sill, o.width + 26, 1, dark)
        if not curtain:
            return
        rod = o.top - 14
        self.fill(o.left - 34, rod, o.width + 68, 3, "#7a4841")
        self.fill(o.left - 34, rod, o.width + 68, 1, "#ad7757")
        for x in (o.left - 37, o.left + o.width + 33):
            self.disc(x + 1, rod + 1, 3, 3, "#7a4841")
        long = o.height + 34
        for side in (-1, 1):
            for row in range(long):
                t = row / long
                # Gathered by a band two thirds down
                wide = 30 - 13 * math.exp(-(((t - 0.62) / 0.2) ** 2))
                outer = o.left - 30 if side < 0 else o.left + o.width + 30
                for k in range(round(wide)):
                    fold = (k * 30 / wide) % 10
                    tone = 0 if fold < 4 else 1 if fold < 7 else 2
                    x = outer + k if side < 0 else outer - k - 1
                    self.fill(x, rod + 3 + row, 1, 1, curtain[tone])
                edge = outer + round(wide) if side < 0 else outer - round(wide) - 1
                self.fill(edge, rod + 3 + row, 1, 1, curtain[3])
            band = rod + 3 + round(long * 0.62)
            x = o.left - 30 if side < 0 else o.left + o.width + 12
            self.fill(x, band, 18, 4, curtain[3])

    def skirting(self, light: str, dark: str) -> None:
        top = self.floor - SKIRTING
        self.fill(0, top, self.width, SKIRTING, light)
        self.fill(0, top - 1, self.width, 1, dark)
        self.fill(0, top + 3, self.width, 1, dark)
        self.fill(0, self.floor - 1, self.width, 1, dark)

    def boards(self, base: str, line: str, light: str) -> None:
        """Wooden floorboards, wider the closer they are."""
        self.fill(0, self.floor, self.width, self.height, base)
        y, row = self.floor, 0
        while y < self.height:
            tall = 9 + row * 3
            self.fill(0, y, self.width, 1, line)
            self.fill(0, y + 1, self.width, 1, light)
            for x in range((row * 97) % 190, self.width, 190):
                self.fill(x, y, 1, tall, line)
            y, row = y + tall, row + 1

    def wood_floor(self) -> None:
        if self.evening:
            self.boards("#7a4841", "#4d2b32", "#ad7757")
        else:
            self.boards("#ad7757", "#7a4841", "#c09473")


def openings(name: str, width: int, floor: int) -> list[Opening]:
    """Where a room has windows, so that plants and the cat can use the sills."""
    tall = min(170, round(floor * 0.42))
    sill = floor - min(170, round(floor * 0.42))
    top = sill - 5 - tall
    if name == "greenhouse":
        knee = floor - 62
        return [Opening(0, 0, width, knee - 5)]
    if name in ("morning", "night"):
        return [Opening(round(width * 0.1), top, round(width * 0.42), tall)]
    if name == "brick":
        spots, wide = (0.1, 0.56), 190
    else:
        spots, wide = (0.14, 0.62), 132
    wide = min(wide, round(width * 0.26))
    return [Opening(round(width * x), top, wide, tall) for x in spots]


def _lamps(s: Scene, *spots: float) -> list[tuple[float, float]]:
    return [(s.width * x, s.floor * 0.4) for x in spots]


RED = ["#a53030", "#a53030", "#752438", "#411d31"]
CREAM = ["#ebede9", "#e7d5b3", "#d7b594", "#c09473"]
BLUE = ["#4f8fba", "#3c5e8b", "#3c5e8b", "#253a5e"]


def _plaster(s: Scene) -> None:
    lamps = _lamps(s, 0.47, 0.9)
    s.wall(["#e7d5b3", "#d7b594", "#c09473"], lamps)
    glass = openings("plaster", s.width, s.floor)
    s.view(glass)
    for o in glass:
        s.window(o, ["#ebede9", "#ad7757"], RED)
    s.picture(s.width * 0.375, s.floor * 0.3, 40, 52, True)
    s.picture(s.width * 0.52, s.floor * 0.34, 54, 40, False)
    for lamp in lamps:
        s.sconce(*lamp)
    s.fairy_lights(6)
    s.skirting("#ebede9", "#c09473")
    s.wood_floor()
    s.rug(s.width * 0.42, 260, ["#a53030", "#de9e41", "#411d31"])


def _striped(s: Scene) -> None:
    lamps = _lamps(s, 0.47, 0.9)
    s.wall(["#a8b5b2" if s.evening else "#c7cfcc", "#819796", "#577277"], lamps)
    glass = openings("striped", s.width, s.floor)
    for x in range(0, s.width, 32):  # narrow stripes leave the wall calm
        s.fill(x, 0, 2, s.floor, "#394a50" if s.evening else "#a8b5b2")
        s.fill(x + 5, 0, 1, s.floor, "#394a50" if s.evening else "#a8b5b2")
    s.view(glass)
    for o in glass:
        s.window(o, ["#ebede9", "#577277"], CREAM)
    s.picture(s.width * 0.375, s.floor * 0.3, 40, 52, True)
    s.picture(s.width * 0.52, s.floor * 0.34, 54, 40, False)
    for lamp in lamps:
        s.sconce(*lamp)
    rail = s.floor - 72
    panel, line = ("#a8b5b2", "#577277") if s.evening else ("#ebede9", "#a8b5b2")
    s.fill(0, rail, s.width, 72, panel)
    s.fill(0, rail, s.width, 1, line)
    s.fill(0, rail + 5, s.width, 1, line)
    for x in range(0, s.width, 24):
        s.fill(x, rail + 6, 1, 66, line)
    s.skirting(panel, line)
    s.wood_floor()
    s.rug(s.width * 0.42, 260, ["#3c5e8b", "#c7cfcc", "#172038"])


def _brick(s: Scene) -> None:
    lamps = _lamps(s, 0.46, 0.9)
    s.wall(["#e7d5b3" if s.evening else "#ebede9", "#d7b594", "#c09473"], lamps)
    # Only the joints and a few darker bricks, on top of the light on the wall
    joint = "#ad7757" if s.evening else "#c7cfcc"
    for row, y in enumerate(range(0, s.floor, 15)):
        s.fill(0, y, s.width, 1, joint)
        for x in range(-22 * (row % 2), s.width, 44):
            s.fill(x, y, 1, 15, joint)
    glass = openings("brick", s.width, s.floor)
    s.view(glass, bars=4)
    for o in glass:
        s.window(o, ["#394a50", "#151d28"], [], bars=4)
    s.picture(s.width * 0.385, s.floor * 0.3, 40, 52, True)
    for lamp in lamps:
        s.sconce(*lamp)
    s.fairy_lights(6)
    s.skirting("#c7cfcc", "#819796")
    s.wood_floor()
    s.rug(s.width * 0.4, 260, ["#468232", "#e7d5b3", "#19332d"])


def _foliage(s: Scene, base: float, tall: float, color: str, count: int) -> None:
    for _ in range(count):
        x, height = s.rng.randrange(s.width), s.rng.uniform(0.4, 1) * tall
        lean, wide = s.rng.uniform(-0.6, 0.6), s.rng.uniform(8, 16)
        for i in range(int(height)):
            t = i / height
            half = wide * math.sin(math.pi * min(1, t * 0.95 + 0.05)) ** 0.8
            s.fill(x + lean * i * t - half, base - i, 2 * half + 1, 1, color)


def _greenhouse(s: Scene) -> None:
    glass = openings("greenhouse", s.width, s.floor)
    knee = glass[0].sill
    s.view(glass, leafy=True)
    bar, edge = ("#819796", "#202e37") if s.evening else ("#ebede9", "#577277")
    for x in range(-40, s.width, 128):
        s.fill(x, 0, 6, knee, bar)
        s.fill(x + 6, 0, 1, knee, edge)
    for y in range(knee - 170, -170, -170):
        s.fill(0, y, s.width, 4, bar)
        s.fill(0, y + 4, s.width, 1, edge)
    tones = ["#7a4841", "#4d2b32"] if s.evening else ["#ad7757", "#c09473"]
    s.fill(0, knee, s.width, s.floor - knee, tones[1])
    for row, y in enumerate(range(knee + 4, s.floor, 15)):
        for x in range(-22 * (row % 2), s.width, 44):
            s.fill(x, y, 42, min(13, s.floor - y), tones[0])
    s.fill(0, knee - 5, s.width, 9, edge)  # a ledge all along the glass
    s.fill(0, knee - 5, s.width, 7, bar)
    s.fairy_lights(6)
    stone, joint = ("#577277", "#394a50") if s.evening else ("#a8b5b2", "#819796")
    s.fill(0, s.floor, s.width, s.height, stone)
    for row, y in enumerate(range(s.floor, s.height, 17)):
        s.fill(0, y, s.width, 1, joint)
        for x in range(row % 2 * 32, s.width, 64):
            s.fill(x, y, 1, 17, joint)
    s.rug(s.width * 0.5, 220, ["#c09473", "#7a4841", "#4d2b32"])


def _cabin(s: Scene, name: str, shades: list[str], line: str, frame: list[str], cloth) -> None:
    lamps = _lamps(s, 0.64, 0.95)
    s.wall(shades, lamps)
    for x in range(0, s.width, 28):
        s.fill(x, 0, 1, s.floor, line)
    glass = openings(name, s.width, s.floor)
    s.view(glass, bars=3)
    for o in glass:
        s.window(o, frame, cloth, bars=3)
    s.picture(s.width * 0.71, s.floor * 0.3, 54, 40, False)
    s.picture(s.width * 0.82, s.floor * 0.27, 40, 52, True)
    for lamp in lamps:
        s.sconce(*lamp)
    s.fairy_lights(6)
    s.skirting(shades[1], line)
    s.wood_floor()


def _morning(s: Scene) -> None:
    line = "#7a4841" if s.evening else "#c09473"
    shades = ["#d7b594", "#c09473", "#ad7757"]
    _cabin(s, "morning", shades, line, ["#ebede9", "#7a4841"], CREAM)
    s.rug(s.width * 0.32, 280, ["#a53030", "#e7d5b3", "#411d31"])


def _night(s: Scene) -> None:
    s.evening = True  # always lamplight in here
    shades = ["#7a4841", "#4d2b32", "#341c27"]
    _cabin(s, "night", shades, "#241527", ["#c09473", "#241527"], BLUE)
    s.rug(s.width * 0.32, 280, ["#3c5e8b", "#de9e41", "#172038"])


SCENES: dict[str, tuple[str, Callable[[Scene], None]]] = {
    "plaster": ("Living room", _plaster),
    "striped": ("Reading room", _striped),
    "brick": ("Brick loft", _brick),
    "greenhouse": ("Greenhouse", _greenhouse),
    "morning": ("Forest cabin", _morning),
    "night": ("Snug den", _night),
}


def draw(name: str, width: int, height: int, floor: int, sky: str = "day") -> QImage:
    """`floor` is the height, from the top, where the wall meets the floor."""
    scene = Scene(width, height, floor, sky)
    SCENES[name][1](scene)
    scene.painter.end()
    return scene.image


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
    name: str, folder: Path, width: int, height: int, pixel: int, covered: int, sky: str
) -> bool:
    """Draw a room for a screen of this many real pixels and make it the wallpaper."""
    floor = floor_line(height, covered, pixel)
    small = draw(name, math.ceil(width / pixel), math.ceil(height / pixel), floor, sky)
    path = (folder / FILE_NAME).resolve()
    image = small.scaled(small.width() * pixel, small.height() * pixel).copy(0, 0, width, height)
    return image.save(str(path)) and set_wallpaper(str(path))

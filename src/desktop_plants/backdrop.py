"""Room backgrounds, shown as the Windows wallpaper so desktop icons stay usable.

Rooms use the same scale as everything else (2 art pixels are 1 cm) and all have a floor,
so furniture and pots have something to stand on. They keep to calm, low-contrast colors.
"""

import math
import random
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter

from desktop_plants import palette

SUPPORTED = sys.platform == "win32"
FILE_NAME = "background.png"
FLOOR = 44  # art pixels of floor that stay visible above the taskbar
SKIRTING = 16


class Scene:
    def __init__(self, width: int, height: int, floor: int):
        self.width, self.height, self.floor = width, height, floor
        self.image = QImage(width, height, QImage.Format.Format_RGB32)
        self.painter = QPainter(self.image)
        self.rng = random.Random(11)

    def fill(self, x: float, y: float, width: float, height: float, color: str) -> None:
        area = (round(x), round(y), round(width), round(height))
        self.painter.fillRect(*area, palette.color(color))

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

    def bricks(self, top: int, bottom: int, tones: list[str], mortar: str) -> None:
        """Real bricks: 21 x 6.5 cm with a 1 cm joint."""
        self.fill(0, top, self.width, bottom - top, mortar)
        for row, y in enumerate(range(top, bottom, 15)):
            for x in range(-22 * (row % 2), self.width, 44):
                tall = min(13, bottom - y)
                self.fill(x, y, 42, tall, self.rng.choice(tones))

    def panels(self, base: str, line: str, light: str) -> None:
        """Vertical wall boards."""
        self.fill(0, 0, self.width, self.floor, base)
        for x in range(0, self.width, 28):
            self.fill(x, 0, 1, self.floor, line)
            self.fill(x + 1, 0, 1, self.floor, light)


def _plaster(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, "#e7d5b3")
    for _ in range(s.width * s.floor // 900):
        s.fill(s.rng.randrange(s.width), s.rng.randrange(s.floor), 3, 1, "#d7b594")
    s.skirting("#ebede9", "#c09473")
    s.boards("#ad7757", "#7a4841", "#c09473")


def _striped(s: Scene) -> None:
    s.fill(0, 0, s.width, s.floor, "#a8b5b2")
    for x in range(0, s.width, 32):
        s.fill(x, 0, 16, s.floor, "#c7cfcc")
    rail = s.floor - 100  # a chair rail at 50 cm
    s.fill(0, rail, s.width, 100, "#ebede9")
    s.fill(0, rail, s.width, 1, "#819796")
    s.fill(0, rail + 6, s.width, 1, "#a8b5b2")
    for x in range(10, s.width, 76):
        for left, top, wide, tall in ((0, 0, 60, 1), (0, 0, 1, 62), (0, 61, 60, 1), (59, 0, 1, 62)):
            s.fill(x + left, rail + 14 + top, wide, tall, "#a8b5b2")
    s.skirting("#ebede9", "#a8b5b2")
    s.boards("#ad7757", "#7a4841", "#c09473")


def _brick(s: Scene) -> None:
    s.bricks(0, s.floor, ["#ebede9", "#ebede9", "#c7cfcc"], "#a8b5b2")
    s.skirting("#ebede9", "#819796")
    s.boards("#c09473", "#7a4841", "#d7b594")


def _foliage(s: Scene, base: float, tall: float, color: str, count: int) -> None:
    for _ in range(count):
        x, height = s.rng.randrange(s.width), s.rng.uniform(0.4, 1) * tall
        lean, wide = s.rng.uniform(-0.6, 0.6), s.rng.uniform(8, 16)
        for i in range(int(height)):
            t = i / height
            half = wide * math.sin(math.pi * min(1, t * 0.95 + 0.05)) ** 0.8
            s.fill(x + lean * i * t - half, base - i, 2 * half + 1, 1, color)


def _greenhouse(s: Scene) -> None:
    knee = s.floor - 62
    s.fill(0, 0, s.width, knee, "#c7cfcc")
    s.fill(0, 0, s.width, knee * 0.4, "#ebede9")
    # Misted glass: what grows outside stays pale, so the player's plants stand out
    _foliage(s, knee, s.floor * 0.5, "#a8b5b2", s.width // 14)
    _foliage(s, knee, s.floor * 0.28, "#819796", s.width // 16)
    for x in range(0, s.width, 96):
        s.fill(x, 0, 5, knee, "#ebede9")
        s.fill(x + 5, 0, 1, knee, "#577277")
    for y in range(knee - 130, -130, -130):
        s.fill(0, y, s.width, 4, "#ebede9")
        s.fill(0, y + 4, s.width, 1, "#577277")
    s.bricks(knee, s.floor, ["#c09473", "#ad7757", "#c09473"], "#d7b594")
    s.fill(0, knee - 6, s.width, 7, "#ebede9")
    s.fill(0, knee + 1, s.width, 1, "#7a4841")
    s.fill(0, s.floor, s.width, s.height, "#a8b5b2")  # stone tiles
    for row, y in enumerate(range(s.floor, s.height, 17)):
        s.fill(0, y, s.width, 1, "#577277")
        for x in range(row % 2 * 32, s.width, 64):
            s.fill(x, y, 1, 17, "#819796")


def _view(s: Scene, sky: list[str], ridges: list[str], sun: str, frame: list[str]) -> QRect:
    """A wide window over hills. Returns the glass area."""
    view = QRect(
        round(s.width * 0.07), round(s.floor * 0.1), round(s.width * 0.5), round(s.floor * 0.5)
    )
    left, top, wide, tall = view.getRect()
    s.fill(left - 9, top - 9, wide + 18, tall + 18, frame[0])
    s.fill(left - 8, top - 8, wide + 16, tall + 16, frame[1])
    s.fill(left - 1, top - 1, wide + 2, tall + 2, frame[0])
    s.painter.setClipRect(view)
    for i, color in enumerate(sky):
        s.fill(left, top + i * tall * 0.7 / len(sky), wide, tall, color)
    radius = 13
    for dy in range(-radius, radius + 1):
        half = math.sqrt(radius**2 - dy * dy)
        s.fill(left + wide * 0.3 - half, top + tall * 0.27 + dy, 2 * half, 1, sun)
    for i, color in enumerate(ridges):
        base = top + tall * (0.5 + 0.14 * i)
        a, b = s.rng.uniform(0, 6), s.rng.uniform(0, 6)
        for x in range(left, left + wide):
            wave = math.sin(x / (60 - 8 * i) + a) * 9 + math.sin(x / (21 - 2 * i) + b) * 3
            s.fill(x, base + wave, 1, tall, color)
    return view


def _window_bars(s: Scene, view: QRect, frame: list[str]) -> None:
    s.painter.setClipping(False)
    left, top, wide, tall = view.getRect()
    for i in (1, 2):
        s.fill(left + wide * i / 3 - 2, top, 5, tall, frame[1])
        s.fill(left + wide * i / 3 + 3, top, 1, tall, frame[0])
    s.fill(left - 14, top + tall + 8, wide + 28, 6, frame[1])
    s.fill(left - 14, top + tall + 14, wide + 28, 1, frame[0])


def _morning(s: Scene) -> None:
    s.panels("#d7b594", "#c09473", "#e7d5b3")
    frame = ["#7a4841", "#ebede9"]
    sky = ["#a4dddb", "#c7cfcc", "#e7d5b3"]
    view = _view(s, sky, ["#a8b5b2", "#819796", "#577277"], "#ebede9", frame)
    _window_bars(s, view, frame)
    s.skirting("#ebede9", "#ad7757")
    s.boards("#ad7757", "#7a4841", "#c09473")


def _night(s: Scene) -> None:
    s.panels("#394a50", "#202e37", "#394a50")
    frame = ["#151d28", "#577277"]
    view = _view(s, ["#172038", "#253a5e"], ["#202e37", "#151d28", "#10141f"], "#e7d5b3", frame)
    for _ in range(70):
        x = view.left() + s.rng.randrange(view.width())
        y = view.top() + s.rng.randrange(max(1, round(view.height() * 0.42)))
        s.fill(x, y, 1, 1, s.rng.choice(["#e7d5b3", "#819796"]))
    _window_bars(s, view, frame)
    s.skirting("#577277", "#202e37")
    s.boards("#4d2b32", "#241527", "#7a4841")


SCENES: dict[str, tuple[str, Callable[[Scene], None]]] = {
    "plaster": ("Warm plaster", _plaster),
    "striped": ("Striped wallpaper", _striped),
    "brick": ("White brick", _brick),
    "greenhouse": ("Greenhouse", _greenhouse),
    "morning": ("Morning cabin", _morning),
    "night": ("Night cabin", _night),
}


def draw(name: str, width: int, height: int, floor: int) -> QImage:
    """`floor` is the height, from the top, where the wall meets the floor."""
    scene = Scene(width, height, floor)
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


def show(name: str, folder: Path, width: int, height: int, pixel: int, covered: int) -> bool:
    """Draw a room for a screen of this many real pixels and make it the wallpaper.

    `covered` is how many of them the taskbar hides at the bottom.
    """
    art_height = math.ceil(height / pixel)
    floor = round((height - covered) / pixel) - FLOOR
    small = draw(name, math.ceil(width / pixel), art_height, floor)
    path = (folder / FILE_NAME).resolve()
    image = small.scaled(small.width() * pixel, small.height() * pixel).copy(0, 0, width, height)
    return image.save(str(path)) and set_wallpaper(str(path))

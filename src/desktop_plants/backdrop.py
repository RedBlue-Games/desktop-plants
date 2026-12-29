"""Pixel-art backgrounds, shown as the Windows wallpaper so desktop icons stay usable."""

import math
import random
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QColor, QImage, QPainter

SUPPORTED = sys.platform == "win32"
FILE_NAME = "background.png"


class Scene:
    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.image = QImage(width, height, QImage.Format.Format_RGB32)
        self.painter = QPainter(self.image)
        self.rng = random.Random(11)

    def fill(self, x: float, y: float, width: float, height: float, color: str) -> None:
        self.painter.fillRect(round(x), round(y), round(width), round(height), QColor(color))

    def bands(self, colors: list[str], bottom: int) -> None:
        """A sky of flat bands with a dithered edge between them."""
        step = bottom / len(colors)
        for i, color in enumerate(colors):
            self.fill(0, i * step, self.width, step + 1, color)
            if i:
                for row in range(3):
                    for x in range(row % 2, self.width, 2 + 2 * row):
                        self.fill(x, i * step - 1 - row, 1, 1, color)

    def floor(self, top: int) -> None:
        """Wooden floorboards behind a skirting board."""
        self.fill(0, top - 10, self.width, 10, "#efe4cc")
        self.fill(0, top - 10, self.width, 1, "#fffaf0")
        self.fill(0, top - 2, self.width, 2, "#b9a988")
        self.fill(0, top, self.width, self.height - top, "#a87450")
        y, row = top, 0
        while y < self.height:
            tall = 6 + row * 2
            self.fill(0, y, self.width, 1, "#7d5238")
            self.fill(0, y + 1, self.width, 1, "#bd8a63")
            for x in range((row * 53) % 90, self.width, 90):
                self.fill(x, y, 1, tall, "#7d5238")
            for _ in range(self.width // 40):
                self.fill(
                    self.rng.randrange(self.width), y + self.rng.randrange(2, tall), 9, 1, "#9b6846"
                )
            y, row = y + tall, row + 1


def _plaster(s: Scene) -> None:
    floor = s.height * 9 // 10
    s.fill(0, 0, s.width, floor, "#e3c9a8")
    for _ in range(s.width * floor // 260):
        x, y = s.rng.randrange(s.width), s.rng.randrange(floor)
        s.fill(x, y, s.rng.randrange(2, 7), 1, s.rng.choice(["#dcc09d", "#ead3b5"]))
    # Late sun through a window that is out of view
    for pane_x in range(2):
        for pane_y in range(2):
            left = s.width * 0.16 + pane_x * 46
            top = s.height * 0.2 + pane_y * 50
            for row in range(44):
                s.fill(left + (top + row) * 0.28, top + row, 40, 1, "#f1ddb9")
    s.floor(floor)


def _striped(s: Scene) -> None:
    floor = s.height * 9 // 10
    s.fill(0, 0, s.width, floor, "#8fae94")
    for x in range(0, s.width, 24):
        s.fill(x, 0, 12, floor, "#9dbaa0")
        for y in range((x // 24) % 2 * 14, floor, 28):
            for dx, dy in ((5, 0), (4, 1), (6, 1), (5, 2), (5, 3), (3, 4), (7, 4), (5, 5)):
                s.fill(x + dx, y + dy, 1, 1, "#7a9b81")
    panel = floor - s.height // 4
    s.fill(0, panel, s.width, floor - panel, "#f0e6d0")
    s.fill(0, panel - 3, s.width, 4, "#fffaf0")
    s.fill(0, panel + 1, s.width, 2, "#c9b998")
    for x in range(8, s.width, 44):
        s.fill(x, panel + 10, 34, floor - panel - 26, "#d8caad")
        s.fill(x + 1, panel + 11, 33, floor - panel - 27, "#fbf4e4")
        s.fill(x + 2, panel + 12, 31, floor - panel - 29, "#f0e6d0")
    s.floor(floor)


def _brick(s: Scene) -> None:
    floor = s.height * 9 // 10
    s.fill(0, 0, s.width, floor, "#b9b2a6")
    for row, y in enumerate(range(0, floor, 9)):
        for x in range(-12 * (row % 2), s.width, 24):
            tone = s.rng.choice(["#e4dfd4", "#ded8cc", "#eae6dc", "#d8d1c3"])
            s.fill(x, y, 23, 8, tone)
            s.fill(x, y, 23, 1, "#f4f1ea")
            s.fill(x, y + 7, 23, 1, "#c9c1b2")
            if s.rng.random() < 0.15:
                s.fill(x + s.rng.randrange(3, 16), y + 3, 4, 1, "#c9c1b2")
    s.floor(floor)


def _leaves(s: Scene, base: float, tall: float, color: str, count: int) -> None:
    """A bank of foliage silhouettes growing up from `base`."""
    s.fill(0, base, s.width, s.height - base, color)
    for _ in range(count):
        x, height = s.rng.randrange(s.width), s.rng.uniform(0.4, 1) * tall
        lean, wide = s.rng.uniform(-0.6, 0.6), s.rng.uniform(4, 9)
        for i in range(int(height)):
            t = i / height
            half = wide * math.sin(math.pi * min(1, t * 0.95 + 0.05)) ** 0.8
            s.fill(x + lean * i * t - half, base - i, 2 * half + 1, 1, color)


def _greenhouse(s: Scene) -> None:
    s.bands(["#b9dbe0", "#c6e3e2", "#d4eae0", "#e2f0dc"], s.height)
    _leaves(s, s.height * 0.72, s.height * 0.3, "#b2d3b4", s.width // 9)
    _leaves(s, s.height * 0.8, s.height * 0.26, "#94bf99", s.width // 11)
    for x in range(0, s.width, 60):
        s.fill(x, 0, 3, s.height, "#f6f7f0")
        s.fill(x + 3, 0, 1, s.height, "#93aca3")
    for y in range(0, s.height, 74):
        s.fill(0, y, s.width, 3, "#f6f7f0")
        s.fill(0, y + 3, s.width, 1, "#93aca3")
    _leaves(s, s.height * 0.95, s.height * 0.16, "#5f9168", s.width // 10)
    _leaves(s, s.height * 1.0, s.height * 0.12, "#437350", s.width // 9)


def _hills(s: Scene, sky: list[str], ridges: list[str], sun: str, trees: str) -> None:
    s.bands(sky, int(s.height * 0.75))
    x0, y0, radius = s.width * 0.3, s.height * 0.3, s.height * 0.07
    for dy in range(int(-radius), int(radius) + 1):
        half = math.sqrt(max(0, radius**2 - dy * dy))
        s.fill(x0 - half, y0 + dy, 2 * half, 1, sun)
    for i, color in enumerate(ridges):
        base = s.height * (0.52 + 0.12 * i)
        a, b = s.rng.uniform(0, 6), s.rng.uniform(0, 6)
        for x in range(s.width):
            wave = math.sin(x / (70 - 8 * i) + a) * 14 + math.sin(x / (23 - 2 * i) + b) * 4
            s.fill(x, base + wave, 1, s.height, color)
    for _ in range(s.width // 7):
        x, tall = s.rng.randrange(s.width), s.rng.randrange(14, 34)
        for i in range(tall):
            half = i * 0.24 + (i % 4) * 0.5
            s.fill(x - half, s.height - tall + i - 6, 2 * half + 1, 1, trees)
    s.fill(0, s.height - 7, s.width, 7, trees)


def _morning(s: Scene) -> None:
    sky = ["#a9c8dc", "#c0d5dc", "#d9e0d6", "#efe5cc", "#f8e6c0"]
    _hills(s, sky, ["#b8cdc8", "#96b5ab", "#719a8c", "#4f7c6d"], "#fff6dc", "#355f52")


def _night(s: Scene) -> None:
    sky = ["#10162f", "#161e3d", "#1e294d", "#2a365e", "#3a466e"]
    _hills(s, sky, ["#2b3657", "#222c49", "#1a233c", "#131a2f"], "#f2ecc8", "#0c1122")
    for _ in range(s.width // 5):
        x, y = s.rng.randrange(s.width), s.rng.randrange(s.height // 2)
        s.fill(x, y, 1, 1, s.rng.choice(["#f2ecc8", "#8f9cc4", "#c9d0e6"]))


SCENES: dict[str, tuple[str, Callable[[Scene], None]]] = {
    "plaster": ("Sunny plaster", _plaster),
    "striped": ("Sage wallpaper", _striped),
    "brick": ("White brick", _brick),
    "greenhouse": ("Greenhouse", _greenhouse),
    "morning": ("Misty morning", _morning),
    "night": ("Quiet night", _night),
}


def draw(name: str, width: int, height: int) -> QImage:
    scene = Scene(width, height)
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


def show(name: str, folder: Path, width: int, height: int, pixel: int) -> bool:
    """Draw a background for a screen of this many real pixels and make it the wallpaper."""
    small = draw(name, math.ceil(width / pixel), math.ceil(height / pixel))
    path = (folder / FILE_NAME).resolve()
    image = small.scaled(small.width() * pixel, small.height() * pixel).copy(0, 0, width, height)
    return image.save(str(path)) and set_wallpaper(str(path))

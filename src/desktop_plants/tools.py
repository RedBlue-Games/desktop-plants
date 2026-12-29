"""Tools the player picks up, the rack they hang on, and what using them looks like."""

import math
import random
from collections.abc import Callable

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QWidget

from desktop_plants import furniture, plant_art

STEEL = ["#2b333b", "#5c6b78", "#8b9ba8", "#bccad3", "#eaf1f4"]
ENAMEL = ["#243550", "#3a5680", "#5179a8", "#76a0c9", "#b4d2ea"]
RED = ["#5b1f1c", "#8f342d", "#bd4b3e", "#dd7462", "#f2a593"]
GREEN = ["#1f3d25", "#2f6b35", "#469040", "#6cb24a", "#a5cf5c"]
WOOD = furniture.WOODS["oak"]
DROPS = ["#5a9fc4", "#8cc3dd", "#d2ecf6"]

CAN, SHEARS, TROWEL, BOOK = "can", "shears", "trowel", "book"
TIPS = {CAN: (2, 6), SHEARS: (3, 3), TROWEL: (3, 3)}  # the working end, in art pixels
TOOL_WIDTH, TOOL_HEIGHT = 30, 24
RACK_WIDTH, RACK_HEIGHT, HOOK_Y = 124, 34, 9
SLOTS = {CAN: 3, SHEARS: 34, TROWEL: 64, BOOK: 93}


class Art:
    def __init__(self, width: int, height: int):
        self.image = QImage(width, height, QImage.Format.Format_ARGB32)
        self.image.fill(0)

    def dot(self, x: float, y: float, color: str) -> None:
        x, y = round(x), round(y)
        if 0 <= x < self.image.width() and 0 <= y < self.image.height():
            self.image.setPixelColor(x, y, QColor(color))

    def outline(self, color: str) -> None:
        """Draw a line around everything drawn so far."""
        solid = {
            (x, y)
            for x in range(self.image.width())
            for y in range(self.image.height())
            if self.image.pixelColor(x, y).alpha()
        }
        for x, y in solid:
            for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if spot not in solid:
                    self.dot(*spot, color)

    def stroke(self, points: list[tuple[float, float]], colors: list[str]) -> None:
        """A bar as wide as `colors`, lit from the upper left."""
        for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
            steps = max(1, round(2 * max(abs(x1 - x0), abs(y1 - y0))))
            steep = abs(y1 - y0) > abs(x1 - x0)
            for i in range(steps + 1):
                x, y = x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps
                for offset, color in enumerate(colors):
                    self.dot(x + offset * steep, y + offset * (not steep), color)


def _can(art: Art) -> None:
    arc = [math.radians(a) for a in range(-80, 100, 12)]
    art.stroke([(22 + 5 * math.cos(a), 14 + 5 * math.sin(a)) for a in arc], [ENAMEL[3], ENAMEL[1]])
    top = [math.radians(a) for a in range(180, 361, 15)]
    art.stroke([(16 + 5 * math.cos(a), 8 + 5 * math.sin(a)) for a in top], [ENAMEL[3], ENAMEL[2]])
    art.stroke([(11, 17), (3, 8)], [ENAMEL[3], ENAMEL[2], ENAMEL[1]])
    art.stroke([(1, 8), (5, 5)], [STEEL[3], STEEL[2]])
    for y in range(8, 22):
        half = 6 + (y - 8) * 0.12
        for dx in range(-8, 9):
            if abs(dx) <= half:
                shade = (dx + half) / (2 * half)
                tone = 4 if 0.15 < shade < 0.3 else 3 if shade < 0.5 else 2 if shade < 0.8 else 1
                art.dot(16 + dx, y, ENAMEL[1 if y in (11, 19) else tone])
    art.outline(ENAMEL[0])


def _shears(art: Art) -> None:
    art.stroke([(12, 12), (20, 14), (23, 18)], [RED[3], RED[2], RED[1]])
    art.stroke([(12, 12), (15, 18), (18, 21)], [RED[3], RED[2], RED[1]])
    art.stroke([(3, 3), (13, 13)], [STEEL[4], STEEL[3], STEEL[2]])
    art.stroke([(4, 7), (12, 13)], [STEEL[2], STEEL[1]])
    art.outline(STEEL[0])
    for spot in ((12, 12), (13, 13), (12, 13), (13, 12)):
        art.dot(*spot, STEEL[1])


def _trowel(art: Art) -> None:
    for y in range(16):
        for x in range(16):
            along, across = (x + y) / 2 - 3, (x - y) / 2
            if 0 <= along <= 10 and abs(across) <= 0.6 + min(along, 14 - along) * 0.42:
                tone = 4 if across > 1 else 3 if across > -0.6 else 2
                art.dot(x, y, STEEL[tone])
    art.stroke([(12, 12), (15, 15)], [STEEL[3], STEEL[1]])
    art.stroke([(15, 14), (22, 20)], [WOOD[4], WOOD[3], WOOD[2], WOOD[1]])
    art.outline("#3a2a20")


def _book(art: Art) -> None:
    for y in range(2, 22):
        for x in range(5, 23):
            tone = 3 if x < 8 else 1 if y > 19 else 2
            art.dot(x, y, GREEN[tone])
    for x in range(8, 23):
        art.dot(x, 20, "#f6ecd2")
        art.dot(x, 19, "#d9c7a0")
    art.stroke([(15, 15), (15, 9)], ["#f6ecd2"])
    leaves = ((13, 11), (12, 10), (13, 10), (17, 9), (18, 8), (17, 8), (14, 8), (15, 7), (16, 7))
    for x, y in leaves:
        art.dot(x, y, "#f6ecd2")
    art.outline(GREEN[0])


_DRAWERS = {CAN: _can, SHEARS: _shears, TROWEL: _trowel, BOOK: _book}


def draw_tool(name: str) -> QImage:
    art = Art(TOOL_WIDTH, TOOL_HEIGHT)
    _DRAWERS[name](art)
    return art.image


def draw_rack(held: str | None) -> QImage:
    painter = furniture.Painter(RACK_WIDTH, RACK_HEIGHT, "walnut", "day")
    painter.plank(0, 0, RACK_WIDTH, 7)
    top = QPainter(painter.image)
    for name, x in SLOTS.items():
        top.fillRect(x + 13, 5, 3, 6, QColor(STEEL[0]))
        top.fillRect(x + 14, 5, 1, 5, QColor(STEEL[3]))
        if name != held:
            top.drawImage(x, HOOK_Y, draw_tool(name))
    top.end()
    return painter.image


def tool_at(x: int, y: int) -> str | None:
    """The hook at a point of the rack, in art pixels. None on the board itself."""
    if y < 7:
        return None
    return next((n for n, left in SLOTS.items() if left <= x < left + TOOL_WIDTH), None)


def _overlay(widget: QWidget) -> None:
    widget.setWindowFlags(
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.Tool
        | Qt.WindowType.WindowDoesNotAcceptFocus
        | Qt.WindowType.WindowTransparentForInput
        | Qt.WindowType.WindowStaysOnTopHint
    )
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


class HeldTool(QWidget):
    """The picked-up tool, drawn with its working end at the pointer."""

    def __init__(self, name: str, size: int):
        super().__init__()
        _overlay(self)
        self.name = name
        image = draw_tool(name)
        self.sprite = QPixmap.fromImage(image.scaled(image.size() * size))
        self.tip = QPoint(*TIPS[name]) * size - QPoint(4, 4)
        self.setFixedSize(self.sprite.size())

    def follow(self, pointer: QPoint) -> None:
        self.move(pointer - self.tip)

    def paintEvent(self, event) -> None:
        QPainter(self).drawPixmap(0, 0, self.sprite)


class Effect(QWidget):
    """A short animation in front of a plant. Calls `act` partway and closes itself."""

    FRAME_MS = 45
    MARGIN = 26  # art pixels added on every side of the plant

    def __init__(self, kind: str, size: int, corner: QPoint, spot: QPoint, act: Callable, done):
        super().__init__()
        _overlay(self)
        self.kind, self.art_size, self.act, self.done = kind, size, act, done
        self.spot = spot + QPoint(self.MARGIN, self.MARGIN)  # what it is aimed at
        self.frame = 0
        self.frames = 34 if kind == "pour" else 16
        width = (plant_art.WIDTH + 2 * self.MARGIN) * size
        self.setFixedSize(width, (plant_art.HEIGHT + 2 * self.MARGIN) * size)
        self.move(corner - QPoint(self.MARGIN, self.MARGIN) * size)
        self.timer = QTimer(self, interval=self.FRAME_MS)
        self.timer.timeout.connect(self.advance)
        self.timer.start()

    def advance(self) -> None:
        self.frame += 1
        if self.frame == (12 if self.kind == "pour" else 2):
            self.act()
        if self.frame >= self.frames:
            self.timer.stop()
            self.close()
            self.done()
            self.deleteLater()
        self.update()

    def paintEvent(self, event) -> None:
        width = self.width() // self.art_size
        image = QImage(width, self.height() // self.art_size, QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        if self.kind == "pour":
            self._pour(painter)
        else:
            self._crumbs(painter)
        painter.end()
        QPainter(self).drawImage(QRect(QPoint(0, 0), self.size()), image)

    def _pour(self, painter: QPainter) -> None:
        # Tip the can over, hold, then set it upright again
        progress = min(1.0, self.frame / 6, (self.frames - self.frame) / 5)
        turn = -38 * max(0.0, progress)
        lip = self.spot - QPoint(0, 58)
        tip = QPointF(*TIPS[CAN])
        place = QTransform().translate(lip.x(), lip.y()).rotate(turn).translate(-tip.x(), -tip.y())
        painter.setTransform(place)
        painter.drawImage(0, 0, draw_tool(CAN))
        painter.resetTransform()
        rng = random.Random(3)
        for i in range(46):
            born, drift, start = 5 + i * 0.45, rng.uniform(-1, 1), rng.uniform(-3, 2)
            age = self.frame - born
            if age < 0:
                continue
            fallen = 2.2 * age + 0.42 * age * age
            x = lip.x() + start + drift * age * 0.7
            color = QColor(DROPS[i % 3])
            if fallen < 57:
                painter.fillRect(round(x), round(lip.y() + 2 + fallen), 1 + i % 2, 3, color)
            elif fallen < 78:  # a small splash on the soil
                hop = (fallen - 57) / 7
                for side in (-1, 1):
                    height = round(3 * math.sin(math.pi * hop / 3))
                    painter.fillRect(
                        round(x + side * (1 + hop)), self.spot.y() - height, 1, 1, color
                    )

    def _crumbs(self, painter: QPainter) -> None:
        colors = GREEN[1:4] if self.kind == "snip" else plant_art.DRY_SOIL
        rng = random.Random(self.spot.x())
        for i in range(12):
            speed, rise = rng.uniform(-1.3, 1.3), rng.uniform(0.6, 2.2)
            x = self.spot.x() + speed * self.frame
            y = self.spot.y() - rise * self.frame + 0.2 * self.frame**2
            painter.fillRect(round(x), round(y), 2 - i % 2, 1 + i % 2, QColor(colors[i % 2]))

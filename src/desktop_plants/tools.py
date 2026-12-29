"""Tools the player picks up, where they are kept, and what using them looks like."""

import math
import random
from collections.abc import Callable

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPixmap, QTransform, qAlpha, qRgba
from PySide6.QtWidgets import QWidget

from desktop_plants import furniture, palette
from desktop_plants.plant_art import DRY_SOIL, LARGE, Frame

STEEL = ["#2b333b", "#5c6b78", "#8b9ba8", "#bccad3", "#eaf1f4"]
ENAMEL = ["#243550", "#3a5680", "#5179a8", "#76a0c9", "#b4d2ea"]
RED = ["#5b1f1c", "#8f342d", "#bd4b3e", "#dd7462", "#f2a593"]
GREEN = ["#1f3d25", "#2f6b35", "#469040", "#6cb24a", "#a5cf5c"]
WOOD = furniture.WOODS["oak"]
DROPS = ["#5a9fc4", "#8cc3dd", "#d2ecf6"]

CAN, SHEARS, TROWEL = "can", "shears", "trowel"
CRATE, BOOK = "crate", "book"
HOMES = (CAN, CRATE, BOOK)  # what stands in the garden; the crate holds shears and trowel
TIPS = {CAN: (3, 12), SHEARS: (3, 3), TROWEL: (3, 3)}  # the working end, in art pixels


class Art:
    def __init__(self, width: int, height: int):
        self.image = QImage(width, height, QImage.Format.Format_ARGB32)
        self.image.fill(0)

    def dot(self, x: float, y: float, color: str) -> None:
        x, y = round(x), round(y)
        if 0 <= x < self.image.width() and 0 <= y < self.image.height():
            self.image.setPixel(x, y, palette.argb(color))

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
    """A 30 cm can with a long spout."""
    arch = [math.radians(a) for a in range(180, 400, 12)]
    path = [(37 + 12 * math.cos(a), 17 + 12 * math.sin(a)) for a in arch]
    art.stroke([*path, (50, 33)], [ENAMEL[3], ENAMEL[2]])
    art.stroke([(26, 35), (17, 26), (7, 12)], [ENAMEL[3], ENAMEL[2], ENAMEL[1]])
    art.stroke([(2, 14), (10, 8)], [STEEL[4], STEEL[3], STEEL[1]])
    for y in range(17, 41):
        half = 11 + (y - 17) * 0.09
        for dx in range(-14, 15):
            if abs(dx) <= half:
                shade = (dx + half) / (2 * half)
                tone = 4 if 0.14 < shade < 0.24 else 3 if shade < 0.5 else 2 if shade < 0.8 else 1
                art.dot(37 + dx, y, ENAMEL[1 if y in (20, 37) else tone])
    art.outline(ENAMEL[0])


def _shears(art: Art) -> None:
    grip = [RED[3], RED[2], RED[2], RED[1]]
    art.stroke([(17, 17), (27, 19), (31, 25)], grip)
    art.stroke([(17, 17), (20, 26), (25, 30)], grip)
    art.stroke([(3, 3), (18, 18)], [STEEL[4], STEEL[3], STEEL[2]])
    art.stroke([(4, 8), (10, 15), (17, 18)], [STEEL[2], STEEL[1]])
    art.outline(STEEL[0])
    for x in range(16, 19):
        for y in range(16, 19):
            art.dot(x, y, STEEL[1])


def _trowel(art: Art) -> None:
    for y in range(22):
        for x in range(22):
            along, across = (x + y) / 2 - 3, (x - y) / 2
            if 0 <= along <= 14 and abs(across) <= 0.6 + min(along, 19 - along) * 0.4:
                tone = 4 if across > 1.4 else 3 if across > -0.6 else 2
                art.dot(x, y, STEEL[tone])
    art.stroke([(16, 16), (22, 22)], [STEEL[3], STEEL[1]])
    art.stroke([(22, 21), (33, 32)], [WOOD[4], WOOD[3], WOOD[2], WOOD[1]])
    art.outline(WOOD[0])


def _crate(art: Art, held: str | None) -> None:
    """A wooden box with the handles of the tools sticking out."""
    if held != SHEARS:
        grip = [RED[3], RED[2], RED[1]]
        art.stroke([(14, 24), (8, 14), (8, 5)], grip)
        art.stroke([(14, 24), (19, 14), (19, 5)], grip)
    if held != TROWEL:
        art.stroke([(35, 24), (35, 17)], [STEEL[3], STEEL[1]])
        art.stroke([(33, 17), (33, 2)], [WOOD[4], WOOD[3], WOOD[2], WOOD[2], WOOD[1]])
    art.outline("#241527")
    for y in range(20, 44):
        for x in range(50):
            slat = (y - 20) % 8
            edge = x in (0, 49) or slat == 7 or y == 43
            post = 2 <= x <= 5 or 44 <= x <= 47
            tone = 4 if slat == 0 else 3 if post else 2
            art.dot(x, y, WOOD[0 if edge and not post or x in (0, 49) or y == 43 else tone])


def _book(art: Art) -> None:
    for y in range(1, 41):
        for x in range(1, 31):
            art.dot(x, y, GREEN[3 if x < 5 else 1 if x == 5 else 2])
    for x in range(6, 31):
        art.dot(x, 38, "#e7d5b3")
        art.dot(x, 39, "#c09473")
    for x, y, wide, tall in ((10, 6, 17, 1), (10, 28, 17, 1), (10, 6, 1, 23), (26, 6, 1, 23)):
        for dx in range(wide):
            for dy in range(tall):
                art.dot(x + dx, y + dy, "#e8c170")
    art.stroke([(18, 24), (18, 13)], ["#e7d5b3"])
    for turn, y in ((-1, 18), (1, 15), (-1, 12)):  # a sprig with three leaves
        for i in range(5):
            for dy in range(-1, 2):
                if abs(dy) + abs(i - 2) < 3:
                    art.dot(18 + turn * (1 + i), y - i // 2 + dy, "#e7d5b3")
    art.outline(GREEN[0])


_DRAWERS = {CAN: (_can, 56, 42), SHEARS: (_shears, 36, 36), TROWEL: (_trowel, 38, 38)}


def draw_tool(name: str) -> QImage:
    """A tool as it is held."""
    drawer, width, height = _DRAWERS[name]
    art = Art(width, height)
    drawer(art)
    return art.image


def draw_home(name: str, held: str | None) -> QImage:
    """What stands in the garden while `held` is in the player's hand."""
    if name == CAN:
        image = draw_tool(CAN)
    elif name == CRATE:
        art = Art(50, 44)
        _crate(art, held)
        image = art.image
    else:
        art = Art(32, 42)
        _book(art)
        image = art.image
    if name == held:  # leave a faint trace, to put it back on
        for x in range(image.width()):
            for y in range(image.height()):
                if qAlpha(image.pixel(x, y)):
                    image.setPixel(x, y, qRgba(20, 24, 32, 60))
    grounded = image.copy(0, 0, image.width(), image.height() + 2)
    palette.cast_shadow(grounded, image.height(), 0, image.width() - 1)
    return grounded


def tool_at(home: str, x: int) -> str:
    """The tool kept at a point of a home, in art pixels."""
    if home == CRATE:
        return SHEARS if x < 27 else TROWEL
    return home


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
    MARGIN = 46  # art pixels added on every side of the plant

    def __init__(
        self,
        kind: str,
        size: int,
        plant: Frame,
        corner: QPoint,
        spot: QPoint,
        act: Callable,
        done: Callable,
    ):
        super().__init__()
        _overlay(self)
        self.kind, self.art_size, self.act, self.done = kind, size, act, done
        self.spot = spot + QPoint(self.MARGIN, self.MARGIN)  # what it is aimed at
        # Small plants are watered from above, large ones under their leaves
        self.lip = QPoint(8, -28) if plant is LARGE else QPoint(0, -58)
        self.frame = 0
        self.frames = {"pour": 34, "hearts": 40}.get(kind, 16)
        width = (plant.width + 2 * self.MARGIN) * size
        self.setFixedSize(width, (plant.height + 2 * self.MARGIN) * size)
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
        elif self.kind == "hearts":
            self._hearts(painter)
        else:
            self._crumbs(painter)
        painter.end()
        QPainter(self).drawImage(QRect(QPoint(0, 0), self.size()), image)

    def _pour(self, painter: QPainter) -> None:
        # Tip the can over, hold, then set it upright again
        progress = min(1.0, self.frame / 6, (self.frames - self.frame) / 5)
        turn = -38 * max(0.0, progress)
        lip = self.spot + self.lip
        drop = -self.lip.y() - 1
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
            color = palette.color(DROPS[i % 3])
            if fallen < drop:
                painter.fillRect(round(x), round(lip.y() + 2 + fallen), 1 + i % 2, 3, color)
            elif fallen < drop + 21:  # a small splash on the soil
                hop = (fallen - drop) / 7
                for side in (-1, 1):
                    height = round(3 * math.sin(math.pi * hop / 3))
                    painter.fillRect(
                        round(x + side * (1 + hop)), self.spot.y() - height, 1, 1, color
                    )

    def _hearts(self, painter: QPainter) -> None:
        shape = (".##.##.", "#######", "#######", ".#####.", "..###..", "...#...")
        for i, x in enumerate((-9, 7, -1)):
            age = self.frame - i * 7
            if not 0 <= age < 24:
                continue
            left = self.spot.x() + x + round(2 * math.sin(age / 4 + i))
            top = self.spot.y() - 6 - age
            for dy, row in enumerate(shape):
                for dx, cell in enumerate(row):
                    if cell == "#":
                        shine = (dx, dy) in ((1, 1), (2, 1))
                        color = "#ebede9" if shine else "#c65197" if dx > 4 else "#df84a5"
                        painter.fillRect(left + dx, top + dy, 1, 1, palette.color(color))

    def _crumbs(self, painter: QPainter) -> None:
        colors = GREEN[1:4] if self.kind == "snip" else DRY_SOIL
        rng = random.Random(self.spot.x())
        for i in range(12):
            speed, rise = rng.uniform(-1.3, 1.3), rng.uniform(0.6, 2.2)
            x = self.spot.x() + speed * self.frame
            y = self.spot.y() - rise * self.frame + 0.2 * self.frame**2
            painter.fillRect(round(x), round(y), 2 - i % 2, 1 + i % 2, palette.color(colors[i % 2]))

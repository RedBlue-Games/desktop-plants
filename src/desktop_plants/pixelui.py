"""A tiny pixel-art interface: everything is painted small, then enlarged without smoothing."""

from collections.abc import Callable

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from desktop_plants import palette

INK, FADED = "#4a2c20", "#9a8468"
PAPER, SHADE, EDGE = "#f8edd2", "#ead9b2", "#cbb68a"
LEAF, LEAF_DARK, LEAF_LIGHT = "#4d8f45", "#2f6b35", "#9cc979"
WATER, WARN = "#5a9fc4", "#b9573c"
LINE = 13


def font(bold: bool = False, italic: bool = False) -> QFont:
    """Tahoma carries hand-tuned pixel letters at this size, accents included."""
    chosen = QFont("Tahoma")
    chosen.setPixelSize(11)
    chosen.setBold(bold)
    chosen.setItalic(italic)
    chosen.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    return chosen


_cropped: dict[int, QImage] = {}  # pictures without their empty border


class Page:
    """One frame being painted. Remembers which areas can be clicked."""

    def __init__(self, width: int, height: int, pointer: QPoint, scale: int = 2):
        self.scale = scale
        self.details: list[tuple[QPoint, QImage]] = []  # in screen pixels, on top of the rest
        self.image = QImage(width, height, QImage.Format.Format_ARGB32)
        self.image.fill(0)
        self.painter = QPainter(self.image)
        self.pointer = pointer
        self.hits: list[tuple[QRect, Callable[[], None]]] = []

    def fill(self, x: int, y: int, width: int, height: int, color: str) -> None:
        self.painter.fillRect(x, y, width, height, palette.color(color))

    def box(self, x: int, y: int, width: int, height: int, color: str, line: str = INK) -> None:
        """A filled box with clipped corners."""
        self.fill(x + 1, y, width - 2, height, line)
        self.fill(x, y + 1, width, height - 2, line)
        self.fill(x + 1, y + 1, width - 2, height - 2, color)

    def click(self, x: int, y: int, width: int, height: int, act: Callable[[], None]) -> bool:
        """Make an area clickable. True while the pointer is over it."""
        area = QRect(x, y, width, height)
        self.hits.append((area, act))
        return area.contains(self.pointer)

    def text(self, x, y, words: str, color=INK, bold=False, italic=False, width=0) -> int:
        """Write one line with its top at y, shortened to fit. Returns where it ends."""
        chosen = font(bold, italic)
        metrics = QFontMetrics(chosen)
        if width:
            words = metrics.elidedText(words, Qt.TextElideMode.ElideRight, width)
        self.painter.setFont(chosen)
        self.painter.setPen(palette.color(color))
        self.painter.drawText(x, y + metrics.ascent(), words)
        return x + metrics.horizontalAdvance(words)

    def centered(self, x: int, y: int, width: int, words: str, **style) -> None:
        metrics = QFontMetrics(font(style.get("bold", False), style.get("italic", False)))
        used = min(width, metrics.horizontalAdvance(words))
        self.text(x + (width - used) // 2, y, words, width=width, **style)

    def paragraph(self, x: int, y: int, width: int, words: str, color: str = INK) -> int:
        metrics, line = QFontMetrics(font()), ""
        for word in words.split():
            if line and metrics.horizontalAdvance(f"{line} {word}") > width:
                self.text(x, y, line, color)
                y, line = y + LINE, word
            else:
                line = f"{line} {word}".strip()
        self.text(x, y, line, color)
        return y + LINE

    def button(self, x, y, words: str, act: Callable[[], None], width=0, color=SHADE) -> int:
        """Returns the right edge."""
        width = width or QFontMetrics(font()).horizontalAdvance(words) + 14
        hover = self.click(x, y, width, 17, act)
        self.box(x, y, width, 17, LEAF if hover else color)
        if not hover:
            self.fill(x + 1, y + 14, width - 2, 2, EDGE)
        self.centered(x, y + 1, width, words, color="#ffffff" if hover else INK)
        return x + width

    def check(
        self, x: int, y: int, words: str, on: bool, act: Callable[[], None], width: int = 160
    ) -> None:
        hover = self.click(x, y, width, 14, act)
        self.box(x, y + 1, 11, 11, SHADE if hover else PAPER)
        if on:
            for dx, dy in ((2, 5), (3, 6), (4, 7), (5, 6), (6, 5), (7, 4), (8, 3)):
                self.fill(x + dx, y + dy, 1, 2, LEAF_DARK)
        self.text(x + 16, y, words, LEAF_DARK if hover else INK)

    def swatch(self, x: int, y: int, color: str, on: bool, act: Callable[[], None]) -> None:
        hover = self.click(x, y, 15, 15, act)
        self.box(x, y, 15, 15, color, LEAF_DARK if on or hover else FADED)
        if on:
            self.box(x + 1, y + 1, 13, 13, color, "#ffffff")

    def bar(self, x: int, y: int, level: float, color: str) -> None:
        self.box(x, y, 84, 8, INK)
        for i in range(16):
            self.fill(x + 2 + i * 5, y + 2, 4, 4, color if i < round(level * 16) else SHADE)

    def picture(self, image: QImage, x: int, y: int, width: int, height: int) -> None:
        """Center a picture in an area, as large as fits. One that is too big for the page's own
        pixels uses the finer pixels of the screen, so it keeps all its detail."""
        key = image.cacheKey()
        if key not in _cropped:
            if len(_cropped) > 80:
                _cropped.clear()
            solid = QRegion(QPixmap.fromImage(image).mask()).boundingRect()
            _cropped[key] = image.copy(solid) if solid.isValid() else image
        image = _cropped[key]
        room = QSize(width, height) * self.scale
        times = min(room.width() // image.width(), room.height() // image.height(), self.scale)
        if times:
            image = image.scaled(image.size() * times)
        else:  # a little smaller than life; blended, because dropped pixels would leave gaps
            smooth = Qt.TransformationMode.SmoothTransformation
            image = image.scaled(room, Qt.AspectRatioMode.KeepAspectRatio, smooth)
        corner = QPoint(x, y) * self.scale
        corner += QPoint(room.width() - image.width(), room.height() - image.height()) / 2
        self.details.append((corner, image))


class PixelWindow(QWidget):
    """A frameless window painted by `compose`. Drag it anywhere that isn't clickable."""

    def __init__(self, width: int, height: int, scale: int = 2):
        super().__init__()
        self.art_width, self.art_height, self.scale = width, height, scale
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFixedSize(width * scale, height * scale)
        self.pointer, self.hovered = QPoint(-1, -1), -1
        self.grab_point: QPoint | None = None
        self.hits: list[tuple[QRect, Callable[[], None]]] = []
        self.shown = QPixmap()

    def compose(self, page: Page) -> None:
        raise NotImplementedError

    def refresh(self) -> None:
        page = Page(self.art_width, self.art_height, self.pointer, self.scale)
        self.compose(page)
        page.painter.end()
        self.hits = page.hits
        self.shown = QPixmap.fromImage(page.image.scaled(self.size()))
        painter = QPainter(self.shown)
        for corner, image in page.details:
            painter.drawImage(corner, image)
        painter.end()
        self.update()

    def _hit(self) -> int:
        """The last area added is on top."""
        found = [i for i, (area, _) in enumerate(self.hits) if area.contains(self.pointer)]
        return found[-1] if found else -1

    def paintEvent(self, event) -> None:
        QPainter(self).drawPixmap(0, 0, self.shown)

    def mousePressEvent(self, event) -> None:
        self.pointer = event.position().toPoint() / self.scale
        hit = self._hit()
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if hit >= 0:
            self.hits[hit][1]()
            if self.isVisible():
                self.refresh()
        else:
            self.grab_point = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self.grab_point is not None:
            self.move(event.globalPosition().toPoint() - self.grab_point)
            return
        self.pointer = event.position().toPoint() / self.scale
        hit = self._hit()
        if hit != self.hovered:
            self.hovered = hit
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if hit >= 0 else Qt.CursorShape.ArrowCursor
            )
            self.refresh()

    def mouseReleaseEvent(self, event) -> None:
        self.grab_point = None

    def leaveEvent(self, event) -> None:
        self.pointer, self.hovered = QPoint(-1, -1), -1
        self.refresh()


class Bubble(PixelWindow):
    """A small note above a plant that goes away by itself."""

    def __init__(self, lines: list[str], above: QPoint):
        widths = [QFontMetrics(font(bold=i == 0)).horizontalAdvance(s) for i, s in enumerate(lines)]
        super().__init__(max(widths) + 14, len(lines) * LINE + 14)
        self.lines = lines
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.move(above - QPoint(self.width() // 2, self.height()))
        QTimer.singleShot(2600, self, self.close)
        self.refresh()

    def compose(self, page: Page) -> None:
        width, height = self.art_width, self.art_height - 6
        page.box(0, 0, width, height, PAPER)
        for i in range(5):
            page.fill(width // 2 - 5 + i, height - 1 + i, 10 - 2 * i, 1, INK)
            if i < 4:
                page.fill(width // 2 - 4 + i, height - 1 + i, 8 - 2 * i, 1, PAPER)
        for i, line in enumerate(self.lines):
            page.centered(0, 3 + i * LINE, width, line, bold=i == 0)

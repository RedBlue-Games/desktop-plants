"""The game's own look for menus and windows."""

from collections.abc import Callable

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

INK, PAPER, SHADE = "#4a2c20", "#fbf3df", "#ecdcbb"
LEAF, LEAF_DARK = "#4d8f45", "#2f6b35"
WATER, FADED = "#5a9fc4", "#94826c"

STYLE = f"""
QMenu, QDialog {{ background: {PAPER}; color: {INK}; border: 3px solid {INK}; }}
QMenu {{ padding: 4px; }}
QMenu::item {{ padding: 6px 26px 6px 26px; }}
QMenu::item:selected {{ background: {LEAF}; color: white; }}
QMenu::item:disabled {{ color: {FADED}; background: transparent; }}
QMenu::separator {{ height: 3px; background: {SHADE}; margin: 4px 6px; }}
QMenu::indicator {{ width: 8px; height: 8px; margin-left: 8px; border: 2px solid {INK}; }}
QMenu::indicator:checked {{ background: {LEAF}; }}
QLabel {{ color: {INK}; background: transparent; }}
QLabel#title {{ background: {LEAF_DARK}; color: white; padding: 6px 8px; font-weight: bold; }}
QPushButton {{ background: {SHADE}; color: {INK}; border: 2px solid {INK}; padding: 5px 14px; }}
QPushButton:hover, QPushButton:focus {{ background: {LEAF}; color: white; }}
QPushButton#close {{ background: {LEAF_DARK}; color: white; border: none; padding: 6px 12px; }}
QPushButton#close:hover {{ background: #b9573c; }}
QLineEdit, QTreeWidget, QTextBrowser {{
    background: #fffaf0; color: {INK}; border: 2px solid {INK}; padding: 4px;
    selection-background-color: {LEAF}; selection-color: white;
}}
QTreeWidget::item {{ padding: 4px; }}
QTreeWidget::item:selected {{ background: {LEAF}; color: white; }}
QHeaderView::section {{ background: {SHADE}; color: {INK}; border: none; padding: 5px; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: {SHADE}; color: {INK}; border: 2px solid {INK}; padding: 5px 14px; margin: 4px 2px;
}}
QTabBar::tab:selected {{ background: {LEAF}; color: white; }}
QScrollBar:vertical {{ background: {SHADE}; width: 12px; }}
QScrollBar::handle:vertical {{ background: {FADED}; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""


def apply(app: QApplication) -> None:
    """Crisp, unsmoothed letters sit well next to pixel art."""
    font = QFont("Tahoma")
    font.setPixelSize(13)
    font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    app.setFont(font)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)


class Menu(QMenu):
    def __init__(self, title: str = "", parent: QWidget | None = None):
        super().__init__(title, parent)
        self.setFont(QApplication.font())  # Qt gives menus their own font otherwise
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )

    def submenu(self, title: str) -> "Menu":
        menu = Menu(title, self)
        self.addMenu(menu)
        return menu

    def add_header(self, html: str, bars: list[tuple[str, float, str]] = ()) -> None:
        action = QWidgetAction(self)
        action.setDefaultWidget(Header(html, bars))
        action.setEnabled(False)
        self.addAction(action)


class Header(QWidget):
    """The top of a menu: a few lines about the thing, then level bars."""

    def __init__(self, html: str, bars: list[tuple[str, float, str]]):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 6)
        label = QLabel(html)
        label.setStyleSheet(f"color: {INK};")
        layout.addWidget(label)
        for name, level, color in bars:
            row = QHBoxLayout()
            caption = QLabel(name)
            caption.setStyleSheet(f"color: {INK};")
            caption.setFixedWidth(48)
            row.addWidget(caption)
            row.addWidget(Bar(level, color))
            layout.addLayout(row)


class Bar(QWidget):
    BLOCKS = 12

    def __init__(self, level: float, color: str):
        super().__init__()
        self.level, self.color = level, color
        self.setFixedSize(self.BLOCKS * 9 + 5, 13)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(INK))
        filled = round(self.level * self.BLOCKS)
        for i in range(self.BLOCKS):
            color = self.color if i < filled else SHADE
            painter.fillRect(QRect(3 + i * 9, 3, 8, 7), QColor(color))


class Dialog(QDialog):
    """A window with the game's own title bar. Add content to `self.body`."""

    def __init__(self, title: str):
        super().__init__()
        self.setWindowTitle(title)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.grab_point: QPoint | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(3, 3, 3, 3)
        outer.setSpacing(0)
        bar = QHBoxLayout()
        bar.setSpacing(0)
        self.title = QLabel(title, objectName="title")
        close = QPushButton("X", objectName="close")
        close.setAutoDefault(False)
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(self.reject)
        bar.addWidget(self.title, 1)
        bar.addWidget(close)
        outer.addLayout(bar)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(12, 12, 12, 12)
        self.body.setSpacing(12)
        outer.addLayout(self.body)

    def add_buttons(self, *buttons: tuple[str, Callable[[], None]]) -> None:
        """The first button is the default."""
        row = QHBoxLayout()
        row.addStretch()
        for i, (text, act) in enumerate(buttons):
            button = QPushButton(text)
            button.setAutoDefault(i == 0)
            button.setDefault(i == 0)
            button.clicked.connect(act)
            row.addWidget(button)
        self.body.addLayout(row)

    def mousePressEvent(self, event) -> None:
        if self.title.geometry().contains(event.position().toPoint()):
            self.grab_point = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self.grab_point is not None:
            self.move(event.globalPosition().toPoint() - self.grab_point)

    def mouseReleaseEvent(self, event) -> None:
        self.grab_point = None


def ask_text(title: str, text: str) -> str | None:
    dialog = Dialog(title)
    entry = QLineEdit(text)
    entry.setMinimumWidth(240)
    entry.selectAll()
    dialog.body.addWidget(entry)
    dialog.add_buttons(("Save", dialog.accept), ("Cancel", dialog.reject))
    entry.setFocus()
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    return entry.text().strip() or None if accepted else None


def confirm(title: str, question: str, yes: str) -> bool:
    dialog = Dialog(title)
    label = QLabel(question)
    label.setTextFormat(Qt.TextFormat.PlainText)
    dialog.body.addWidget(label)
    dialog.add_buttons(("Cancel", dialog.reject), (yes, dialog.accept))
    return dialog.exec() == QDialog.DialogCode.Accepted

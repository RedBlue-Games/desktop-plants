"""The look of the small tray menu. Everything else is painted by pixelui.py."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu

from desktop_plants import palette
from desktop_plants.pixelui import FADED, INK, LEAF, PAPER, SHADE, font


def _style() -> str:
    paper, ink, leaf, shade, faded = (
        palette.color(c).name() for c in (PAPER, INK, LEAF, SHADE, FADED)
    )
    return f"""
QMenu {{ background: {paper}; color: {ink}; border: 4px solid {ink}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {leaf}; color: white; }}
QMenu::separator {{ height: 4px; background: {shade}; margin: 4px 6px; }}
QMenu::indicator {{ width: 8px; height: 8px; margin-left: 6px; border: 2px solid {faded}; }}
QMenu::indicator:checked {{ background: {leaf}; }}
"""


class Menu(QMenu):
    def __init__(self):
        super().__init__()
        self.setFont(font())
        self.setStyleSheet(_style())
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )

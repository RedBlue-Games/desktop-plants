"""The look of the small tray menu. Everything else is painted by pixelui.py."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu

from desktop_plants.pixelui import FADED, INK, LEAF, PAPER, SHADE, font

STYLE = f"""
QMenu {{ background: {PAPER}; color: {INK}; border: 4px solid {INK}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {LEAF}; color: white; }}
QMenu::separator {{ height: 4px; background: {SHADE}; margin: 4px 6px; }}
QMenu::indicator {{ width: 8px; height: 8px; margin-left: 6px; border: 2px solid {FADED}; }}
QMenu::indicator:checked {{ background: {LEAF}; }}
"""


class Menu(QMenu):
    def __init__(self):
        super().__init__()
        self.setFont(font())
        self.setStyleSheet(STYLE)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )

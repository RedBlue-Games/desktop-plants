from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, QPoint, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QLabel, QWidget
import logging

LOG_FILE = Path("plant.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, mode="a")
    ]
)

logger = logging.getLogger()

STATE_FILE = Path("data/plant_state.json")
ASSETS_PATH = Path("app/assets")


@dataclass
class PlantState:
    stage: int
    last_watered: datetime


class Plant:
    """Represents a simple plant with growth stages."""

    def __init__(self, state: PlantState) -> None:
        self.state = state

    def water(self) -> None:
        logger.info(f'Watering plant. Stage: {self.state.stage}')
        self.state.last_watered = datetime.now(timezone.utc)
        self._update_growth()

    def _update_growth(self) -> None:
        if datetime.now(timezone.utc) - self.state.last_watered > timedelta(days=1):
            return
        if self.state.stage < 4:
            self.state.stage += 1

    def sprite_path(self) -> Path:
        path = ASSETS_PATH / f"stage_{self.state.stage}.png"
        return path


class StateManager:
    """Handles loading and saving plant state."""

    @staticmethod
    def load_state() -> PlantState:
        if not STATE_FILE.exists():
            return PlantState(stage=0, last_watered=datetime.now(timezone.utc))
        raw = json.loads(STATE_FILE.read_text())
        return PlantState(
            stage=raw["stage"],
            last_watered=datetime.fromisoformat(raw["last_watered"]),
        )

    @staticmethod
    def save_state(state: PlantState) -> None:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(
            json.dumps(
                {
                    "stage": state.stage,
                    "last_watered": state.last_watered.isoformat(),
                },
                indent=4,
            )
        )


class ShelfWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.drag_offset: Optional[QPoint] = None

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.label = QLabel(self)
        pixmap = QPixmap(str(ASSETS_PATH / "shelf.png"))
        scaled = pixmap.scaled(
            pixmap.width() * 3,
            pixmap.height() * 3,
            Qt.KeepAspectRatio,
            Qt.FastTransformation,
        )
        self.label.setPixmap(scaled)
        self.resize(scaled.size())

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self.drag_offset is not None:
            self.move(event.globalPos() - self.drag_offset)

    def mouseReleaseEvent(self, event) -> None:
        self.drag_offset = None


class PlantWindow(QWidget):

    def __init__(self, plant: Plant) -> None:
        super().__init__()
        self.plant = plant
        self.drag_offset: Optional[QPoint] = None

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.label = QLabel(self)
        self._update_sprite()

        self.timer = QTimer()
        self.timer.timeout.connect(self._update_sprite)
        self.timer.start(2000)

    def _update_sprite(self) -> None:
        pixmap = QPixmap(str(self.plant.sprite_path()))

        # Apply scaling factor (same as shelf: ×3)
        scale_factor = 3
        pixmap = pixmap.scaled(
            pixmap.width() * scale_factor,
            pixmap.height() * scale_factor,
            Qt.KeepAspectRatio,
            Qt.FastTransformation,
        )

        self.label.setPixmap(pixmap)
        self.resize(pixmap.size())

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.globalPos() - self.frameGeometry().topLeft()
        elif event.button() == Qt.RightButton:
            self.plant.water()
            self._update_sprite()
            StateManager.save_state(self.plant.state)

    def mouseMoveEvent(self, event) -> None:
        if self.drag_offset is not None:
            self.move(event.globalPos() - self.drag_offset)

    def mouseReleaseEvent(self, event) -> None:
        self.drag_offset = None


def main() -> None:
    app = QApplication([])

    state = StateManager.load_state()
    plant = Plant(state)

    shelf = ShelfWindow()
    shelf.show()

    window = PlantWindow(plant)
    window.show()

    app.exec_()


if __name__ == "__main__":
    main()

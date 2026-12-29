"""The potting bench: choose a pot, scoop in soil, then set the plant in by hand."""

import random
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication

from desktop_plants import plant_art
from desktop_plants.furniture import WOODS
from desktop_plants.pixelui import (
    EDGE,
    FADED,
    INK,
    LEAF,
    LEAF_DARK,
    PAPER,
    SHADE,
    Page,
    PixelWindow,
)
from desktop_plants.plant_art import Look

WIDTH, HEIGHT, BENCH_Y = 400, 312, 270
POT_X = 292  # where the new pot stands
SCOOPS = 3


class PottingBench(PixelWindow):
    def __init__(
        self,
        name: str,
        look: Look,
        done: Callable[[str, str], None],
        sound: Callable[[str], None],
    ):
        super().__init__(WIDTH, HEIGHT)
        self.setWindowTitle("Potting bench")
        self.name, self.plant, self.done, self.sound = name, look, done, sound
        self.frame_size = plant_art.frame(look.habit)
        self.shape, self.pot = look.shape, look.pot
        self.scoops, self.planted = 0, False
        bare = replace(look, shape="bare", in_glass=False)
        self.bare = plant_art.draw(bare).image
        self.crumbs: list[list[float]] = []
        self.crumb_timer = QTimer(self, interval=40)
        self.crumb_timer.timeout.connect(self._fall)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.center() - QPoint(self.width() // 2, self.height() // 2))
        self.refresh()

    # Steps

    def choose_shape(self, shape: str) -> None:
        self.shape = shape
        self.sound("place")

    def choose_color(self, pot: str) -> None:
        self.pot = pot

    def scoop(self) -> None:
        if self.scoops >= SCOOPS or self.crumbs:
            return
        self.scoops += 1
        self.sound("pot")
        half, top = self.frame_size.pot_half // 2, BENCH_Y - self.frame_size.pot_height
        self.crumbs = [
            [POT_X + random.randint(-half, half), top - random.randint(8, 46), 0.0]
            for _ in range(36)
        ]
        self.crumb_timer.start()

    def _fall(self) -> None:
        top = BENCH_Y - self.frame_size.pot_height
        for crumb in self.crumbs:
            crumb[2] += 0.9
            crumb[1] += crumb[2]
        self.crumbs = [c for c in self.crumbs if c[1] < top]
        if not self.crumbs:
            self.crumb_timer.stop()
        self.refresh()

    def set_plant(self) -> None:
        if self.scoops < SCOOPS or self.planted:
            return
        self.planted = True
        self.sound("pot")
        self.done(self.shape, self.pot)
        QTimer.singleShot(1400, self, self.close)

    # Drawing

    def compose(self, page: Page) -> None:
        wood = WOODS["oak"]
        page.box(0, 0, WIDTH, HEIGHT, PAPER)
        for x in range(18, WIDTH - 4, 28):
            page.fill(x, 2, 1, BENCH_Y - 6, SHADE)
        page.fill(1, BENCH_Y - 8, WIDTH - 2, HEIGHT - BENCH_Y + 7, wood[3])
        page.fill(1, BENCH_Y - 8, WIDTH - 2, 1, wood[4])
        page.fill(1, BENCH_Y + 12, WIDTH - 2, 1, wood[0])
        page.fill(1, BENCH_Y + 13, WIDTH - 2, HEIGHT - BENCH_Y - 14, wood[2])
        for x in range(60, WIDTH, 110):
            page.fill(x, BENCH_Y + 13, 1, HEIGHT - BENCH_Y - 14, wood[1])

        page.text(12, 7, f"Potting {self.name}", LEAF_DARK, bold=True, width=320)
        page.text(12, 22, self._hint())
        if page.click(WIDTH - 22, 6, 14, 14, self.close):
            page.box(WIDTH - 22, 6, 14, 14, SHADE)
        page.text(WIDTH - 18, 6, "x", INK, bold=True)
        if not self.planted:
            self._choices(page)
        self._sack(page)
        self._pot(page)

    def _hint(self) -> str:
        if self.planted:
            return "All settled in."
        if self.scoops < SCOOPS:
            return f"Choose a pot, then scoop soil from the sack ({self.scoops} of {SCOOPS})."
        return "Now set the plant into the pot."

    def _choices(self, page: Page) -> None:
        for i, (shape, title) in enumerate(plant_art.SHAPES.items()):
            x, chosen = 12 + i * 47, shape == self.shape
            hover = page.click(x, 42, 45, 52, lambda shape=shape: self.choose_shape(shape))
            back = "#ffffff" if chosen or hover else PAPER
            page.box(x, 42, 45, 52, back, LEAF if chosen else EDGE)
            image = plant_art.draw_pot(shape, self.pot, filled=False)
            page.painter.drawImage(x + (45 - image.width()) // 2, 46, image)
            page.centered(x, 79, 45, title, color=LEAF_DARK if chosen else FADED)
        for i, (pot, colors) in enumerate(plant_art.POTS.items()):
            page.swatch(
                12 + i * 19, 100, colors[2], pot == self.pot, lambda pot=pot: self.choose_color(pot)
            )

    def _sack(self, page: Page) -> None:
        left, top, wide = 28, BENCH_Y - 78, 62
        hover = self.scoops < SCOOPS and page.click(left, top - 8, wide, 86, self.scoop)
        soil = plant_art.WET_SOIL
        for y in range(BENCH_Y - top):
            bulge = min(4, y // 3, (BENCH_Y - top - y) // 2)
            page.fill(left - bulge, top + y, wide + 2 * bulge, 1, "#7a4841")
            page.fill(left - bulge + 1, top + y, wide + 2 * bulge - 2, 1, "#d7b594")
            page.fill(left + wide + bulge - 9, top + y, 8, 1, "#c09473")
        page.fill(left + 3, top - 5, wide - 6, 7, soil[0])
        page.fill(left + 8, top - 8, wide - 18, 4, soil[1])
        page.fill(left, top + 2, wide, 4, "#e7d5b3")
        page.box(left + 9, top + 24, wide - 18, 30, LEAF if hover else "#ebede9", LEAF_DARK)
        ink = "#ffffff" if hover else LEAF_DARK
        page.centered(left + 9, top + 32, wide - 18, "SOIL", color=ink, bold=True)

    def _pot(self, page: Page) -> None:
        size = self.frame_size
        corner = (POT_X - size.center, BENCH_Y - size.foot[1])
        if self.planted:
            finished = replace(self.plant, shape=self.shape, pot=self.pot, in_glass=False, wet=True)
            page.painter.drawImage(*corner, plant_art.draw(finished).image)
            return
        filled = self.scoops == SCOOPS and not self.crumbs
        image = plant_art.draw_pot(self.shape, self.pot, size, filled)
        page.painter.drawImage(POT_X - image.width() // 2, BENCH_Y - size.pot_height - 2, image)
        for x, y, _ in self.crumbs:
            page.fill(round(x), round(y), 2, 2, plant_art.WET_SOIL[1])
        if filled:
            area = (POT_X - size.pot_half - 20, BENCH_Y - size.pot_height - 50)
            page.click(*area, 2 * size.pot_half + 40, size.pot_height + 60, self.set_plant)
            held = self.pointer if self.pointer.x() >= 0 else QPoint(170, 190)
            page.painter.drawImage(held.x() - size.center, held.y() - size.soil_y - 6, self.bare)

    def mouseMoveEvent(self, event) -> None:
        super().mouseMoveEvent(event)
        if self.scoops == SCOOPS and not self.planted and self.grab_point is None:
            self.refresh()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()

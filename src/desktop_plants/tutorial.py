"""The first minutes: one short task at a time, done with the real tools. Can be skipped."""

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication

from desktop_plants import tools
from desktop_plants.pixelui import (
    FADED,
    INK,
    LEAF_DARK,
    LEAF_LIGHT,
    PAPER,
    Page,
    PixelWindow,
)

CHOOSE = "choose"  # the player hasn't picked plants yet, see the book's welcome page
STEPS = {
    "water": ("Water a plant", "Click the watering can to pick it up, then click a plant."),
    "look": (
        "See how it is doing",
        "Right-click to put the can back. Then click a plant to see if it is thirsty or healthy.",
    ),
    "move": (
        "Make it yours",
        "Drag a plant or a piece of furniture to another place. Plants fit on shelves and tables.",
    ),
    "book": (
        "Open the garden book",
        "Click the green book. It has your plants, new species, furniture, rooms and a cat.",
    ),
    "end": (
        "That is all!",
        "Plants grow in real time, even while the game is closed. Looking in once a week is "
        "enough. Healthy plants bring points for new things.",
    ),
}
WIDTH, HEIGHT = 250, 83


class Tutorial(PixelWindow):
    """A note at the top of the screen, with an arrow at what it talks about."""

    def __init__(self, desktop):
        super().__init__(WIDTH, HEIGHT)
        self.desktop = desktop
        self.setWindowTitle("Tutorial")
        self.setWindowFlags(
            self.windowFlags() | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.top() + 6)
        self.arrow = Arrow()
        self.timer = QTimer(self, interval=300)
        self.timer.timeout.connect(self._point)

    @property
    def step(self) -> str:
        return self.desktop.data.tutorial

    def start(self) -> None:
        self._go("water")

    def resume(self) -> None:
        """Show the current step, if there is one."""
        if self.step in STEPS and self.desktop.visible:
            self.refresh()
            self.show()
            self.timer.start()
        else:
            self.pause()

    def pause(self) -> None:
        self.timer.stop()
        self.arrow.hide()
        self.hide()

    def did(self, step: str) -> None:
        """The player did something. Only what the current step asks for counts."""
        if step == self.step and step in STEPS:
            names = [*STEPS, ""]
            self._go(names[names.index(step) + 1])

    def finish(self) -> None:
        self._go("")

    def _go(self, step: str) -> None:
        self.desktop.data.tutorial = step
        self.desktop.save()
        self.resume()

    def _target(self) -> QPoint | None:
        """The top of what the player should click next."""
        desktop, item = self.desktop, None
        if self.step == "book":
            item = desktop.tool_items[tools.BOOK]
        elif self.step == "water" and not desktop.held:
            item = desktop.tool_items[tools.CAN]
        elif self.step in ("water", "look") and desktop.garden.plants:
            return desktop.plant_top(desktop.garden.plants[0])
        return item.pos() + QPoint(item.width() // 2, 0) if item else None

    def _point(self) -> None:
        self.arrow.point_at(self._target())

    def compose(self, page: Page) -> None:
        title, words = STEPS[self.step]
        page.box(0, 0, WIDTH, HEIGHT, PAPER)
        page.text(10, 6, title, LEAF_DARK, bold=True)
        page.paragraph(10, 21, WIDTH - 20, words)
        if self.step == "end":
            page.button(WIDTH - 58, 61, "Done", self.finish, width=48, color=LEAF_LIGHT)
        else:
            number = list(STEPS).index(self.step) + 1
            page.text(10, 63, f"{number} of {len(STEPS) - 1}", FADED)
            page.button(WIDTH - 88, 61, "Skip tutorial", self.finish, width=78)


class Arrow(PixelWindow):
    """Bobs above something. Clicks go through it."""

    def __init__(self):
        super().__init__(21, 21)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.up = False
        self.refresh()

    def point_at(self, spot: QPoint | None) -> None:
        if spot is None:
            self.hide()
            return
        self.up = not self.up
        self.move(spot - QPoint(self.width() // 2, self.height() + (12 if self.up else 4)))
        self.show()

    def compose(self, page: Page) -> None:
        for grow, color in ((1, INK), (0, "#e8c170")):
            page.fill(7 - grow, 2 - grow, 7 + 2 * grow, 9 + grow, color)
            for i in range(9):
                page.fill(2 + i - grow, 10 + i, 17 - 2 * i + 2 * grow, 1 + grow, color)
        page.fill(7, 2, 2, 8, "#e7d5b3")

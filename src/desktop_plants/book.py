"""The garden book: every page of the game's interface, painted as an open book."""

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QImage

from desktop_plants import autostart, backdrop, furniture, plant_art
from desktop_plants.botany import HABITS
from desktop_plants.furniture import KINDS, WOODS
from desktop_plants.garden import Plant
from desktop_plants.pixelui import (
    EDGE,
    FADED,
    INK,
    LEAF,
    LEAF_DARK,
    LEAF_LIGHT,
    LINE,
    PAPER,
    SHADE,
    WARN,
    WATER,
    Page,
    PixelWindow,
)
from desktop_plants.plant_art import Look
from desktop_plants.species import all_species

WIDTH, HEIGHT = 422, 256
LEFT, RIGHT, TOP, PAGE = 20, 210, 18, 172  # page corners and text width
ROWS = 13
TABS = [
    ("plants", "Plants", "#4d8f45"),
    ("species", "Species", "#b9573c"),
    ("furniture", "Furniture", "#a87440"),
    ("room", "Room", "#5179a8"),
    ("settings", "Settings", "#74658f"),
]
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
MAX_NAME = 28


def date(timestamp: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(timestamp))


class GardenBook(PixelWindow):
    def __init__(self, desktop):
        super().__init__(WIDTH, HEIGHT)
        self.desktop = desktop
        self.setWindowTitle("Garden book")
        self.tab = "plants"
        self.plant_id = self.piece_id = None
        self.species_id = next(iter(all_species()))
        self.first_row = 0
        self.typing: str | None = None  # the new name while renaming
        self.confirming = False
        self.turning = 0  # frames left of the page turn
        self.drawings: dict[object, QImage] = {}
        self.page_timer = QTimer(self, interval=40)
        self.page_timer.timeout.connect(self._turn)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.center() - QPoint(self.width() // 2, self.height() // 2))

    # Opening

    def open_at(self, tab: str, plant_id: str | None = None, piece_id: str | None = None) -> None:
        self.plant_id = plant_id or self.plant_id
        self.piece_id = piece_id or self.piece_id
        self.go(tab)
        if plant_id:
            order = [p.id for p, _ in self._family()]
            self.first_row = order.index(plant_id) // ROWS * ROWS
        self.refresh()
        self.show()
        self.raise_()
        self.activateWindow()

    def go(self, tab: str) -> None:
        if tab != self.tab:
            self.turning = 5
            self.page_timer.start()
            self.desktop.sound("page")
        self.tab, self.first_row = tab, 0
        self._settle()

    def _settle(self) -> None:
        self.typing, self.confirming = None, False

    def _turn(self) -> None:
        self.turning -= 1
        if self.turning <= 0:
            self.page_timer.stop()
        self.refresh()

    def keyPressEvent(self, event) -> None:
        if self.typing is None:
            if event.key() == Qt.Key.Key_Escape:
                self.close()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._finish_rename()
        elif event.key() == Qt.Key.Key_Escape:
            self._settle()
        elif event.key() == Qt.Key.Key_Backspace:
            self.typing = self.typing[:-1]
        elif event.text().isprintable():
            self.typing = (self.typing + event.text())[:MAX_NAME]
        self.refresh()

    # Drawing

    def compose(self, page: Page) -> None:
        self._cover(page)
        getattr(self, f"_{self.tab}_page")(page)
        for i, (_, name, color) in enumerate(TABS):  # name the bookmark under the pointer
            if self.pointer.x() >= 392 and 20 + i * 36 <= self.pointer.y() < 50 + i * 36:
                page.box(326, 26 + i * 36, 62, 17, color)
                page.centered(326, 27 + i * 36, 62, name, color="#ffffff")
        if self.turning > 0:
            width = round((PAGE + 18) * self.turning / 5)
            page.hits.clear()
            page.fill(RIGHT - 8, TOP - 10, width, HEIGHT - 20, SHADE)
            page.fill(RIGHT - 8 + width, TOP - 10, 2, HEIGHT - 20, EDGE)

    def _cover(self, page: Page) -> None:
        for i, (tab, _, color) in enumerate(TABS):
            chosen = tab == self.tab
            y = 20 + i * 36
            hover = page.click(394, y, 28, 30, lambda tab=tab: self.go(tab))
            out = 418 if chosen else 415 if hover else 412
            page.box(386, y, out - 386, 30, color)
            _icon(page, tab, out - 11, y + 8)
        page.box(0, 0, 394, HEIGHT, "#6b4128", "#3a2015")
        page.fill(3, 2, 388, 1, "#8c5a3a")
        for layer in range(4):  # the edges of the pages underneath
            color = EDGE if layer % 2 else SHADE
            page.fill(5 + layer, HEIGHT - 6 - layer, 384 - 2 * layer, 1, color)
            page.fill(5 + layer, 6, 1, HEIGHT - 12, color)
            page.fill(388 - layer, 6, 1, HEIGHT - 12, color)
        page.fill(9, 6, 376, HEIGHT - 15, PAPER)
        for i, color in enumerate(["#d8c69c", "#e2d2aa", "#ecdeba", "#f2e6c8"]):
            for side in (196 - 3 * i - 3, 197 + 3 * i):  # the fold
                page.fill(side, 6, 3, HEIGHT - 15, color)
        page.fill(196, 6, 1, HEIGHT - 15, "#b9a577")
        for x, y, turn_x, turn_y in ((13, 10, 1, 1), (380, HEIGHT - 14, -1, -1)):
            for dx, dy in ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (3, 1), (0, 2), (2, 2), (1, 3)):
                page.fill(x + dx * turn_x, y + dy * turn_y, 1, 1, LEAF_LIGHT)
        if page.click(368, 9, 14, 13, self.close):
            page.box(368, 9, 14, 13, WARN)
            page.text(372, 8, "x", "#ffffff", bold=True)
        else:
            page.text(372, 8, "x", FADED, bold=True)

    def _title(self, page: Page, x: int, words: str) -> None:
        page.text(x, TOP - 4, words, LEAF_DARK, bold=True)
        page.fill(x, TOP + 11, PAGE - (18 if x == RIGHT else 0), 1, EDGE)

    def _list(self, page: Page, rows: list[tuple[str, str, int, Callable[[], None]]], chosen: str):
        """Rows of (id, words, indent, act), a few at a time."""
        for i, (key, words, indent, act) in enumerate(rows[self.first_row :][:ROWS]):
            y = TOP + 16 + i * 15
            hover = page.click(LEFT, y, PAGE, 15, act)
            if key == chosen:
                page.box(LEFT, y, PAGE, 15, LEAF, LEAF_DARK)
            elif hover:
                page.box(LEFT, y, PAGE, 15, SHADE, SHADE)
            x = LEFT + 5 + indent * 9
            if indent:
                page.fill(x - 6, y + 2, 1, 6, FADED)
                page.fill(x - 6, y + 7, 4, 1, FADED)
            color = "#ffffff" if key == chosen else INK
            page.text(x, y, words, color, width=LEFT + PAGE - 4 - x)
        if self.first_row:
            page.button(LEFT, 230, "Back", lambda: self._scroll(-ROWS))
        if len(rows) > self.first_row + ROWS:
            page.button(LEFT + PAGE - 40, 230, "More", lambda: self._scroll(ROWS), width=40)

    def _scroll(self, by: int) -> None:
        self.first_row = max(0, self.first_row + by)

    def _drawing(self, key: object, draw: Callable[[], QImage]) -> QImage:
        if key not in self.drawings:
            if len(self.drawings) > 60:
                self.drawings.clear()
            self.drawings[key] = draw()
        return self.drawings[key]

    # My plants

    def _family(self) -> list[tuple[Plant, int]]:
        """Plants with their depth in the family tree, children below their parent."""
        plants = self.desktop.garden.plants
        known = {p.id for p in plants}
        found = []

        def add(plant: Plant, depth: int) -> None:
            found.append((plant, depth))
            for child in plants:
                if child.parent_id == plant.id:
                    add(child, depth + 1)

        for plant in plants:
            if plant.parent_id not in known:
                add(plant, 0)
        return found

    def _choose_plant(self, plant_id: str) -> None:
        self.plant_id = plant_id
        self._settle()

    def _plants_page(self, page: Page) -> None:
        self._title(page, LEFT, "My plants")
        family = self._family()
        if not family:
            page.paragraph(LEFT, TOP + 20, PAGE, "No plants yet. Look for one under Species.")
            return
        if self.plant_id not in {p.id for p, _ in family}:
            self.plant_id = family[0][0].id
        rows = [
            (p.id, p.name, min(depth, 6), lambda p=p: self._choose_plant(p.id))
            for p, depth in family
        ]
        self._list(page, rows, self.plant_id)
        self._plant_details(page, next(p for p, _ in family if p.id == self.plant_id))

    def _plant_details(self, page: Page, plant: Plant) -> None:
        species = plant.species
        if self.typing is None:
            end = page.text(RIGHT, TOP - 4, plant.name, LEAF_DARK, bold=True, width=PAGE - 50)
            if page.click(RIGHT, TOP - 5, end - RIGHT + 14, 15, lambda: self._rename(plant)):
                page.fill(RIGHT, TOP + 8, end - RIGHT, 1, LEAF_DARK)
            for i in range(5):  # a small pencil
                page.fill(end + 5 + i, TOP + 5 - i, 2, 2, FADED if i else INK)
        else:
            page.box(RIGHT - 3, TOP - 5, PAGE - 20, 16, "#ffffff")
            page.text(RIGHT, TOP - 4, self.typing + "_", INK, bold=True, width=PAGE - 28)
        page.text(RIGHT, TOP + 11, species.scientific_name, FADED, italic=True)

        drawing = self.desktop.pictures[plant.id].drawing
        page.picture(drawing, RIGHT + 48, TOP + 14, plant_art.WIDTH, plant_art.HEIGHT)
        y = TOP + 28
        page.text(RIGHT, y, plant.status, width=70)
        page.text(RIGHT, y + LINE, f"{plant.leaves} leaves")
        if plant.generation > 1:
            page.text(RIGHT, y + 2 * LINE, f"Generation {plant.generation}")

        y = TOP + 134
        page.text(RIGHT, y, "Water")
        page.bar(RIGHT + 40, y + 3, plant.moisture, WATER)
        page.text(RIGHT, y + LINE, "Health")
        page.bar(RIGHT + 40, y + LINE + 3, plant.health, LEAF)

        y += 2 * LINE + 3
        origin = f"Taken from {plant.parent_name}" if plant.parent_name else "First of its family"
        page.text(RIGHT, y, f"{date(plant.planted_at)}  {origin}", FADED, width=PAGE)
        for when, what in plant.journal[:0:-1][:1]:  # the latest, after how it began
            page.text(RIGHT, y + LINE, f"{date(when)}  {what}", FADED, width=PAGE)

        y = 226
        if self.confirming:
            page.text(RIGHT, y, "Gone for good?", WARN)
            page.button(RIGHT + 84, y, "Yes", lambda: self._remove(plant), color="#e8b7a4")
            page.button(RIGHT + 122, y, "Keep it", self._settle)
            return
        for i, (pot, colors) in enumerate(plant_art.POTS.items()):
            if not plant.in_glass:
                page.swatch(
                    RIGHT + i * 18,
                    y + 1,
                    colors[2],
                    plant.pot == pot,
                    lambda pot=pot: self.desktop.set_pot(plant, pot),
                )
        page.button(RIGHT + 104, y, "Give away", self._ask_remove)

    def _rename(self, plant: Plant) -> None:
        self.typing = plant.name

    def _finish_rename(self) -> None:
        plant = next((p for p in self.desktop.garden.plants if p.id == self.plant_id), None)
        if plant and self.typing.strip():
            plant.name = self.typing.strip()
            self.desktop.save()
        self._settle()

    def _ask_remove(self) -> None:
        self.confirming = True

    def _remove(self, plant: Plant) -> None:
        self._settle()
        self.desktop.remove(plant)

    # Species

    def _choose_species(self, species_id: str) -> None:
        self.species_id = species_id

    def _species_page(self, page: Page) -> None:
        self._title(page, LEFT, "Species")
        rows = [
            (s.id, s.name, 0, lambda s=s: self._choose_species(s.id))
            for s in all_species().values()
        ]
        self._list(page, rows, self.species_id)

        species = all_species()[self.species_id]
        self._title(page, RIGHT, species.name)
        page.text(RIGHT, TOP + 13, species.scientific_name, FADED, italic=True)

        def draw() -> QImage:
            sample = Plant(species.id, species.name, 0, id=species.id)
            return plant_art.draw(Look(species.habit, sample.shoots, 14)).image

        image = self._drawing(species.id, draw).copy(0, 21, plant_art.WIDTH, 72)
        page.picture(image, RIGHT + 28, TOP + 20, plant_art.WIDTH, 72)
        days = (1 - species.dry_below) / species.water_use_per_day
        rooting = f"Cuttings root in {species.root_days:.0f} days."
        if HABITS[species.habit].offset_rooted:
            rooting = "Its pups already have roots."
        facts = f"A full watering lasts {days:.0f} days. {rooting}"
        y = page.paragraph(RIGHT, TOP + 94, PAGE, species.about)
        page.paragraph(RIGHT, y + 2, PAGE, facts, LEAF_DARK)
        page.button(RIGHT, 226, "Bring one home", lambda: self.desktop.add_plant(species.id))

    # Furniture

    def _choose_piece(self, piece_id: str) -> None:
        self.piece_id = piece_id

    def _furniture_page(self, page: Page) -> None:
        self._title(page, LEFT, "Catalog")
        for i, (kind, shape) in enumerate(KINDS.items()):
            x, y = LEFT + i % 2 * 88, TOP + 16 + i // 2 * 53
            hover = page.click(x, y, 84, 50, lambda kind=kind: self._buy(kind))
            page.box(x, y, 84, 50, SHADE if hover else "#fdf6e3", EDGE)
            drawing = self._drawing(("piece", kind), lambda kind=kind: furniture.draw(kind, "oak"))
            page.picture(drawing, x + 2, y + 2, 80, 32)
            page.centered(x, y + 35, 84, shape.name, color=LEAF_DARK if hover else INK)

        self._title(page, RIGHT, "In my garden")
        pieces = self.desktop.data.furniture
        if not pieces:
            page.paragraph(RIGHT, TOP + 18, PAGE, "Click something in the catalog to add it.")
            return
        if self.piece_id not in {p.id for p in pieces}:
            self.piece_id = pieces[-1].id
        number = next(i for i, p in enumerate(pieces) if p.id == self.piece_id)
        piece = pieces[number]
        page.text(RIGHT, TOP + 16, KINDS[piece.kind].name, bold=True)
        page.text(RIGHT + PAGE - 42, TOP + 16, f"{number + 1} of {len(pieces)}", FADED)
        drawing = self._drawing(
            (piece.kind, piece.wood, self.desktop.sky),
            lambda: furniture.draw(piece.kind, piece.wood, self.desktop.sky),
        )
        page.picture(drawing, RIGHT, TOP + 32, PAGE, 114)
        for i, (wood, colors) in enumerate(WOODS.items()):
            page.swatch(
                RIGHT + i * 18,
                TOP + 154,
                colors[2],
                piece.wood == wood,
                lambda wood=wood: self.desktop.set_wood(piece, wood),
            )
        page.button(
            RIGHT + 100, TOP + 153, "Put away", lambda: self.desktop.remove_furniture(piece)
        )
        if len(pieces) > 1:
            before, after = pieces[number - 1], pieces[(number + 1) % len(pieces)]
            page.button(RIGHT, 226, "Previous", lambda: self._choose_piece(before.id))
            page.button(RIGHT + 100, 226, "Next", lambda: self._choose_piece(after.id))

    def _buy(self, kind: str) -> None:
        self.desktop.add_furniture(kind)
        self.piece_id = self.desktop.data.furniture[-1].id

    # Room

    def _room_page(self, page: Page) -> None:
        self._title(page, LEFT, "Room")
        self._title(page, RIGHT, "Background")
        if not backdrop.SUPPORTED:
            page.paragraph(LEFT, TOP + 18, PAGE, "Backgrounds need Windows for now.")
            return
        for i, (name, (title, _)) in enumerate(backdrop.SCENES.items()):
            x = (LEFT if i < 3 else RIGHT) + 14
            y = TOP + 16 + i % 3 * 66
            act = lambda name=name: self.desktop.set_background(name)  # noqa: E731
            hover = page.click(x, y, 140, 62, act)
            chosen = self.desktop.settings.background == name
            page.box(x, y, 140, 62, LEAF if chosen else SHADE if hover else "#fdf6e3", EDGE)
            image = self._drawing(
                ("scene", name),
                lambda name=name: backdrop.draw(name, 384, 216).scaled(
                    134, 45, Qt.AspectRatioMode.IgnoreAspectRatio
                ),
            )
            page.painter.drawImage(x + 3, y + 3, image)
            page.centered(x, y + 48, 140, title, color="#ffffff" if chosen else INK)
        if self.desktop.settings.background:
            page.button(
                RIGHT + 14, 229, "My own wallpaper", lambda: self.desktop.set_background("")
            )
        page.text(LEFT + 14, 230, "Changes your wallpaper", FADED)

    # Settings

    def _settings_page(self, page: Page) -> None:
        desktop, settings = self.desktop, self.desktop.settings
        self._title(page, LEFT, "Settings")
        y = TOP + 20
        page.check(LEFT, y, "Sounds", settings.sound, lambda: desktop.set_sound(not settings.sound))
        page.check(
            LEFT,
            y + 18,
            "Keep above other windows",
            settings.on_top,
            lambda: desktop.set_behavior(on_top=not settings.on_top),
        )
        page.check(
            LEFT,
            y + 36,
            "Lock, clicks pass through",
            settings.locked,
            lambda: desktop.set_behavior(locked=not settings.locked),
        )
        if autostart.SUPPORTED:
            on = autostart.is_enabled()
            page.check(
                LEFT, y + 54, "Start with Windows", on, lambda: autostart.set_enabled(not on)
            )
        page.text(LEFT, y + 82, "Size of the garden")
        x = LEFT
        for name, size in SIZES.items():
            color = LEAF_LIGHT if settings.size == size else SHADE
            x = 4 + page.button(
                x, y + 97, name, lambda size=size: desktop.set_size(size), color=color
            )
        page.button(LEFT, y + 126, "Bring the tool rack here", desktop.fetch_rack)
        page.button(LEFT, 226, "Leave the garden", QGuiApplication.quit, color="#e8b7a4")

        self._title(page, RIGHT, "How to garden")
        y = TOP + 18
        for words in (
            "Take a tool from the rack, then click a plant. Right-click, or click the rack, "
            "to hang it back.",
            "The can waters. The shears cut stems and runners at the red marks.",
            "The trowel moves rooted cuttings into pots and lifts out pups.",
            "Click a plant to see how it is doing. Right-click it for its page in this book.",
            "While the garden is locked, use the plant icon next to the clock.",
        ):
            y = page.paragraph(RIGHT, y, PAGE, words) + 4


ICONS = {
    "plants": "..#..#.. .##.###. .######. ...##... ...#.... .######. ..####..",
    "species": "..##.. .#..#. #....# #....# .#..#. ..###. .....#",
    "furniture": "#..... #..... #..... ###### #....# #....# #....#",
    "room": "####### #..#..# #..#..# ####### #..#..# #..#..# #######",
    "settings": ".#.#.#. .#.###. .#..#.. ###.#.. .#..#.# .#..### .#..#.#",
}


def _icon(page: Page, tab: str, x: int, y: int) -> None:
    for dy, row in enumerate(ICONS[tab].split()):
        for dx, cell in enumerate(row):
            if cell == "#":
                page.fill(x - 3 + dx, y + 3 + dy, 1, 1, "#fff6e0")

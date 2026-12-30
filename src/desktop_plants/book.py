"""The garden book: every page of the game's interface, painted as an open book."""

import time
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFontMetrics, QGuiApplication, QImage

from desktop_plants import autostart, backdrop, cat_art, furniture, plant_art, progress
from desktop_plants.botany import HABITS
from desktop_plants.debug import LIGHTS, SKIPS, SPEEDS
from desktop_plants.furniture import KINDS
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
    font,
)
from desktop_plants.plant_art import Look
from desktop_plants.save import Cat
from desktop_plants.species import all_species

WIDTH, HEIGHT = 422, 256
LEFT, RIGHT, TOP, PAGE = 20, 210, 18, 172  # page corners and text width
ROWS = 13
CATALOG = 4  # pieces of furniture on a page
TABS = [
    ("plants", "Plants", "#4d8f45"),
    ("species", "Species", "#b9573c"),
    ("furniture", "Furniture", "#a87440"),
    ("cat", "Cat", "#da863e"),
    ("room", "Room", "#5179a8"),
    ("progress", "Points", "#de9e41"),
    ("settings", "Settings", "#74658f"),
]
DEBUG_TAB = ("debug", "Debug", "#6b4128")
# Offered to a new player; the rest is in the catalog
FIRST_PIECES = (
    ("shelf", "hanger", "stand", "stool"),
    ("table", "long_shelf", "lamp", "rug", "ladder", "armchair"),
)
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
MAX_NAME = 28


def date(timestamp: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(timestamp))


def _points(count: int) -> str:
    return "1 point" if count == 1 else f"{count} points"


class GardenBook(PixelWindow):
    def __init__(self, desktop):
        super().__init__(WIDTH, HEIGHT)
        self.desktop = desktop
        self.setWindowTitle("Garden book")
        self.tabs = [*TABS, DEBUG_TAB] if desktop.debug else TABS
        self.tab_top, self.tab_gap = (8, 30) if desktop.debug else (14, 33)
        self.tab = "plants"
        self.plant_id = self.piece_id = None
        self.species_id = next(iter(all_species()))
        self.first_row = 0
        self.typing: str | None = None  # the new name while renaming
        self.confirming = False
        self.kind = "shelf"  # of furniture
        self.wanted = ""  # a room that was clicked once
        self.draft = Cat("Mia")  # until one is adopted
        self.picked: list[str] = []  # by a new player
        self.welcome_step = 0
        self.turning = 0  # frames left of the page turn
        self.drawings: dict[object, QImage] = {}
        self.page_timer = QTimer(self, interval=40)
        self.page_timer.timeout.connect(self._turn)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.center() - QPoint(self.width() // 2, self.height() // 2))

    # Opening

    def open_at(self, tab: str, plant_id: str | None = None, piece_id: str | None = None) -> None:
        self.plant_id = plant_id or self.plant_id
        if piece_id:
            self.piece_id = piece_id
            pieces = self.desktop.data.furniture
            self.kind = next(p.kind for p in pieces if p.id == piece_id)
        self.go(tab)
        if plant_id:
            order = [p.id for p, _ in self._family()]
            self.first_row = order.index(plant_id) // ROWS * ROWS
        if piece_id:
            self.first_row = list(KINDS).index(self.kind) // CATALOG * CATALOG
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
        self.typing, self.confirming, self.wanted = None, False, ""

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
        for i, (_, name, color) in enumerate(
            self._shown_tabs()
        ):  # name the bookmark under the pointer
            y = self.tab_top + i * self.tab_gap
            if self.pointer.x() >= 392 and y <= self.pointer.y() < y + 30:
                page.box(326, y + 6, 62, 17, color)
                page.centered(326, y + 7, 62, name, color="#ffffff")
        if self.turning > 0:
            width = round((PAGE + 18) * self.turning / 5)
            page.hits.clear()
            page.details = [d for d in page.details if d[0].x() < (RIGHT - 8) * self.scale]
            page.fill(RIGHT - 8, TOP - 10, width, HEIGHT - 20, SHADE)
            page.fill(RIGHT - 8 + width, TOP - 10, 2, HEIGHT - 20, EDGE)

    def _shown_tabs(self) -> list[tuple[str, str, str]]:
        return [] if self.tab == "welcome" else self.tabs

    def _cover(self, page: Page) -> None:
        for i, (tab, _, color) in enumerate(self._shown_tabs()):
            chosen = tab == self.tab
            y = self.tab_top + i * self.tab_gap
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
            if key in all_species() and not self._open(key):
                color = "#e7d5b3" if key == chosen else FADED
                self._right(page, LEFT + PAGE - 4, y, _points(progress.PRICES[key]), color)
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

    # Welcome

    def _welcome_page(self, page: Page) -> None:
        """A new player chooses plants on the first spread and furniture on the second."""
        left = progress.FIRST_POINTS - sum(progress.PRICES[thing] for thing in self.picked)
        plants = [thing for thing in self.picked if thing in progress.SPECIES]
        if self.welcome_step == 0:
            everything = sorted(all_species(), key=progress.PRICES.get)
            groups = everything[:4], everything[4:]
            self._title(page, LEFT, "Welcome to your garden!")
            words = f"You have {_points(int(progress.FIRST_POINTS))} to start with. "
            words += "Choose your first plants. More points will come, and so can the others."
            self._title(page, RIGHT, "Choose plants")
        else:
            groups = FIRST_PIECES
            self._title(page, LEFT, "A place for them")
            words = "Now some furniture, if you like. Plants can also stand on the floor. "
            words += "Keep what is left for later."
            self._title(page, RIGHT, "Choose furniture")
        page.paragraph(LEFT, TOP + 16, PAGE, words)
        self._right(page, RIGHT + PAGE - 20, TOP - 4, f"{int(left)} left", "#be772b", bold=True)
        for x, top, group in ((LEFT, 94, groups[0]), (RIGHT, 32, groups[1])):
            for i, thing in enumerate(group):
                self._offer_first(page, x + i % 2 * 87, top + i // 2 * 65, thing, left)
        if self.welcome_step == 0:
            if plants:
                go_on = RIGHT + PAGE - 104
                page.button(go_on, 229, "Next: furniture", self._next, width=104, color=LEAF_LIGHT)
            else:
                page.text(RIGHT, 230, "Pick at least one plant.", FADED)
        else:
            page.button(RIGHT, 229, "Back", self._next)
            page.button(
                RIGHT + PAGE - 104, 229, "Start my garden", self._begin, width=104, color=LEAF_LIGHT
            )

    def _offer_first(self, page: Page, x: int, y: int, thing: str, left: float) -> None:
        price, picked = progress.PRICES[thing], thing in self.picked
        can = picked or price <= left
        hover = can and page.click(x, y, 84, 62, lambda: self._pick(thing))
        page.box(x, y, 84, 62, SHADE if hover else "#fdf6e3", LEAF if picked else EDGE)
        if picked:
            page.box(x + 1, y + 1, 82, 60, SHADE if hover else "#fdf6e3", LEAF)
        if thing in progress.SPECIES:
            name, picture = all_species()[thing].name, self._species_picture(thing)
        else:
            name, picture = KINDS[thing].name, self._piece_picture(thing)
        page.picture(picture, x + 3, y + 3, 78, 32)
        if QFontMetrics(font()).horizontalAdvance(name) > 82:
            name = name.split(" ", 1)[-1]  # "Bird of Paradise" is clear enough here
        page.centered(x + 1, y + 35, 82, name, color=INK if can else FADED)
        words = "Chosen" if picked else _points(price)
        color = LEAF_DARK if picked else "#be772b" if can else FADED
        page.centered(x, y + 47, 84, words, color=color, bold=picked)

    def _pick(self, thing: str) -> None:
        if thing in self.picked:
            self.picked.remove(thing)
        else:
            self.picked.append(thing)

    def _next(self) -> None:
        self.welcome_step = 1 - self.welcome_step
        self.desktop.sound("page")

    def _begin(self) -> None:
        plants = [thing for thing in self.picked if thing in progress.SPECIES]
        self.close()
        self.tab = "plants"
        self.desktop.start_garden(plants, [t for t in self.picked if t in progress.FURNITURE])
        self.desktop.tutorial.start()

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
        page.picture(drawing, RIGHT + 60, TOP + 24, PAGE - 60, 106)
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
        if not plant.in_glass:
            page.button(RIGHT, y, "New pot", lambda: self._to_bench(plant))
        elif plant.rooted >= 1:
            page.button(RIGHT, y, "Plant it", lambda: self._to_bench(plant))
        page.button(RIGHT + 104, y, "Give away", self._ask_remove)

    def _to_bench(self, plant: Plant) -> None:
        self.close()
        self.desktop.repot(plant)

    def _rename(self, plant: Plant) -> None:
        self.typing = plant.name

    def _finish_rename(self) -> None:
        if self.tab == "cat":
            self.draft.name = self.typing.strip() or self.draft.name
            self._settle()
            self.desktop.save()
            return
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

    # Progress

    def _open(self, thing: str) -> bool:
        return self.desktop.garden.collection.has(thing)

    def _right(
        self, page: Page, x: int, y: int, words: str, color: str, bold: bool = False
    ) -> None:
        """Text that ends at x."""
        wide = QFontMetrics(font(bold=bold)).horizontalAdvance(words)
        page.text(x - wide, y, words, color, bold=bold)

    def _balance(self, page: Page, x: int) -> None:
        points = int(self.desktop.garden.collection.points)
        self._right(page, x, TOP - 4, _points(points), "#be772b", bold=True)

    def _offer(self, page: Page, x: int, y: int, words: str, thing: str) -> None:
        """A button to get something, or how many points are missing."""
        price, missing = progress.PRICES[thing], self.desktop.garden.collection.missing(thing)
        if missing:
            page.text(x, y + 1, f"{_points(price)}, you need {missing} more", FADED)
        else:
            page.button(
                x,
                y,
                f"{words}: {_points(price)}",
                lambda: self.desktop.get(thing),
                color=LEAF_LIGHT,
            )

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
        self._balance(page, LEFT + PAGE)

        species = all_species()[self.species_id]
        self._title(page, RIGHT, species.name)
        page.text(RIGHT, TOP + 13, species.scientific_name, FADED, italic=True)

        drawing, is_open = self._species_picture(species.id), self._open(species.id)
        page.picture(drawing, RIGHT, TOP + 26, PAGE, 66)
        days = (1 - species.dry_below) / species.water_use_per_day
        rooting = f"Cuttings root in {species.root_days:.0f} days."
        if species.habit == "kentia":
            rooting = "It can't be propagated."
        if HABITS[species.habit].offset_rooted:
            rooting = "Its pups already have roots."
        facts = f"A full watering lasts {days:.0f} days. {rooting}"
        y = page.paragraph(RIGHT, TOP + 94, PAGE, species.about)
        page.paragraph(RIGHT, y + 2, PAGE, facts, LEAF_DARK)
        if is_open:
            page.button(RIGHT, 226, "Bring one home", lambda: self._bring_home(species.id))
            return
        self._offer(page, RIGHT, 226, "Unlock", species.id)

    def _species_picture(self, species_id: str) -> QImage:
        species = all_species()[species_id]

        def draw() -> QImage:
            sample = Plant(species.id, species.name, 0, id=species.id)
            return plant_art.draw(Look(species.habit, sample.shoots, 14)).image

        return self._drawing(species.id, draw)

    def _bring_home(self, species_id: str) -> None:
        self.close()
        self.desktop.pot_new(species_id)

    # Furniture

    def _choose_kind(self, kind: str) -> None:
        self.kind, self.piece_id = kind, None

    def _choose_piece(self, piece_id: str) -> None:
        self.piece_id = piece_id

    def _furniture_page(self, page: Page) -> None:
        self._title(page, LEFT, "Furniture")
        mine = self.desktop.garden.collection
        for i, kind in enumerate(list(KINDS)[self.first_row :][:CATALOG]):
            x, y = LEFT + i % 2 * 88, TOP + 16 + i // 2 * 106
            hover = page.click(x, y, 84, 103, lambda kind=kind: self._choose_kind(kind))
            page.box(
                x, y, 84, 103, SHADE if hover else "#fdf6e3", LEAF if kind == self.kind else EDGE
            )
            page.picture(self._piece_picture(kind), x + 2, y + 2, 80, 72)
            page.centered(x, y + 75, 84, KINDS[kind].name, color=LEAF_DARK if hover else INK)
            stock = self.desktop.stock(kind)
            if stock:
                words, color = f"{stock} in stock", LEAF_DARK
            elif mine.has(kind):
                words, color = "In use", FADED
            else:
                words = _points(progress.PRICES[kind])
                color = FADED if mine.missing(kind) else "#be772b"
            page.centered(x, y + 88, 84, words, color=color, bold=color != FADED)
        if self.first_row:
            page.button(LEFT + PAGE - 92, TOP - 8, "Back", lambda: self._scroll(-CATALOG), width=44)
        if self.first_row + CATALOG < len(KINDS):
            page.button(LEFT + PAGE - 46, TOP - 8, "More", lambda: self._scroll(CATALOG), width=44)
        self._kind_details(page, self.kind)

    def _kind_details(self, page: Page, kind: str) -> None:
        self._title(page, RIGHT, KINDS[kind].name)
        self._balance(page, RIGHT + PAGE - 20)
        everything = self.desktop.data.furniture
        placed = [p for p in everything if p.kind == kind]
        piece = next((p for p in placed if p.id == self.piece_id), placed[0] if placed else None)
        wood = piece.wood if piece else "oak"
        lit = piece.is_lit(self.desktop.sky) if piece else False
        drawing = self._drawing((kind, wood, lit), lambda: furniture.draw(kind, wood, lit))
        page.picture(drawing, RIGHT, TOP + 15, PAGE, 92)
        stock = self.desktop.stock(kind)
        words = f"{stock} in stock, {len(placed)} in use"
        page.text(RIGHT, TOP + 110, words if stock or placed else "You don't have one yet.")
        x = RIGHT
        if stock:
            x = 4 + page.button(x, TOP + 126, "Place one", lambda: self._place(kind))
        self._offer(page, x, TOP + 126, "Buy", kind)
        if piece:
            for i, (finish, colors) in enumerate(KINDS[kind].finishes.items()):
                page.swatch(
                    RIGHT + i * 18,
                    TOP + 151,
                    colors[2],
                    furniture.finish(kind, wood) == finish,
                    lambda finish=finish: self.desktop.set_wood(piece, finish),
                )
            page.button(
                RIGHT + 100, TOP + 150, "Put away", lambda: self.desktop.remove_furniture(piece)
            )
        if len(placed) > 1:
            at = placed.index(piece)
            page.text(RIGHT, TOP + 173, f"Showing {at + 1} of {len(placed)} in use", FADED)
            after = placed[(at + 1) % len(placed)]
            page.button(RIGHT + 124, TOP + 172, "Next", lambda: self._choose_piece(after.id))
        if self.confirming:
            page.text(RIGHT, 227, f"Put away all {len(everything)}?", WARN)
            page.button(RIGHT + 96, 226, "Yes", self._store, color="#e8b7a4")
            page.button(RIGHT + 130, 226, "Keep", self._settle)
        elif everything:
            page.button(RIGHT, 226, "Put everything away", self._ask_remove)

    def _piece_picture(self, kind: str) -> QImage:
        return self._drawing(("piece", kind), lambda: furniture.draw(kind, "oak"))

    def _store(self) -> None:
        self._settle()
        self.desktop.store_furniture()

    def _place(self, kind: str) -> None:
        self.desktop.add_furniture(kind)
        self.piece_id = self.desktop.data.furniture[-1].id

    # Cat

    def _change_cat(self, **changes) -> None:
        if self.desktop.data.cat:
            self.desktop.dress(**changes)
        else:
            self.draft.look = replace(self.draft.look, **changes)

    def _cat_page(self, page: Page) -> None:
        mine = self.desktop.data.cat
        if mine:
            self.draft = mine
        look = self.draft.look
        self._title(page, LEFT, "My cat" if mine else "Adopt a cat")
        page.box(LEFT, TOP + 18, PAGE, 116, SHADE, EDGE)
        page.fill(LEFT + 1, TOP + 112, PAGE - 2, 21, EDGE)
        pose = cat_art.Pose("sit", breath=int(time.time()) % 2 == 0)
        page.painter.drawImage(LEFT + 22, TOP + 24, cat_art.draw(look, pose))
        if self.typing is None:
            end = page.text(LEFT, TOP + 140, self.draft.name, INK, bold=True, width=PAGE - 60)
            page.button(max(end + 8, LEFT + 60), TOP + 139, "Rename", self._rename_cat)
        else:
            page.box(LEFT - 3, TOP + 139, PAGE - 20, 16, "#ffffff")
            page.text(LEFT, TOP + 140, self.typing + "_", INK, bold=True, width=PAGE - 28)
        if not mine:
            page.paragraph(
                LEFT, TOP + 162, PAGE, "Cats need no care here. They nap, climb and play."
            )
            page.button(LEFT, 226, "Bring home", self._adopt, color=LEAF_LIGHT)
        elif self.confirming:
            page.text(LEFT, 227, "Find a new home?", WARN)
            page.button(LEFT + 96, 226, "Yes", self._part, color="#e8b7a4")
            page.button(LEFT + 130, 226, "Keep", self._settle)
        else:
            page.paragraph(
                LEFT, TOP + 162, PAGE, "Click to pet, drag to carry. Furniture has beds and toys."
            )
            page.button(LEFT, 226, "Call over", self._call_cat)
            page.button(LEFT + 96, 226, "Rehome", self._ask_remove)

        self._title(page, RIGHT, "Looks")
        y = TOP + 18
        page.text(RIGHT, y, "Fur")
        for i, (coat, colors) in enumerate(cat_art.COATS.items()):
            self._choice(page, RIGHT + i * 22, y + 15, colors[3], "coat", coat)
        page.text(RIGHT, y + 38, "Markings")
        for i, (marking, title) in enumerate(cat_art.MARKINGS.items()):
            page.button(
                RIGHT + i % 2 * 84,
                y + 53 + i // 2 * 20,
                title,
                lambda marking=marking: self._change_cat(marking=marking),
                width=80,
                color=LEAF_LIGHT if look.marking == marking else SHADE,
            )
        page.text(RIGHT, y + 118, "Eyes")
        for i, (eyes, color) in enumerate(cat_art.EYES.items()):
            self._choice(page, RIGHT + i * 22, y + 133, color[0], "eyes", eyes)
        page.text(RIGHT, y + 156, "Collar")
        for i, (collar, color) in enumerate(cat_art.COLLARS.items()):
            self._choice(page, RIGHT + i * 22, y + 171, color or PAPER, "collar", collar)

    def _choice(self, page: Page, x: int, y: int, color: str, field: str, value: str) -> None:
        chosen = getattr(self.draft.look, field) == value
        page.swatch(x, y, color, chosen, lambda: self._change_cat(**{field: value}))

    def _rename_cat(self) -> None:
        self.typing = self.draft.name

    def _adopt(self) -> None:
        self._settle()
        self.desktop.adopt(self.draft)

    def _part(self) -> None:
        self._settle()
        self.draft = Cat(self.draft.name, self.draft.look)
        self.desktop.say_goodbye()

    def _call_cat(self) -> None:
        self.desktop.cat_life.call(self.geometry().center())

    # Room

    def _room_page(self, page: Page) -> None:
        self._title(page, LEFT, "Room")
        if not backdrop.SUPPORTED:
            page.paragraph(LEFT, TOP + 18, PAGE, "Backgrounds need Windows for now.")
            return
        self._title(page, RIGHT, "")
        curtains = self.desktop.settings.curtains
        page.check(
            RIGHT,
            TOP - 6,
            "Curtains",
            curtains,
            lambda: self.desktop.set_curtains(not curtains),
            width=80,
        )
        self._balance(page, LEFT + PAGE)
        mine = self.desktop.garden.collection
        for i, (name, (title, _)) in enumerate(backdrop.SCENES.items()):
            x = (LEFT if i < 3 else RIGHT) + 14
            y = TOP + 16 + i % 3 * 66
            hover = page.click(x, y, 140, 62, lambda name=name: self._choose_room(name))
            chosen = self.desktop.settings.background == name
            page.box(x, y, 140, 62, LEAF if chosen else SHADE if hover else "#fdf6e3", EDGE)
            page.picture(self._room_picture(name), x + 3, y + 3, 134, 45)
            words, color, price = title, INK, _points(progress.PRICES[name])
            if chosen:
                color = "#ffffff"
            elif not self._open(name):
                words, color = f"{title}: {price}", FADED if mine.missing(name) else "#be772b"
                if self.wanted == name:
                    missing = mine.missing(name)
                    words = f"You need {missing} more" if missing else f"Click again: {price}"
            page.centered(x, y + 48, 140, words, color=color)
        if self.desktop.settings.background:
            page.button(
                RIGHT + 14, 229, "My own wallpaper", lambda: self.desktop.set_background("")
            )
        page.text(LEFT + 14, 230, "Only while the game is open", FADED)

    def _choose_room(self, name: str) -> None:
        """The first click on a new room shows the price, the second pays."""
        if not self._open(name) and not (self.wanted == name and self.desktop.get(name)):
            self.wanted = name
            return
        self.wanted = ""
        self.desktop.set_background(name)

    def _room_picture(self, name: str) -> QImage:
        sky, curtains = "day", self.desktop.settings.curtains  # easiest to compare
        return self._drawing(
            ("scene", name, sky, curtains),
            lambda: (
                backdrop.draw(name, 670, 434, 390, sky, curtains=curtains)
                .copy(67, 90, 536, 180)
                .scaled(268, 90, mode=Qt.TransformationMode.SmoothTransformation)
            ),
        )

    # Progress

    def _progress_page(self, page: Page) -> None:
        mine = self.desktop.garden.collection
        self._title(page, LEFT, f"You have {_points(int(mine.points))}")
        page.paragraph(
            LEFT,
            TOP + 18,
            PAGE,
            "Spend them on any plant, room or furniture you like, in any order.",
        )
        page.text(LEFT, TOP + 56, "What gives points", bold=True)
        rows = (
            (f"+{progress.WATERED:.0f}", "Watering a plant that needs it"),
            (f"+{progress.ROOTED:.0f}", "Potting a rooted cutting"),
            ("+1", f"A day of a healthy plant, for up to {progress.COUNTED} plants at a time"),
        )
        y = TOP + 72
        for points, words in rows:
            page.text(LEFT, y, points, LEAF_DARK, bold=True)
            y = page.paragraph(LEFT + 20, y, PAGE - 20, words) + 3
        page.paragraph(
            LEFT,
            y + 10,
            PAGE,
            "You never lose points, however long you are away. "
            "An unlocked plant or room is yours for good. "
            "Furniture is bought by the piece and goes back in stock when you put it away.",
            FADED,
        )

        self._title(page, RIGHT, "Some ideas")
        new = [thing for thing in progress.PRICES if not mine.has(thing)]
        if not new:
            page.paragraph(
                RIGHT, TOP + 18, PAGE, "You have everything! Points still buy furniture."
            )
            return
        # The best that is within reach, then what comes closest
        new.sort(key=lambda t: (mine.missing(t), -progress.PRICES[t]))
        for i, thing in enumerate(new[:6]):
            x, y = RIGHT + i % 2 * 86, TOP + 16 + i // 2 * 70
            hover = page.click(x, y, 83, 67, lambda thing=thing: self._show(thing))
            page.box(x, y, 83, 67, SHADE if hover else "#fdf6e3", EDGE)
            if thing in progress.SPECIES:
                name, picture = all_species()[thing].name, self._species_picture(thing)
            elif thing in progress.ROOMS:
                name, picture = backdrop.SCENES[thing][0], self._room_picture(thing)
            else:
                name, picture = KINDS[thing].name, self._piece_picture(thing)
            page.picture(picture, x + 2, y + 2, 79, 38)
            page.centered(x + 1, y + 40, 81, name)
            color = FADED if mine.missing(thing) else "#be772b"
            page.centered(x, y + 52, 83, _points(progress.PRICES[thing]), color=color)

    def _show(self, thing: str) -> None:
        """Open the page where something can be had."""
        if thing in progress.SPECIES:
            self.go("species")
            self.species_id = thing
        elif thing in progress.ROOMS:
            self.go("room")
            self.wanted = thing
        else:
            self.go("furniture")
            self._choose_kind(thing)
            self.first_row = list(KINDS).index(thing) // CATALOG * CATALOG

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
        page.button(LEFT, y + 126, "Bring my tools here", desktop.fetch_tools)
        page.button(LEFT, y + 148, "Show the tutorial", desktop.tutorial.start)
        page.button(LEFT, 226, "Leave the garden", QGuiApplication.quit, color="#e8b7a4")

        self._title(page, RIGHT, "How to garden")
        y = TOP + 18
        for words in (
            "Click a tool to pick it up, then click a plant. Right-click to put it back.",
            "The can waters. The shears cut stems and runners at the red marks.",
            "The trowel repots plants, pots rooted cuttings and lifts out pups.",
            "Click a plant to see how it is doing. Right-click it for its page in this book.",
            "Click a lamp to switch it on or off.",
            "While the garden is locked, use the plant icon next to the clock.",
        ):
            y = page.paragraph(RIGHT, y, PAGE, words) + 4

    # Debug, see debug.py

    def _debug_page(self, page: Page) -> None:
        desktop, tools = self.desktop, self.desktop.debug
        self._title(page, LEFT, "Debug: time")
        y = self._row(page, LEFT, TOP + 18, "Speed", SPEEDS, tools.set_speed, desktop.speed)
        y = self._row(page, LEFT, y, "Skip ahead", SKIPS, tools.skip)
        y = self._row(page, LEFT, y, "Light", LIGHTS, tools.set_light, tools.light)
        plants = {"Water all": tools.water_all, "Dry out all": tools.dry_all}
        plants |= {"Root all cuttings": tools.root_cuttings, "One of each": tools.one_of_each}
        y = self._row(page, LEFT, y, "Plants", plants, lambda act: act())

        def switch() -> None:
            tools.keep_watered = not tools.keep_watered

        page.check(LEFT, y, "Keep plants watered", tools.keep_watered, switch)

        self._title(page, RIGHT, "Debug: points and cat")
        points = int(desktop.garden.collection.points)
        amounts = {str(n): lambda n=n: tools.set_points(n) for n in (0, 5, 999)}
        amounts["+10"] = lambda: tools.add_points(10)
        y = self._row(page, RIGHT, TOP + 18, f"Points: {points}", amounts, lambda act: act())
        locks = {"Unlock all": tools.unlock_all, "Start from zero": tools.lock_all}
        y = self._row(page, RIGHT, y, "Species and rooms", locks, lambda act: act())
        if desktop.data.cat:
            names = ("Sit", "Loaf", "Nap", "Groom", "Climb", "Ball", "Scratch")
            acts = {name: name.lower() for name in names}
            self._row(page, RIGHT, y, f"{desktop.data.cat.name} should", acts, tools.cat)
        else:
            page.text(RIGHT, y, "Bring home a cat to direct it.", FADED)

    def _row(self, page: Page, x: int, y: int, title: str, choices: dict, act, now=...) -> int:
        """A title with a button for each choice. Returns where the next row starts."""
        page.text(x, y, title, bold=True)
        left, y = x, y + 15
        for words, value in choices.items():
            wide = QFontMetrics(font()).horizontalAdvance(words) + 12
            if left + wide > x + PAGE:
                left, y = x, y + 20
            color = LEAF_LIGHT if value == now else SHADE
            left = 3 + page.button(
                left, y, words, lambda value=value: act(value), width=wide, color=color
            )
        return y + 24


ICONS = {
    "debug": ".#...#. ..###.. ####### ..###.. ####### ..###.. .#...#.",
    "progress": "...#... ...#... ####### .#####. ..###.. .##.##. .#...#.",
    "plants": "..#..#.. .##.###. .######. ...##... ...#.... .######. ..####..",
    "species": "..##.. .#..#. #....# #....# .#..#. ..###. .....#",
    "furniture": "#..... #..... #..... ###### #....# #....# #....#",
    "cat": "#.....# ##...## ####### #.###.# ####### .#####. ..###..",
    "room": "####### #..#..# #..#..# ####### #..#..# #..#..# #######",
    "settings": ".#.#.#. .#.###. .#..#.. ###.#.. .#..#.# .#..### .#..#.#",
}


def _icon(page: Page, tab: str, x: int, y: int) -> None:
    for dy, row in enumerate(ICONS[tab].split()):
        for dx, cell in enumerate(row):
            if cell == "#":
                page.fill(x - 3 + dx, y + 3 + dy, 1, 1, "#fff6e0")

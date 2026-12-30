"""The garden book: every page of the game's interface, painted as an open book."""

import math
import time
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from desktop_plants import autostart, backdrop, cat_art, furniture, palette, plant_art, progress
from desktop_plants.botany import HABITS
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
    ("progress", "Progress", "#de9e41"),
    ("settings", "Settings", "#74658f"),
]
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
MAX_NAME = 28


def date(timestamp: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(timestamp))


def _shadow(image: QImage) -> QImage:
    """Only the outline of something that is still to come."""
    shape = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(shape)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(shape.rect(), palette.color("#c09473"))
    painter.end()
    return shape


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
        self.draft = Cat("Mia")  # until one is adopted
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
            if self.pointer.x() >= 392 and 14 + i * 33 <= self.pointer.y() < 44 + i * 33:
                page.box(326, 20 + i * 33, 62, 17, color)
                page.centered(326, 21 + i * 33, 62, name, color="#ffffff")
        if self.turning > 0:
            width = round((PAGE + 18) * self.turning / 5)
            page.hits.clear()
            page.details = [d for d in page.details if d[0].x() < (RIGHT - 8) * self.scale]
            page.fill(RIGHT - 8, TOP - 10, width, HEIGHT - 20, SHADE)
            page.fill(RIGHT - 8 + width, TOP - 10, 2, HEIGHT - 20, EDGE)

    def _cover(self, page: Page) -> None:
        for i, (tab, _, color) in enumerate(TABS):
            chosen = tab == self.tab
            y = 14 + i * 33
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
                page.text(LEFT + PAGE - 42, y, f"Level {progress.level(key)}", color)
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
        return progress.is_open(thing, self.desktop.garden.experience)

    def _progress(self, page: Page, x: int, y: int) -> None:
        """How close the garden is to the next new things."""
        experience = self.desktop.garden.experience
        now = progress.reached(experience)
        if now == len(progress.STEPS) - 1:
            page.text(x, y, "Every level reached", LEAF_DARK)
            return
        page.text(x, y, f"Level {now + 1}", LEAF_DARK, bold=True)
        page.bar(x + 86, y + 3, progress.toward_next(experience), LEAF)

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
        self._progress(page, LEFT, 230)

        species = all_species()[self.species_id]
        self._title(page, RIGHT, species.name)
        page.text(RIGHT, TOP + 13, species.scientific_name, FADED, italic=True)

        drawing, is_open = self._species_picture(species.id), self._open(species.id)
        if not is_open:
            drawing = self._drawing((species.id, "shadow"), lambda: _shadow(drawing))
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
        page.text(RIGHT, 218, f"Opens at level {progress.level(species.id)}", LEAF_DARK, bold=True)
        page.text(RIGHT, 218 + LINE, "See the Progress page.", FADED)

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

    def _choose_piece(self, piece_id: str) -> None:
        self.piece_id = piece_id

    def _furniture_page(self, page: Page) -> None:
        self._title(page, LEFT, "Furniture")
        kinds = sorted(KINDS, key=progress.needed)  # what opens first comes first
        for i, kind in enumerate(kinds[self.first_row :][:CATALOG]):
            x, y = LEFT + i % 2 * 88, TOP + 16 + i // 2 * 106
            is_open = self._open(kind)
            left = self.desktop.stock(kind)
            used_up = is_open and left == 0  # a click shows the one in use
            act = self._show_kind if used_up else self._buy
            hover = is_open and page.click(x, y, 84, 103, lambda act=act, kind=kind: act(kind))
            page.box(x, y, 84, 103, SHADE if hover else "#fdf6e3", EDGE)
            drawing = self._piece_picture(kind)
            if not is_open:
                drawing = self._drawing(
                    ("piece", kind, 0), lambda drawing=drawing: _shadow(drawing)
                )
            page.picture(drawing, x + 2, y + 2, 80, 72)
            color = LEAF_DARK if hover else INK if is_open and not used_up else FADED
            page.centered(x, y + 75, 84, KINDS[kind].name, color=color)
            if not is_open:
                words, color = f"Level {progress.level(kind)}", FADED
            elif left is None:
                words, color = "No limit", LEAF_DARK
            elif used_up:
                words, color = "In use", FADED
            else:
                words, color = f"{left} in stock", LEAF_DARK
            page.centered(x, y + 88, 84, words, color=color, bold=is_open and not used_up)
        if self.first_row:
            page.button(LEFT + PAGE - 92, TOP - 8, "Back", lambda: self._scroll(-CATALOG), width=44)
        if self.first_row + CATALOG < len(KINDS):
            page.button(LEFT + PAGE - 46, TOP - 8, "More", lambda: self._scroll(CATALOG), width=44)

        self._title(page, RIGHT, "In my garden")
        pieces = self.desktop.data.furniture
        if not pieces:
            page.paragraph(
                RIGHT,
                TOP + 18,
                PAGE,
                "Click a piece that is in stock to place it.",
            )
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
        for i, (wood, colors) in enumerate(KINDS[piece.kind].finishes.items()):
            page.swatch(
                RIGHT + i * 18,
                TOP + 154,
                colors[2],
                furniture.finish(piece.kind, piece.wood) == wood,
                lambda wood=wood: self.desktop.set_wood(piece, wood),
            )
        page.button(
            RIGHT + 100, TOP + 153, "Put away", lambda: self.desktop.remove_furniture(piece)
        )
        if self.confirming:
            page.text(RIGHT, 203, f"Put away all {len(pieces)}?", WARN)
            page.button(RIGHT + 96, 202, "Yes", self._store, color="#e8b7a4")
            page.button(RIGHT + 130, 202, "Keep", self._settle)
        else:
            page.button(RIGHT, 202, "Put everything away", self._ask_remove)
        if len(pieces) > 1:
            before, after = pieces[number - 1], pieces[(number + 1) % len(pieces)]
            page.button(RIGHT, 226, "Previous", lambda: self._choose_piece(before.id))
            page.button(RIGHT + 100, 226, "Next", lambda: self._choose_piece(after.id))

    def _piece_picture(self, kind: str) -> QImage:
        return self._drawing(("piece", kind), lambda: furniture.draw(kind, "oak"))

    def _store(self) -> None:
        self._settle()
        self.desktop.store_furniture()

    def _show_kind(self, kind: str) -> None:
        self.piece_id = next(p.id for p in self.desktop.data.furniture if p.kind == kind)

    def _buy(self, kind: str) -> None:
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
        for i, (name, (title, _)) in enumerate(backdrop.SCENES.items()):
            x = (LEFT if i < 3 else RIGHT) + 14
            y = TOP + 16 + i % 3 * 66
            act = lambda name=name: self.desktop.set_background(name)  # noqa: E731
            is_open = self._open(name)
            hover = is_open and page.click(x, y, 140, 62, act)
            chosen = self.desktop.settings.background == name
            page.box(x, y, 140, 62, LEAF if chosen else SHADE if hover else "#fdf6e3", EDGE)
            image = self._room_picture(name)
            if not is_open:
                image = self._drawing(("scene", name, 0), lambda image=image: _shadow(image))
            page.picture(image, x + 3, y + 3, 134, 45)
            color = "#ffffff" if chosen else INK if is_open else FADED
            words = title if is_open else f"{title}: level {progress.level(name)}"
            page.centered(x, y + 48, 140, words, color=color)
        if self.desktop.settings.background:
            page.button(
                RIGHT + 14, 229, "My own wallpaper", lambda: self.desktop.set_background("")
            )
        page.text(LEFT + 14, 230, "Only while the game is open", FADED)

    def _room_picture(self, name: str) -> QImage:
        sky, curtains = self.desktop.sky, self.desktop.settings.curtains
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
        experience = self.desktop.garden.experience
        now, last = progress.reached(experience), len(progress.STEPS) - 1
        self._title(page, LEFT, f"Level {now + 1} of {last + 1}")
        page.bar(LEFT, TOP + 20, progress.toward_next(experience), LEAF)
        y = TOP + 34
        if now < last:
            points = math.ceil(progress.STEPS[now + 1].at - experience)
            words = "1 more point" if points == 1 else f"{points} more points"
            page.text(LEFT, y, f"{words} to level {now + 2}", LEAF_DARK)
        else:
            page.text(LEFT, y, "You reached every level.", LEAF_DARK)
        page.text(LEFT, y + 24, "What gives points", bold=True)
        rows = (
            (f"+{progress.WATERED:.0f}", "Watering a plant that needs it"),
            (f"+{progress.ROOTED:.0f}", "Potting a rooted cutting"),
            ("+1", f"A day of a healthy plant, for up to {progress.COUNTED} plants at a time"),
        )
        y += 40
        for points, words in rows:
            page.text(LEFT, y, points, LEAF_DARK, bold=True)
            y = page.paragraph(LEFT + 20, y, PAGE - 20, words) + 3
        page.paragraph(
            LEFT,
            y + 10,
            PAGE,
            "There is no money. Points open new things and are never spent or lost. "
            "Whatever is open is free.",
            FADED,
        )

        if now == last:
            self._title(page, RIGHT, "Everything is open")
            page.paragraph(
                RIGHT, TOP + 18, PAGE, "All plants and rooms, and as much furniture as you like."
            )
            return
        self._title(page, RIGHT, f"Level {now + 2} brings")
        step = progress.STEPS[now + 1]
        things = [(all_species()[s].name, self._species_picture(s)) for s in step.species]
        for kind in step.furniture:
            another = progress.is_open(kind, experience)
            name = f"+1 {KINDS[kind].name}" if another else KINDS[kind].name
            things.append((name, self._piece_picture(kind)))
        things += [(backdrop.SCENES[r][0], self._room_picture(r)) for r in step.rooms]
        for i, (name, picture) in enumerate(things):
            x, y = RIGHT + i % 2 * 86, TOP + 16 + i // 2 * 70
            page.box(x, y, 83, 67, "#fdf6e3", EDGE)
            page.picture(picture, x + 2, y + 2, 79, 49)
            page.centered(x, y + 52, 83, name)
        if now + 1 == last:
            page.paragraph(RIGHT, TOP + 90, PAGE, "And as much furniture as you like.", LEAF_DARK)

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
        page.button(LEFT, 226, "Leave the garden", QGuiApplication.quit, color="#e8b7a4")

        self._title(page, RIGHT, "How to garden")
        y = TOP + 18
        for words in (
            "Click a tool to pick it up, then click a plant. Right-click to put it back.",
            "The can waters. The shears cut stems and runners at the red marks.",
            "The trowel repots plants, pots rooted cuttings and lifts out pups.",
            "Click a plant to see how it is doing. Right-click it for its page in this book.",
            "While the garden is locked, use the plant icon next to the clock.",
        ):
            y = page.paragraph(RIGHT, y, PAGE, words) + 4


ICONS = {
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

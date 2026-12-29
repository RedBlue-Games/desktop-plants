"""Everything on screen: one small transparent window per object, plus the tray icon."""

import html
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from desktop_plants import autostart, botany, furniture, plant_art, save, sounds, theme
from desktop_plants.book import GardenBook
from desktop_plants.furniture import KINDS, WOODS, Furniture
from desktop_plants.garden import Garden, Plant
from desktop_plants.plant_art import Look
from desktop_plants.species import all_species

SIZES = {"Small": 2, "Medium": 3, "Large": 4}
POT_SPACING = 42  # art pixels between plants placed automatically
POT_HALF = 20
SNAP = 10  # art pixels
MARKER = 7  # screen pixels, radius of a cut marker
TICK_MS = 1000


def enlarge(art: QPixmap, size: int) -> QPixmap:
    return art.scaled(art.size() * size, mode=Qt.TransformationMode.FastTransformation)


@dataclass(frozen=True)
class PlantPicture:
    look: Look
    sprite: QPixmap
    cuts: dict[tuple[str, int], QPoint] = field(compare=False)


def picture(plant: Plant, size: int, current: PlantPicture | None = None) -> PlantPicture:
    """Draw the plant, or return `current` if it still looks the same."""
    look = plant_art.look(plant)
    if current and current.look == look:
        return current
    drawing = plant_art.draw(look)
    cuts = {key: QPoint(*spot) * size for key, spot in drawing.cuts.items()}
    return PlantPicture(look, enlarge(QPixmap.fromImage(drawing.image), size), cuts)


class DesktopItem(QWidget):
    """A draggable sprite. Fully transparent pixels let clicks through to the desktop."""

    def __init__(self, sprite: QPixmap, foot: QPoint, menu: Callable[[], QMenu]):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.foot, self.menu = foot, menu
        self.on_move: Callable[[QPoint], None] = lambda delta: None
        self.on_drop: Callable[[], None] = lambda: None
        self.on_cut: Callable[[tuple[str, int]], None] = lambda point: None
        self.grab_point: QPoint | None = None
        self.markers: dict[tuple[str, int], QPoint] = {}
        self.set_sprite(sprite)

    def set_behavior(self, locked: bool, on_top: bool) -> None:
        layer = (
            Qt.WindowType.WindowStaysOnTopHint if on_top else Qt.WindowType.WindowStaysOnBottomHint
        )
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | layer
        )
        if locked:
            flags |= Qt.WindowType.WindowTransparentForInput
        position = self.pos()
        self.setWindowFlags(flags)  # hides the window
        self.move(position)

    def foot_position(self) -> QPoint:
        return self.pos() + self.foot

    def stand_at(self, point: QPoint) -> None:
        self.move(point - self.foot)

    def set_sprite(self, sprite: QPixmap) -> None:
        self.sprite = sprite
        self.setFixedSize(sprite.size())
        self.update()

    def set_markers(self, markers: dict[tuple[str, int], QPoint]) -> None:
        self.markers = markers
        self.setCursor(Qt.CursorShape.CrossCursor if markers else Qt.CursorShape.ArrowCursor)
        self.update()

    def marker_at(self, spot: QPoint) -> tuple[str, int] | None:
        def distance(key):
            return (self.markers[key] - spot).manhattanLength()

        nearest = min(self.markers, key=distance, default=None)
        return nearest if nearest and distance(nearest) <= 2 * MARKER else None

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.sprite)
        painter.setPen(QPen(QColor("#5e2a26"), 2))
        painter.setBrush(QColor("#fdf6e3"))
        for spot in self.markers.values():
            painter.drawEllipse(spot, MARKER, MARKER)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.markers:
            chosen = self.marker_at(event.position().toPoint())
            self.set_markers({})
            if chosen:
                self.on_cut(chosen)
            return
        self.grab_point = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self.grab_point is not None:
            target = event.globalPosition().toPoint() - self.grab_point
            delta = target - self.pos()
            self.move(target)
            self.on_move(delta)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.grab_point is not None:
            self.grab_point = None
            self.on_drop()

    def contextMenuEvent(self, event) -> None:
        self.open_menu = self.menu()  # keep a reference while it is open
        self.open_menu.popup(event.globalPos())


class Desktop(QObject):
    """Connects the garden to its windows and keeps both saved."""

    def __init__(self, save_path: Path, speed: float = 1.0):
        super().__init__()
        self.save_path, self.speed = save_path, speed
        data = save.load(save_path)
        self.data = data or save.SaveData(Garden(simulated_until=time.time()))
        if data is None:
            self._plant_starters()
        self.garden.advance(time.time(), speed)
        self.visible = True
        self.book: GardenBook | None = None
        self.items: dict[str, DesktopItem] = {}
        self.furniture_items: dict[str, DesktopItem] = {}
        self.sky = furniture.sky_at(time.localtime().tm_hour)
        self.pictures: dict[str, PlantPicture] = {}
        self._build_items()

        self.tray = QSystemTrayIcon(self._icon())
        self.tray.setToolTip("Desktop Plants")
        self.tray_menu = self._build_garden_menu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

        self.timer = QTimer(self, interval=TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.autosave = QTimer(self, interval=60_000)
        self.autosave.timeout.connect(self.save)
        self.autosave.start()
        self.save()

    @property
    def garden(self) -> Garden:
        return self.data.garden

    @property
    def settings(self) -> save.Settings:
        return self.data.settings

    # Simulation -> screen

    def tick(self) -> None:
        self.garden.advance(time.time(), self.speed)
        for plant in self.garden.plants:
            current = self.pictures[plant.id]
            latest = picture(plant, self.settings.size, current)
            if latest is not current:
                self.pictures[plant.id] = latest
                item = self.items[plant.id]
                item.set_sprite(latest.sprite)
                if item.markers:
                    item.set_markers(self._markers(plant))

        sky = furniture.sky_at(time.localtime().tm_hour)
        if sky != self.sky:
            self.sky = sky
            for piece in self.data.furniture:
                self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))

    def save(self) -> None:
        self.data.positions = {
            key: list(item.foot_position().toTuple())
            for key, item in {**self.furniture_items, **self.items}.items()
        }
        save.store(self.save_path, self.data)

    def _sound(self, name: str) -> None:
        if self.settings.sound:
            sounds.play(name)

    # Player actions

    def add_plant(self, species_id: str) -> None:
        self._show_plant(self.garden.add(species_id, time.time()))
        self._stack()
        self.save()

    def water(self, plant: Plant) -> None:
        plant.water()
        self._sound("water")
        self.tick()
        self.save()

    def start_pruning(self, plant: Plant) -> None:
        self.items[plant.id].set_markers(self._markers(plant))

    def cut(self, plant: Plant, point: tuple[str, int]) -> None:
        cutting = self.garden.take_cutting(plant, *point, time.time())
        self._sound("snip")
        self._show_plant(cutting, near=self.items[plant.id])
        self.tick()
        self._stack()
        self.save()

    def move_to_pot(self, plant: Plant) -> None:
        plant.move_to_pot(time.time())
        self._sound("pot")
        self.tick()
        self.save()

    def set_pot(self, plant: Plant, pot: str) -> None:
        plant.pot = pot
        self.tick()
        self.save()

    def rename(self, plant: Plant) -> None:
        name = theme.ask_text("Rename plant", plant.name)
        if name:
            plant.name = name
            self.save()

    def remove(self, plant: Plant) -> None:
        question = f"Remove {plant.name} for good? This cannot be undone."
        if not theme.confirm("Remove plant", question, "Remove"):
            return
        self.garden.plants.remove(plant)
        self.data.resting.pop(plant.id, None)
        del self.pictures[plant.id]
        self._discard(self.items.pop(plant.id))
        self.save()

    def add_furniture(self, kind: str) -> None:
        piece = Furniture(kind)
        self.data.furniture.append(piece)
        self._show_furniture(piece)
        self._stack()
        self.save()

    def set_wood(self, piece: Furniture, wood: str) -> None:
        piece.wood = wood
        self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))
        self.save()

    def remove_furniture(self, piece: Furniture) -> None:
        """Plants that stood on it stay where they are."""
        self.data.furniture.remove(piece)
        self.data.resting = {p: f for p, f in self.data.resting.items() if f != piece.id}
        self._discard(self.furniture_items.pop(piece.id))
        self.save()

    def set_visible(self, visible: bool) -> None:
        self.visible = visible
        for item in self._all_items():
            item.setVisible(visible)
        self._stack()

    def set_behavior(self, *, locked: bool | None = None, on_top: bool | None = None) -> None:
        if locked is not None:
            self.settings.locked = locked
        if on_top is not None:
            self.settings.on_top = on_top
        for item in self._all_items():
            item.set_behavior(self.settings.locked, self.settings.on_top)
        self.set_visible(self.visible)
        self.save()

    def set_sound(self, on: bool) -> None:
        self.settings.sound = on
        self.save()

    def set_size(self, size: int) -> None:
        """Resize the garden, keeping plants at the same spots on their furniture."""
        self.save()
        old, positions = self.settings.size, self.data.positions
        for plant_id, furniture_id in self.data.resting.items():
            corner, foot = positions[furniture_id], positions[plant_id]
            positions[plant_id] = [
                c + round((f - c) / old * size) for c, f in zip(corner, foot, strict=True)
            ]
        self.settings.size = size
        for item in self._all_items():
            self._discard(item)
        self.items, self.furniture_items, self.pictures = {}, {}, {}
        self._build_items()
        self.save()

    def open_book(self) -> None:
        self.book = GardenBook(self.garden)
        self.book.show()
        self.book.activateWindow()

    # Placement

    def _plant_starters(self) -> None:
        """A new garden: a hanging Pothos, a Monstera on a stand, a Spider Plant on a shelf."""
        area = QGuiApplication.primaryScreen().availableGeometry()
        size = self.settings.size
        spots = {
            "pothos_golden": ("hanger", -232, -220),
            "monstera_deliciosa": ("stand", -165, -62),
            "spider_plant": ("shelf", -105, -95),
        }
        for species_id, (kind, dx, dy) in spots.items():
            plant, piece = self.garden.add(species_id, time.time()), Furniture(kind)
            corner = QPoint(area.right() + dx * size, area.bottom() + dy * size)
            surface = KINDS[kind].surfaces[0]
            foot = corner + QPoint((surface.left + surface.right) // 2, surface.y) * size
            self.data.furniture.append(piece)
            self.data.resting[plant.id] = piece.id
            self.data.positions[piece.id] = list(corner.toTuple())
            self.data.positions[plant.id] = list(foot.toTuple())

    def _all_items(self) -> list[DesktopItem]:
        return [*self.furniture_items.values(), *self.items.values()]

    def _build_items(self) -> None:
        for piece in self.data.furniture:
            self._show_furniture(piece)
        for plant in self.garden.plants:
            self._show_plant(plant)
        self._stack()

    def _furniture_sprite(self, piece: Furniture) -> QPixmap:
        image = furniture.draw(piece.kind, piece.wood, self.sky)
        return enlarge(QPixmap.fromImage(image), self.settings.size)

    def _show_furniture(self, piece: Furniture) -> None:
        item = DesktopItem(
            self._furniture_sprite(piece),
            QPoint(0, 0),
            lambda: self._build_furniture_menu(piece),
        )
        item.on_move = lambda delta: self._furniture_moved(piece.id, delta)
        item.on_drop = self._furniture_dropped
        item.set_behavior(self.settings.locked, self.settings.on_top)
        self.furniture_items[piece.id] = item
        self._place(item, piece.id, self._free_corner(item))
        item.setVisible(self.visible)

    def _free_corner(self, item: DesktopItem) -> QPoint:
        """A spot for new furniture that covers no other furniture, if there is one."""
        area = QGuiApplication.primaryScreen().availableGeometry()
        taken = [i.geometry() for i in self.furniture_items.values() if i is not item]
        step = 20 * self.settings.size
        for y in range(area.bottom() - item.height(), area.top(), -step):
            for x in range(area.right() - item.width() - step, area.left(), -step):
                corner = QPoint(x, y)
                room = QRect(corner, item.size()).adjusted(-step, -step, step, 0)
                if not any(room.intersects(other) for other in taken):
                    return corner
        return area.center()

    @staticmethod
    def _discard(item: DesktopItem) -> None:
        item.close()
        item.deleteLater()

    def _stack(self) -> None:
        """Plants stand in front of furniture, and furniture in front of windows."""
        kinds = {piece.id: piece.kind for piece in self.data.furniture}
        back_to_front = sorted(self.furniture_items, key=lambda i: kinds[i] != "window")
        if self.settings.on_top:
            for key in back_to_front:
                self.furniture_items[key].raise_()
            for item in self.items.values():
                item.raise_()
        else:
            for key in reversed(back_to_front):
                self.furniture_items[key].lower()

    def _markers(self, plant: Plant) -> dict[tuple[str, int], QPoint]:
        cuts = self.pictures[plant.id].cuts
        return {point: cuts[point] for point in plant.cut_points() if point in cuts}

    def _show_plant(self, plant: Plant, near: DesktopItem | None = None) -> None:
        size = self.settings.size
        shown = self.pictures[plant.id] = picture(plant, size)
        foot = QPoint(*plant_art.FOOT) * size
        item = DesktopItem(shown.sprite, foot, lambda: self._build_plant_menu(plant))
        item.on_drop = lambda: self._plant_dropped(plant.id)
        item.on_cut = lambda point: self.cut(plant, point)
        item.set_behavior(self.settings.locked, self.settings.on_top)
        self.items[plant.id] = item
        if plant.id in self.data.positions:
            self._place(item, plant.id, item.foot_position())
        else:
            self._place_new(plant.id, item, near)
        item.setVisible(self.visible)

    def _surfaces(self) -> list[tuple[str, int, int, int]]:
        """Every (furniture id, left, right, y) on screen where pots can stand."""
        size, found = self.settings.size, []
        for piece in self.data.furniture:
            corner = self.furniture_items[piece.id].pos()
            for surface in KINDS[piece.kind].surfaces:
                left, right = (corner.x() + x * size for x in (surface.left, surface.right))
                found.append((piece.id, left, right, corner.y() + surface.y * size))
        return found

    def _place_new(self, plant_id: str, item: DesktopItem, near: DesktopItem | None) -> None:
        """Use the closest free spot on furniture, else stand beside `near` or the first plant."""
        size = self.settings.size
        taken = [i.foot_position() for i in self.items.values() if i is not item]

        def is_free(x: int, y: int) -> bool:
            return all(
                abs(p.y() - y) > SNAP * size or abs(p.x() - x) >= POT_SPACING * size for p in taken
            )

        free = [
            (furniture_id, QPoint(x, y))
            for furniture_id, left, right, y in self._surfaces()
            for x in range(left + POT_HALF * size, right - POT_HALF * size + 1, size)
            if is_free(x, y)
        ]
        if free:
            start = near.foot_position() if near else free[0][1]
            furniture_id, spot = min(free, key=lambda f: (f[1] - start).manhattanLength())
            self.data.resting[plant_id] = furniture_id
        else:
            area = QGuiApplication.primaryScreen().availableGeometry()
            spot = near.foot_position() if near else QPoint(area.right() - 200, area.bottom())
            while not is_free(spot.x(), spot.y()) and spot.x() > area.left():
                spot.setX(spot.x() - POT_SPACING * size)
        item.stand_at(spot)

    def _place(self, item: DesktopItem, key: str, default: QPoint) -> None:
        """Restore a saved position unless its monitor is gone."""
        point = QPoint(*self.data.positions.get(key, default.toTuple()))
        spot = QRect(point - item.foot, item.size())
        if not any(s.geometry().intersects(spot) for s in QGuiApplication.screens()):
            spot.moveCenter(QGuiApplication.primaryScreen().availableGeometry().center())
        item.move(spot.topLeft())

    def _furniture_moved(self, furniture_id: str, delta: QPoint) -> None:
        for plant_id, resting_on in self.data.resting.items():
            if resting_on == furniture_id:
                self.items[plant_id].move(self.items[plant_id].pos() + delta)

    def _furniture_dropped(self) -> None:
        self._stack()
        self.save()

    def _plant_dropped(self, plant_id: str) -> None:
        item = self.items[plant_id]
        foot = item.foot_position()
        reach = SNAP * self.settings.size
        below = [
            (abs(foot.y() - y), furniture_id, y)
            for furniture_id, left, right, y in self._surfaces()
            if left <= foot.x() <= right and abs(foot.y() - y) <= reach
        ]
        if below:
            _, self.data.resting[plant_id], y = min(below)
            item.stand_at(QPoint(foot.x(), y))
            self._sound("place")
        else:
            self.data.resting.pop(plant_id, None)
        self.save()

    # Menus

    @staticmethod
    def _icon() -> QIcon:
        species = all_species()["pothos_golden"]
        sample = Plant(species.id, species.name, 0, id="icon")
        return QIcon(QPixmap.fromImage(plant_art.draw(Look(species.habit, sample.shoots, 9)).image))

    def _build_plant_menu(self, plant: Plant) -> QMenu:
        menu = theme.Menu()
        species = plant.species
        kind = f"{species.name}<br>" if plant.name != species.name else ""
        menu.add_header(
            f"<b>{html.escape(plant.name)}</b><br>{kind}<i>{species.scientific_name}</i>"
            f"<br>{plant.status}, {plant.leaves} leaves",
            [("Water", plant.moisture, theme.WATER), ("Health", plant.health, theme.LEAF)],
        )
        menu.addSeparator()
        refill = "Refill water" if plant.in_glass else "Water"
        menu.addAction(refill, lambda: self.water(plant))
        if plant.in_glass:
            pot_up = menu.addAction("Move to a pot", lambda: self.move_to_pot(plant))
            pot_up.setEnabled(plant.rooted >= 1)
        else:
            text = {"stolon": "Cut off a plantlet…", "pup": "Separate a pup…"}.get(
                botany.HABITS[species.habit].offset, "Prune and take cutting…"
            )
            prune = menu.addAction(text, lambda: self.start_pruning(plant))
            prune.setEnabled(bool(self._markers(plant)))
            pots = menu.submenu("Pot")
            for pot in plant_art.POTS:
                action = pots.addAction(pot.capitalize(), lambda pot=pot: self.set_pot(plant, pot))
                action.setCheckable(True)
                action.setChecked(plant.pot == pot)
        menu.addSeparator()
        menu.addAction("Rename…", lambda: self.rename(plant))
        menu.addAction("Remove…", lambda: self.remove(plant))
        menu.addSeparator()
        self._fill_garden_menu(menu.submenu("Garden"))
        return menu

    def _build_furniture_menu(self, piece: Furniture) -> QMenu:
        menu = theme.Menu()
        menu.add_header(f"<b>{KINDS[piece.kind].name}</b>")
        menu.addSeparator()
        woods = menu.submenu("Color")
        for wood in WOODS:
            action = woods.addAction(
                wood.capitalize(), lambda wood=wood: self.set_wood(piece, wood)
            )
            action.setCheckable(True)
            action.setChecked(piece.wood == wood)
        menu.addAction("Remove", lambda: self.remove_furniture(piece))
        menu.addSeparator()
        self._fill_garden_menu(menu.submenu("Garden"))
        return menu

    def _build_garden_menu(self) -> QMenu:
        menu = theme.Menu()
        self._fill_garden_menu(menu)
        return menu

    def _fill_garden_menu(self, menu: theme.Menu) -> None:
        menu.addAction("Garden book", self.open_book)
        add = menu.submenu("Add plant")
        for species in all_species().values():
            title = f"{species.name} ({species.scientific_name})"
            add.addAction(title, lambda sid=species.id: self.add_plant(sid))
        add = menu.submenu("Add furniture")
        for kind, shape in KINDS.items():
            add.addAction(shape.name, lambda kind=kind: self.add_furniture(kind))
        menu.addSeparator()
        shown = self._toggle(menu, "Show garden", self.set_visible)
        locked = self._toggle(
            menu, "Lock (clicks pass through)", lambda on: self.set_behavior(locked=on)
        )
        on_top = self._toggle(
            menu, "Keep above other windows", lambda on: self.set_behavior(on_top=on)
        )
        sizes, group = menu.submenu("Size"), QActionGroup(menu)
        for name, size in SIZES.items():
            action = sizes.addAction(name, lambda size=size: self.set_size(size))
            action.setCheckable(True)
            action.setData(size)
            group.addAction(action)
        sound = self._toggle(menu, "Sounds", self.set_sound)
        startup = None
        if autostart.SUPPORTED:
            startup = self._toggle(menu, "Start with Windows", autostart.set_enabled)
        menu.addSeparator()
        menu.addAction("Quit", QGuiApplication.quit)

        def refresh() -> None:
            shown.setChecked(self.visible)
            locked.setChecked(self.settings.locked)
            on_top.setChecked(self.settings.on_top)
            sound.setChecked(self.settings.sound)
            for action in group.actions():
                action.setChecked(action.data() == self.settings.size)
            if startup:
                startup.setChecked(autostart.is_enabled())

        menu.aboutToShow.connect(refresh)

    @staticmethod
    def _toggle(menu: QMenu, text: str, act: Callable[[bool], None]) -> QAction:
        action = menu.addAction(text)
        action.setCheckable(True)
        action.triggered.connect(act)  # only the player's clicks, not setChecked
        return action

"""Everything on screen: one small transparent window per object, plus the tray icon."""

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
from PySide6.QtWidgets import QInputDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from desktop_plants import autostart, plant_art, save
from desktop_plants.book import GardenBook
from desktop_plants.garden import Garden, Plant
from desktop_plants.plant_art import Look
from desktop_plants.species import PACKAGE, all_species

SIZES = {"Small": 2, "Medium": 3, "Large": 4}
SHELF_WIDTH = 160  # art pixels
POT_SPACING = 42  # art pixels between plants placed automatically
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


def shelf_sprite(size: int) -> QPixmap:
    """Widen the small shelf art by repeating its middle column."""
    art = QPixmap(str(PACKAGE / "assets" / "furniture" / "shelf.png"))
    half, height = art.width() // 2, art.height()
    wide = QPixmap(SHELF_WIDTH, height)
    wide.fill(Qt.GlobalColor.transparent)
    painter = QPainter(wide)
    middle = QRect(half, 0, SHELF_WIDTH - 2 * half, height)
    painter.drawPixmap(middle, art, QRect(half, 0, 1, height))
    painter.drawPixmap(0, 0, art, 0, 0, half, height)
    painter.drawPixmap(SHELF_WIDTH - half, 0, art, art.width() - half, 0, half, height)
    painter.end()
    return enlarge(wide, size)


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
            for species_id in all_species():
                self.garden.add(species_id, time.time())
        self.garden.advance(time.time(), speed)
        self.visible = True
        self.book: GardenBook | None = None
        self.items: dict[str, DesktopItem] = {}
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

    def save(self) -> None:
        self.data.positions = {
            key: list(item.foot_position().toTuple())
            for key, item in {"shelf": self.shelf, **self.items}.items()
        }
        save.store(self.save_path, self.data)

    # Player actions

    def add_plant(self, species_id: str) -> None:
        self._show_plant(self.garden.add(species_id, time.time()))
        self._stack()
        self.save()

    def water(self, plant: Plant) -> None:
        plant.water()
        self.tick()
        self.save()

    def start_pruning(self, plant: Plant) -> None:
        self.items[plant.id].set_markers(self._markers(plant))

    def cut(self, plant: Plant, point: tuple[str, int]) -> None:
        cutting = self.garden.take_cutting(plant, *point, time.time())
        self._show_plant(cutting, near=self.items[plant.id])
        self.tick()
        self._stack()
        self.save()

    def move_to_pot(self, plant: Plant) -> None:
        plant.move_to_pot(time.time())
        self.tick()
        self.save()

    def set_pot(self, plant: Plant, pot: str) -> None:
        plant.pot = pot
        self.tick()
        self.save()

    def rename(self, plant: Plant) -> None:
        name, accepted = QInputDialog.getText(None, "Rename plant", "Name:", text=plant.name)
        if accepted and name.strip():
            plant.name = name.strip()
            self.save()

    def remove(self, plant: Plant) -> None:
        answer = QMessageBox.question(
            None, "Remove plant", f"Remove {plant.name} for good? This cannot be undone."
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.garden.plants.remove(plant)
        if plant.id in self.data.on_shelf:
            self.data.on_shelf.remove(plant.id)
        del self.pictures[plant.id]
        self._discard(self.items.pop(plant.id))
        self.save()

    def set_visible(self, visible: bool) -> None:
        self.visible = visible
        for item in [self.shelf, *self.items.values()]:
            item.setVisible(visible)
        self._stack()

    def set_behavior(self, *, locked: bool | None = None, on_top: bool | None = None) -> None:
        if locked is not None:
            self.settings.locked = locked
        if on_top is not None:
            self.settings.on_top = on_top
        for item in [self.shelf, *self.items.values()]:
            item.set_behavior(self.settings.locked, self.settings.on_top)
        self.set_visible(self.visible)
        self.save()

    def set_size(self, size: int) -> None:
        """Resize the garden, keeping plants at the same spots along the shelf."""
        self.save()
        old, positions = self.settings.size, self.data.positions
        left, top = positions["shelf"]
        for plant_id in self.data.on_shelf:
            x = positions[plant_id][0]
            positions[plant_id] = [left + (x - left) * size // old, top]
        self.settings.size = size
        for item in [self.shelf, *self.items.values()]:
            self._discard(item)
        self.items, self.pictures = {}, {}
        self._build_items()
        self.save()

    def open_book(self) -> None:
        self.book = GardenBook(self.garden)
        self.book.show()
        self.book.activateWindow()

    # Placement

    def _build_items(self) -> None:
        sprite = shelf_sprite(self.settings.size)
        self.shelf = DesktopItem(sprite, QPoint(0, 0), self._build_garden_menu)
        self.shelf.on_move, self.shelf.on_drop = self._shelf_moved, self._shelf_dropped
        self.shelf.set_behavior(self.settings.locked, self.settings.on_top)
        self._place(self.shelf, "shelf", self._default_shelf_position())
        self.shelf.setVisible(self.visible)
        for plant in self.garden.plants:
            self._show_plant(plant)
        self._stack()

    @staticmethod
    def _discard(item: DesktopItem) -> None:
        item.close()
        item.deleteLater()

    def _stack(self) -> None:
        """Vines hang in front of the shelf."""
        if self.settings.on_top:
            for item in self.items.values():
                item.raise_()
        else:
            self.shelf.lower()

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

    def _place_new(self, plant_id: str, item: DesktopItem, near: DesktopItem | None) -> None:
        """Use the free shelf spot closest to `near`, else the first free spot beside the shelf."""
        shelf, spacing = self.shelf.geometry(), POT_SPACING * self.settings.size
        taken = [i.foot_position() for i in self.items.values() if i is not item]

        def is_free(x: int) -> bool:
            return all(p.y() != shelf.top() or abs(p.x() - x) >= spacing for p in taken)

        margin = 20 * self.settings.size
        spots = range(shelf.left() + margin, shelf.right() - margin, self.settings.size * 2)
        free = [x for x in spots if is_free(x)]
        if free:
            x = min(free, key=lambda x: abs(x - near.foot_position().x())) if near else free[0]
            self.data.on_shelf.append(plant_id)
        else:
            x = shelf.left() - spacing
            while not is_free(x) and x > 0:
                x -= spacing
        item.stand_at(QPoint(x, shelf.top()))

    def _place(self, item: DesktopItem, key: str, default: QPoint) -> None:
        """Restore a saved position unless its monitor is gone."""
        point = QPoint(*self.data.positions.get(key, default.toTuple()))
        spot = QRect(point - item.foot, item.size())
        if not any(s.geometry().intersects(spot) for s in QGuiApplication.screens()):
            spot.moveCenter(QGuiApplication.primaryScreen().availableGeometry().center())
        item.move(spot.topLeft())

    def _default_shelf_position(self) -> QPoint:
        area = QGuiApplication.primaryScreen().availableGeometry()
        return QPoint(area.right() - self.shelf.width() - 80, area.bottom() - 200)

    def _shelf_moved(self, delta: QPoint) -> None:
        for plant_id in self.data.on_shelf:
            self.items[plant_id].move(self.items[plant_id].pos() + delta)

    def _shelf_dropped(self) -> None:
        self._stack()
        self.save()

    def _plant_dropped(self, plant_id: str) -> None:
        item, shelf = self.items[plant_id], self.shelf.geometry()
        foot = item.foot_position()
        above_shelf = shelf.left() <= foot.x() <= shelf.right()
        resting = above_shelf and abs(foot.y() - shelf.top()) <= SNAP * self.settings.size
        if resting:
            item.stand_at(QPoint(foot.x(), shelf.top()))
        if resting and plant_id not in self.data.on_shelf:
            self.data.on_shelf.append(plant_id)
        elif not resting and plant_id in self.data.on_shelf:
            self.data.on_shelf.remove(plant_id)
        self.save()

    # Menus

    @staticmethod
    def _icon() -> QIcon:
        species = all_species()["pothos_golden"]
        sample = Plant(species.id, species.name, 0, id="icon")
        return QIcon(QPixmap.fromImage(plant_art.draw(Look(species.habit, sample.shoots, 9)).image))

    def _build_plant_menu(self, plant: Plant) -> QMenu:
        menu = QMenu()
        species = plant.species
        named = plant.name != species.name
        title = f"{plant.name} · {species.name}" if named else species.name
        menu.addAction(f"{title} · {species.scientific_name}").setEnabled(False)
        water = "Glass" if plant.in_glass else "Soil water"
        details = f"{plant.status} · {water} {plant.moisture:.0%} · {plant.leaves} leaves"
        menu.addAction(details).setEnabled(False)
        menu.addSeparator()
        refill = "Refill water" if plant.in_glass else "Water"
        menu.addAction(refill, lambda: self.water(plant))
        if plant.in_glass:
            pot_up = menu.addAction("Move to a pot", lambda: self.move_to_pot(plant))
            pot_up.setEnabled(plant.rooted >= 1)
        else:
            text = "Cut a plantlet…" if species.habit == "spider" else "Prune and take cutting…"
            prune = menu.addAction(text, lambda: self.start_pruning(plant))
            prune.setEnabled(bool(self._markers(plant)))
            pots = menu.addMenu("Pot")
            for pot in plant_art.POTS:
                action = pots.addAction(pot.capitalize(), lambda pot=pot: self.set_pot(plant, pot))
                action.setCheckable(True)
                action.setChecked(plant.pot == pot)
        menu.addSeparator()
        menu.addAction("Rename…", lambda: self.rename(plant))
        menu.addAction("Remove…", lambda: self.remove(plant))
        return menu

    def _build_garden_menu(self) -> QMenu:
        menu = QMenu()
        menu.addAction("Garden book", self.open_book)
        add = menu.addMenu("Add plant")
        for species in all_species().values():
            title = f"{species.name} · {species.scientific_name}"
            add.addAction(title, lambda sid=species.id: self.add_plant(sid))
        menu.addSeparator()
        shown = self._toggle(menu, "Show garden", self.set_visible)
        locked = self._toggle(
            menu, "Lock (clicks pass through)", lambda on: self.set_behavior(locked=on)
        )
        on_top = self._toggle(
            menu, "Keep above other windows", lambda on: self.set_behavior(on_top=on)
        )
        sizes, group = menu.addMenu("Size"), QActionGroup(menu)
        for name, size in SIZES.items():
            action = sizes.addAction(name, lambda size=size: self.set_size(size))
            action.setCheckable(True)
            action.setData(size)
            group.addAction(action)
        startup = None
        if autostart.SUPPORTED:
            startup = self._toggle(menu, "Start with Windows", autostart.set_enabled)
        menu.addSeparator()
        menu.addAction("Quit", QGuiApplication.quit)

        def refresh() -> None:
            shown.setChecked(self.visible)
            locked.setChecked(self.settings.locked)
            on_top.setChecked(self.settings.on_top)
            for action in group.actions():
                action.setChecked(action.data() == self.settings.size)
            if startup:
                startup.setChecked(autostart.is_enabled())

        menu.aboutToShow.connect(refresh)
        return menu

    @staticmethod
    def _toggle(menu: QMenu, text: str, act: Callable[[bool], None]) -> QAction:
        action = menu.addAction(text)
        action.setCheckable(True)
        action.triggered.connect(act)  # only the player's clicks, not setChecked
        return action

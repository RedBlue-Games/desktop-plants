"""Everything on screen: one small transparent window per object, plus the tray icon."""

import time
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QInputDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from desktop_plants import plant_art, save
from desktop_plants.garden import Garden, Plant
from desktop_plants.species import PACKAGE, all_species

SCALE = 3
SHELF_WIDTH = 160  # art pixels
POT_SPACING = 126  # screen pixels between plants placed automatically
SNAP = 30  # screen pixels
TICK_MS = 1000


def enlarge(art: QPixmap) -> QPixmap:
    return art.scaled(art.size() * SCALE, mode=Qt.TransformationMode.FastTransformation)


@dataclass(frozen=True)
class PlantPicture:
    key: Hashable  # changes only when the plant looks different
    sprite: QPixmap
    foot: QPoint  # where the pot stands, inside the sprite


def picture(plant: Plant, current: PlantPicture | None = None) -> PlantPicture:
    """Draw the plant, or return `current` if it still looks the same."""
    drawer = plant.species.drawer
    path = plant.species.sprite_path(plant.growth_days)
    key = plant_art.look(plant) if drawer else path
    if current and current.key == key:
        return current
    if drawer:
        art = QPixmap.fromImage(plant_art.DRAWERS[drawer](key))
        return PlantPicture(key, enlarge(art), QPoint(*plant_art.FOOT) * SCALE)
    sprite = enlarge(QPixmap(str(path)))
    return PlantPicture(key, sprite, QPoint(sprite.width() // 2, sprite.height()))


def shelf_sprite() -> QPixmap:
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
    return enlarge(wide)


class DesktopItem(QWidget):
    """A draggable sprite. Fully transparent pixels let clicks through to the desktop."""

    def __init__(self, sprite: QPixmap, on_move: Callable[[QPoint], None], on_drop: Callable):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnBottomHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.on_move, self.on_drop = on_move, on_drop
        self.grab_point: QPoint | None = None
        self.foot = QPoint(0, 0)
        self.menu_factory: Callable[[], QMenu] | None = None
        self.set_sprite(sprite)

    def foot_position(self) -> QPoint:
        return self.pos() + self.foot

    def stand_at(self, point: QPoint) -> None:
        self.move(point - self.foot)

    def set_sprite(self, sprite: QPixmap) -> None:
        self.sprite = sprite
        self.setFixedSize(sprite.size())
        self.update()

    def paintEvent(self, event) -> None:
        QPainter(self).drawPixmap(0, 0, self.sprite)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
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
        if self.menu_factory:
            self.menu_factory().popup(event.globalPos())


class Desktop(QObject):
    """Connects the garden to its windows and keeps both saved."""

    def __init__(self, save_path: Path, speed: float = 1.0):
        super().__init__()
        self.save_path, self.speed = save_path, speed
        data = save.load(save_path)
        first_run = data is None
        self.data = data or save.SaveData(Garden(simulated_until=time.time()))
        self.pictures: dict[str, PlantPicture] = {}
        self.items: dict[str, DesktopItem] = {}

        self.shelf = DesktopItem(shelf_sprite(), self._shelf_moved, self._shelf_dropped)
        self._place(self.shelf, "shelf", self._default_shelf_position())
        self.shelf.show()

        if first_run:
            for species_id in all_species():
                self.add_plant(species_id)
        else:
            for plant in self.garden.plants:
                self._show_plant(plant)

        self.tray = QSystemTrayIcon(QIcon(str(self.garden_icon())))
        self.tray.setToolTip("Desktop Plants")
        self.tray_menu = self._build_tray_menu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

        self.timer = QTimer(self, interval=TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.autosave = QTimer(self, interval=60_000)
        self.autosave.timeout.connect(self.save)
        self.autosave.start()
        self.tick()

    @property
    def garden(self) -> Garden:
        return self.data.garden

    @staticmethod
    def garden_icon() -> Path:
        return PACKAGE / "assets" / "plants" / "placeholder" / "stage_4.png"

    # Simulation -> screen

    def tick(self) -> None:
        self.garden.advance(time.time(), self.speed)
        for plant in self.garden.plants:
            current = self.pictures[plant.id]
            latest = picture(plant, current)
            if latest is not current:
                self.pictures[plant.id] = latest
                item = self.items[plant.id]
                standing_at = item.foot_position()
                item.set_sprite(latest.sprite)
                item.foot = latest.foot
                item.stand_at(standing_at)

    def save(self) -> None:
        self.data.positions = {
            key: list(item.foot_position().toTuple())
            for key, item in {"shelf": self.shelf, **self.items}.items()
        }
        save.store(self.save_path, self.data)

    # Player actions

    def add_plant(self, species_id: str) -> None:
        plant = self.garden.add(species_id, time.time())
        self._show_plant(plant)
        self.save()

    def water(self, plant: Plant) -> None:
        plant.water()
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
        item = self.items.pop(plant.id)
        item.close()
        item.deleteLater()
        self.save()

    def set_visible(self, visible: bool) -> None:
        for item in [self.shelf, *self.items.values()]:
            item.setVisible(visible)
        self.shelf.lower()  # vines hang in front of the shelf

    # Placement

    def _show_plant(self, plant: Plant) -> None:
        shown = self.pictures[plant.id] = picture(plant)
        item = DesktopItem(shown.sprite, lambda delta: None, lambda: self._plant_dropped(plant.id))
        item.foot = shown.foot
        item.menu_factory = lambda: self._build_plant_menu(plant)
        self.items[plant.id] = item
        if plant.id in self.data.positions:
            self._place(item, plant.id, item.foot_position())
        else:
            self._place_new(plant.id, item)
        item.show()
        self.shelf.lower()

    def _place_new(self, plant_id: str, item: DesktopItem) -> None:
        """Use the first free spot on the shelf, else stand beside it."""
        shelf = self.shelf.geometry()
        taken = [i.foot_position() for i in self.items.values() if i is not item]
        for x in range(shelf.left() + POT_SPACING // 2 + 50, shelf.right() - 50, POT_SPACING):
            if all(p.y() != shelf.top() or abs(p.x() - x) >= POT_SPACING for p in taken):
                item.stand_at(QPoint(x, shelf.top()))
                self.data.on_shelf.append(plant_id)
                return
        item.stand_at(QPoint(shelf.left() - POT_SPACING, shelf.top()))

    def _place(self, item: DesktopItem, key: str, default: QPoint) -> None:
        """Restore a saved position unless its monitor is gone."""
        point = QPoint(*self.data.positions.get(key, default.toTuple()))
        spot = QRect(point - item.foot, item.size())
        if not any(s.geometry().intersects(spot) for s in QGuiApplication.screens()):
            spot.moveCenter(QGuiApplication.primaryScreen().availableGeometry().center())
        item.move(spot.topLeft())

    def _default_shelf_position(self) -> QPoint:
        area = QGuiApplication.primaryScreen().availableGeometry()
        return QPoint(area.right() - self.shelf.width() - 60, area.bottom() - 200)

    def _shelf_moved(self, delta: QPoint) -> None:
        for plant_id in self.data.on_shelf:
            self.items[plant_id].move(self.items[plant_id].pos() + delta)

    def _shelf_dropped(self) -> None:
        self.shelf.lower()
        self.save()

    def _plant_dropped(self, plant_id: str) -> None:
        item, shelf = self.items[plant_id], self.shelf.geometry()
        foot = item.foot_position()
        above_shelf = shelf.left() <= foot.x() <= shelf.right()
        resting = above_shelf and abs(foot.y() - shelf.top()) <= SNAP
        if resting:
            item.stand_at(QPoint(foot.x(), shelf.top()))
        if resting and plant_id not in self.data.on_shelf:
            self.data.on_shelf.append(plant_id)
        elif not resting and plant_id in self.data.on_shelf:
            self.data.on_shelf.remove(plant_id)
        self.save()

    # Menus

    def _build_plant_menu(self, plant: Plant) -> QMenu:
        menu = QMenu()
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        species = plant.species
        named = plant.name != species.name
        title = f"{plant.name} · {species.name}" if named else species.name
        menu.addAction(f"{title} · {species.scientific_name}").setEnabled(False)
        details = f"{plant.status} · Water {plant.moisture:.0%} · Health {plant.health:.0%}"
        menu.addAction(details).setEnabled(False)
        menu.addSeparator()
        menu.addAction("Water", lambda: self.water(plant))
        menu.addAction("Rename…", lambda: self.rename(plant))
        menu.addSeparator()
        menu.addAction("Remove…", lambda: self.remove(plant))
        self._open_menu = menu  # keep a reference while it is open
        return menu

    def _build_tray_menu(self) -> QMenu:
        menu = QMenu()
        visible = menu.addAction("Show garden")
        visible.setCheckable(True)
        visible.setChecked(True)
        visible.toggled.connect(self.set_visible)
        add = menu.addMenu("Add plant")
        for species in all_species().values():
            title = f"{species.name} · {species.scientific_name}"
            add.addAction(title, lambda sid=species.id: self.add_plant(sid))
        menu.addSeparator()
        menu.addAction("Quit", QGuiApplication.quit)
        return menu

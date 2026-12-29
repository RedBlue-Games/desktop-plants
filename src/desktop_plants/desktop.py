"""Everything on screen: one small transparent window per object, plus the tray icon."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QSystemTrayIcon, QWidget

from desktop_plants import backdrop, furniture, plant_art, save, sounds, theme, tools
from desktop_plants.book import GardenBook
from desktop_plants.furniture import KINDS, Furniture
from desktop_plants.garden import Garden, Plant
from desktop_plants.pixelui import Bubble
from desktop_plants.plant_art import Look
from desktop_plants.species import all_species

RACK = "rack"  # its key among the furniture windows
POT_UP = ("", 0)  # the marker on a cutting that can be potted
POT_SPACING = 42  # art pixels between plants placed automatically
POT_HALF = 20
SNAP = 10  # art pixels
MARKER = 3  # art pixels, radius of a mark to click with a tool
FOLLOW_MS = 16
TICK_MS = 1000


def enlarge(art: QPixmap, size: int) -> QPixmap:
    return art.scaled(art.size() * size, mode=Qt.TransformationMode.FastTransformation)


@dataclass(frozen=True)
class PlantPicture:
    look: Look
    drawing: QImage
    sprite: QPixmap
    cuts: dict[tuple[str, int], QPoint] = field(compare=False)


def picture(plant: Plant, size: int, current: PlantPicture | None = None) -> PlantPicture:
    """Draw the plant, or return `current` if it still looks the same."""
    look = plant_art.look(plant)
    if current and current.look == look:
        return current
    drawing = plant_art.draw(look)
    cuts = {key: QPoint(*spot) * size for key, spot in drawing.cuts.items()}
    sprite = enlarge(QPixmap.fromImage(drawing.image), size)
    return PlantPicture(look, drawing.image, sprite, cuts)


class DesktopItem(QWidget):
    """A draggable sprite. Fully transparent pixels let clicks through to the desktop."""

    def __init__(self, sprite: QPixmap, foot: QPoint, art_size: int):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.foot, self.art_size = foot, art_size
        self.on_move: Callable[[QPoint], None] = lambda delta: None
        self.on_drop: Callable[[], None] = lambda: None
        self.on_press: Callable[[QPoint], bool] = lambda spot: False  # True = no dragging
        self.on_click: Callable[[], None] = lambda: None
        self.on_right_click: Callable[[], None] = lambda: None
        self.moved = False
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
        if markers != self.markers:
            self.markers = markers
            self.update()

    def marker_at(self, spot: QPoint) -> tuple[str, int] | None:
        def distance(key):
            return (self.markers[key] - spot).manhattanLength()

        nearest = min(self.markers, key=distance, default=None)
        return nearest if nearest and distance(nearest) <= 3 * MARKER * self.art_size else None

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.sprite)
        for spot in self.markers.values():
            for half_width, half_height, color in (
                (MARKER, MARKER - 1, "#4a2c20"),
                (MARKER - 1, MARKER, "#4a2c20"),
                (MARKER - 1, MARKER - 1, "#fff6e0"),
                (MARKER - 2, MARKER - 2, "#b9573c"),
            ):
                corner = QPoint(half_width, half_height) * self.art_size
                size = QPoint(2 * half_width + 1, 2 * half_height + 1) * self.art_size
                painter.fillRect(
                    QRect(spot - corner, spot - corner + size - QPoint(1, 1)), QColor(color)
                )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.on_right_click()
        elif event.button() == Qt.MouseButton.LeftButton:
            if not self.on_press(event.position().toPoint()):
                self.grab_point, self.moved = event.globalPosition().toPoint() - self.pos(), False

    def mouseMoveEvent(self, event) -> None:
        if self.grab_point is None:
            return
        target = event.globalPosition().toPoint() - self.grab_point
        delta = target - self.pos()
        if not self.moved and delta.manhattanLength() < 5:
            return  # a click with a slightly shaky hand
        self.moved = True
        self.move(target)
        self.on_move(delta)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.grab_point is not None:
            self.grab_point = None
            if self.moved:
                self.on_drop()
            else:
                self.on_click()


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
        self.held: tools.HeldTool | None = None
        self.bubble: Bubble | None = None
        self.effects: dict[str, tools.Effect] = {}  # by plant id
        self.follow_timer = QTimer(self, interval=FOLLOW_MS)
        self.follow_timer.timeout.connect(self._follow_pointer)
        self.items: dict[str, DesktopItem] = {}
        self.furniture_items: dict[str, DesktopItem] = {}
        self.sky = furniture.sky_at(time.localtime().tm_hour)
        self.pictures: dict[str, PlantPicture] = {}
        self._build_items()
        self.book = GardenBook(self)

        self.tray = QSystemTrayIcon(self._icon())
        self.tray.setToolTip("Desktop Plants")
        self.tray_menu = self._build_tray_menu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._tray_clicked)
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
                self.items[plant.id].set_sprite(latest.sprite)

        sky = furniture.sky_at(time.localtime().tm_hour)
        if sky != self.sky:
            self.sky = sky
            for piece in self.data.furniture:
                self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))
        if self.book.isVisible():
            self.book.refresh()

    def save(self) -> None:
        self.data.positions = {
            key: list(item.foot_position().toTuple())
            for key, item in {**self.furniture_items, **self.items}.items()
        }
        save.store(self.save_path, self.data)

    def sound(self, name: str) -> None:
        if self.settings.sound:
            sounds.play(name)

    # Player actions

    def add_plant(self, species_id: str) -> None:
        self._show_plant(self.garden.add(species_id, time.time()))
        self._stack()
        self.save()

    def pour(self, plant: Plant) -> None:
        soil = QPoint(plant_art.CENTER, plant_art.SOIL_Y)
        if self._animate("pour", plant, soil, lambda: self._soak(plant)):
            self.sound("water")

    def _soak(self, plant: Plant) -> None:
        plant.water()
        self.tick()
        self.save()

    def cut(self, plant: Plant, point: tuple[str, int]) -> None:
        cutting = self.garden.take_cutting(plant, *point, time.time())
        self.sound("snip")
        spot = self.pictures[plant.id].cuts.get(point)
        if spot:
            self._animate("snip", plant, spot / self.settings.size)
        self._show_plant(cutting, near=self.items[plant.id])
        self.tick()
        self._stack()
        self.save()

    def move_to_pot(self, plant: Plant) -> None:
        plant.move_to_pot(time.time())
        self.sound("pot")
        self._animate("crumbs", plant, QPoint(plant_art.CENTER, plant_art.SOIL_Y))
        self.tick()
        self.save()

    def set_pot(self, plant: Plant, pot: str) -> None:
        plant.pot = pot
        self.tick()
        self.save()

    def remove(self, plant: Plant) -> None:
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
        self.put_back()
        for item in self._all_items():
            item.setVisible(visible)
        self._stack()

    def set_behavior(self, *, locked: bool | None = None, on_top: bool | None = None) -> None:
        self.put_back()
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
        self.put_back()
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

    def set_background(self, name: str) -> None:
        """Show a preset as wallpaper, or the player's own one again if `name` is empty."""
        settings = self.settings
        if not name:
            if settings.background and backdrop.set_wallpaper(settings.own_wallpaper):
                settings.background = ""
        else:
            screen = QGuiApplication.primaryScreen()
            ratio = screen.devicePixelRatio()
            if not settings.background:
                settings.own_wallpaper = backdrop.current_wallpaper()
                self.save()  # remember it before changing anything
            width = round(screen.size().width() * ratio)
            height = round(screen.size().height() * ratio)
            pixel = max(1, round(settings.size * ratio))
            if backdrop.show(name, self.save_path.parent, width, height, pixel):
                settings.background = name
        self.save()

    def fetch_rack(self) -> None:
        rack = self.furniture_items[RACK]
        rack.move(self.book.geometry().center().x() - rack.width() // 2, self.book.y() - 120)
        self._stack()
        self.save()

    # Tools

    def pick_up(self, tool: str) -> None:
        self.put_back()
        self.held = tools.HeldTool(tool, self.settings.size)
        self._draw_rack()
        self._follow_pointer()
        self.held.show()
        self.follow_timer.start()
        self.sound("place")

    def put_back(self) -> None:
        if not self.held:
            return
        self.follow_timer.stop()
        self.held.close()
        self.held.deleteLater()
        self.held = None
        for item in self.items.values():
            item.set_markers({})
        self._draw_rack()

    def _draw_rack(self) -> None:
        held = self.held.name if self.held else None
        image = tools.draw_rack(held)
        self.furniture_items[RACK].set_sprite(enlarge(QPixmap.fromImage(image), self.settings.size))

    def _rack_pressed(self, spot: QPoint) -> bool:
        tool = tools.tool_at(spot.x() // self.settings.size, spot.y() // self.settings.size)
        if tool == tools.BOOK:
            self.put_back()
            self.open_book()
        elif self.held:
            swap = tool and tool != self.held.name
            self.put_back()
            if swap:
                self.pick_up(tool)
        elif tool:
            self.pick_up(tool)
        else:
            return False
        return True

    def _follow_pointer(self) -> None:
        """Move the held tool along and mark where it can be used on the nearest plant."""
        pointer = QCursor.pos()
        self.held.follow(pointer)
        nearest = self._plant_near(pointer)
        for plant in self.garden.plants:
            self.items[plant.id].set_markers(self._markers(plant) if plant is nearest else {})

    def _plant_near(self, pointer: QPoint) -> Plant | None:
        size = self.settings.size
        middle = QPoint(0, 30 * size)
        close = [
            ((self.items[p.id].foot_position() - middle - pointer).manhattanLength(), i)
            for i, p in enumerate(self.garden.plants)
            if self.items[p.id].geometry().contains(pointer)
        ]
        return self.garden.plants[min(close)[1]] if close else None

    def _markers(self, plant: Plant) -> dict[tuple[str, int], QPoint]:
        """Shears cut stems and runners. The trowel lifts pups and pots rooted cuttings."""
        tool, size = self.held.name if self.held else None, self.settings.size
        if tool == tools.TROWEL and plant.in_glass and plant.rooted >= 1:
            return {POT_UP: QPoint(plant_art.CENTER, plant_art.RIM_Y + 10) * size}
        pups = {s.seed for s in plant.shoots if s.kind == "pup"}
        cuts = self.pictures[plant.id].cuts
        return {
            point: cuts[point]
            for point in plant.cut_points()
            if point in cuts and tool == (tools.TROWEL if point[0] in pups else tools.SHEARS)
        }

    def use_tool(self, plant: Plant, pointer: QPoint) -> None:
        if self.held.name == tools.CAN:
            self.pour(plant)
            return
        # Windows overlap, so the marked plant may not be the one that got the click
        for other in self.garden.plants:
            item = self.items[other.id]
            point = item.marker_at(pointer - item.pos())
            if point == POT_UP:
                self.move_to_pot(other)
                return
            if point:
                self.cut(other, point)
                return
        if plant.in_glass and self.held.name == tools.TROWEL:
            self.say(plant, [plant.name, plant.status])
        elif not self._markers(plant):
            words = "Nothing to lift out" if self.held.name == tools.TROWEL else "Nothing to cut"
            self.say(plant, [plant.name, words])

    def _animate(
        self, kind: str, plant: Plant, spot: QPoint, act: Callable[[], None] = lambda: None
    ) -> bool:
        """Play an effect on a plant. False if one is still playing there."""
        if plant.id in self.effects:
            return False

        def act_if_there() -> None:
            if plant.id in self.items:
                act()

        if kind == "pour" and self.held:
            self.held.hide()

        def done() -> None:
            self.effects.pop(plant.id, None)
            if self.held:
                self.held.show()

        effect = tools.Effect(
            kind, self.settings.size, self.items[plant.id].pos(), spot, act_if_there, done
        )
        self.effects[plant.id] = effect
        effect.show()
        return True

    def say(self, plant: Plant, lines: list[str]) -> None:
        if self.bubble:
            self.bubble.close()
        size = self.settings.size
        above = self.items[plant.id].foot_position() - QPoint(0, 78 * size)
        self.bubble = Bubble(lines, above)
        self.bubble.show()

    # The book

    def open_book(self, tab: str = "plants", **chosen) -> None:
        self.book.open_at(tab, **chosen)

    def _right_clicked(self, tab: str, **chosen) -> None:
        if self.held:
            self.put_back()
        else:
            self.open_book(tab, **chosen)

    def _tray_clicked(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_book()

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
        rack = QPoint(area.right() - 126 * size, area.bottom() - 215 * size)
        self.data.positions[RACK] = list(rack.toTuple())

    def _all_items(self) -> list[DesktopItem]:
        return [*self.furniture_items.values(), *self.items.values()]

    def _build_items(self) -> None:
        for piece in self.data.furniture:
            self._show_furniture(piece)
        for plant in self.garden.plants:
            self._show_plant(plant)
        self._show_rack()
        self._stack()

    def _show_rack(self) -> None:
        size = self.settings.size
        sprite = enlarge(QPixmap.fromImage(tools.draw_rack(None)), size)
        rack = DesktopItem(sprite, QPoint(0, 0), size)
        rack.on_press = self._rack_pressed
        rack.on_drop = self._furniture_dropped
        rack.on_right_click = lambda: self._right_clicked("settings")
        rack.set_behavior(self.settings.locked, self.settings.on_top)
        self.furniture_items[RACK] = rack
        self._place(rack, RACK, self._free_corner(rack))
        rack.setVisible(self.visible)

    def _furniture_sprite(self, piece: Furniture) -> QPixmap:
        image = furniture.draw(piece.kind, piece.wood, self.sky)
        return enlarge(QPixmap.fromImage(image), self.settings.size)

    def _show_furniture(self, piece: Furniture) -> None:
        item = DesktopItem(self._furniture_sprite(piece), QPoint(0, 0), self.settings.size)
        item.on_right_click = lambda: self._right_clicked("furniture", piece_id=piece.id)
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
        back_to_front = sorted(self.furniture_items, key=lambda i: kinds.get(i) != "window")
        if self.settings.on_top:
            for key in back_to_front:
                self.furniture_items[key].raise_()
            for item in self.items.values():
                item.raise_()
        else:
            for key in reversed(back_to_front):
                self.furniture_items[key].lower()

    def _show_plant(self, plant: Plant, near: DesktopItem | None = None) -> None:
        size = self.settings.size
        shown = self.pictures[plant.id] = picture(plant, size)
        foot = QPoint(*plant_art.FOOT) * size
        item = DesktopItem(shown.sprite, foot, size)
        item.on_press = lambda spot: self._plant_pressed(plant, spot)
        item.on_click = lambda: self.say(plant, [plant.name, plant.status])
        item.on_right_click = lambda: self._right_clicked("plants", plant_id=plant.id)
        item.on_drop = lambda: self._plant_dropped(plant.id)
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

    def _plant_pressed(self, plant: Plant, spot: QPoint) -> bool:
        if not self.held:
            return False
        self.use_tool(plant, self.items[plant.id].pos() + spot)
        return True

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
            self.sound("place")
        else:
            self.data.resting.pop(plant_id, None)
        self.save()

    # Menus

    @staticmethod
    def _icon() -> QIcon:
        species = all_species()["pothos_golden"]
        sample = Plant(species.id, species.name, 0, id="icon")
        return QIcon(QPixmap.fromImage(plant_art.draw(Look(species.habit, sample.shoots, 9)).image))

    def _build_tray_menu(self) -> theme.Menu:
        """The only way to reach a garden that is hidden or locked."""
        menu = theme.Menu()
        menu.addAction("Open the garden book", self.open_book)
        shown = menu.addAction("Show garden")
        locked = menu.addAction("Lock, clicks pass through")
        for action, act in (
            (shown, self.set_visible),
            (locked, lambda on: self.set_behavior(locked=on)),
        ):
            action.setCheckable(True)
            action.triggered.connect(act)
        menu.addSeparator()
        menu.addAction("Leave the garden", QGuiApplication.quit)

        def refresh() -> None:
            shown.setChecked(self.visible)
            locked.setChecked(self.settings.locked)

        menu.aboutToShow.connect(refresh)
        return menu

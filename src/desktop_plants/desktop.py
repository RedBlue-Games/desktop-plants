"""Everything on screen: one small transparent window per object, plus the tray icon."""

import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
    QCursor,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QSystemTrayIcon, QWidget

from desktop_plants import (
    backdrop,
    cat_art,
    furniture,
    palette,
    plant_art,
    progress,
    save,
    sounds,
    theme,
    tools,
)
from desktop_plants.book import GardenBook
from desktop_plants.cat_life import CAT, HALF, CatLife
from desktop_plants.debug import Debug
from desktop_plants.furniture import KINDS, Furniture
from desktop_plants.garden import Garden, Plant
from desktop_plants.pixelui import Bubble
from desktop_plants.plant_art import LARGE, Look, frame
from desktop_plants.potting import PottingBench
from desktop_plants.save import Cat, Settings
from desktop_plants.species import all_species
from desktop_plants.tutorial import CHOOSE, Tutorial

POT_UP = ("", 0)  # the marker on a cutting that can be potted
POT_HALF = 21  # art pixels that a small plant needs on each side
LARGE_HALF = 48
SNAP = 10  # art pixels
MARKER = 3  # art pixels, radius of a mark to click with a tool
ROOM = "room"  # what things on a window sill of the room rest on
FOLLOW_MS = 16
TICK_MS = 1000
TRAILING = ("pothos_golden", "spider_plant")  # look best in a hanger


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

    def __init__(self, sprite: QPixmap, foot: QPoint, art_size: int, half: int = 0):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.foot, self.art_size = foot, art_size
        self.half = half * art_size  # room it needs on each side when placed
        self.on_move: Callable[[QPoint], None] = lambda delta: None
        self.on_drop: Callable[[], None] = lambda: None
        self.on_press: Callable[[QPoint], bool] = lambda spot: False  # True = no dragging
        self.on_click: Callable[[], None] = lambda: None
        self.on_right_click: Callable[[], None] = lambda: None
        self.moved = False
        self.last_press = QPoint()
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
                    QRect(spot - corner, spot - corner + size - QPoint(1, 1)), palette.color(color)
                )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.on_right_click()
        elif event.button() == Qt.MouseButton.LeftButton:
            self.last_press = event.position().toPoint()
            if not self.on_press(self.last_press):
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

    def __init__(self, save_path: Path, speed: float = 1.0, debug: bool = False):
        super().__init__()
        self.debug = Debug(self) if debug else None
        self.save_path, self.speed = save_path, speed
        data = save.load(save_path)
        self.data = data or save.SaveData(Garden(simulated_until=time.time()), tutorial=CHOOSE)
        for kind, count in Counter(piece.kind for piece in self.data.furniture).items():
            pieces = self.garden.collection.pieces
            pieces[kind] = max(count, pieces.get(kind, 0))
        self.garden.advance(time.time(), speed)
        self.visible = True
        self.held: tools.HeldTool | None = None
        self.bubble: Bubble | None = None
        self.effects: dict[str, tools.Effect] = {}  # by plant id
        self.follow_timer = QTimer(self, interval=FOLLOW_MS)
        self.follow_timer.timeout.connect(self._follow_pointer)
        self.light_timer = QTimer(self, singleShot=True, interval=250)
        self.light_timer.timeout.connect(self._paint_again)
        self.items: dict[str, DesktopItem] = {}
        self.furniture_items: dict[str, DesktopItem] = {}
        self.tool_items: dict[str, DesktopItem] = {}
        self.bench: PottingBench | None = None
        self.cat_item: DesktopItem | None = None
        self.cat_life: CatLife | None = None
        self.sky = self._sky_now()
        self.pictures: dict[str, PlantPicture] = {}
        self._build_items()
        self.book = GardenBook(self)
        self.tutorial = Tutorial(self)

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
    def settings(self) -> Settings:
        return self.data.settings

    @property
    def standing(self) -> dict[str, DesktopItem]:
        """Everything that stands on furniture or the floor."""
        cat = {CAT: self.cat_item} if self.cat_item else {}
        return {**self.items, **self.tool_items, **cat}

    def enter(self) -> None:
        """Show the player's room again. `leave` gives the desktop back."""
        if self.settings.background:
            self.set_background(self.settings.background)
        self._fit_sills()

    def welcome(self) -> None:
        """Let a new player choose plants, or go on with the tutorial."""
        if self.data.tutorial == CHOOSE:
            self.open_book()
        else:
            self.tutorial.resume()

    def leave(self) -> None:
        self.put_back()
        self.tutorial.pause()
        self.save()
        self._restore_wallpaper()

    # Simulation -> screen

    def _sky_now(self) -> str:
        chosen = self.debug.light if self.debug else None
        return chosen or backdrop.sky_at(time.localtime().tm_hour)

    def tick(self) -> None:
        if self.debug:
            self.debug.refill()
        self.garden.advance(time.time(), self.speed)
        for plant in self.garden.plants:
            current = self.pictures[plant.id]
            latest = picture(plant, self.settings.size, current)
            if latest is not current:
                self.pictures[plant.id] = latest
                self.items[plant.id].set_sprite(latest.sprite)

        sky = self._sky_now()
        if sky != self.sky:
            self.sky = sky
            for piece in self.data.furniture:
                self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))
            if backdrop.is_ours(backdrop.current_wallpaper(), self.save_path.parent):
                self.enter()  # new light in the room
        if self.book.isVisible():
            self.book.refresh()
        self._announce()

    def _announce(self) -> None:
        """Tell the player, once, what has come within reach."""
        mine, known = self.garden.collection, self.data.announced
        if mine.points < known + 1 or not self.visible or self.held:
            return
        places = {room: title for room, (title, _) in backdrop.SCENES.items()}
        titles = places | {s.id: s.name for s in all_species().values()}
        new = [
            title
            for thing, title in titles.items()
            if thing not in mine.unlocked and known < progress.PRICES[thing] <= mine.points
        ]
        self.data.announced = mine.points
        if not new:
            return
        more = [f"and {len(new) - 3} more"] if len(new) > 3 else []
        shelf = self.tool_items[tools.BOOK]
        self._show_bubble(
            [f"{int(mine.points)} points! You could get:", *new[:3], *more],
            shelf.foot_position() - QPoint(0, 50 * self.settings.size),
        )
        self.sound("page")
        self.save()

    def get(self, thing: str) -> bool:
        """Spend points on a species, a room or a piece of furniture."""
        if not self.garden.collection.get(thing):
            return False
        self.data.announced = self.garden.collection.points
        self.sound("page")
        self.save()
        return True

    def save(self) -> None:
        self.data.positions = {
            key: list(item.foot_position().toTuple())
            for key, item in {**self.furniture_items, **self.standing}.items()
        }
        save.store(self.save_path, self.data)

    def sound(self, name: str) -> None:
        if self.settings.sound:
            sounds.play(name)

    # Player actions

    def pot_new(self, species_id: str) -> None:
        """Bring a plant home by way of the potting bench."""
        sample = Plant(species_id, all_species()[species_id].name, time.time())

        def done(shape: str, pot: str) -> None:
            self.add_plant(species_id, id=sample.id, pot_shape=shape, pot=pot)

        self._open_bench(sample, done)

    def repot(self, plant: Plant) -> None:
        def done(shape: str, pot: str) -> None:
            if plant.id in self.items:
                self.garden.pot(plant, time.time(), shape, pot)
                self.tick()
                self.save()

        self._open_bench(plant, done)

    def _open_bench(self, plant: Plant, done: Callable[[str, str], None]) -> None:
        self.put_back()
        if self.bench:
            self.bench.close()
        self.bench = PottingBench(plant.name, plant_art.look(plant), done, self.sound)
        self.bench.show()
        self.bench.activateWindow()

    def add_plant(self, species_id: str, **details) -> None:
        self._show_plant(self.garden.add(species_id, time.time(), **details))
        self._stack()
        self.save()

    def pour(self, plant: Plant) -> None:
        size = frame(plant.species.habit)
        soil = QPoint(size.center, size.soil_y)
        if self._animate("pour", plant, soil, lambda: self._soak(plant)):
            self.sound("water")

    def _soak(self, plant: Plant) -> None:
        self.garden.water(plant)
        self.tick()
        self.save()
        self.tutorial.did("water")

    def cut(self, plant: Plant, point: tuple[str, int]) -> Plant:
        cutting = self.garden.take_cutting(plant, *point, time.time())
        self.sound("snip")
        spot = self.pictures[plant.id].cuts.get(point)
        if spot:
            self._animate("snip", plant, spot / self.settings.size)
        self._show_plant(cutting, near=self.items[plant.id])
        self.tick()
        self._stack()
        self.save()
        return cutting

    def remove(self, plant: Plant) -> None:
        self.garden.plants.remove(plant)
        self.data.resting.pop(plant.id, None)
        del self.pictures[plant.id]
        self._discard(self.items.pop(plant.id))
        self.save()

    def stock(self, kind: str) -> int:
        """How many pieces of a kind are put away."""
        used = sum(piece.kind == kind for piece in self.data.furniture)
        return max(0, self.garden.collection.pieces.get(kind, 0) - used)

    def add_furniture(self, kind: str) -> None:
        piece = Furniture(kind)
        self.data.furniture.append(piece)
        self._show_furniture(piece)
        self._stack()
        self.save()
        self._relight(piece)

    def set_wood(self, piece: Furniture, wood: str) -> None:
        piece.wood = wood
        self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))
        self.save()

    def remove_furniture(self, piece: Furniture) -> None:
        """What stood on it stays there, or drops to the floor of a room."""
        self.data.furniture.remove(piece)
        self.data.resting = {p: f for p, f in self.data.resting.items() if f != piece.id}
        self._discard(self.furniture_items.pop(piece.id))
        if self.cat_life:
            self.cat_life.play(iter(()))  # it may have lost its place
        self._settle()
        self.save()
        self._relight(piece)

    def store_furniture(self) -> None:
        """Put every piece away at once. Plants stay where they are, or drop to the floor."""
        pieces, self.data.furniture = self.data.furniture, []
        self.data.resting = {}
        for piece in pieces:
            self._discard(self.furniture_items.pop(piece.id))
        if self.cat_life:
            self.cat_life.play(iter(()))
        self._settle()
        self.save()
        if any(KINDS[piece.kind].glow for piece in pieces):
            self._paint_again()

    def set_visible(self, visible: bool) -> None:
        self.visible = visible
        self.put_back()
        for item in self._all_items():
            item.setVisible(visible)
        if self.cat_life:
            self.cat_life.start() if visible else self.cat_life.stop()
        self._stack()
        self.tutorial.resume()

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
        """Resize the garden, keeping things at the same spots on their furniture."""
        self.put_back()
        self.save()
        old, positions = self.settings.size, self.data.positions
        for plant_id, furniture_id in self.data.resting.items():
            if furniture_id == ROOM:
                continue  # the room moves these to its new sills
            corner, foot = positions[furniture_id], positions[plant_id]
            positions[plant_id] = [
                c + round((f - c) / old * size) for c, f in zip(corner, foot, strict=True)
            ]
        self.settings.size = size
        if self.cat_life:
            self.cat_life.stop()
        for item in self._all_items():
            self._discard(item)
        self.items, self.furniture_items, self.pictures = {}, {}, {}
        self.tool_items, self.cat_item, self.cat_life = {}, None, None
        self._build_items()
        self.save()
        self.enter()  # the room follows the new size

    def set_background(self, name: str) -> None:
        """Show a room as wallpaper, or the player's own one again if `name` is empty."""
        settings, folder = self.settings, self.save_path.parent
        if not name:
            self._restore_wallpaper()
            settings.background = ""
            self._fit_sills()
            self.save()
            return
        current = backdrop.current_wallpaper()
        if not backdrop.is_ours(current, folder):
            settings.own_wallpaper = current
            self.save()  # remember it before changing anything
        screen = QGuiApplication.primaryScreen()
        ratio, whole = screen.devicePixelRatio(), screen.geometry()
        covered = whole.bottom() - screen.availableGeometry().bottom()
        width, height = round(whole.width() * ratio), round(whole.height() * ratio)
        pixel = max(1, round(settings.size * ratio))
        if backdrop.show(
            name,
            folder,
            width,
            height,
            pixel,
            round(covered * ratio),
            self.sky,
            self._lights(),
            self.settings.curtains,
        ):
            settings.background = name
            self._fit_sills()
            self._settle()
        self.save()

    def _lights(self) -> tuple[backdrop.Light, ...]:
        """Where the lamps are, in art pixels of the room."""
        size, whole = self.settings.size, QGuiApplication.primaryScreen().geometry().topLeft()
        found = []
        for piece in self.data.furniture:
            if not piece.is_lit(self.sky):
                continue
            corner = (self.furniture_items[piece.id].pos() - whole) / size
            for x, y, reach in KINDS[piece.kind].glow:
                found.append(backdrop.Light(corner.x() + x, corner.y() + y, reach))
        return tuple(found)

    def switch_lamp(self, piece: Furniture) -> None:
        """From the first click on, a lamp stays as the player left it."""
        piece.on = not piece.is_lit(self.sky)
        self.furniture_items[piece.id].set_sprite(self._furniture_sprite(piece))
        self.sound("switch")
        self.save()
        self._relight(piece)

    def _relight(self, piece: Furniture) -> None:
        """A lamp was moved, added or put away: its light on the wall follows shortly after."""
        if KINDS[piece.kind].glow and self.settings.background:
            self.light_timer.start()

    def _paint_again(self) -> None:
        if backdrop.is_ours(backdrop.current_wallpaper(), self.save_path.parent):
            self.set_background(self.settings.background)

    def set_curtains(self, on: bool) -> None:
        self.settings.curtains = on
        self._paint_again()
        self.save()

    def _restore_wallpaper(self) -> None:
        """Only if a room is showing: the player may have changed the wallpaper themselves."""
        if self.settings.background and backdrop.is_ours(
            backdrop.current_wallpaper(), self.save_path.parent
        ):
            backdrop.set_wallpaper(self.settings.own_wallpaper)

    def _sills(self) -> list[tuple[int, int, int]]:
        """(left, right, y) on screen of every window sill in the room."""
        if not self.settings.background:
            return []
        screen, size = QGuiApplication.primaryScreen(), self.settings.size
        whole, area = screen.geometry(), screen.availableGeometry()
        covered = whole.bottom() - area.bottom()
        floor = backdrop.floor_line(whole.height(), covered, size)
        width = -(-whole.width() // size)
        return [
            (
                max(area.left(), whole.left() + (o.left - 12) * size),
                min(area.right(), whole.left() + (o.left + o.width + 12) * size),
                whole.top() + o.sill * size - 5 * size,
            )
            for o in backdrop.openings(self.settings.background, width, floor)
        ]

    def _fit_sills(self) -> None:
        """Move what stands on a sill to the closest sill of the room there is now."""
        sills = self._sills()
        for key, item in self.standing.items():
            if self.data.resting.get(key) != ROOM:
                continue
            if not sills:
                del self.data.resting[key]
                continue
            foot = item.foot_position()

            def fitted(sill, foot=foot, half=item.half) -> QPoint:
                left, right, y = sill
                return QPoint(max(left + half, min(right - half, foot.x())), y)

            item.stand_at(min(map(fitted, sills), key=lambda p: (p - foot).manhattanLength()))

    def floor_area(self) -> QRect:
        return QGuiApplication.primaryScreen().availableGeometry()

    # The cat

    def adopt(self, cat: Cat) -> None:
        self.data.cat = cat
        self._show_cat()
        self._stack()
        self.save()

    def say_goodbye(self) -> None:
        """The cat moves out."""
        self.cat_life.stop()
        self._discard(self.cat_item)
        self.data.cat = self.cat_item = self.cat_life = None
        self.data.resting.pop(CAT, None)
        self.save()

    def dress(self, **changes) -> None:
        self.data.cat.look = replace(self.data.cat.look, **changes)
        self.cat_life.show_pose(self.cat_life.pose)
        self.save()

    def _show_cat(self) -> None:
        size = self.settings.size
        blank = QPixmap(cat_art.WIDTH * size, cat_art.HEIGHT * size)
        blank.fill(Qt.GlobalColor.transparent)
        item = DesktopItem(blank, QPoint(*cat_art.FOOT) * size, size, HALF)
        item.on_right_click = lambda: self._right_clicked("cat")
        item.set_behavior(self.settings.locked, self.settings.on_top)
        self.cat_item = item
        area = self.floor_area()
        self._place(item, CAT, QPoint(area.center().x(), area.bottom() - 5 * size))
        self.cat_life = CatLife(self, item)
        self.cat_life.show_pose(self.cat_life.pose)
        item.setVisible(self.visible)
        if self.visible:
            self.cat_life.start()

    def ball_sprite(self, piece: Furniture, turned: float) -> QPixmap:
        image = furniture.draw_ball(piece.wood, turned)
        return enlarge(QPixmap.fromImage(image), self.settings.size)

    def fetch_tools(self) -> None:
        x = self.book.geometry().left() + 60 * self.settings.size
        for name, item in self.tool_items.items():
            self.data.resting.pop(name, None)
            item.stand_at(QPoint(x, self.book.geometry().bottom() + 50 * self.settings.size))
            x += 60 * self.settings.size
        self._settle()
        self._stack()
        self.save()

    # Tools

    def pick_up(self, tool: str) -> None:
        self.put_back()
        self.held = tools.HeldTool(tool, self.settings.size)
        self._draw_tools()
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
        self._draw_tools()

    def _tool_sprite(self, home: str) -> QPixmap:
        image = tools.draw_home(home, self.held.name if self.held else None)
        return enlarge(QPixmap.fromImage(image), self.settings.size)

    def _draw_tools(self) -> None:
        for home, item in self.tool_items.items():
            item.set_sprite(self._tool_sprite(home))

    def _home_clicked(self, home: str) -> None:
        """Take a tool, put it back, or swap it for another one."""
        x = self.tool_items[home].last_press.x() // self.settings.size
        tool = tools.tool_at(home, x)
        held = self.held.name if self.held else None
        self.put_back()
        if tool == tools.BOOK:
            self.open_book()
        elif tool != held:
            self.pick_up(tool)

    def _follow_pointer(self) -> None:
        """Move the held tool along and mark where it can be used on the nearest plant."""
        pointer = QCursor.pos()
        self.held.follow(pointer)
        nearest = self._plant_near(pointer)
        for plant in self.garden.plants:
            self.items[plant.id].set_markers(self._markers(plant) if plant is nearest else {})

    def _plant_near(self, pointer: QPoint) -> Plant | None:
        size = self.settings.size

        def middle(plant: Plant) -> QPoint:
            height = frame(plant.species.habit).foot[1] // 3
            return self.items[plant.id].foot_position() - QPoint(0, height * size)

        close = [
            ((middle(p) - pointer).manhattanLength(), i)
            for i, p in enumerate(self.garden.plants)
            if self.items[p.id].geometry().contains(pointer)
        ]
        return self.garden.plants[min(close)[1]] if close else None

    def _markers(self, plant: Plant) -> dict[tuple[str, int], QPoint]:
        """Shears cut stems and runners. The trowel lifts pups and pots rooted cuttings."""
        tool, size = self.held.name if self.held else None, self.settings.size
        if tool == tools.TROWEL and plant.in_glass and plant.rooted >= 1:
            glass = frame(plant.species.habit)
            return {POT_UP: QPoint(glass.center, glass.rim_y + 10) * size}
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
                self.repot(other)
                return
            if point:
                piece = self.cut(other, point)
                if not piece.in_glass:
                    self.repot(piece)
                return
        if self.held.name == tools.TROWEL and not plant.in_glass:
            self.repot(plant)
        elif self.held.name == tools.TROWEL:
            self.say(plant, [plant.name, plant.status])
        elif not self._markers(plant):
            self.say(plant, [plant.name, "Nothing to cut"])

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
            kind,
            self.settings.size,
            frame(plant.species.habit),
            self.items[plant.id].pos(),
            spot,
            act_if_there,
            done,
        )
        self.effects[plant.id] = effect
        effect.show()
        return True

    def plant_top(self, plant: Plant) -> QPoint:
        height = (frame(plant.species.habit).foot[1] - 13) * self.settings.size
        return self.items[plant.id].foot_position() - QPoint(0, height)

    def say(self, plant: Plant, lines: list[str]) -> None:
        self._show_bubble(lines, self.plant_top(plant))

    def _look_at(self, plant: Plant) -> None:
        self.say(plant, [plant.name, plant.status])
        self.tutorial.did("look")

    def _show_bubble(self, lines: list[str], above: QPoint) -> None:
        if self.bubble:
            self.bubble.close()
        self.bubble = Bubble(lines, above)
        self.bubble.show()

    # The book

    def open_book(self, tab: str = "plants", **chosen) -> None:
        if self.data.tutorial == CHOOSE:
            tab, chosen = "welcome", {}
        self.book.open_at(tab, **chosen)
        self.tutorial.did("book")

    def _right_clicked(self, tab: str, **chosen) -> None:
        if self.held:
            self.put_back()
        else:
            self.open_book(tab, **chosen)

    def _tray_clicked(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_book()

    # Placement

    def start_garden(self, species: list[str], kinds: list[str]) -> None:
        """Pay for what a new player chose, and set it up: a plant on every piece it fits on."""
        mine = self.garden.collection
        for thing in [*species, *kinds]:
            mine.get(thing)
        self.data.announced = mine.points
        for kind in kinds:
            self.add_furniture(kind)
        free = sorted(
            (p for p in self.data.furniture if KINDS[p.kind].surfaces),
            key=lambda piece: piece.kind != "hanger",  # for the first that trails
        )
        size, now = self.settings.size, time.time()
        for species_id in sorted(species, key=lambda s: s not in TRAILING):
            plant = self.garden.add(species_id, now, moisture=0.45)  # ready for a first watering
            if free and frame(plant.species.habit) is not LARGE:
                piece = free.pop(0)
                surface = KINDS[piece.kind].surfaces[0]
                middle = QPoint((surface.left + surface.right) // 2, surface.y) * size
                spot = self.furniture_items[piece.id].pos() + middle
                self.data.resting[plant.id] = piece.id
                self.data.positions[plant.id] = list(spot.toTuple())
            self._show_plant(plant)
        self._settle()
        self._stack()
        self.save()

    def _all_items(self) -> list[DesktopItem]:
        return [*self.furniture_items.values(), *self.standing.values()]

    def _build_items(self) -> None:
        for piece in self.data.furniture:
            self._show_furniture(piece)
        for plant in self.garden.plants:
            self._show_plant(plant)
        for home in tools.HOMES:
            self._show_tool(home)
        if self.data.cat:
            self._show_cat()
        self._stack()

    def _show_tool(self, home: str) -> None:
        sprite, size = self._tool_sprite(home), self.settings.size
        foot = QPoint(sprite.width() // 2, sprite.height() - 2 * size)
        item = DesktopItem(sprite, foot, size, sprite.width() // size // 2 + 4)
        item.on_click = lambda: self._home_clicked(home)
        item.on_right_click = lambda: self._right_clicked("settings")
        item.on_drop = lambda: self._dropped(home)
        item.set_behavior(self.settings.locked, self.settings.on_top)
        self.tool_items[home] = item
        if home in self.data.positions:
            self._place(item, home, item.foot_position())
        else:
            item.stand_at(self._floor_spot(item))
        item.setVisible(self.visible)

    def _furniture_sprite(self, piece: Furniture) -> QPixmap:
        image = furniture.draw(piece.kind, piece.wood, piece.is_lit(self.sky))
        return enlarge(QPixmap.fromImage(image), self.settings.size)

    def _show_furniture(self, piece: Furniture) -> None:
        item = DesktopItem(self._furniture_sprite(piece), QPoint(0, 0), self.settings.size)
        item.on_right_click = lambda: self._right_clicked("furniture", piece_id=piece.id)
        item.on_move = lambda delta: self._furniture_moved(piece.id, delta)
        if KINDS[piece.kind].glow:
            item.on_click = lambda: self.switch_lamp(piece)
        item.on_drop = lambda: self._furniture_dropped(piece)
        item.set_behavior(self.settings.locked, self.settings.on_top)
        self.furniture_items[piece.id] = item
        self._place(item, piece.id, self._free_corner(piece, item))
        item.setVisible(self.visible)

    def _free_corner(self, piece: Furniture, item: DesktopItem) -> QPoint:
        """A spot for new furniture that covers nothing else, if there is one."""
        area = QGuiApplication.primaryScreen().availableGeometry()
        size, kind = self.settings.size, KINDS[piece.kind]
        taken = [i.geometry() for i in self._all_items() if i is not item]
        if kind.on_wall and self.settings.background:  # leave windows clear
            taken += [
                QRect(left - 24 * size, y - 190 * size, right - left + 48 * size, 210 * size)
                for left, right, y in self._sills()
            ]
        step = 20 * size
        lowest = area.bottom() - kind.height * size
        if kind.flat:  # things stand on it
            return QPoint(area.center().x() - item.width() // 2, lowest - 6 * size)
        heights = [lowest]
        if kind.on_wall:  # above eye level of what stands on the floor, first
            heights = range(min(lowest, area.bottom() - 150 * size), area.top(), -step)
        for y in heights:
            for x in range(area.right() - item.width() - step, area.left(), -step):
                room = QRect(QPoint(x, y), item.size()).adjusted(-size, -size, size, 0)
                if not any(room.intersects(other) for other in taken):
                    return QPoint(x, y)
        return QPoint(area.center().x(), heights[0])

    @staticmethod
    def _discard(item: DesktopItem) -> None:
        item.close()
        item.deleteLater()

    def _stack(self) -> None:
        """Back to front: window sills, the wall, rugs, then the floor from far to near.
        Whatever stands on furniture is in front of it."""
        pieces = {piece.id: KINDS[piece.kind] for piece in self.data.furniture}

        def depth(key: str) -> tuple[int, int, int, int]:
            base = key if key in pieces else self.data.resting.get(key)
            if base == ROOM:
                return 0, 0, 1, self.standing[key].foot_position().y()
            if base not in pieces:
                return 3, self.standing[key].foot_position().y(), 1, 0
            item, kind = self.furniture_items[base], pieces[base]
            layer = 1 if kind.on_wall else 2 if kind.flat else 3
            bottom = item.y() + kind.height * self.settings.size
            height = 0 if key == base else self.standing[key].foot_position().y()
            return layer, bottom, int(key != base), height

        everything = {**self.furniture_items, **self.standing}
        order = sorted(everything, key=depth)
        if self.settings.on_top:
            for key in order:
                everything[key].raise_()
        else:
            for key in reversed(order):
                everything[key].lower()

    def _show_plant(self, plant: Plant, near: DesktopItem | None = None) -> None:
        size = self.settings.size
        shown = self.pictures[plant.id] = picture(plant, size)
        shape = frame(plant.species.habit)
        half = LARGE_HALF if shape is LARGE else POT_HALF
        item = DesktopItem(shown.sprite, QPoint(*shape.foot) * size, size, half)
        item.on_press = lambda spot: self._plant_pressed(plant, spot)
        item.on_click = lambda: self._look_at(plant)
        item.on_right_click = lambda: self._right_clicked("plants", plant_id=plant.id)
        item.on_drop = lambda: self._dropped(plant.id)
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
        return found + [(ROOM, *sill) for sill in self._sills()]

    def _is_free(self, item: DesktopItem, x: int, y: int) -> bool:
        """Whether an item could stand here without crowding others at about this height."""
        for other in self.standing.values():
            foot = other.foot_position()
            close = abs(foot.x() - x) < item.half + other.half
            if other is not item and close and abs(foot.y() - y) <= SNAP * self.settings.size:
                return False
        return True

    def _place_new(self, plant_id: str, item: DesktopItem, near: DesktopItem | None) -> None:
        """Small plants go to the closest free spot on furniture, others on the floor."""
        half, large = item.half, item.half > POT_HALF * item.art_size
        free = [
            (furniture_id, QPoint(x, y))
            for furniture_id, left, right, y in ([] if large else self._surfaces())
            for x in range(left + half, right - half + 1, item.art_size)
            if self._is_free(item, x, y)
        ]
        if free:
            start = near.foot_position() if near else free[0][1]
            self.data.resting[plant_id], spot = min(
                free, key=lambda f: (f[1] - start).manhattanLength()
            )
        else:
            spot = self._floor_spot(item, near)
        item.stand_at(spot)

    def _floor_spot(self, item: DesktopItem, near: DesktopItem | None = None) -> QPoint:
        """The closest free spot on the floor, clear of furniture that stands there."""
        area = QGuiApplication.primaryScreen().availableGeometry()
        size, y = self.settings.size, area.bottom()
        blocked = [
            self.furniture_items[piece.id].geometry()
            for piece in self.data.furniture
            if not (KINDS[piece.kind].on_wall or KINDS[piece.kind].flat)
        ]
        start = near.foot_position().x() if near else area.right()
        spots = range(area.right() - item.half, area.left() + item.half, -4 * size)
        for x in sorted(spots, key=lambda x: abs(x - start)):
            room = QRect(x - item.half, y - 30 * size, 2 * item.half, 30 * size)
            if self._is_free(item, x, y) and not any(room.intersects(b) for b in blocked):
                return QPoint(x, y)
        rows = len(self.standing)  # a crowded floor: stand a little further back
        return QPoint(area.left() + (rows * 23 * size) % area.width(), y - rows % 5 * 5 * size)

    def _place(self, item: DesktopItem, key: str, default: QPoint) -> None:
        """Restore a saved position unless its monitor is gone."""
        point = QPoint(*self.data.positions.get(key, default.toTuple()))
        spot = QRect(point - item.foot, item.size())
        if not any(s.geometry().intersects(spot) for s in QGuiApplication.screens()):
            spot.moveCenter(QGuiApplication.primaryScreen().availableGeometry().center())
        item.move(spot.topLeft())

    def _settle(self) -> None:
        """In a room nothing floats: whatever isn't on the wall or on furniture stands on the
        floor. On the player's own wallpaper things stay wherever they are dropped."""
        if not self.settings.background:
            return
        size, screen = self.settings.size, QGuiApplication.primaryScreen()
        lowest = screen.availableGeometry().bottom()
        highest = lowest - (backdrop.FLOOR - 5) * size
        for piece in self.data.furniture:
            item, height = self.furniture_items[piece.id], KINDS[piece.kind].height * size
            foot = item.y() + height
            back = highest + (height - 5 * size if KINDS[piece.kind].flat else 0)
            wanted = max(back, min(lowest, foot))
            if not KINDS[piece.kind].on_wall and screen.geometry().contains(item.pos()):
                item.move(item.x(), wanted - height)
                self._furniture_moved(piece.id, QPoint(0, wanted - foot))
        for key, item in self.standing.items():
            foot = item.foot_position()
            if key == CAT:
                continue  # it finds its own way down
            if key not in self.data.resting and screen.geometry().contains(foot):
                item.stand_at(QPoint(foot.x(), max(highest, min(lowest, foot.y()))))

    def _furniture_moved(self, furniture_id: str, delta: QPoint) -> None:
        for key, resting_on in self.data.resting.items():
            if resting_on == furniture_id:
                self.standing[key].move(self.standing[key].pos() + delta)

    def _furniture_dropped(self, piece: Furniture) -> None:
        self._settle()
        self._stack()
        self.save()
        self._relight(piece)
        self.tutorial.did("move")

    def _plant_pressed(self, plant: Plant, spot: QPoint) -> bool:
        if not self.held:
            return False
        self.use_tool(plant, self.items[plant.id].pos() + spot)
        return True

    def _dropped(self, key: str) -> None:
        """A plant or tool was let go: snap to a surface close by, or stand on the floor."""
        item = self.standing[key]
        foot = item.foot_position()
        below = [
            (abs(foot.y() - y), furniture_id, y)
            for furniture_id, left, right, y in self._surfaces()
            if left <= foot.x() <= right and abs(foot.y() - y) <= SNAP * self.settings.size
        ]
        if below:
            _, self.data.resting[key], y = min(below)
            item.stand_at(QPoint(foot.x(), y))
            self.sound("place")
        else:
            self.data.resting.pop(key, None)
            self._settle()
        self._stack()
        self.save()
        self.tutorial.did("move")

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

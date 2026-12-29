import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from desktop_plants import autostart, sounds
from desktop_plants.book import GardenBook
from desktop_plants.desktop import Desktop
from desktop_plants.furniture import KINDS


@pytest.fixture
def desktop(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    monkeypatch.setattr(autostart, "set_enabled", lambda on: None)
    monkeypatch.setattr(sounds, "play", lambda name: None)
    desktop = Desktop(tmp_path / "garden.json")
    for plant in desktop.garden.plants:
        for _ in range(35):
            plant.moisture = 0.7
            plant.step(1)
    desktop.tick()
    return desktop


def mouse(item, kind, spot, button=Qt.MouseButton.LeftButton):
    here = QPointF(spot)
    event = QMouseEvent(
        kind, here, here + QPointF(item.pos()), button, button, Qt.KeyboardModifier.NoModifier
    )
    handler = {
        QEvent.Type.MouseButtonPress: item.mousePressEvent,
        QEvent.Type.MouseMove: item.mouseMoveEvent,
        QEvent.Type.MouseButtonRelease: item.mouseReleaseEvent,
    }
    handler[kind](event)


def drag(item, by):
    start = QPoint(5, 5)
    mouse(item, QEvent.Type.MouseButtonPress, start)
    mouse(item, QEvent.Type.MouseMove, start + by)
    mouse(item, QEvent.Type.MouseButtonRelease, start)


def test_first_run_gives_each_starter_its_own_furniture(desktop):
    assert len(desktop.garden.plants) == 3
    assert len(set(desktop.data.resting.values())) == 3


def test_dragging_furniture_carries_only_its_own_plants(desktop):
    before = {key: item.pos() for key, item in desktop.items.items()}
    moved, furniture_id = next(iter(desktop.data.resting.items()))
    drag(desktop.furniture_items[furniture_id], QPoint(-40, -25))
    for key, item in desktop.items.items():
        assert item.pos() == before[key] + (QPoint(-40, -25) if key == moved else QPoint(0, 0))


def test_dropping_near_a_surface_snaps_and_away_detaches(desktop):
    plant_id = next(iter(desktop.data.resting))
    item = desktop.items[plant_id]
    resting = item.y()
    drag(item, QPoint(-300, -40))
    assert plant_id not in desktop.data.resting
    drag(item, QPoint(300, 25))
    assert plant_id in desktop.data.resting
    assert item.y() == resting


@pytest.mark.parametrize("kind", KINDS)
def test_plants_can_stand_on_every_surface(desktop, kind):
    desktop.add_furniture(kind)
    piece = desktop.data.furniture[-1]
    plant_id = next(iter(desktop.items))
    for furniture_id, left, right, y in desktop._surfaces():
        if furniture_id == piece.id:
            desktop.items[plant_id].stand_at(QPoint((left + right) // 2, y - 4))
            desktop._plant_dropped(plant_id)
            assert desktop.data.resting[plant_id] == piece.id
            assert desktop.items[plant_id].foot_position().y() == y


def test_removing_furniture_leaves_its_plants_in_place(desktop):
    plant_id, furniture_id = next(iter(desktop.data.resting.items()))
    position = desktop.items[plant_id].pos()
    desktop.remove_furniture(next(f for f in desktop.data.furniture if f.id == furniture_id))
    assert plant_id not in desktop.data.resting
    assert desktop.items[plant_id].pos() == position


def test_garden_works_without_any_furniture(desktop):
    for piece in list(desktop.data.furniture):
        desktop.remove_furniture(piece)
    for _ in range(3):
        desktop.add_plant("pothos_golden")
    spots = {i.foot_position().toTuple() for i in desktop.items.values()}
    assert len(spots) == 6
    assert len(Desktop(desktop.save_path).items) == 6


def test_layout_survives_a_restart(desktop):
    drag(next(iter(desktop.furniture_items.values())), QPoint(-90, -30))
    again = Desktop(desktop.save_path)
    for before, after in (
        (desktop.items, again.items),
        (desktop.furniture_items, again.furniture_items),
    ):
        assert {k: i.pos() for k, i in after.items()} == {k: i.pos() for k, i in before.items()}


@pytest.mark.parametrize("index", range(3))
def test_clicking_a_marker_takes_a_cutting(desktop, index):
    plant = desktop.garden.plants[index]
    desktop.start_pruning(plant)
    item = desktop.items[plant.id]
    assert item.markers
    mouse(item, QEvent.Type.MouseButtonPress, next(iter(item.markers.values())))
    cutting = desktop.garden.plants[-1]
    assert cutting.parent_id == plant.id
    assert cutting.id in desktop.items
    assert not item.markers


def test_clicking_elsewhere_cancels_pruning(desktop):
    plant = desktop.garden.plants[0]
    desktop.start_pruning(plant)
    item = desktop.items[plant.id]
    mouse(item, QEvent.Type.MouseButtonPress, QPoint(0, 0))
    assert not item.markers
    assert len(desktop.garden.plants) == 3


def test_resizing_keeps_plants_on_their_furniture(desktop):
    for size in (4, 2, 3):
        desktop.set_size(size)
        surfaces = {f: (left, right, y) for f, left, right, y in desktop._surfaces()}
        for plant_id, furniture_id in desktop.data.resting.items():
            foot = desktop.items[plant_id].foot_position()
            left, right, y = surfaces[furniture_id]
            assert foot.y() == y
            assert left < foot.x() < right


def test_settings_survive_a_restart(desktop):
    desktop.set_behavior(locked=True, on_top=True)
    again = Desktop(desktop.save_path)
    assert again.settings == desktop.settings
    assert again.items.keys() == desktop.items.keys()
    flags = next(iter(again.items.values())).windowFlags()
    assert flags & Qt.WindowType.WindowTransparentForInput


def test_menus_and_book_open_for_every_plant(desktop):
    plant = desktop.garden.plants[0]
    desktop.cut(plant, plant.cut_points()[0])
    for each in desktop.garden.plants:
        assert desktop._build_plant_menu(each).actions()
    for piece in desktop.data.furniture:
        assert desktop._build_furniture_menu(piece).actions()
    desktop.tray_menu.aboutToShow.emit()
    assert GardenBook(desktop.garden)

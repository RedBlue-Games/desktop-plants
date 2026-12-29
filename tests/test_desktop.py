import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from desktop_plants import autostart
from desktop_plants.book import GardenBook
from desktop_plants.desktop import Desktop


@pytest.fixture
def desktop(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    monkeypatch.setattr(autostart, "set_enabled", lambda on: None)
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


def test_first_run_puts_all_starters_on_the_shelf(desktop):
    assert len(desktop.garden.plants) == 3
    assert len(desktop.data.on_shelf) == 3


def test_dragging_the_shelf_carries_its_plants(desktop):
    before = {key: item.pos() for key, item in desktop.items.items()}
    drag(desktop.shelf, QPoint(-40, -25))
    assert all(i.pos() == before[k] + QPoint(-40, -25) for k, i in desktop.items.items())


def test_dropping_near_the_shelf_snaps_and_away_detaches(desktop):
    plant_id = desktop.data.on_shelf[0]
    item = desktop.items[plant_id]
    resting = item.y()
    drag(item, QPoint(0, -200))
    assert plant_id not in desktop.data.on_shelf
    drag(item, QPoint(0, 185))
    assert plant_id in desktop.data.on_shelf
    assert item.y() == resting


def test_layout_survives_a_restart(desktop):
    drag(desktop.shelf, QPoint(-90, -30))
    again = Desktop(desktop.save_path)
    assert again.shelf.pos() == desktop.shelf.pos()
    assert {k: i.pos() for k, i in again.items.items()} == {
        k: i.pos() for k, i in desktop.items.items()
    }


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


def test_resizing_keeps_plants_on_the_shelf(desktop):
    shelf_width = desktop.shelf.width()
    desktop.set_size(4)
    assert desktop.shelf.width() == shelf_width * 4 // 3
    for plant_id in desktop.data.on_shelf:
        foot = desktop.items[plant_id].foot_position()
        assert foot.y() == desktop.shelf.y()
        assert desktop.shelf.x() < foot.x() < desktop.shelf.geometry().right()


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
    desktop.tray_menu.aboutToShow.emit()
    assert GardenBook(desktop.garden)

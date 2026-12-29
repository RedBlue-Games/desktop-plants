import pytest
from PySide6.QtCore import QPoint

from desktop_plants.desktop import Desktop


@pytest.fixture
def desktop(qapp, tmp_path):
    return Desktop(tmp_path / "garden.json")


def test_first_run_puts_all_starters_on_the_shelf(desktop):
    assert len(desktop.garden.plants) == 3
    assert len(desktop.data.on_shelf) == 3


def test_shelf_carries_its_plants(desktop):
    before = {key: item.pos() for key, item in desktop.items.items()}
    desktop._shelf_moved(QPoint(-40, -25))
    assert all(i.pos() == before[k] + QPoint(-40, -25) for k, i in desktop.items.items())


def test_dropping_near_the_shelf_snaps_and_away_detaches(desktop):
    plant_id = desktop.data.on_shelf[0]
    item = desktop.items[plant_id]
    resting_y = item.y()
    item.move(item.x(), resting_y - 200)
    desktop._plant_dropped(plant_id)
    assert plant_id not in desktop.data.on_shelf
    item.move(item.x(), resting_y - 20)
    desktop._plant_dropped(plant_id)
    assert plant_id in desktop.data.on_shelf
    assert item.y() == resting_y


def test_layout_survives_a_restart(desktop):
    desktop.shelf.move(50, 300)
    desktop.save()
    again = Desktop(desktop.save_path)
    assert again.shelf.pos() == QPoint(50, 300)
    assert {k: i.pos() for k, i in again.items.items()} == {
        k: i.pos() for k, i in desktop.items.items()
    }

import pytest

from desktop_plants import autostart, backdrop, progress, sounds
from desktop_plants.desktop import Desktop
from desktop_plants.species import all_species


@pytest.fixture
def desktop(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    monkeypatch.setattr(sounds, "play", lambda name: None)
    walls = ["C:/mine.jpg"]  # never touch the real one
    monkeypatch.setattr(backdrop, "current_wallpaper", lambda: walls[-1])
    monkeypatch.setattr(backdrop, "set_wallpaper", lambda path: not walls.append(path))
    desktop = Desktop(tmp_path / "garden.json", debug=True)
    desktop.debug.start()
    assert not desktop.data.tutorial
    return desktop


def test_a_debug_garden_has_everything(desktop):
    mine = desktop.garden.collection
    assert {*progress.SPECIES, *progress.ROOMS} <= set(mine.unlocked)
    desktop.debug.one_of_each()
    assert {p.species_id for p in desktop.garden.plants} == set(all_species())
    desktop.debug.lock_all()
    assert desktop.garden.collection.points == 0
    assert not desktop.garden.collection.has("brick")


@pytest.mark.parametrize("speed", [1.0, 3600.0])
def test_skipping_time_grows_healthy_plants(desktop, speed):
    desktop.debug.set_speed(speed)
    before = [p.growth_days for p in desktop.garden.plants]
    desktop.debug.skip(7)
    for plant, was in zip(desktop.garden.plants, before, strict=True):
        assert plant.growth_days - was > 6 * plant.species.growth_rate
        assert plant.health == 1


def test_dry_plants_stay_dry(desktop):
    desktop.debug.dry_all()
    desktop.tick()
    assert all(p.thirsty for p in desktop.garden.plants)


def test_the_light_can_be_chosen(desktop):
    for light in ("night", "day", "dusk"):
        desktop.debug.set_light(light)
        assert desktop.sky == light


@pytest.mark.parametrize("action", ["sit", "loaf", "nap", "groom", "climb", "ball", "scratch"])
def test_the_cat_can_be_directed(desktop, action):
    desktop.debug.cat(action)
    for _ in range(30):
        desktop.cat_life.step()


def test_every_button_on_the_debug_page_works(desktop):
    book = desktop.book
    book.turning = 0
    book.refresh()
    for i in range(len(book.hits)):
        book.open_at("debug")
        book.turning = 0
        book.refresh()
        area, act = book.hits[i]
        if area.x() < 368:  # not the bookmarks or the closing cross
            act()


def test_the_normal_game_has_no_debug_page(qapp, tmp_path):
    desktop = Desktop(tmp_path / "garden.json")
    assert desktop.debug is None
    assert "debug" not in [tab for tab, _, _ in desktop.book.tabs]


def test_added_points_are_announced(desktop):
    desktop.debug.lock_all()
    desktop.bubble = None
    desktop.debug.add_points(10)
    assert desktop.bubble

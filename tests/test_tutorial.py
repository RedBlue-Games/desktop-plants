import json

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QFont
from test_desktop import click, drag, finish_effects, take

from desktop_plants import autostart, backdrop, book, progress, save, sounds, tools
from desktop_plants.desktop import Desktop


@pytest.fixture
def new(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    monkeypatch.setattr(sounds, "play", lambda name: None)
    monkeypatch.setattr(backdrop, "current_wallpaper", lambda: "C:/mine.jpg")
    monkeypatch.setattr(backdrop, "set_wallpaper", lambda path: True)
    return Desktop(tmp_path / "garden.json")


def choose(desktop, *things):
    desktop.welcome()
    for thing in things:
        desktop.book._pick(thing)
    desktop.book._begin()


def test_a_new_garden_is_empty_until_the_player_chooses(new):
    new.welcome()
    assert not new.garden.plants and not new.data.furniture
    assert new.book.tab == "welcome"
    new.book.close()
    new.open_book("settings")  # nothing leads around it
    assert new.book.tab == "welcome"


def test_the_player_gets_what_was_chosen_and_keeps_the_rest(new):
    choose(new, "kentia_palm")
    assert [p.species_id for p in new.garden.plants] == ["kentia_palm"]
    mine = new.garden.collection
    assert mine.points == progress.FIRST_POINTS - 24
    assert mine.has("kentia_palm") and not mine.has("pothos_golden")


def test_the_page_never_offers_more_than_the_points_allow(new):
    new.welcome()
    book = new.book
    for step in (0, 1):
        book.welcome_step = step
        for i in range(10):  # click everything there is to choose
            book.turning = 0
            book.refresh()
            boxes = [act for area, act in book.hits if area.height() == 62]
            if i < len(boxes):
                boxes[i]()
            assert sum(progress.PRICES[t] for t in book.picked) <= progress.FIRST_POINTS
    assert book.picked


def test_every_first_plant_stands_on_its_own_piece(new):
    choose(new, "snake_plant", "pothos_golden", "stand", "hanger")
    kinds = {p.id: p.kind for p in new.data.furniture}
    species = {p.id: p.species_id for p in new.garden.plants}
    where = {species[key]: kinds[piece] for key, piece in new.data.resting.items()}
    assert where == {"pothos_golden": "hanger", "snake_plant": "stand"}


def test_the_tutorial_follows_what_the_player_does(new):
    choose(new, "spider_plant", "stool")
    points = new.garden.collection.points
    plant = new.items[new.garden.plants[0].id]
    middle = QPoint(plant.width() // 2, plant.height() // 2)
    assert new.tutorial.step == "water" and new.tutorial.isVisible()
    take(new, tools.CAN)
    click(plant, middle)
    finish_effects(new)
    assert new.garden.collection.points == points + 1
    assert new.tutorial.step == "look"
    new.put_back()
    click(plant, middle)
    assert new.tutorial.step == "move"
    drag(plant, QPoint(-60, 0))
    assert new.tutorial.step == "book"
    new.open_book()
    assert new.tutorial.step == "end"
    new.tutorial.finish()
    assert not new.tutorial.isVisible()


def test_the_tutorial_goes_on_after_a_restart_and_can_be_skipped(new):
    choose(new, "spider_plant")
    new.leave()
    assert not new.tutorial.isVisible()
    again = Desktop(new.save_path)
    again.welcome()
    assert again.tutorial.isVisible() and again.tutorial.step == "water"
    again.tutorial.finish()
    last = Desktop(new.save_path)
    last.welcome()
    assert not last.tutorial.isVisible() and not last.book.isVisible()


def test_the_tutorial_hides_with_the_garden(new):
    choose(new, "spider_plant")
    new.tutorial._point()
    new.set_visible(False)
    assert not new.tutorial.isVisible() and not new.tutorial.arrow.isVisible()
    new.set_visible(True)
    assert new.tutorial.isVisible()


def test_old_gardens_get_no_tutorial(new):
    choose(new, "spider_plant")
    raw = json.loads(new.save_path.read_text(encoding="utf-8"))
    raw["version"] = 9
    del raw["tutorial"]
    new.save_path.write_text(json.dumps(raw), encoding="utf-8")
    assert save.load(new.save_path).tutorial == ""


def test_the_welcome_page_works_with_a_much_wider_font(new, monkeypatch):
    monkeypatch.setattr(book, "font", lambda *style, **more: QFont("Tahoma", 40))
    new.welcome()
    new.book.welcome_step = 1
    new.book.refresh()


def test_new_gardens_are_small_and_old_ones_keep_their_size(new):
    assert new.settings.size == 2
    raw = json.loads(new.save_path.read_text(encoding="utf-8"))
    del raw["settings"]["size"]  # from before there was a choice
    new.save_path.write_text(json.dumps(raw), encoding="utf-8")
    assert save.load(new.save_path).settings.size == 3

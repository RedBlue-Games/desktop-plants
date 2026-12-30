import json

import pytest

from desktop_plants import backdrop, progress, save
from desktop_plants.furniture import KINDS
from desktop_plants.garden import DAY, Garden
from desktop_plants.species import all_species


def test_everything_has_a_price():
    assert set(progress.PRICES) == {*all_species(), *KINDS, *backdrop.SCENES}


def test_anything_can_come_first():
    for thing, price in progress.PRICES.items():
        mine = progress.Collection(points=price)
        if thing in mine.unlocked:
            continue
        assert mine.get(thing) and mine.has(thing)
        assert mine.points == 0


def test_getting_something_needs_enough_points_and_happens_once():
    mine = progress.Collection(points=10)
    assert not mine.get("kentia_palm") and mine.missing("kentia_palm") == 14
    assert mine.get("monstera_deliciosa") and not mine.get("monstera_deliciosa")
    assert mine.points == 2
    mine.points = 9
    assert mine.get("shelf") and mine.get("shelf")
    assert mine.pieces["shelf"] == 2


def test_healthy_days_bring_points_and_absence_takes_nothing():
    garden = Garden(simulated_until=0)
    garden.collection.points = 0
    for _ in range(3):
        garden.add("pothos_golden", now=0)
    garden.advance(DAY)
    assert garden.collection.points == pytest.approx(3)
    garden.advance(90 * DAY)
    dry = garden.collection.points
    garden.advance(200 * DAY)
    assert garden.collection.points == dry


def test_a_small_garden_is_enough():
    garden = Garden(simulated_until=0)
    garden.collection.points = 0
    for _ in range(30):
        garden.add("pothos_golden", now=0)
    garden.advance(DAY)
    assert garden.collection.points == pytest.approx(progress.COUNTED)


def test_only_needed_water_counts():
    garden = Garden(simulated_until=0)
    garden.collection.points = 0
    plant = garden.add("pothos_golden", now=0)
    plant.moisture = 0.3
    for _ in range(20):
        garden.water(plant)
    assert garden.collection.points == progress.WATERED


def test_old_gardens_keep_what_they_have(tmp_path):
    path = tmp_path / "garden.json"
    plant = {"species_id": "fiddle_leaf_fig", "name": "Fig", "planted_at": 0, "id": "a"}
    raw = {
        "version": 6,
        "garden": {"simulated_until": 1, "plants": [plant]},
        "positions": {"b": [100, 200]},
        "furniture": [{"kind": "bookcase", "wood": "oak", "id": "b"}],
        "resting": {},
        "settings": {"size": 2, "background": "brick"},
        "cat": {"name": "Mia", "look": {"collar": "pink"}},
    }
    path.write_text(json.dumps(raw))
    data = save.load(path)
    mine = data.garden.collection
    for thing in ("fiddle_leaf_fig", "bookcase", "brick"):
        assert mine.has(thing)
    assert not mine.has("kentia_palm")
    assert mine.points >= progress.FIRST_POINTS
    assert data.positions["b"] == [100, 196]
    assert "sconce" in [piece.kind for piece in data.furniture]  # it used to be painted on the wall
    assert data.cat.look.collar == "red"


def test_levels_become_points_to_spend(tmp_path):
    path = tmp_path / "garden.json"
    raw = {
        "version": 8,
        "garden": {"simulated_until": 1, "plants": [], "experience": 24.5},
        "positions": {},
        "furniture": [{"kind": "stool", "id": str(i)} for i in range(3)],
        "resting": {},
        "settings": {},
        "announced": 3,
    }
    path.write_text(json.dumps(raw))
    mine = save.load(path).garden.collection
    assert mine.points == 8.5  # what was collected since level 4, at 16
    assert mine.has("mexican_snowball") and mine.has("brick") and not mine.has("rubber_plant")
    assert mine.pieces["stool"] == 3 and mine.pieces["shelf"] == 2

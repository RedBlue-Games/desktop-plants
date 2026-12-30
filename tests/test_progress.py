import json

import pytest

from desktop_plants import backdrop, progress, save
from desktop_plants.furniture import KINDS
from desktop_plants.garden import DAY, Garden
from desktop_plants.species import all_species


def test_everything_opens_at_some_point():
    opened = {thing for step in progress.STEPS for thing in step.things}
    assert opened == {*all_species(), *KINDS, *backdrop.SCENES}


def test_furniture_is_scarce_at_first_and_unlimited_at_last():
    assert progress.allowance("shelf", 0) == 1
    assert progress.allowance("ladder", 0) == 0
    assert progress.allowance("shelf", 20) == 2
    assert progress.allowance("shelf", 120) is None


def test_healthy_days_bring_experience_and_absence_takes_nothing():
    garden = Garden(simulated_until=0)
    for _ in range(3):
        garden.add("pothos_golden", now=0)
    garden.advance(DAY)
    assert garden.experience == pytest.approx(3)
    garden.advance(90 * DAY)
    dry = garden.experience
    garden.advance(200 * DAY)
    assert garden.experience == dry


def test_a_small_garden_is_enough():
    garden = Garden(simulated_until=0)
    for _ in range(30):
        garden.add("pothos_golden", now=0)
    garden.advance(DAY)
    assert garden.experience == pytest.approx(progress.COUNTED)


def test_only_needed_water_counts():
    garden = Garden(simulated_until=0)
    plant = garden.add("pothos_golden", now=0)
    plant.moisture = 0.3
    for _ in range(20):
        garden.water(plant)
    assert garden.experience == progress.WATERED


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
    for thing in ("fiddle_leaf_fig", "bookcase", "brick"):
        assert progress.is_open(thing, data.garden.experience)
    assert not progress.is_open("kentia_palm", data.garden.experience)
    assert data.positions["b"] == [100, 196]
    assert "sconce" in [piece.kind for piece in data.furniture]  # it used to be painted on the wall
    assert data.cat.look.collar == "red"

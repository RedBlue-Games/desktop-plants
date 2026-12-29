from desktop_plants import save
from desktop_plants.cat_art import CatLook
from desktop_plants.furniture import Furniture
from desktop_plants.garden import Garden


def test_round_trip(tmp_path):
    garden = Garden(simulated_until=123.0)
    plant = garden.add("pothos_golden", now=100.0)
    plant.growth_days = 20
    garden.take_cutting(plant, *plant.cut_points()[0], now=200.0)
    shelf = Furniture("shelf", "walnut")
    positions, resting = {plant.id: [10, 20]}, {plant.id: shelf.id}
    data = save.SaveData(garden, positions, [shelf], resting, save.Settings(size=2))
    save.store(tmp_path / "garden.json", data)
    assert save.load(tmp_path / "garden.json") == data


def test_version_1_positions_become_foot_points(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text(
        '{"version": 1, "garden": {"simulated_until": 1, "plants": []},'
        ' "positions": {"shelf": [5, 6], "a": [10, 20]}, "on_shelf": ["a"]}'
    )
    data = save.load(path)
    assert data.positions == {"shelf": [5, 6], "a": [44, 113]}
    assert data.resting == {"a": data.furniture[0].id}


def test_missing_save(tmp_path):
    assert save.load(tmp_path / "garden.json") is None


def test_unreadable_save_is_kept(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text("{ broken")
    assert save.load(path) is None
    backups = list(tmp_path.glob("garden.unreadable-*.json"))
    assert [b.read_text() for b in backups] == ["{ broken"]


def test_version_2_plants_get_shoots(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text(
        '{"version": 2, "garden": {"simulated_until": 1, "plants": [{"species_id":'
        ' "pothos_golden", "name": "Old", "planted_at": 0, "id": "a", "parent_id": null,'
        ' "generation": 1, "moisture": 0.5, "health": 1, "growth_days": 10}]},'
        ' "positions": {}, "on_shelf": []}'
    )
    plant = save.load(path).garden.plants[0]
    assert plant.name == "Old"
    assert plant.leaves > 3


def test_version_4_furniture_grows_from_the_floor_up(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text(
        '{"version": 4, "garden": {"simulated_until": 1, "plants": []},'
        ' "positions": {"t": [100, 500], "w": [50, 60], "a": [120, 500], "b": [90, 372],'
        ' "rack": [1, 1]}, "furniture": [{"kind": "table", "wood": "oak", "id": "t"},'
        ' {"kind": "window", "wood": "oak", "id": "w"}],'
        ' "resting": {"a": "t", "b": "w"}, "settings": {"size": 3}}'
    )
    data = save.load(path)
    # Windows are part of the room since version 6; what stood on one moves to a sill
    assert data.positions == {"t": [100, 392], "a": [120, 392], "b": [90, 372]}
    assert data.resting == {"a": "t", "b": "room"}
    assert [piece.kind for piece in data.furniture] == ["table"]


def test_the_cat_is_saved(tmp_path):
    path = tmp_path / "garden.json"
    data = save.SaveData(Garden(simulated_until=1))
    data.cat = save.Cat("Olive", CatLook("black", "socks", "gold", "none"))
    save.store(path, data)
    assert save.load(path).cat == data.cat

from desktop_plants import save
from desktop_plants.garden import Garden


def test_round_trip(tmp_path):
    garden = Garden(simulated_until=123.0)
    plant = garden.add("pothos_golden", now=100.0)
    data = save.SaveData(garden, {plant.id: [10, 20]}, [plant.id])
    save.store(tmp_path / "garden.json", data)
    assert save.load(tmp_path / "garden.json") == data


def test_version_1_positions_become_foot_points(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text(
        '{"version": 1, "garden": {"simulated_until": 1, "plants": []},'
        ' "positions": {"shelf": [5, 6], "a": [10, 20]}, "on_shelf": ["a"]}'
    )
    assert save.load(path).positions == {"shelf": [5, 6], "a": [44, 113]}


def test_missing_save(tmp_path):
    assert save.load(tmp_path / "garden.json") is None


def test_unreadable_save_is_kept(tmp_path):
    path = tmp_path / "garden.json"
    path.write_text("{ broken")
    assert save.load(path) is None
    backups = list(tmp_path.glob("garden.unreadable-*.json"))
    assert [b.read_text() for b in backups] == ["{ broken"]

import pytest

from desktop_plants.garden import DAY, MIN_HEALTH, Garden
from desktop_plants.species import all_species


def garden_with(*species_ids):
    garden = Garden(simulated_until=0)
    for species_id in species_ids:
        garden.add(species_id, now=0)
    return garden


def test_watering_does_not_grow_the_plant():
    plant = garden_with("pothos_golden").plants[0]
    for _ in range(50):
        plant.water()
    assert plant.growth_days == 0
    assert plant.moisture == 1.0


def test_species_grow_at_different_rates():
    garden = garden_with("monstera_deliciosa", "pothos_golden", "spider_plant")
    garden.advance(2 * DAY)
    monstera, pothos, spider = (p.growth_days for p in garden.plants)
    assert monstera < pothos < spider


def test_neglected_plant_wilts_but_survives_and_recovers():
    garden = garden_with("pothos_golden")
    plant = garden.plants[0]
    garden.advance(60 * DAY)
    assert plant.status == "Thirsty"
    assert plant.health == MIN_HEALTH
    plant.water()
    garden.advance(61 * DAY)
    assert plant.health > MIN_HEALTH


def test_offline_catch_up_matches_running_continuously():
    offline, running = garden_with("pothos_golden"), garden_with("pothos_golden")
    offline.advance(3 * DAY)
    for second in range(0, int(3 * DAY) + 1, 450):
        running.advance(second)
    assert running.plants[0].growth_days == pytest.approx(offline.plants[0].growth_days)


def test_clock_moved_back_changes_nothing():
    garden = garden_with("pothos_golden")
    garden.advance(3 * DAY)
    before = garden.plants[0].growth_days
    garden.advance(1 * DAY)
    assert garden.plants[0].growth_days == before
    garden.advance(2 * DAY)
    assert garden.plants[0].growth_days > before


def test_speed_scales_time():
    normal, fast = garden_with("pothos_golden"), garden_with("pothos_golden")
    normal.advance(2 * DAY)
    fast.advance(1 * DAY, speed=2)
    assert fast.plants[0].growth_days == pytest.approx(normal.plants[0].growth_days)


@pytest.mark.parametrize("species", all_species().values(), ids=lambda s: s.id)
def test_every_growth_stage_has_a_sprite(species):
    for days in (0, *species.stage_days):
        assert species.sprite_path(days).is_file()

import pytest

from desktop_plants.garden import DAY, MIN_HEALTH, Garden


def garden_with(*species_ids):
    garden = Garden(simulated_until=0)
    for species_id in species_ids:
        garden.add(species_id, now=0)
    return garden


def grow(garden, days):
    """Grow with perfect care."""
    for _ in range(int(days * 4)):
        for plant in garden.plants:
            plant.moisture = 0.7
        garden.advance(garden.simulated_until + DAY / 4)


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


@pytest.mark.parametrize(
    "species_id", ["pothos_golden", "monstera_deliciosa", "spider_plant", "sweet_basil"]
)
def test_a_cutting_roots_is_potted_and_can_be_cut_again(species_id):
    garden = garden_with(species_id)
    parent = garden.plants[0]
    grow(garden, 45)
    for generation in (2, 3):
        point = parent.cut_points()[0]
        cutting = garden.take_cutting(parent, *point, now=0)
        assert (cutting.parent_id, cutting.generation) == (parent.id, generation)
        assert cutting.leaves >= 1
        with pytest.raises(ValueError):
            cutting.move_to_pot(0)
        grow(garden, cutting.species.root_days + 1)
        assert cutting.status == "Ready to pot"
        cutting.move_to_pot(0)
        grow(garden, 45)
        assert cutting.status == "Healthy"
        parent = cutting


def test_neglected_cutting_survives():
    garden = garden_with("pothos_golden")
    grow(garden, 20)
    cutting = garden.take_cutting(garden.plants[0], *garden.plants[0].cut_points()[0], now=0)
    garden.advance(garden.simulated_until + 90 * DAY)
    assert cutting.health == MIN_HEALTH
    cutting.water()
    garden.advance(garden.simulated_until + 5 * DAY)
    assert not cutting.thirsty
    assert cutting.health > MIN_HEALTH


@pytest.mark.parametrize("species_id", ["snake_plant", "mexican_snowball"])
def test_a_rooted_pup_goes_straight_into_a_pot(species_id):
    garden = garden_with(species_id)
    parent = garden.plants[0]
    grow(garden, 80)
    pup = garden.take_cutting(parent, *parent.cut_points()[0], now=0)
    assert not pup.in_glass
    assert pup.parent_id == parent.id
    leaves = pup.leaves
    grow(garden, 60)
    assert pup.leaves > leaves

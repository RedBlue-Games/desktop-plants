import pytest

from desktop_plants import botany
from desktop_plants.plant_art import HEIGHT, WIDTH, Look, draw


def grown(habit, plant_id, growth, **state):
    shoots, day = botany.starter_shoots(habit, plant_id), 0.0
    while day < growth:
        day += 1
        shoots = botany.sprout(habit, shoots, day)
    return Look(habit, shoots, growth, **state)


@pytest.mark.parametrize("wilt", [0, 3])
@pytest.mark.parametrize("habit", botany.HABITS)
def test_full_grown_plants_fit_the_canvas(habit, wilt):
    border = [(x, y) for x in range(WIDTH) for y in (0, HEIGHT - 1)]
    border += [(x, y) for y in range(HEIGHT) for x in (0, WIDTH - 1)]
    for plant_id in range(8):
        image = draw(grown(habit, str(plant_id), 80, wilt=wilt)).image
        assert not any(image.pixelColor(x, y).alpha() for x, y in border), plant_id


@pytest.mark.parametrize("habit", botany.HABITS)
def test_every_cut_point_is_on_the_picture(habit):
    state = grown(habit, "a", 40)
    cuts = draw(state).cuts
    points = botany.cut_points(habit, state.shoots, state.growth)
    assert points
    for point in points:
        x, y = cuts[point]
        assert 0 <= x < WIDTH and 0 <= y < HEIGHT


@pytest.mark.parametrize("habit", botany.HABITS)
def test_same_plant_always_looks_the_same(habit):
    first = Look(habit, botany.starter_shoots(habit, "a"), 12)
    other = Look(habit, botany.starter_shoots(habit, "b"), 12)
    assert draw(first).image == draw(first).image
    assert draw(first).image != draw(other).image

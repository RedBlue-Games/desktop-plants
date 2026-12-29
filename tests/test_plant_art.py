import pytest

from desktop_plants import botany, palette
from desktop_plants.plant_art import POTS, SHAPES, Look, draw, frame


def grown(habit, plant_id, growth, **state):
    shoots, day = botany.starter_shoots(habit, plant_id), 0.0
    while day < growth:
        day += 1
        shoots = botany.sprout(habit, shoots, day)
    return Look(habit, shoots, growth, **state)


@pytest.mark.parametrize("wilt", [0, 3])
@pytest.mark.parametrize("habit", botany.HABITS)
def test_full_grown_plants_fit_the_canvas(habit, wilt):
    width, height = frame(habit).width, frame(habit).height
    border = [(x, y) for x in range(width) for y in (0, height - 1)]
    border += [(x, y) for y in range(height) for x in (0, width - 1)]
    for plant_id in range(8):
        image = draw(grown(habit, str(plant_id), 80, wilt=wilt)).image
        assert not any(image.pixelColor(x, y).alpha() for x, y in border), plant_id


@pytest.mark.parametrize("habit", [h for h in botany.HABITS if h != "kentia"])
def test_every_cut_point_is_on_the_picture(habit):
    state = grown(habit, "a", 40)
    cuts = draw(state).cuts
    points = botany.cut_points(habit, state.shoots, state.growth)
    assert points
    for point in points:
        x, y = cuts[point]
        assert 0 <= x < frame(habit).width and 0 <= y < frame(habit).height


@pytest.mark.parametrize("habit", botany.HABITS)
def test_same_plant_always_looks_the_same(habit):
    first = Look(habit, botany.starter_shoots(habit, "a"), 12)
    other = Look(habit, botany.starter_shoots(habit, "b"), 12)
    assert draw(first).image == draw(first).image
    assert draw(first).image != draw(other).image


def test_a_palm_with_one_growing_point_cannot_be_cut():
    state = grown("kentia", "a", 60)
    assert not botany.cut_points("kentia", state.shoots, state.growth)


@pytest.mark.parametrize("shape", SHAPES)
def test_every_pot_is_different_and_drawn_in_palette_colors(shape):
    allowed = {f"#{c}" for c in palette.PALETTES["apollo"].split()}
    shoots = botany.starter_shoots("fiddle", "a")
    images = [draw(Look("fiddle", shoots, 9, shape=shape, pot=pot)).image for pot in POTS]
    assert len({bytes(i.constBits()) for i in images}) == len(POTS)
    for image in images:
        solid = {
            image.pixelColor(x, y).name()
            for x in range(image.width())
            for y in range(image.height())
            if image.pixelColor(x, y).alpha() == 255
        }
        assert solid <= allowed

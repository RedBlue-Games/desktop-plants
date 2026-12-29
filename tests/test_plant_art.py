import pytest

from desktop_plants.plant_art import (
    DRAWERS,
    HEIGHT,
    WIDTH,
    Look,
    draw_pothos,
    pothos_leaf_ages,
)
from desktop_plants.species import all_species


def test_every_drawer_exists():
    assert {s.drawer for s in all_species().values() if s.drawer} <= DRAWERS.keys()


@pytest.mark.parametrize("plant_id", [str(n) for n in range(12)])
def test_full_grown_pothos_fits_the_canvas(plant_id):
    image = draw_pothos(Look(plant_id, 100, 0, True))
    border = [(x, y) for x in range(WIDTH) for y in (0, HEIGHT - 1)]
    border += [(x, y) for y in range(HEIGHT) for x in (0, WIDTH - 1)]
    assert not any(image.pixelColor(x, y).alpha() for x, y in border)


def test_leaves_only_get_older_and_more_numerous():
    previous = pothos_leaf_ages("a", 0)
    for day in range(1, 60):
        current = pothos_leaf_ages("a", day)
        for old, new in zip(previous, current, strict=True):
            assert len(new) >= len(old)
            assert all(n > o for n, o in zip(new, old, strict=False))
        previous = current


def test_same_plant_always_looks_the_same():
    state = Look("a", 12.0, 0, True)
    assert draw_pothos(state) == draw_pothos(state)
    assert draw_pothos(state) != draw_pothos(Look("b", 12.0, 0, True))

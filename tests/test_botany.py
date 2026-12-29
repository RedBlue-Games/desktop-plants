import random

import pytest

from desktop_plants import botany

PRUNED = [name for name, habit in botany.HABITS.items() if habit.buds]
OFFSETS = [name for name, habit in botany.HABITS.items() if habit.offsets]


def test_leaves_only_get_older_and_more_numerous():
    for habit in botany.HABITS:
        shoot = botany.starter_shoots(habit, "a")[0]
        previous = botany.leaf_ages(habit, shoot, 0)
        for day in range(1, 60):
            current = botany.leaf_ages(habit, shoot, day)
            assert all(current[node] > age for node, age in previous.items())
            previous = current


@pytest.mark.parametrize("habit", PRUNED)
def test_cut_splits_the_leaves_between_plant_and_piece(habit):
    shoots, growth = botany.starter_shoots(habit, "a"), 30
    seed, node = botany.cut_points(habit, shoots, growth)[2]
    before = botany.leaf_ages(habit, shoots[0], growth)
    stays, piece = botany.cut(habit, shoots, growth, seed, node)
    kept = botany.leaf_ages(habit, stays[0], growth)
    moved = botany.leaf_ages(habit, piece, 0)
    assert kept.keys() | moved.keys() == before.keys()
    assert not kept.keys() & moved.keys()
    assert all(moved[n] == pytest.approx(before[n]) for n in moved)


@pytest.mark.parametrize("habit", PRUNED)
def test_pruned_plant_branches_and_grows_back(habit):
    shoots, growth = botany.starter_shoots(habit, "a"), 30
    stays, _ = botany.cut(habit, shoots, growth, *botany.cut_points(habit, shoots, growth)[0])
    after_cut = botany.leaf_count(habit, stays, growth)
    assert botany.leaf_count(habit, stays, growth + 25) > after_cut


@pytest.mark.parametrize("habit", PRUNED)
def test_repeated_random_pruning_keeps_the_plant_consistent(habit):
    rng = random.Random(1)
    shoots, growth = botany.starter_shoots(habit, "a"), 20.0
    for _ in range(60):
        points = botany.cut_points(habit, shoots, growth)
        if points:
            shoots, piece = botany.cut(habit, shoots, growth, *rng.choice(points))
            assert botany.leaf_ages(habit, piece, 0)
        seen = {}
        for shoot in shoots:
            if shoot.parent:
                assert shoot.parent_node in botany.leaf_ages(habit, seen[shoot.parent], growth)
            seen[shoot.seed] = shoot
        growth += rng.uniform(0, 12)


@pytest.mark.parametrize("habit", OFFSETS)
def test_a_plant_replaces_a_taken_offset(habit):
    shoots, growth = botany.starter_shoots(habit, "a"), 0.0
    while growth < 50:
        growth += 0.5
        shoots = botany.sprout(habit, shoots, growth)
    assert len(shoots) == 4
    stays, _ = botany.cut(habit, shoots, growth, *botany.cut_points(habit, shoots, growth)[0])
    assert len(stays) == 3
    assert len(botany.sprout(habit, stays, growth + 9)) == 4


def test_cut_basil_grows_two_branches():
    shoots = botany.starter_shoots("basil", "a")
    stays, _ = botany.cut("basil", shoots, 12, *botany.cut_points("basil", shoots, 12)[1])
    assert len(stays) == len(shoots) + 2


def test_invalid_cut_is_refused():
    shoots = botany.starter_shoots("pothos", "a")
    with pytest.raises(ValueError):
        botany.cut("pothos", shoots, 20, shoots[0].seed, 0)

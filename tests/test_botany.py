import random

import pytest

from desktop_plants import botany

PRUNED = ["pothos", "monstera"]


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


def test_spider_plant_replaces_a_cut_stolon():
    shoots, growth = botany.starter_shoots("spider", "a"), 0.0
    while growth < 40:
        growth += 0.5
        shoots = botany.sprout("spider", shoots, growth)
    assert sum(s.kind == "stolon" for s in shoots) == 3
    stays, _ = botany.cut("spider", shoots, growth, *botany.cut_points("spider", shoots, growth)[0])
    assert sum(s.kind == "stolon" for s in stays) == 2
    assert len(botany.sprout("spider", stays, growth + 5)) == len(shoots)


def test_invalid_cut_is_refused():
    shoots = botany.starter_shoots("pothos", "a")
    with pytest.raises(ValueError):
        botany.cut("pothos", shoots, 20, shoots[0].seed, 0)

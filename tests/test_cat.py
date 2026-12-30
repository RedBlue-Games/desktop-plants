import pytest
from PySide6.QtCore import QPoint
from test_desktop import desktop, drag  # noqa: F401

from desktop_plants import cat_art
from desktop_plants.cat_art import CatLook, Pose
from desktop_plants.cat_life import CAT
from desktop_plants.furniture import KINDS
from desktop_plants.save import Cat

CAT_THINGS = ["cat_tree", "cat_house", "cat_bed", "cat_step", "scratcher", "box", "ball"]


@pytest.fixture
def home(desktop):  # noqa: F811
    for kind in CAT_THINGS:
        desktop.add_furniture(kind)
    desktop.adopt(Cat("Olive"))
    desktop.cat_life.stop()
    desktop.cat_life.rng.seed(4)
    return desktop


@pytest.mark.parametrize("name", cat_art.POSES)
def test_every_pose_fits_its_canvas(name, qapp):
    for frame in range(cat_art.FRAMES.get(name, 1)):
        image = cat_art.draw(CatLook(), Pose(name, frame))
        w, h = image.width(), image.height()
        edge = [(x, y) for x in range(w) for y in (0, h - 1)]
        edge += [(x, y) for x in (0, w - 1) for y in range(h)]
        assert not any(image.pixel(x, y) for x, y in edge)


def test_every_look_is_different(qapp):
    looks = [CatLook(coat, marking) for coat in cat_art.COATS for marking in cat_art.MARKINGS]
    drawn = {bytes(cat_art.draw(look, Pose("sit")).constBits()) for look in looks}
    assert len(drawn) == len(looks)


def test_a_long_life_stays_on_screen_and_on_something(home):
    life, seen, perches = home.cat_life, set(), set()
    area = home.floor_area()
    for _ in range(12000):
        pose, wait = next(life.script)
        life.show_pose(pose)
        seen.add(pose.name)
        assert wait > 0
        assert area.left() <= life.here.x() <= area.right()
        if pose.name != "jump":
            if life.perch:
                perches.add(life.perch)
            else:
                assert life.here.y() == life._floor()
    assert seen == set(cat_art.POSES)
    assert len(perches) >= 3


def test_it_moves_from_pose_to_pose_in_small_steps(home):
    life = home.cat_life
    life.show_pose(Pose("sit"))
    shown = life._blend(Pose("sleep"), 500)
    assert [p.step for p, _ in shown] == [1, 2, 3, 4, 5, 0]
    joints = [cat_art.rig(Pose("sit")), *(cat_art.rig(p) for p, _ in shown)]
    heads = [r.head[1] for r in joints]
    assert heads == sorted(heads)
    assert max(b - a for a, b in zip(heads, heads[1:], strict=False)) < 14


def test_putting_away_its_perch_brings_the_cat_down(home):
    life = home.cat_life
    key, spot, sink = next(p for p in life._perches() if p[1].y() < life._floor() - 100)
    life._land(key, spot, sink)
    piece = next((p for p in home.data.furniture if p.id == key), None)
    assert piece is not None
    home.remove_furniture(piece)
    life.stop()
    for _ in range(60):
        life.show_pose(next(life.script)[0])
    assert life.perch != key


def test_petting_makes_it_happy(home):
    home.cat_life.pet()
    home.cat_life.stop()
    assert home.cat_life.pose.eyes == "happy"


def test_moving_furniture_carries_the_cat(home):
    life = home.cat_life
    tree = next(p for p in home.data.furniture if p.kind == "cat_tree")
    key, spot, sink = next(p for p in life._perches() if p[0] == tree.id)
    life._land(key, spot, sink)
    before = life.here
    drag(home.furniture_items[tree.id], QPoint(-30, 0))
    assert life.here - before == QPoint(-30, 0)


def test_looks_change_and_the_cat_can_move_out(home):
    home.dress(coat="black", collar="blue")
    assert home.data.cat.look == CatLook("black", "tabby", "green", "blue")
    home.say_goodbye()
    assert home.data.cat is None
    assert CAT not in home.standing and CAT not in home.data.resting


def test_windows_are_not_furniture():
    assert "window" not in KINDS


def test_plants_can_stand_on_the_sill_of_a_room(home):
    home.set_background("plaster")
    left, right, y = home._sills()[0]
    key, item = next(iter(home.items.items()))
    item.stand_at(QPoint((left + right) // 2, y - 8))
    home._dropped(key)
    assert home.data.resting[key] == "room"
    assert item.foot_position().y() == y
    home.set_background("greenhouse")
    assert item.foot_position().y() == home._sills()[0][2]
    home.set_size(2)
    assert home.data.resting[key] == "room"
    assert home.items[key].foot_position().y() == home._sills()[0][2]

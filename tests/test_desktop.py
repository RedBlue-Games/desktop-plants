import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QKeyEvent, QMouseEvent

from desktop_plants import autostart, backdrop, furniture, pixelui, sounds, tools
from desktop_plants.book import TABS
from desktop_plants.desktop import Desktop
from desktop_plants.furniture import KINDS


@pytest.fixture
def desktop(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "is_enabled", lambda: False)
    monkeypatch.setattr(autostart, "set_enabled", lambda on: None)
    monkeypatch.setattr(sounds, "play", lambda name: None)
    wallpapers = ["C:/mine.jpg"]  # never touch the real one
    monkeypatch.setattr(backdrop, "current_wallpaper", lambda: wallpapers[-1])
    monkeypatch.setattr(backdrop, "set_wallpaper", lambda path: not wallpapers.append(path))
    desktop = Desktop(tmp_path / "garden.json")
    desktop.data.tutorial = ""
    desktop.start_garden(
        ["pothos_golden", "snake_plant", "spider_plant"], ["hanger", "stand", "shelf"]
    )
    for plant in desktop.garden.plants:
        for _ in range(35):
            plant.moisture = 0.7
            plant.step(1)
    desktop.tick()
    desktop.wallpapers = wallpapers
    return desktop


def mouse(item, kind, spot, button=Qt.MouseButton.LeftButton):
    here = QPointF(spot)
    event = QMouseEvent(
        kind, here, here + QPointF(item.pos()), button, button, Qt.KeyboardModifier.NoModifier
    )
    handler = {
        QEvent.Type.MouseButtonPress: item.mousePressEvent,
        QEvent.Type.MouseMove: item.mouseMoveEvent,
        QEvent.Type.MouseButtonRelease: item.mouseReleaseEvent,
    }
    handler[kind](event)


def drag(item, by):
    start = QPoint(5, 5)
    mouse(item, QEvent.Type.MouseButtonPress, start)
    mouse(item, QEvent.Type.MouseMove, start + by)
    mouse(item, QEvent.Type.MouseButtonRelease, start)


def test_a_new_garden_gives_each_plant_its_own_furniture(desktop):
    assert len(desktop.garden.plants) == 3
    assert len(set(desktop.data.resting.values())) == 3


def test_dragging_furniture_carries_only_its_own_plants(desktop):
    before = {key: item.pos() for key, item in desktop.items.items()}
    moved, furniture_id = next(iter(desktop.data.resting.items()))
    drag(desktop.furniture_items[furniture_id], QPoint(-40, -25))
    for key, item in desktop.items.items():
        assert item.pos() == before[key] + (QPoint(-40, -25) if key == moved else QPoint(0, 0))


def test_dropping_near_a_surface_snaps_and_away_detaches(desktop):
    plant_id = next(iter(desktop.data.resting))
    item = desktop.items[plant_id]
    resting = item.y()
    drag(item, QPoint(-300, -40))
    assert plant_id not in desktop.data.resting
    drag(item, QPoint(300, 25))
    assert plant_id in desktop.data.resting
    assert item.y() == resting


@pytest.mark.parametrize("kind", KINDS)
def test_plants_can_stand_on_every_surface(desktop, kind):
    desktop.add_furniture(kind)
    piece = desktop.data.furniture[-1]
    desktop.furniture_items[piece.id].move(20, 60)  # away from the other pieces
    plant_id = next(iter(desktop.items))
    for furniture_id, left, right, y in desktop._surfaces():
        if furniture_id == piece.id:
            desktop.items[plant_id].stand_at(QPoint((left + right) // 2, y - 4))
            desktop._dropped(plant_id)
            assert desktop.data.resting[plant_id] == piece.id
            assert desktop.items[plant_id].foot_position().y() == y


def test_removing_furniture_leaves_its_plants_in_place(desktop):
    plant_id, furniture_id = next(iter(desktop.data.resting.items()))
    position = desktop.items[plant_id].pos()
    desktop.remove_furniture(next(f for f in desktop.data.furniture if f.id == furniture_id))
    assert plant_id not in desktop.data.resting
    assert desktop.items[plant_id].pos() == position


def test_garden_works_without_any_furniture(desktop):
    for piece in list(desktop.data.furniture):
        desktop.remove_furniture(piece)
    for _ in range(3):
        desktop.add_plant("pothos_golden")
    spots = {i.foot_position().toTuple() for i in desktop.items.values()}
    assert len(spots) == 6
    assert len(Desktop(desktop.save_path).items) == 6


def test_layout_survives_a_restart(desktop):
    drag(next(iter(desktop.furniture_items.values())), QPoint(-90, -30))
    again = Desktop(desktop.save_path)
    for before, after in (
        (desktop.items, again.items),
        (desktop.furniture_items, again.furniture_items),
    ):
        assert {k: i.pos() for k, i in after.items()} == {k: i.pos() for k, i in before.items()}


def finish_effects(desktop):
    while desktop.effects:
        next(iter(desktop.effects.values())).advance()


def click(item, spot):
    mouse(item, QEvent.Type.MouseButtonPress, spot)
    mouse(item, QEvent.Type.MouseButtonRelease, spot)


def take(desktop, tool):
    home = tool if tool in tools.HOMES else tools.CRATE
    x = {tools.SHEARS: 10, tools.TROWEL: 40}.get(tool, 30)
    click(desktop.tool_items[home], QPoint(x, 35) * desktop.settings.size)


def finish_potting(desktop, shape="round", pot="blue"):
    bench = desktop.bench
    bench.set_plant()  # does nothing without soil
    assert not bench.planted
    bench.choose_shape(shape)
    bench.choose_color(pot)
    for _ in range(3):
        bench.scoop()
        while bench.crumbs:
            bench._fall()
    bench.refresh()
    bench.hits[-1][1]()  # the pot itself, waiting for the plant
    assert bench.planted


def test_every_tool_can_be_taken_swapped_and_put_back(desktop):
    for tool in (tools.CAN, tools.SHEARS, tools.TROWEL):
        take(desktop, tool)
        assert desktop.held.name == tool
    take(desktop, tools.TROWEL)
    assert desktop.held is None
    take(desktop, tools.CAN)
    item = next(iter(desktop.items.values()))
    mouse(item, QEvent.Type.MouseButtonPress, QPoint(5, 5), Qt.MouseButton.RightButton)
    assert desktop.held is None
    assert not desktop.book.isVisible()
    take(desktop, tools.BOOK)
    assert desktop.book.isVisible()


def test_tools_can_stand_on_furniture_and_move_with_it(desktop):
    piece = next(f for f in desktop.data.furniture if f.kind == "shelf")
    _, left, _, y = next(s for s in desktop._surfaces() if s[0] == piece.id)
    crate = desktop.tool_items[tools.CRATE]
    crate.stand_at(QPoint(left + 30, y - 5))
    drag(crate, QPoint(6, 0))
    assert desktop.held is None  # it was dragged, not picked up
    assert desktop.data.resting[tools.CRATE] == piece.id
    before = crate.pos()
    drag(desktop.furniture_items[piece.id], QPoint(-20, -10))
    assert crate.pos() == before + QPoint(-20, -10)
    assert Desktop(desktop.save_path).tool_items[tools.CRATE].pos() == crate.pos()


def test_the_can_waters_once_per_pour(desktop):
    plant = desktop.garden.plants[0]
    plant.moisture = 0.3
    take(desktop, tools.CAN)
    for _ in range(3):
        click(desktop.items[plant.id], QPoint(100, 100))
    assert plant.moisture < 0.31
    finish_effects(desktop)
    assert plant.moisture == pytest.approx(0.7, abs=0.01)


def test_removing_a_plant_while_it_is_watered_is_safe(desktop):
    plant = desktop.garden.plants[0]
    desktop.pour(plant)
    desktop.remove(plant)
    finish_effects(desktop)
    assert plant not in desktop.garden.plants


@pytest.mark.parametrize("species_id", ["pothos_golden", "spider_plant", "monstera_deliciosa"])
def test_shears_cut_and_the_trowel_pots(desktop, species_id):
    desktop.add_plant(species_id)
    plant = desktop.garden.plants[-1]
    for _ in range(35):
        plant.moisture = 0.7
        plant.step(1)
    desktop.tick()
    item = desktop.items[plant.id]
    take(desktop, tools.SHEARS)
    item.set_markers(desktop._markers(plant))
    click(item, next(iter(item.markers.values())))
    finish_effects(desktop)
    cutting = desktop.garden.plants[-1]
    assert (cutting.parent_id, cutting.in_glass) == (plant.id, True)

    take(desktop, tools.TROWEL)
    glass = desktop.items[cutting.id]
    click(glass, QPoint(150, 200))
    assert cutting.in_glass  # no roots yet
    cutting.root_days = 100
    glass.set_markers(desktop._markers(cutting))
    click(glass, next(iter(glass.markers.values())))
    assert cutting.in_glass  # until it is planted at the bench
    finish_potting(desktop)
    assert (cutting.in_glass, cutting.pot_shape, cutting.pot) == (False, "round", "blue")


def test_the_trowel_lifts_pups_but_shears_do_not(desktop):
    desktop.add_plant("snake_plant")
    plant = desktop.garden.plants[-1]
    for _ in range(80):
        plant.moisture = 0.5
        plant.step(1)
    desktop.tick()
    take(desktop, tools.SHEARS)
    assert not desktop._markers(plant)
    take(desktop, tools.TROWEL)
    desktop.cut(plant, next(iter(desktop._markers(plant))))
    assert not desktop.garden.plants[-1].in_glass


def test_bringing_a_plant_home_goes_through_the_bench(desktop):
    count = len(desktop.garden.plants)
    desktop.pot_new("fiddle_leaf_fig")
    assert len(desktop.garden.plants) == count
    shown = desktop.bench.plant.shoots
    finish_potting(desktop, "footed", "cream")
    plant = desktop.garden.plants[-1]
    assert (plant.pot_shape, plant.pot) == ("footed", "cream")
    assert plant.shoots == shown  # the very plant that was on the bench


def test_leaving_the_bench_changes_nothing(desktop):
    plant = desktop.garden.plants[0]
    desktop.repot(plant)
    desktop.bench.choose_shape("basket")
    desktop.bench.close()
    assert plant.pot_shape == "classic"


def test_large_plants_go_on_the_floor(desktop):
    desktop.add_plant("rubber_plant")
    plant = desktop.garden.plants[-1]
    assert plant.id not in desktop.data.resting
    others = [i for k, i in desktop.items.items() if k != plant.id]
    assert all(desktop.items[plant.id].foot_position() != o.foot_position() for o in others)


def test_rooms_give_the_wallpaper_back_when_leaving(desktop):
    desktop.set_background("night")
    desktop.set_background("brick")
    assert desktop.settings.own_wallpaper == "C:/mine.jpg"
    assert desktop.wallpapers[-1].endswith(backdrop.FILE_NAME)
    desktop.leave()
    assert desktop.wallpapers[-1] == "C:/mine.jpg"

    again = Desktop(desktop.save_path)
    again.enter()
    assert desktop.wallpapers[-1].endswith(backdrop.FILE_NAME)
    again.enter()  # as after a crash: our own picture is never taken for the player's
    assert again.settings.own_wallpaper == "C:/mine.jpg"
    again.set_background("")
    assert desktop.wallpapers[-1] == "C:/mine.jpg"
    assert again.settings.background == ""


def test_a_wallpaper_changed_during_play_is_kept(desktop):
    desktop.set_background("brick")
    desktop.wallpapers.append("C:/new.jpg")
    desktop.leave()
    assert desktop.wallpapers[-1] == "C:/new.jpg"


def test_nothing_floats_in_a_room(desktop):
    desktop.add_furniture("table")
    plant_id = next(iter(desktop.items))
    desktop.items[plant_id].stand_at(QPoint(100, 200))
    desktop._dropped(plant_id)
    assert plant_id not in desktop.data.resting
    table = desktop.furniture_items[desktop.data.furniture[-1].id]
    table.move(table.x(), 20)
    desktop.set_background("brick")
    bottom = desktop.items[plant_id].screen().availableGeometry().bottom()
    floor = bottom - backdrop.FLOOR * desktop.settings.size
    assert floor < desktop.items[plant_id].foot_position().y() <= bottom
    foot = table.y() + KINDS["table"].height * desktop.settings.size
    assert floor < foot <= bottom


def test_resizing_keeps_plants_on_their_furniture(desktop):
    for size in (4, 2, 3):
        desktop.set_size(size)
        surfaces = {f: (left, right, y) for f, left, right, y in desktop._surfaces()}
        for plant_id, furniture_id in desktop.data.resting.items():
            foot = desktop.standing[plant_id].foot_position()
            left, right, y = surfaces[furniture_id]
            assert foot.y() == y
            assert left < foot.x() < right


def test_settings_survive_a_restart(desktop):
    desktop.set_behavior(locked=True, on_top=True)
    again = Desktop(desktop.save_path)
    assert again.settings == desktop.settings
    assert again.items.keys() == desktop.items.keys()
    flags = next(iter(again.items.values())).windowFlags()
    assert flags & Qt.WindowType.WindowTransparentForInput


def press_key(book, key, text=""):
    event = QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, text)
    book.keyPressEvent(event)


def test_every_page_of_the_book_opens(desktop):
    plant = desktop.garden.plants[0]
    desktop.cut(plant, plant.cut_points()[0])
    for tab, _, _ in TABS:
        desktop.open_book(tab)
        while desktop.book.turning > 0:
            desktop.book._turn()
        assert len(desktop.book.hits) > len(TABS)
    for each in desktop.garden.plants:
        desktop.open_book("plants", plant_id=each.id)
        assert desktop.book.plant_id == each.id


def test_book_works_for_an_empty_garden(desktop):
    for plant in list(desktop.garden.plants):
        desktop.remove(plant)
    for piece in list(desktop.data.furniture):
        desktop.remove_furniture(piece)
    for tab, _, _ in TABS:
        desktop.open_book(tab)


def test_long_plant_lists_scroll_to_the_right_page(desktop):
    for _ in range(30):
        desktop.add_plant("pothos_golden")
    last = desktop.garden.plants[-1]
    desktop.open_book("plants", plant_id=last.id)
    assert desktop.book.first_row == 26


def test_renaming_in_the_book(desktop):
    plant = desktop.garden.plants[0]
    book = desktop.book
    desktop.open_book("plants", plant_id=plant.id)
    book._rename(plant)
    for _ in range(len(plant.name)):
        press_key(book, Qt.Key.Key_Backspace)
    for letter in "Ödön":
        press_key(book, Qt.Key.Key_unknown, letter)
    press_key(book, Qt.Key.Key_Return)
    assert plant.name == "Ödön"
    book._rename(plant)
    press_key(book, Qt.Key.Key_Backspace)
    press_key(book, Qt.Key.Key_Escape)
    assert plant.name == "Ödön"


def test_giving_a_plant_away_asks_first(desktop):
    plant = desktop.garden.plants[0]
    book = desktop.book
    desktop.open_book("plants", plant_id=plant.id)
    book._ask_remove()
    book.refresh()
    assert plant in desktop.garden.plants
    book.hits[-2][1]()  # "Yes" comes before "Keep it"
    assert plant not in desktop.garden.plants


def test_tray_menu_reflects_settings(desktop):
    desktop.set_behavior(locked=True)
    desktop.tray_menu.aboutToShow.emit()
    assert [a.isChecked() for a in desktop.tray_menu.actions() if a.isCheckable()] == [True, True]


def test_evening_light_leaves_a_wallpaper_chosen_meanwhile_alone(desktop):
    desktop.set_background("plaster")
    ours = len(desktop.wallpapers)
    desktop.sky = "another time"
    desktop.tick()
    assert len(desktop.wallpapers) == ours + 1  # the room is redrawn in the new light
    desktop.wallpapers.append("C:/new.jpg")
    desktop.sky = "another time"
    desktop.tick()
    assert desktop.wallpapers[-1] == "C:/new.jpg"


def test_lamps_light_the_room_where_they_hang(desktop):
    desktop.sky = "night"
    desktop.set_background("plaster")
    desktop.add_furniture("sconce")
    before = desktop._lights()[-1]
    piece = desktop.data.furniture[-1]
    drag(desktop.furniture_items[piece.id], QPoint(-60, 30))
    size = desktop.settings.size
    after = desktop._lights()[-1]
    assert (after.x - before.x, after.y - before.y) == (-60 // size, 30 // size)
    assert desktop.light_timer.isActive()


def test_the_player_hears_once_about_what_is_within_reach(desktop):
    desktop.bubble = None
    desktop.data.announced = 5
    desktop.garden.collection.points = 9
    desktop.tick()
    assert "Monstera" in desktop.bubble.lines
    desktop.bubble = None
    desktop.tick()
    assert desktop.bubble is None


def test_furniture_is_bought_by_the_piece_and_goes_back_in_stock(desktop):
    assert desktop.stock("shelf") == 0  # the starter shelf is in use
    desktop.garden.collection.points = 4
    desktop.open_book("furniture")
    assert desktop.get("shelf") and not desktop.get("shelf")
    assert desktop.stock("shelf") == 1
    desktop.book._place("shelf")
    assert desktop.stock("shelf") == 0
    desktop.remove_furniture(desktop.data.furniture[-1])
    assert desktop.stock("shelf") == 1


def test_a_new_room_takes_two_clicks(desktop):
    desktop.open_book("room")
    desktop.garden.collection.points = 12
    desktop.book._choose_room("brick")
    assert desktop.settings.background != "brick"
    assert desktop.garden.collection.points == 12
    desktop.book._choose_room("brick")
    assert desktop.settings.background == "brick"
    assert desktop.garden.collection.points == 2
    desktop.book._choose_room("greenhouse")
    desktop.book._choose_room("greenhouse")
    assert desktop.settings.background == "brick"  # too expensive


def test_curtains_are_optional(desktop):
    desktop.set_background("plaster")
    path = desktop.wallpapers[-1]
    bare = QImage(path)
    assert not desktop.settings.curtains
    desktop.set_curtains(True)
    assert QImage(path) != bare


def test_lamplight_fades_without_an_edge(desktop):
    scene = backdrop.Scene(400, 300, 260)
    glow = backdrop._glow(scene, (backdrop.Light(200, 120, 150),))
    scene.painter.end()
    strength = [glow.pixelColor(x, 120).alpha() for x in range(200, 352)]
    assert strength[0] > 100 and strength[-1] == 0
    assert all(0 <= a - b <= 4 for a, b in zip(strength, strength[1:], strict=False))


def test_the_catalog_shows_every_pixel_of_a_piece(desktop):
    page = pixelui.Page(100, 100, QPoint())
    page.picture(furniture.draw("bookcase", "oak"), 0, 0, 80, 85)
    page.painter.end()
    _, shown = page.details[0]
    assert shown.height() >= KINDS["bookcase"].height - 2


def test_everything_can_be_put_away_at_once(desktop):
    plants = len(desktop.garden.plants)
    desktop.open_book("furniture")
    desktop.book._ask_remove()
    assert desktop.data.furniture  # it asks first
    desktop.book._store()
    assert not desktop.data.furniture and not desktop.furniture_items
    assert not desktop.data.resting
    assert len(desktop.garden.plants) == plants
    assert desktop.stock("shelf") == 1


@pytest.mark.parametrize("points", [0, 5, 1000])
def test_ideas_lead_to_the_page_where_something_can_be_had(desktop, points):
    desktop.garden.collection.points = points
    desktop.open_book("progress")
    for thing, tab in (("rubber_plant", "species"), ("brick", "room"), ("lamp", "furniture")):
        desktop.book._show(thing)
        desktop.book.turning = 0
        desktop.book.refresh()
        assert desktop.book.tab == tab


def test_a_click_switches_a_lamp(desktop):
    desktop.sky = "night"
    desktop.set_background("plaster")
    desktop.add_furniture("lamp")
    lamp = desktop.data.furniture[-1]
    item = desktop.furniture_items[lamp.id]
    assert len(desktop._lights()) == 1  # after sunset it is on by itself
    drag(item, QPoint(0, 0))
    assert not lamp.is_lit("night") and not desktop._lights()
    drag(item, QPoint(0, 0))
    assert lamp.is_lit("night") and lamp.is_lit("day")
    drag(item, QPoint(-40, 0))
    assert lamp.is_lit("night")  # moving it doesn't switch it

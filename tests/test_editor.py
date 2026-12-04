import pytest

from war1edit.editor import Editor
from war1edit.scenario import Route, Scenario, Segment, Unit, expand


def ed():
    return Editor(Scenario.blank(117, 0, 1))


def test_paint_undo_redo():
    e = ed()
    e.paint(2, 3, 9)
    assert e.scenario.tiles[3 * 64 + 2] == 9 and e.dirty
    assert e.undo() and e.scenario.tiles[3 * 64 + 2] == 1
    assert e.redo() and e.scenario.tiles[3 * 64 + 2] == 9
    assert not e.redo()


def test_drag_is_one_step():
    e = ed()
    e.begin()
    for x in range(3):
        e.paint(x, 0, 5)
    e.undo()
    assert e.scenario.tiles[:3] == [1, 1, 1] and not e.undo()


def test_end_closes_the_step():
    e = ed()
    e.begin()
    e.paint(0, 0, 5)
    e.end()
    e.paint(1, 0, 5)
    e.undo()
    assert e.scenario.tiles[:2] == [5, 1]


def test_gesture_that_changes_nothing_leaves_no_step():
    e = ed()
    e.begin()
    e.paint(0, 0, 1)      # same tile as already there
    e.paint(99, 99, 7)    # outside the map
    e.end()
    assert not e.dirty and not e.undo()


def test_new_action_clears_redo():
    e = ed()
    e.paint(0, 0, 2)
    e.undo()
    e.paint(1, 0, 3)
    assert not e.redo()


def test_fill_inclusive_and_clipped():
    e = ed()
    e.fill(70, 70, 62, 62, 4)
    assert e.scenario.tiles.count(4) == 4 and e.scenario.tiles[63 * 64 + 63] == 4


def test_units():
    e = ed()
    i = e.add_unit(5, 5, 2, 0)
    e.move_unit(i, 99, -3)
    assert (e.scenario.units[i].x, e.scenario.units[i].y) == (63, 0)
    e.set_unit(i, player=1)
    e.remove_unit(i)
    assert e.scenario.units == []
    e.undo()
    assert e.scenario.units[0].player == 1


def test_unknown_field_changes_nothing():
    e = ed()
    i = e.add_unit(1, 1, 2, 0)
    e.mark_saved()
    with pytest.raises(TypeError):
        e.set_unit(i, colour="red")
    with pytest.raises(TypeError):
        e.update(no_such_field=1)
    assert not e.dirty


def test_edit_inherited_route_and_undo():
    original = [Route(70, [(10, 4)]), Route(30, [(25, 7)])]
    e = Editor(Scenario.blank(117, 0, 1), slot_routes={117: original})
    e.move_route_point(0, 0, 10, 4)
    assert not e.dirty and e.scenario.routes is None
    e.add_route_point(0, 12, 8)
    e.begin()
    e.move_route_point(0, 1, 13, 9)
    e.move_route_point(0, 1, 15, 11)
    e.end()
    assert e.routes == [Route(70, [(10, 4), (15, 11)]), Route(30, [(25, 7)])]
    e.remove_route_point(0, 1)
    assert e.routes == original
    assert e.undo() and e.routes[0].points[-1] == (15, 11)
    assert e.undo() and e.routes[0].points[-1] == (12, 8)
    assert e.undo() and e.scenario.routes is None and original == [Route(70, [(10, 4)]), Route(30, [(25, 7)])]
    assert e.redo() and e.routes[0].points[-1] == (12, 8)


def test_add_weight_and_remove_route_with_undo():
    e = ed()
    i = e.add_route()
    assert e.routes == [Route(100, [])]
    e.set_route_weight(i, 0)
    e.remove_route(i)
    assert e.routes == []
    assert e.undo() and e.routes == [Route(0, [])]
    assert e.undo() and e.routes == [Route(100, [])]
    assert e.undo() and e.scenario.routes is None


def test_roads_normalized():
    e = ed()
    for x in (3, 4, 5):
        e.set_road(x, 7, True)
    assert e.scenario.roads == [Segment(3, 7, 5, 7, 0)]
    e.set_road(4, 7, False)
    assert e.scenario.roads == [Segment(3, 7, 3, 7, 0), Segment(5, 7, 5, 7, 0)]
    e.set_wall(0, 0, True, kind=2)
    assert e.scenario.walls == [Segment(0, 0, 0, 0, 2)]


def test_update_and_saved_flag():
    e = ed()
    e.update(objectives="Win", allowed=3)
    assert e.scenario.objectives == "Win" and e.scenario.allowed == 3 and e.dirty
    e.mark_saved()
    assert not e.dirty
    e.undo()
    assert e.dirty and e.scenario.objectives == ""


def test_undo_limit():
    e = ed()
    for n in range(2, 152):
        e.paint(0, 0, n)
    assert sum(1 for _ in iter(e.undo, False)) == 100


def test_paint_sets_default_passability():
    e = Editor(Scenario.blank(117, 0, 1), tile_flags={9: 0x80})
    e.paint(2, 3, 9)
    assert e.scenario.flags[3 * 64 + 2] == 0x80
    e.paint(2, 3, 5)  # a tile the table does not know counts as passable
    assert e.scenario.flags[3 * 64 + 2] == 0
    e.fill(0, 0, 1, 0, 9)
    assert e.scenario.flags[:3] == [0x80, 0x80, 0]


def test_paint_without_table_keeps_passability():
    e = ed()
    e.scenario.flags[0] = 0x40
    e.paint(0, 0, 7)
    assert e.scenario.flags[0] == 0x40


def test_set_flag_and_undo():
    e = ed()
    e.set_flag(1, 1, 0x40)
    e.set_flag(99, 0, 0x40)  # outside the map
    assert e.scenario.flags[65] == 0x40 and e.scenario.flags.count(0x40) == 1 and e.dirty
    e.undo()
    assert e.scenario.flags[65] == 0 and not e.undo()


@pytest.fixture(scope="module")
def terrain():
    from test_terrain import original_level
    from war1edit.terrain import Terrain
    return Terrain.learn([original_level()] * 3)


def test_smart_strokes_of_one_gesture_undo_together(terrain):
    e = Editor(Scenario.blank(117, 0, 100), terrain=terrain)
    e.begin()
    e.smart(10, 10, "water")
    e.smart(11, 10, "water")
    e.smart(99, 99, "water")  # off the map
    e.end()
    assert e.scenario.tiles[10 * 64 + 10] == 115 and e.scenario.flags[10 * 64 + 11] == 0x40 and e.dirty
    assert e.undo() and e.scenario == Scenario.blank(117, 0, 100) and not e.undo()


def test_a_bridge_that_cannot_be_built_leaves_no_trace(terrain):
    e = Editor(Scenario.blank(117, 0, 100), terrain=terrain)
    assert not e.bridge(10, 20, 12, 20)
    assert not e.dirty and not e.undo()
    assert e.bridge(10, 20, 16, 20) and e.scenario.tiles[20 * 64 + 10] == 310
    assert e.undo() and e.scenario == Scenario.blank(117, 0, 100)


def test_plain_painting_takes_passability_from_the_terrain_rules(terrain):
    e = Editor(Scenario.blank(117, 0, 100), terrain=terrain)
    e.paint(0, 0, 115)
    assert e.scenario.flags[0] == 0x40


def test_smart_brushes_need_terrain_rules():
    e = ed()
    e.smart(1, 1, "water")
    assert not e.bridge(10, 20, 16, 20) and not e.dirty


def test_paste_replaces_every_layer_from_a_snapshot_and_undoes_once():
    s = Scenario.blank(117, 0, 1)
    s.tiles[:3], s.flags[:3] = [4, 5, 6], [0, 32, 64]
    mine = Unit(1, 0, 50, 4, 3000)
    s.units = [mine, Unit(2, 0, 2, 0)]
    s.roads = [Segment(0, 0, 1, 0, 3)]
    s.walls = [Segment(1, 0, 3, 0, 2)]
    e = Editor(s)
    area = e.copy_area(0, 0, 1, 1)
    before = s.to_json()
    assert not e.dirty
    e.paste_area(area, 1, 0)  # overlaps the copied cells
    assert s.tiles[:3] == [4, 4, 5] and s.flags[:3] == [0, 0, 32]
    assert s.units == [Unit(2, 0, 50, 4, 3000)]
    assert expand(s.roads) == {(0, 0): 3, (1, 0): 3, (2, 0): 3}
    assert expand(s.walls) == {(2, 0): 2, (3, 0): 2}
    assert e.undo() and e.scenario.to_json() == before and not e.undo()
    assert e.redo() and e.scenario.units == [Unit(2, 0, 50, 4, 3000)]
    e.paste_area(area, 63, 63)  # only the top-left cell fits
    assert e.scenario.tiles[-1] == 4 and len(e.scenario.tiles) == 4096
    assert (63, 63) in expand(e.scenario.roads) and len(e.scenario.units) == 1
    e.scenario.validate()


def test_delete_area_clears_to_land_in_one_step(terrain):
    s = Scenario.blank(117, 0, 115, 64)
    s.units = [Unit(2, 3, 0, 1), Unit(5, 3, 0, 1)]
    s.roads = s.walls = [Segment(1, 3, 5, 3, 2)]
    e = Editor(s, terrain=terrain)
    before = s.to_json()
    e.clear_area(2, 3, 4, 4)
    assert s.tiles[3 * 64 + 1:3 * 64 + 6] == [115, 100, 100, 100, 115]
    assert s.flags.count(0) == 6 and s.units == [Unit(5, 3, 0, 1)]
    assert expand(s.roads) == expand(s.walls) == {(1, 3): 2, (5, 3): 2}
    assert e.undo() and e.scenario.to_json() == before and not e.undo()

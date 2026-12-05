from copy import deepcopy

import pytest

from test_terrain import (DARK, GLADE, SIGNPOST, blank, block, original_level, path_cells,
                          paths_drawn_right, seams_fit, wood_cells, woods_drawn_right)
from war1edit.archive import Archive
from war1edit.editor import Editor
from war1edit.gfx import DECORATIONS
from war1edit.install import find_data_war, original_levels
from war1edit.scenario import MAP, Route, Segment, Unit, expand
from war1edit.terrain import BRIDGE_FLAG, WATER, Terrain


@pytest.fixture(scope="module")
def terrain():
    return Terrain.learn([original_level()] * 3)


@pytest.mark.parametrize("horizontal", [True, False])
def test_mirror_fits_tiles_and_moves_every_layer(terrain, horizontal):
    s = blank()
    for kind, x, y in (("water", 6, 8), (f"ground:{DARK}", 12, 4), (f"ground:{GLADE}", 24, 19),
                       ("forest", 0, 0), ("forest", 8, 24), ("forest", 9, 25)):
        terrain.paint(s, x, y, kind)
    for x, y in ((36, 11), (37, 11), (38, 11), (37, 12), (37, 13), (38, 13)):
        terrain.paint(s, x, y, "path")
    assert terrain.bridge(s, 42, 42, 48, 42)
    s.tiles[4], s.flags[4] = SIGNPOST, 32
    s.units = [Unit(3, 5, 0, 0), Unit(10, 12, 45, 1)]
    s.roads = [Segment(4, 6, 8, 6, 2)]
    s.walls = [Segment(7, 9, 7, 12, 3)]
    s.camera = (7, 5)
    original = deepcopy(s)

    def flip(x, y, w=1, h=1):
        return (MAP - x - w, y) if horizontal else (x, MAP - y - h)

    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, {45: (3, 2)})
    result = e.scenario
    assert seams_fit(terrain, result)
    order = (1, 0, 3, 2) if horizontal else (2, 3, 0, 1)
    for i, tile in enumerate(original.tiles):
        x, y = flip(i % MAP, i // MAP)
        if tile in terrain.corners:
            assert terrain.corners[result.tiles[y * MAP + x]] == tuple(terrain.corners[tile][k] for k in order)
        elif original.flags[i] != BRIDGE_FLAG:
            assert result.tiles[y * MAP + x] == tile
        assert result.flags[y * MAP + x] == original.flags[i]
    cx, cy = flip(4, 0)
    assert result.tiles[cy * MAP + cx] == SIGNPOST
    assert wood_cells(result) == {flip(x, y) for x, y in wood_cells(original)}
    assert woods_drawn_right(result) and paths_drawn_right(result)
    assert path_cells(result) == {flip(x, y) for x, y in path_cells(original)}
    assert result.units == [Unit(*flip(3, 5), 0, 0), Unit(*flip(10, 12, 3, 2), 45, 1)]
    assert expand(result.roads) == {flip(x, 6): 2 for x in range(4, 9)}
    assert expand(result.walls) == {flip(7, y): 3 for y in range(9, 13)}
    assert result.camera == flip(7, 5)
    assert e.undo() and e.scenario == original and not e.undo()


@pytest.mark.parametrize("horizontal", [True, False])
@pytest.mark.parametrize("along_x", [True, False])
def test_bridge_keeps_its_picture_at_the_mirrored_position(terrain, horizontal, along_x):
    s = blank()
    assert terrain.bridge(s, 1, 1, 9 if along_x else 1, 1 if along_x else 9)
    x, y, w, h = (1, 0, 9, 3) if along_x else (0, 1, 3, 9)
    picture = block(s, x, y, w, h)
    s.flags[y * MAP + x] = 32  # the mapper blocked one corner of the bridge
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, {})
    mx, my = (MAP - x - w, y) if horizontal else (x, MAP - y - h)
    assert block(e.scenario, mx, my, w, h) == picture
    i = y * MAP + MAP - 1 - x if horizontal else (MAP - 1 - y) * MAP + x
    assert e.scenario.flags[i] == 32
    e.mirror_map(horizontal, {})
    assert e.scenario.tiles == s.tiles and e.scenario.flags == s.flags


@pytest.fixture(scope="module")
def forest_maps(game_dir):
    levels = original_levels(Archive.from_bytes(find_data_war(game_dir).read_bytes()), 0)
    return {s.slot: s for s in levels}, Terrain.learn(levels)


@pytest.mark.parametrize("horizontal,start,opposite,length", [
    (True, (42, 5), (46, 9), 3),    # straight banks, west and east
    (True, (40, 9), (46, 13), 4),   # diagonal banks with the same four water corners in the shallows
    (False, (37, 18), (51, 5), 3),  # straight banks, north and south
])
def test_mirrored_shallows_match_the_opposite_bank_in_the_original(forest_maps, horizontal, start, opposite, length):
    levels, terrain = forest_maps
    s = levels[119]
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, {}, DECORATIONS[0])
    x, y = start
    j = y * MAP + MAP - 1 - x if horizontal else (MAP - 1 - y) * MAP + x
    i = opposite[1] * MAP + opposite[0]
    step = 1 if horizontal else MAP
    assert [e.scenario.tiles[j - k * step] for k in range(length)] == [s.tiles[i - k * step] for k in range(length)]


def test_bridge_flag_on_adjacent_shore_preserves_passability_and_fits_the_bank(forest_maps):
    levels, terrain = forest_maps
    s = levels[122]
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, {}, DECORATIONS[0])
    for x, y in ((22, 10), (23, 54), (24, 58)):
        i, j = y * MAP + x, y * MAP + MAP - 1 - x
        shape = terrain.corners[s.tiles[i]]
        assert WATER in shape and s.flags[i] == e.scenario.flags[j] == BRIDGE_FLAG
        assert terrain.corners[e.scenario.tiles[j]] == tuple(shape[k] for k in (1, 0, 3, 2))


def test_forest_grass_shades_survive_a_round_trip(forest_maps):
    levels, terrain = forest_maps
    s = levels[119]
    e = Editor(s, terrain=terrain)
    for _ in range(2):
        e.mirror_map(False, {}, DECORATIONS[0])
    for i, tile in enumerate(s.tiles):
        if any(ground > WATER for ground in terrain.corners.get(tile, ())):
            assert e.scenario.tiles[i] == tile


def test_missing_reflected_shore_is_fitted_to_its_neighbours():
    terrain = Terrain.learn([original_level()] * 3)
    s = blank()
    terrain.paint(s, 20, 20, "water")
    del terrain.plain[(0, 0, 1, 0)]  # a tileset lacking one direction of this corner
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, {})
    assert seams_fit(terrain, e.scenario)


@pytest.mark.parametrize("inherited", [True, False])
@pytest.mark.parametrize("horizontal,expected", [
    (True, [Route(70, [(63, 63), (48, 21)]), Route(30, [(1, 1)])]),
    (False, [Route(70, [(0, 0), (15, 42)]), Route(30, [(62, 62)])]),
])
def test_mirror_routes_is_one_undo_step(inherited, horizontal, expected):
    s = blank()
    routes = [Route(70, [(0, 63), (15, 21)]), Route(30, [(62, 1)])]
    s.routes = None if inherited else deepcopy(routes)
    slot_routes = {s.slot: deepcopy(routes) if inherited else []}
    e = Editor(s, slot_routes=slot_routes)
    e.mirror_map(horizontal, {})
    assert e.scenario.routes == expected
    assert slot_routes[s.slot] == (routes if inherited else [])
    assert e.undo() and e.scenario.routes == (None if inherited else routes) and not e.undo()


def test_scenery_with_misleading_learned_corners_keeps_its_picture(terrain):
    s = blank()
    s.tiles[2], s.flags[2] = 101, 0x20  # a decoration that the original levels only use beside water
    s.tiles[3], s.flags[3] = 102, 0x10  # ground tile reused as part of a bridge
    s.tiles[4], s.flags[4] = 9000, 0x80  # an unknown tile the mapper marked as blocked
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, {}, decorations={101})
    assert (e.scenario.tiles[61], e.scenario.flags[61]) == (101, 0x20)
    assert (e.scenario.tiles[60], e.scenario.flags[60]) == (102, 0x10)
    assert (e.scenario.tiles[59], e.scenario.flags[59]) == (9000, 0x80)


def test_mirrored_dungeon_redraws_walls_and_the_floor_below_them():
    from test_cave import CHEST, blank, cave_drawn_right, original_level, room
    terrain = Terrain.learn([original_level(seed) for seed in (1, 2, 3)])
    s = blank()
    room(terrain, s, 8, 8, 9, 6)
    s.tiles[9 * MAP + 10] = CHEST
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, {}, decorations={CHEST})
    assert e.scenario.tiles[54 * MAP + 10] == CHEST
    assert cave_drawn_right(e.scenario, but={(10, 54)})


@pytest.mark.parametrize("horizontal", [True, False])
def test_two_bridges_side_by_side_keep_their_pictures(terrain, horizontal):
    s = blank()
    assert terrain.bridge(s, 1, 1, 9, 1) and terrain.bridge(s, 1, 4, 9, 4)  # a crossing six cells wide
    picture = block(s, 1, 0, 9, 6)
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, {})
    mx, my = (MAP - 1 - 9, 0) if horizontal else (1, MAP - 6)
    assert block(e.scenario, mx, my, 9, 6) == picture


def test_a_crossing_marked_by_hand_moves_like_any_other_ground(terrain):
    s = blank()
    for y in range(9, 12):
        for x in range(8, 15):
            s.flags[y * MAP + x] = BRIDGE_FLAG  # passable like a bridge, but with no bridge drawn
    s.tiles[10 * MAP + 8] = SIGNPOST
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, {}, [SIGNPOST])
    assert e.scenario.tiles[10 * MAP + MAP - 1 - 8] == SIGNPOST
    assert e.scenario.flags[10 * MAP + MAP - 1 - 8] == BRIDGE_FLAG

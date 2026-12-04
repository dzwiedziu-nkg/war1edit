from copy import deepcopy

import pytest

from test_terrain import (DARK, GLADE, H_BRIDGE, SIGNPOST, blank, original_level, path_cells,
                          paths_drawn_right, seams_fit, wood_cells, woods_drawn_right)
from war1edit.editor import Editor
from war1edit.scenario import MAP, Route, Segment, Unit, expand
from war1edit.terrain import Terrain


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
        else:
            assert result.tiles[y * MAP + x] == tile
        assert result.flags[y * MAP + x] == original.flags[i]
    for x, y, tile in ((4, 0, SIGNPOST), (42, 41, H_BRIDGE[0][0])):
        cx, cy = flip(x, y)
        assert result.tiles[cy * MAP + cx] == tile
    assert wood_cells(result) == {flip(x, y) for x, y in wood_cells(original)}
    assert woods_drawn_right(result) and paths_drawn_right(result)
    assert path_cells(result) == {flip(x, y) for x, y in path_cells(original)}
    assert result.units == [Unit(*flip(3, 5), 0, 0), Unit(*flip(10, 12, 3, 2), 45, 1)]
    assert expand(result.roads) == {flip(x, 6): 2 for x in range(4, 9)}
    assert expand(result.walls) == {flip(7, y): 3 for y in range(9, 13)}
    assert result.camera == flip(7, 5)
    assert e.undo() and e.scenario == original and not e.undo()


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

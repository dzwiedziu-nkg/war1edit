from copy import deepcopy

import pytest
from PIL import Image

from test_terrain import (DARK, GLADE, SIGNPOST, blank, block, original_level, path_cells,
                          paths_drawn_right, seams_fit, wood_cells, woods_drawn_right)
from war1edit.archive import Archive
from war1edit.editor import Editor
from war1edit.gfx import DECORATIONS, Assets
from war1edit.install import BLOCKED_FLAGS, find_data_war, original_levels
from war1edit.scenario import MAP, Route, Scenario, Segment, Unit, expand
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


@pytest.fixture(scope="module")
def dungeon(game_dir):
    arc = Archive.from_bytes(find_data_war(game_dir).read_bytes())
    levels = original_levels(arc, 2)
    return {s.slot: s for s in levels}, Terrain.learn(levels), Assets.load(arc, arc.get(131))


def test_dungeon_tile_with_an_exact_twin_outside_the_training_maps():
    s = Scenario.blank(123, 2, 0, 0)
    terrain = Terrain.learn([s])
    floor = Image.new("RGB", (16, 16))
    left = floor.copy()
    left.paste("red", (0, 0, 8, 16))
    pictures = [floor, left, left.transpose(Image.Transpose.FLIP_LEFT_RIGHT)]
    s.tiles[:2] = [1, 9000]
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, {}, pictures=pictures)
    assert e.scenario.tiles[MAP - 2:MAP] == [9000, 2]
    e.mirror_map(True, {}, pictures=pictures)
    assert e.scenario.tiles == s.tiles


@pytest.mark.parametrize("horizontal", [True, False])
def test_dungeon_furniture_stays_assembled(dungeon, horizontal):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[131])
    s.flags[12 * MAP + 30] = 0x20  # a hand-marked quarter of the pentagram
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, assets.footprints, DECORATIONS[2], assets.tiles)
    against_a_wall = ((26, 9, 2, 2),   # bookcase built into a wall
                      (31, 9, 2, 2))   # cupboard and barrel
    for x, y, w, h in ((30, 12, 2, 2),   # pentagram
                       (34, 12, 2, 1),   # set table
                       (33, 14, 4, 1),   # table with a chair at either end
                       *(against_a_wall if horizontal else ())):
        mx, my = (MAP - x - w, y) if horizontal else (x, MAP - y - h)
        assert block(e.scenario, mx, my, w, h) == block(s, x, y, w, h)
    if not horizontal:  # these went to the wall across their room, each still whole
        r = e.scenario
        places = {tuple(row): [(x, y) for y in range(MAP) for x in range(MAP - 1) if block(r, x, y, 2, 1) == [row]]
                  for row in ([284, 285], [238, 239])}
        (bx, by), (cx, cy) = places[284, 285] + places[238, 239]  # one of each
        assert block(r, bx, by - 1, 2, 1) == [[260, 261]] and r.tiles[(cy - 1) * MAP + cx] == 219  # with their tops
        assert (by, cy) == (45, 45) and block(r, 26, MAP - 9 - 2, 2, 2) != block(s, 26, 9, 2, 2)
    mx, my = (MAP - 1 - 30, 12) if horizontal else (30, MAP - 1 - 12)
    assert e.scenario.flags[my * MAP + mx] == 0x20  # the mark stays where it was reflected to
    assert sorted(e.scenario.flags) == sorted(s.flags)
    if horizontal:  # only a wall redrawn a row higher takes passability along, and that needs a top-bottom mirror
        assert e.scenario.flags == [s.flags[y * MAP + MAP - 1 - x] for y in range(MAP) for x in range(MAP)]
    if horizontal:
        e.mirror_map(horizontal, assets.footprints, DECORATIONS[2], assets.tiles)
        assert e.scenario.tiles == s.tiles and e.scenario.flags == s.flags


def test_dungeon_entrance_reflected_to_the_far_edge_walls_nobody_in(dungeon):
    levels, terrain, assets = dungeon
    s = levels[123]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    # Set upright, the arch would stand between the arriving party and the cave.
    for y in range(6):
        assert r.flags[(MAP - 1 - y) * MAP + 53:][:4] == s.flags[y * MAP + 53:][:4]
    assert [(u.x, u.y) for u in r.units] == [(u.x, MAP - 1 - u.y) for u in s.units]


def test_dungeon_door_stays_upright_in_its_doorway(dungeon):
    levels, terrain, assets = dungeon
    s = levels[132]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert block(e.scenario, 22, MAP - 1 - 7, 1, 2) == block(s, 22, 6, 1, 2)
    assert [e.scenario.flags[y * MAP + 22] for y in (MAP - 1 - 7, MAP - 1 - 6)] == [0x0c, 0x0c]


@pytest.mark.parametrize("horizontal", [True, False])
def test_dungeon_floor_and_carpet_edges(dungeon, horizontal):
    levels, terrain, assets = dungeon
    s = levels[131]
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, assets.footprints, DECORATIONS[2], assets.tiles)
    for x, y in ((26, 11), (28, 11), (26, 13), (28, 13)):
        # The four intact outside corners of a rug, in the mirrored room.
        mx, my = (MAP - 1 - x, y) if horizontal else (x, MAP - 1 - y)
        opposite = (54 - x, y) if horizontal else (x, 24 - y)
        assert e.scenario.tiles[my * MAP + mx] == s.tiles[opposite[1] * MAP + opposite[0]]
    if horizontal:
        # The slope of the paved cave wall matches the opposite slope in another paved room.
        assert e.scenario.tiles[16 * MAP + MAP - 1 - 19] == levels[132].tiles[9 * MAP + 46]
    else:
        # The paved face at the foot of the original north wall becomes a plain paved floor.
        assert e.scenario.tiles[(MAP - 1 - 5) * MAP + 24] in s.tiles[12 * MAP + 32:12 * MAP + 34]


@pytest.mark.parametrize("slot", [123, 124, 131, 132])
def test_dungeon_passability_goes_where_the_picture_goes(dungeon, slot):
    levels, terrain, assets = dungeon
    s = levels[slot]
    seen = {pair for level in levels.values() for pair in zip(level.tiles, level.flags)}
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    # A wall is drawn a row higher than a plain reflection leaves it, so that its face looks south.
    for i, pair in enumerate(zip(r.tiles, r.flags)):
        if pair not in seen:  # only where the original already had a passability unusual for its tile
            j = (MAP - 1 - i // MAP) * MAP + i % MAP
            assert s.flags[j] == r.flags[i] != terrain.usual_flag[s.tiles[j]]
    assert sorted(r.flags) == sorted(s.flags)

    def in_walls(level):
        return sum(level.flags[u.y * MAP + u.x] in BLOCKED_FLAGS for u in level.units)
    assert in_walls(r) <= in_walls(s)


@pytest.mark.parametrize("horizontal", [True, False])
@pytest.mark.parametrize("slot", [123, 124, 131, 132])
def test_dungeon_mirror_neither_loses_nor_repeats_a_cell(dungeon, slot, horizontal):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[slot])
    s.flags = list(range(MAP * MAP))  # every cell its own mark
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, assets.footprints, DECORATIONS[2], assets.tiles)
    assert sorted(e.scenario.flags) == s.flags


def test_stairs_beside_a_dungeon_entrance_stay_in_their_row(dungeon):
    levels, terrain, assets = dungeon
    s = levels[132]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert block(e.scenario, 32, 0, 3, 3) == block(s, 32, 62, 3, 2) + block(s, 32, 61, 3, 1)


@pytest.mark.parametrize("horizontal", [True, False])
@pytest.mark.parametrize("slot", [123, 124, 131, 132])
def test_mirrored_dungeon_leaves_nobody_walled_in(dungeon, slot, horizontal):
    from war1edit.install import _walking_regions
    levels, terrain, assets = dungeon
    s = levels[slot]
    e = Editor(s, terrain=terrain)
    e.mirror_map(horizontal, assets.footprints, DECORATIONS[2], assets.tiles)

    def regions(level):
        labels = _walking_regions(level)
        return len({labels[u.y * MAP + u.x] for u in level.units})
    assert regions(e.scenario) <= regions(s)


def test_unit_under_a_dungeon_wall_stays_on_its_side_of_it(dungeon):
    levels, terrain, assets = dungeon
    s = levels[131]
    assert Unit(33, 59, 27, 1) in s.units and s.flags[58 * MAP + 33] == 0x80  # it stands right under a wall
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    assert [r.flags[y * MAP + 33] for y in (3, 4, 5, 6)] == [0, 0x80, 0x80, 0]  # the wall, a row higher
    assert Unit(33, 3, 27, 1) in r.units


def test_dungeon_door_stays_upright_after_both_mirrors(dungeon):
    levels, terrain, assets = dungeon
    s = levels[131]
    assert block(s, 33, 9, 1, 2) == [[12], [13]]
    e = Editor(s, terrain=terrain)
    e.mirror_map(True, assets.footprints, DECORATIONS[2], assets.tiles)
    door = block(e.scenario, MAP - 1 - 33, 9, 1, 2)
    assert door == [[14], [15]]  # mirror images of the door that no original map uses
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert block(e.scenario, MAP - 1 - 33, MAP - 9 - 2, 1, 2) == door


def test_marked_dungeon_furniture_is_not_copied(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[131])
    s.flags[13 * MAP + 30] = 0x80  # a lower quarter of the pentagram, blocked by hand
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert [e.scenario.tiles.count(tile) for tile in (262, 263, 286, 287)] == [1, 1, 1, 1]
    assert e.scenario.flags[(MAP - 1 - 13) * MAP + 30] == 0x80


def test_furniture_against_a_wall_stays_in_its_room_after_a_top_bottom_mirror(dungeon):
    levels, terrain, assets = dungeon
    s = levels[124]
    # a room with a chest and a barrel against its far wall; the wall at its near side is bare outside
    assert block(s, 40, 35, 2, 1) == [[90, 93]] and block(s, 40, 39, 2, 1) == [[88, 88]]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    # A wall shows its south face, so a plain reflection leaves them outside, at the back of the same wall.
    assert block(r, 40, 25, 2, 1) == [[90, 93]] and block(r, 40, 29, 2, 1) == [[88, 88]]
    assert [r.flags[y * MAP + x] for y in (25, 29) for x in (40, 41)] == [0x80, 0, 0, 0]  # what blocks goes along


def test_a_bookcase_moves_with_its_top_and_beside_a_door_in_its_way(dungeon):
    levels, terrain, assets = dungeon
    s = levels[124]
    assert block(s, 6, 23, 2, 2) == [[260, 261], [284, 285]]  # against the far wall of a room
    assert block(s, 6, 28, 1, 2) == [[12], [13]]  # whose door is straight across from it
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    assert block(r, 6, 34, 1, 2) == [[12], [13]]
    assert block(r, 4, 34, 2, 2) == [[260, 261], [284, 285]]  # two cells aside: the nearest place that holds it
    assert block(r, 1, 35, 2, 1) == [[177, 178]]  # the bench of the same wall, straight across
    # Where the bookcase would have been left, at the back of the wall, is the far wall of the next room:
    # the cupboard and the barrels of that room stand there now.
    assert block(s, 6, 18, 3, 2) == [[219, 220, 64], [238, 239, 92]]
    assert block(r, 6, 39, 2, 2) == [[219, 220], [238, 239]] and r.tiles[40 * MAP + 8] == 92


def test_furniture_does_not_land_on_somebody(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.units.append(Unit(40, 38, 0, 0))  # put by hand into the wall that becomes the room's far wall
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    assert Unit(40, 25, 0, 0) in r.units and r.flags[25 * MAP + 40] == 0
    assert any((u.x, u.y) == (41, 25) for u in r.units)  # the map's own guard stands next to him
    assert block(r, 42, 25, 2, 1) == [[90, 93]]  # so the chest stands past both


def test_the_top_bottom_mirror_keeps_solid_rock_solid(dungeon):
    levels, terrain, assets = dungeon
    e = Editor(levels[123], terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    # cliff edges are drawn at the caves, not inside the rock: as many cells of solid rock as 0.4.0 left
    assert terrain.dungeon_mirror.solid == 52 and e.scenario.tiles.count(52) == 1093


def test_furniture_shuts_nobody_in_and_no_way_off(dungeon):
    from war1edit.install import _walking_regions
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    # The bench and the bookcase of this room would stand left and right of (3, 35). Shut the cell below it, and the
    # ground it stands on is reached only past where they go.
    for x in (2, 3, 4):
        s.flags[(MAP - 1 - 36) * MAP + x] = 0x80
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    labels = _walking_regions(r)
    room = {labels[y * MAP + x] for y in range(35, 39) for x in range(1, 8)} - {0}
    assert len(room) == 1 and block(r, 6, 34, 1, 2) == [[12], [13]]  # one piece, its door with it


def test_furniture_changes_nobodys_ground_under_a_top_or_a_building(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.flags[28 * MAP + 4] = 0  # a gap in the wall, where the top of the bookcase would go
    s.units.append(Unit(4, 29, 0, 0))
    s.flags[38 * MAP + 40] = s.flags[38 * MAP + 41] = 0  # and room for a farm where the chest would go
    s.units.append(Unit(40, 38, 32, 0))
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, {**assets.footprints, 32: (2, 2)}, DECORATIONS[2], assets.tiles)
    r = e.scenario
    for u in r.units[-2:]:
        w, h = (2, 2) if u.type == 32 else (1, 1)
        assert all(r.flags[(u.y + dy) * MAP + u.x + dx] == 0 for dx in range(w) for dy in range(h)), u


def test_furniture_does_not_go_through_a_doorway_into_the_next_room(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[123])
    e = Editor(deepcopy(s), terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert e.scenario.tiles[53 * MAP + 39] == 90  # the chest of the prison, against its far wall
    for x in (37, 38, 40):  # a rock across the prison, with a gap one cell wide straight before the chest
        s.tiles[7 * MAP + x], s.flags[7 * MAP + x] = 52, 0x80
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert e.scenario.tiles[61 * MAP + 39] == 90 and e.scenario.tiles[53 * MAP + 39] != 90  # it stays where it was


def test_a_cupboard_that_cannot_go_whole_stays_whole(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[131])
    assert block(s, 31, 9, 2, 2) == [[219, 64], [238, 239]]
    s.tiles[9 * MAP + 32] = 52  # rock where the wall held the barrel beside the cupboard
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    assert [(x, y) for y in range(MAP) for x in range(MAP - 1) if block(r, x, y, 2, 1) == [[238, 239]]] == [(31, 54)]


def test_furniture_shuts_no_way_where_it_came_from_either(dungeon):
    from war1edit.install import _walking_regions
    levels, terrain, assets = dungeon
    s = deepcopy(levels[132])
    s.flags[3 * MAP + 41], s.flags[9 * MAP + 41] = 0, 0x80  # the barrels passable by hand, the wall across shut
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    labels = _walking_regions(e.scenario)
    assert labels.count(labels[60 * MAP + 40]) > 1000  # the cell beside them is still part of the dungeon


def test_furniture_minds_a_building_in_the_way_round(dungeon):
    from war1edit.scenario import GOLD_MINE
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.flags[29 * MAP + 3] = 0x20  # an exit under the far wall of the room with the bench and the bookcase
    s.units.append(Unit(4, 25, GOLD_MINE, 4, gold=10000))  # and a mine right before it
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, {**assets.footprints, GOLD_MINE: (3, 3)}, DECORATIONS[2], assets.tiles)
    r = e.scenario
    mine = next(u for u in r.units if u.type == GOLD_MINE and u.gold == 10000)
    covered = {(mine.x + dx, mine.y + dy) for dx in range(3) for dy in range(3)}
    (ex, ey), = [(i % MAP, i // MAP) for i, flag in enumerate(r.flags) if flag == 0x20 and i // MAP in (34, 35, 36)]
    assert any(not r.flags[(ey + dy) * MAP + ex + dx] & 0xC0 and (ex + dx, ey + dy) not in covered
               for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)  # there is a way off the exit


def test_a_bookcase_does_not_take_the_place_of_a_wall_corner(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[131])
    assert block(s, 23, 10, 2, 1) == [[90, 91]]  # two chests; give the wall a bookcase in their place
    s.tiles[9 * MAP + 23:9 * MAP + 25], s.tiles[10 * MAP + 23:10 * MAP + 25] = [260, 261], [284, 285]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    tops = [(i % MAP, i // MAP) for i, tile in enumerate(r.tiles) if tile == 260]
    assert all(r.tiles[(y + 1) * MAP + x] == 284 and r.tiles[y * MAP + x + 1] == 261 for x, y in tops)
    assert r.tiles[44 * MAP + 23] == 324 and r.tiles[44 * MAP + 22] == 323  # the corner of that wall, as it was


def test_furniture_takes_a_door_for_no_way_round(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    for x in (2, 3, 4):  # the room of the bench and the bookcase again, the ground under its wall shut by doors
        s.flags[(MAP - 1 - 36) * MAP + x] = 0x0C
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    free = [x for x in range(1, 8) if r.flags[35 * MAP + x] == 0]
    # the game lets nobody through a door, so free ground under the wall needs free ground beside it
    assert free and all(any(r.flags[(35 + dy) * MAP + x + dx] == 0 for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                            if dx or dy) for x in free)


def _way_off(s, x, y):
    """Whether a cell has a neighbour the game lets a unit walk on: no wall, water or door, and no placed wall."""
    walls = expand(s.walls)
    return any(not s.flags[(y + dy) * MAP + x + dx] & 0xCC and (x + dx, y + dy) not in walls
               for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)


def test_furniture_marked_as_a_door_shuts_no_exit(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[132])
    # one barrel free and the wall across a door, both by hand, and an exit that the door would shut in
    s.flags[3 * MAP + 41], s.flags[9 * MAP + 41], s.flags[4 * MAP + 40] = 0, 0x0C, 0x20
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert e.scenario.flags[60 * MAP + 40] == 0x20 and _way_off(e.scenario, 40, 60)


def test_furniture_takes_a_placed_wall_for_no_way_round(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.flags[29 * MAP + 3] = 0x20  # the exit under the far wall again, and a wall placed at its only other side
    s.walls.append(Segment(4, 27, 4, 27, 0))
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    (ex, ey), = [(i % MAP, i // MAP) for i, flag in enumerate(e.scenario.flags) if flag == 0x20 and i // MAP in (34, 35, 36)]
    assert _way_off(e.scenario, ex, ey)


def test_furniture_keeps_off_a_marked_exit(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.flags[29 * MAP + 3] = 0x20  # an exit where the bookcase goes once the ground below is shut
    for x in (2, 3, 4):
        s.flags[27 * MAP + x] = 0x80
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert e.scenario.flags[35 * MAP + 3] == 0x20  # the mark is where the mirror put it, not carried off


def test_furniture_shuts_in_nobody_beside_a_small_building(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[131])
    s.flags[18 * MAP + 23:18 * MAP + 26] = [0, 0, 0]  # room for a farm, a footman beside it, walls placed round him
    s.units += [Unit(23, 17, 32, 0), Unit(26, 17, 0, 0)]
    s.walls += [Segment(26, 16, 27, 16, 0), Segment(27, 17, 27, 17, 0)]
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, {**assets.footprints, 32: (2, 2)}, DECORATIONS[2], assets.tiles)
    footman = e.scenario.units[-1]
    assert _way_off(e.scenario, footman.x, footman.y)


def test_furniture_keeps_off_an_exit_marked_at_both_ends(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[124])
    s.flags[34 * MAP + 40] = s.flags[39 * MAP + 40] = 0x20  # under the chest and where it would go
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    r = e.scenario
    assert r.flags[25 * MAP + 40] == 0x20 and r.tiles[25 * MAP + 40] in terrain.dungeon_mirror.bare


def test_furniture_does_not_go_through_a_doorway_made_by_a_placed_wall(dungeon):
    levels, terrain, assets = dungeon
    s = deepcopy(levels[123])
    s.walls.append(Segment(35, 6, 38, 6, 0))  # across the prison, with a gap one cell wide before the chest
    e = Editor(s, terrain=terrain)
    e.mirror_map(False, assets.footprints, DECORATIONS[2], assets.tiles)
    assert e.scenario.tiles[61 * MAP + 39] == 90 and e.scenario.tiles[53 * MAP + 39] != 90  # it stays where it was

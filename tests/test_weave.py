"""Plain ground drawn by several tiles: the editor mixes them the way the original maps do.

Made-up rule: every third diagonal of plain land is a second texture (99), so that two of them never
lie side by side. The code under test learns that from the "original levels".
"""
import pytest

from test_terrain import LAND, original_level
from war1edit.archive import Archive
from war1edit.editor import Editor
from war1edit.install import find_data_war, original_levels
from war1edit.scenario import MAP, Scenario
from war1edit.terrain import Terrain

OTHER = 99


def two_textures():
    s = original_level()
    for i, tile in enumerate(s.tiles):
        if tile == LAND and (i % MAP + i // MAP) % 3 == 0:
            s.tiles[i] = OTHER
    return s


@pytest.fixture(scope="module")
def terrain():
    return Terrain.learn([two_textures()] * 3)


def side_by_side(s, tile):
    return [(i % MAP, i // MAP) for i, here in enumerate(s.tiles) if here == tile
            and ((i % MAP < MAP - 1 and s.tiles[i + 1] == tile) or (i < MAP * (MAP - 1) and s.tiles[i + MAP] == tile))]


def test_learns_the_textures_of_plain_land(terrain):
    assert terrain.land == LAND and terrain.textures[0] == [LAND, OTHER]


def test_weaving_mixes_textures_as_the_originals_do(terrain):
    s = Scenario.blank(117, 0, LAND)
    terrain.weave(s, [(x, y) for y in range(MAP) for x in range(MAP)])
    assert s.tiles.count(OTHER) > MAP * MAP // 5 and set(s.tiles) == {LAND, OTHER}
    assert side_by_side(s, OTHER) == []
    again = list(s.tiles)
    terrain.weave(s, [(x, y) for y in range(MAP) for x in range(MAP) if s.tiles[y * MAP + x] == OTHER])
    assert s.tiles == again  # only the everyday tile stands for "any texture"


def test_painted_land_goes_with_the_textures_around_it(terrain):
    s = two_textures()
    for y in range(20, 26):
        for x in range(30, 36):
            terrain.paint(s, x, y, "water")
    for y in range(20, 26):
        for x in range(30, 36):
            terrain.paint(s, x, y, "land")
    assert side_by_side(s, OTHER) == []
    assert OTHER in [s.tiles[y * MAP + x] for y in range(21, 25) for x in range(31, 35)]


def test_cleared_area_is_woven(terrain):
    e = Editor(two_textures(), terrain=terrain)
    e.clear_area(28, 18, 37, 27)
    assert side_by_side(e.scenario, OTHER) == []
    assert OTHER in [e.scenario.tiles[y * MAP + x] for y in range(18, 28) for x in range(28, 38)]
    assert e.undo() and e.scenario.tiles == two_textures().tiles


def test_one_texture_is_left_alone():
    terrain = Terrain.learn([original_level()] * 3)
    s = Scenario.blank(117, 0, LAND)
    terrain.weave(s, [(x, y) for y in range(MAP) for x in range(MAP)])
    assert set(s.tiles) == {LAND}


@pytest.fixture(scope="module")
def swamp(game_dir):
    levels = original_levels(Archive.from_bytes(find_data_war(game_dir).read_bytes()), 1)
    return levels, Terrain.learn(levels)


def test_swamp_earth_is_not_one_tile_repeated(swamp):
    terrain = swamp[1]
    assert len(terrain.textures[0]) == 4
    s = Scenario.blank(126, 1, terrain.land)
    terrain.weave(s, [(x, y) for y in range(MAP) for x in range(MAP)])
    assert set(s.tiles) == set(terrain.textures[0])
    assert max(s.tiles.count(tile) for tile in set(s.tiles)) < MAP * MAP * 0.4
    assert len(side_by_side(s, terrain.land)) < 0.6 * s.tiles.count(terrain.land)


def test_swamp_shades_have_all_their_textures(swamp):
    terrain = swamp[1]
    light, dark = (terrain.corners[tile][0] for tile in (209, 257))
    assert sorted(terrain.textures[light]) == [208, 209, 221, 222]  # the four of plain earth, lighter
    assert sorted(terrain.textures[dark]) == [256, 257, 266]
    assert sorted(terrain.textures[0]) == [102, 103, 107, 108]      # no stones or bones strewn about


def rewoven(terrain, levels, wanted):
    """Cells of the originals that hold a texture of plain land, each woven again among its own neighbours."""
    result = []
    for level in levels:
        for i, tile in enumerate(level.tiles):
            if tile in terrain.textures[0] and wanted(level, i):
                s = level
                kept, s.tiles[i] = s.tiles[i], terrain.land
                terrain.weave(s, [(i % MAP, i // MAP)])
                result.append(s.tiles[i])
                s.tiles[i] = kept
    return result


def test_earth_under_the_edge_of_a_swamp_wood_is_the_tile_the_originals_put_there(swamp):
    levels, terrain = swamp
    under = rewoven(terrain, levels, lambda s, i: i >= MAP and s.tiles[i - MAP] == 94)
    assert len(under) > 400 and under.count(103) > 0.9 * len(under)


def test_woven_textures_are_as_common_as_in_the_originals(swamp):
    levels, terrain = swamp
    earth = set(terrain.textures[0])

    def in_the_open(s, i):
        x, y = i % MAP, i // MAP
        return 0 < x < MAP - 1 and 0 < y < MAP - 1 and {s.tiles[i - 1], s.tiles[i + 1], s.tiles[i - MAP], s.tiles[i + MAP]} <= earth
    was = [s.tiles[i] for s in levels for i in range(MAP * MAP) if s.tiles[i] in earth and in_the_open(s, i)]
    now = rewoven(terrain, levels, in_the_open)
    for tile in earth:
        assert abs(now.count(tile) - was.count(tile)) < 0.07 * len(was)


def test_imported_land_is_woven(terrain):
    from test_export import FOOTPRINTS, FOREST_LOOKS
    from test_import import map_data
    from war1edit.import_pud import import_pud
    s, _ = import_pud(map_data(), two_textures(), terrain, FOOTPRINTS, FOREST_LOOKS)
    assert OTHER in s.tiles and side_by_side(s, OTHER) == []


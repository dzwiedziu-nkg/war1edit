"""Export of a Warcraft 1 scenario to a WarCraft II map, on the made-up tilesets of the terrain tests."""
import struct

import pytest
from PIL import Image

import test_cave
import test_terrain
from war1edit import pud
from war1edit.export import export_pud
from war1edit.scenario import GOLD_MINE, MAP, Scenario, Segment, Unit
from war1edit.terrain import Terrain

FOOTMAN, GRUNT, TOWN_HALL_1, TOWER_1 = 0, 1, 40, 38
FOOTPRINTS = {TOWN_HALL_1: (3, 3), GOLD_MINE: (3, 3), TOWER_1: (2, 2)}
GREEN, DARK_GREEN, LIGHT_GREEN, BROWN, GREY, RED = (20, 60, 10), (10, 40, 10), (40, 80, 10), (70, 45, 30), (65, 70, 66), (90, 25, 25)


class Pictures(dict):
    """Flat-coloured stand-ins for tile pictures: all that the export looks at is how bright or grey a ground is."""
    def __missing__(self, tile):
        return Image.new("RGB", (16, 16), (0, 0, 0))


FOREST_LOOKS = Pictures({test_terrain.LAND: Image.new("RGB", (16, 16), GREEN), test_terrain.DARK: Image.new("RGB", (16, 16), DARK_GREEN),
                         test_terrain.GLADE: Image.new("RGB", (16, 16), LIGHT_GREEN)})
CAVE_LOOKS = Pictures({test_cave.FLOOR: Image.new("RGB", (16, 16), BROWN), test_cave.PAVED: Image.new("RGB", (16, 16), GREY)})


@pytest.fixture(scope="module")
def forest():
    return Terrain.learn([test_terrain.original_level()] * 3)


@pytest.fixture(scope="module")
def cave():
    return Terrain.learn([test_cave.original_level(seed) for seed in (1, 2, 3)])


def scenario(terrain):
    s = Scenario.blank(117, 0, test_terrain.LAND)
    for x in range(12, 17):
        for y in range(4, 9):
            terrain.paint(s, x, y, "water")              # a lake: cells 12..16 x 4..8
    terrain.paint(s, 30, 6, "forest")                    # a clump of trees: cells 30..31 x 6..7
    for x in range(40, 44):
        for y in range(4, 8):
            terrain.paint(s, x, y, f"ground:{test_terrain.DARK}")
    for x in range(2, 9):
        terrain.paint(s, x, 20, "path")
    for x in range(20, 30):
        for y in range(16, 25):
            terrain.paint(s, x, y, "water")              # a wider lake: cells 20..29 x 16..24
    assert terrain.bridge(s, 22, 20, 27, 20)             # ... with a bridge over cells 22..27 x 19..21
    s.units = [Unit(5, 5, FOOTMAN, 0), Unit(50, 50, GRUNT, 1), Unit(9, 4, TOWN_HALL_1, 0), Unit(20, 40, GOLD_MINE, 4, 10000),
               Unit(51, 50, 99, 1)]
    s.walls = [Segment(30, 30, 33, 30, 0)]
    s.roads = [Segment(5, 40, 9, 40, 0)]
    s.gold, s.lumber = [1200, 3000, 0, 0, 0], [700, 800, 0, 0, 0]
    return s


def read(data):
    sections = pud.parse_pud(data)
    size = struct.unpack("<HH", sections["DIM "])[0]
    tiles = struct.unpack(f"<{size * size}H", sections["MTXM"])
    units = [struct.unpack_from("<HHBBH", sections["UNIT"], i) for i in range(0, len(sections["UNIT"]), 8)]
    return sections, size, tiles, units


def kinds(tiles, size, x, y):
    return set(pud.tile_corners(tiles[y * size + x]) or ("wall",))


def test_terrain_becomes_what_warcraft_2_has_nearest(forest):
    data, notes = export_pud(scenario(forest), forest, FOREST_LOOKS, FOOTPRINTS)
    sections, size, tiles, units = read(data)
    assert size == 64 and struct.unpack("<H", sections["ERA "])[0] == pud.ERA_FOREST
    assert kinds(tiles, size, 15, 6) == {pud.LIGHT_WATER} and kinds(tiles, size, 50, 20) == {pud.LIGHT_GRASS}
    assert kinds(tiles, size, 41, 5) == {pud.DARK_GRASS}
    # a clump of trees keeps its size: its four cells are half wood, as they are drawn in Warcraft 1
    assert all(kinds(tiles, size, x, y) == {pud.FOREST, pud.LIGHT_GRASS} for x in (30, 31) for y in (6, 7))
    assert kinds(tiles, size, 29, 6) == kinds(tiles, size, 32, 7) == {pud.LIGHT_GRASS}
    # a path is a thin line of bare earth, drawn along the upper edge of its cells
    assert kinds(tiles, size, 5, 20) == kinds(tiles, size, 5, 19) == {pud.LIGHT_COAST, pud.LIGHT_GRASS}
    assert kinds(tiles, size, 5, 21) == kinds(tiles, size, 5, 18) == kinds(tiles, size, 9, 20) == {pud.LIGHT_GRASS}
    assert kinds(tiles, size, 24, 20) == {pud.LIGHT_COAST}          # no bridges there: a ford to walk across
    assert kinds(tiles, size, 24, 17) == {pud.LIGHT_WATER}
    # water never touches grass in WarCraft II: there is coast between them, and every tile can be drawn
    assert all(pud.tile_corners(tile) or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
    assert pud.LIGHT_COAST in kinds(tiles, size, 17, 6) | kinds(tiles, size, 18, 6)
    assert notes == {"roads": 5, "bridges": 18, "dropped": 1, "moved": 0}


def test_units_players_and_walls(forest):
    s = scenario(forest)
    data, _ = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS)
    sections, size, tiles, units = read(data)
    assert (5, 5, pud.FOOTMAN, 0, 0) in units and (50, 50, pud.GRUNT, 1, 0) in units
    assert (9, 4, pud.TOWN_HALL, 0, 0) in units and (20, 40, pud.GOLD_MINE, 15, 4) in units
    starts = {(kind, player) for _, _, kind, player, _ in units if kind in (pud.HUMAN_START, pud.ORC_START)}
    assert starts == {(pud.HUMAN_START, 0), (pud.ORC_START, 1)}
    taken = [(x + dx, y + dy) for x, y, kind, _, _ in units for dx in range(pud.UNIT_SIZE.get(kind, (1, 1))[0])
             for dy in range(pud.UNIT_SIZE.get(kind, (1, 1))[1])]
    assert len(taken) == len(set(taken))                             # nothing stands on anything else
    # the town hall is 4x4 there and stood half in the lake: the ground under it is made fit to build on
    assert all(kinds(tiles, size, x, y) == {pud.LIGHT_GRASS} for x in range(9, 13) for y in range(4, 8))
    assert list(sections["OWNR"][:3]) == [pud.OWNR_PERSON, pud.OWNR_COMPUTER, pud.OWNR_NOBODY] and sections["OWNR"][15] == 2
    assert list(sections["SIDE"][:2]) == [pud.SIDE_HUMAN, pud.SIDE_ORC]
    assert struct.unpack("<16H", sections["SGLD"])[:2] == (1200, 3000) and struct.unpack("<16H", sections["SLBR"])[:2] == (700, 800)
    assert [tiles[30 * size + x] >> 8 for x in range(30, 34)] == [8] * 4  # a human wall, four pieces long
    assert kinds(tiles, size, 34, 30) == {pud.LIGHT_GRASS}


def test_what_does_not_fit_is_moved_and_counted(forest):
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(12, 10, FOOTMAN, 0), Unit(10, 10, TOWN_HALL_1, 0), Unit(13, 13, TOWER_1, 1)]  # the hall is 4x4 there
    s.walls = [Segment(8, 11, 16, 11, 0)]
    s.objectives = "x" * 39
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS)
    sections, size, tiles, units = read(data)
    assert (10, 10, pud.TOWN_HALL, 0, 0) in units            # buildings are placed first and stay where they stood
    assert (12, 10, pud.FOOTMAN, 0, 0) not in units and notes == {"roads": 0, "bridges": 0, "dropped": 0, "moved": 2}
    assert sum(kind == pud.FOOTMAN for _, _, kind, _, _ in units) == 1 and sum(kind == pud.MAGE_TOWER for _, _, kind, _, _ in units) == 1
    # the wall runs up to the hall on both sides and does not go through it
    assert [tiles[11 * size + x] >> 8 == 8 or tiles[11 * size + x] >> 4 == 9 for x in range(8, 17)] == [True, True] + [False] * 4 + [True] * 3
    assert len(sections["DESC"]) == 32 and sections["DESC"].endswith(b"\0")


def test_twice_the_size_keeps_every_place_and_gives_shores_room(forest):
    s = scenario(forest)
    data, _ = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=2)
    sections, size, tiles, units = read(data)
    assert size == 128 and len(tiles) == 128 * 128
    assert (10, 10, pud.FOOTMAN, 0, 0) in units and (19, 9, pud.TOWN_HALL, 0, 0) in units  # the hall centred on its old site
    assert (41, 81, pud.GOLD_MINE, 15, 4) in units
    assert kinds(tiles, size, 29, 13) == {pud.LIGHT_WATER} and kinds(tiles, size, 100, 40) == {pud.LIGHT_GRASS}
    assert [tiles[60 * size + x] >> 8 for x in range(60, 67)] == [8] * 7 and kinds(tiles, size, 67, 60) == {pud.LIGHT_GRASS}
    # the path (cells 2..8 of row 20) runs through the middle of its doubled cells, one corner wide
    assert all(kinds(tiles, size, x, y) == {pud.LIGHT_COAST, pud.LIGHT_GRASS} for x in range(5, 17) for y in (40, 41))
    assert all(kinds(tiles, size, x, y) == {pud.LIGHT_GRASS} for x in range(5, 17) for y in (39, 42))
    assert all(pud.tile_corners(tile) or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
    # the lake keeps its place and size: cells 12..16 became 24..33, the coast lies outside it
    small = read(export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS)[0])[2]
    water = lambda tiles, size: sum(pud.tile_corners(tile) == (pud.LIGHT_WATER,) * 4 for tile in tiles) / size ** 2
    assert water(tiles, 128) > water(small, 64) > 0


def test_a_dungeon_becomes_wasteland_rock(cave):
    s = test_cave.blank()
    test_cave.room(cave, s, 8, 8, 12, 8)
    test_cave.room(cave, s, 11, 11, 4, 3, f"ground:{test_cave.PAVED}")
    data, _ = export_pud(s, cave, CAVE_LOOKS, FOOTPRINTS)
    sections, size, tiles, units = read(data)
    assert struct.unpack("<H", sections["ERA "])[0] == pud.ERA_WASTELAND
    assert kinds(tiles, size, 40, 40) == {pud.MOUNTAINS} and kinds(tiles, size, 17, 14) == {pud.LIGHT_COAST}
    assert kinds(tiles, size, 12, 12) == {pud.LIGHT_GRASS}
    assert units == [(8, 8, pud.HUMAN_START, 0, 0)]  # nobody lives here yet; the player starts on open floor, not in rock


def test_anything_at_all_can_be_exported(forest):
    import random
    rng = random.Random(5)
    s = Scenario.blank(118, 0, test_terrain.LAND)
    paintable = [kind for kind in forest.kinds if kind != "bridge"]
    for _ in range(400):
        forest.paint(s, rng.randrange(MAP), rng.randrange(MAP), rng.choice(paintable))
    s.units = [Unit(rng.randrange(MAP), rng.randrange(MAP), rng.choice((0, 1, 2, 3, 32, 35, 40, 41, 48, GOLD_MINE)), rng.randrange(5), 5000)
               for _ in range(120)]
    s.walls = [Segment(60, 60, 63, 63, 1)]
    for scale in (1, 2):
        data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=scale)
        sections, size, tiles, units = read(data)
        assert all(pud.tile_corners(tile) or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
        taken = [(x + dx, y + dy) for x, y, kind, _, _ in units for dx in range(pud.UNIT_SIZE.get(kind, (1, 1))[0])
                 for dy in range(pud.UNIT_SIZE.get(kind, (1, 1))[1])]
        assert len(taken) == len(set(taken)) and all(0 <= x < size and 0 <= y < size for x, y in taken)
        assert sections["SIDE"][0] == pud.SIDE_ORC  # slot 118 is an orc mission, so the player is an orc

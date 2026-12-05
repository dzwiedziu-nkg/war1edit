"""Export of a Warcraft 1 scenario to a WarCraft II map, on the made-up tilesets of the terrain tests."""
import struct

import pytest
from PIL import Image

import test_cave
import test_terrain
from war1edit import pud
from war1edit.export import _bases, export_pud
from war1edit.scenario import GOLD_MINE, MAP, Scenario, Segment, Unit
from war1edit.terrain import Terrain

FOOTMAN, GRUNT, PEASANT_1, TOWN_HALL_1, TOWER_1, FARM_1, PIG_FARM_1, BARRACKS_1, GREAT_HALL_1 = 0, 1, 2, 40, 38, 32, 33, 34, 41
FOOTPRINTS = {TOWN_HALL_1: (3, 3), GOLD_MINE: (3, 3), TOWER_1: (2, 2), FARM_1: (2, 2), PIG_FARM_1: (2, 2),
              BARRACKS_1: (3, 3), GREAT_HALL_1: (3, 3)}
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
    assert all(pud.tile_corners(tile) or tile in pud.RUBBLE_TILES or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
    assert pud.LIGHT_COAST in kinds(tiles, size, 17, 6) | kinds(tiles, size, 18, 6)
    assert notes == {"roads": 0, "bridges": 18, "dropped": 1, "moved": 0}


@pytest.mark.parametrize("scale", [1, 2])
def test_roads_become_walkable_wall_rubble(forest, scale):
    s = scenario(forest)
    s.roads.extend([Segment(9, 40, 9, 40, 1), Segment(5, 5, 5, 5, 0), Segment(30, 30, 30, 30, 0),
                    Segment(15, 6, 15, 6, 0), Segment(10, 5, 10, 5, 0), Segment(9, 4, 9, 4, 0)])
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale)
    sections, size, tiles, units = read(data)
    open_cells = {(5, 5)} | {(x, 40) for x in range(5, 10)}
    expected = {(x * scale + dx, y * scale + dy) for x, y in open_cells for dy in range(scale) for dx in range(scale)}
    if scale == 2:  # (9,4) becomes a square with just one corner under the town hall
        expected.update({(18, 8), (19, 8), (18, 9)})
    assert {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES} == expected
    for x, y in expected:
        i = y * size + x
        assert struct.unpack_from("<H", sections["SQM "], 2 * i) == (0x0001,)
        assert struct.unpack_from("<H", sections["REGM"], 2 * i) == (0x4000,)
        assert pud.wall_side(tiles[i]) is None
    assert (5 * scale, 5 * scale, pud.FOOTMAN, 0, 0) in units
    assert notes["roads"] == (4 if scale == 1 else 3)  # only wholly hidden original cells count
    if scale == 1:
        assert tiles[5 * size + 5] == 0x0094
        road = tiles[40 * size + 5:40 * size + 10]
        assert road[0] == 0x0814 and road[-1] == 0x0874
        assert set(road[1:-1]) <= {0x0896, 0x0897}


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
    assert all(pud.tile_corners(tile) or tile in pud.RUBBLE_TILES or pud.tile_movement_action(tile)[1] == 0xFFFB for tile in tiles)
    # the lake keeps its place and size: cells 12..16 became 24..33, the coast lies outside it
    small = read(export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS)[0])[2]
    water = lambda tiles, size: sum(pud.tile_corners(tile) == (pud.LIGHT_WATER,) * 4 for tile in tiles) / size ** 2
    assert water(tiles, 128) > water(small, 64) > 0


def two_bases():
    """A human base around a town hall (buildings a road apart, as in the originals), an orc one, a lone farm."""
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(20, 20, TOWN_HALL_1, 0), Unit(24, 20, FARM_1, 0), Unit(24, 23, FARM_1, 0), Unit(20, 24, BARRACKS_1, 0),
               Unit(17, 20, TOWER_1, 0), Unit(20, 15, GOLD_MINE, 4, 20000), Unit(23, 22, PEASANT_1, 0),
               Unit(40, 10, GREAT_HALL_1, 1), Unit(44, 10, PIG_FARM_1, 1), Unit(50, 50, FARM_1, 0)]
    return s


def placed(units):
    return {(kind, player): [(x, y) for x, y, k, p, _ in units if (k, p) == (kind, player)] for _, _, kind, player, _ in units}


def test_buildings_a_road_and_a_cell_apart_are_still_one_base():
    """The capitals of both last missions have parts three cells apart; no two bases of one player are that close."""
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(10, 10, FARM_1, 0), Unit(13, 10, FARM_1, 0), Unit(18, 10, FARM_1, 0), Unit(21, 10, FARM_1, 0),
               Unit(40, 10, FARM_1, 0), Unit(43, 10, FARM_1, 0)]  # seven cells further on: another base
    assert sorted(sorted(base) for base, _, _ in _bases(s, FOOTPRINTS, ())) == [[0, 1, 2, 3], [4, 5]]


def test_touching_walls_stay_with_their_owners_bases():
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(10, 10, FARM_1, 0), Unit(13, 10, FARM_1, 0),
               Unit(17, 10, PIG_FARM_1, 1), Unit(20, 10, PIG_FARM_1, 1)]
    s.walls = [Segment(10, 9, 15, 9, 0), Segment(16, 9, 21, 9, 1)]
    walls = {s.units[base[0]].player: cells for base, cells, _ in _bases(s, FOOTPRINTS, set())}
    assert walls == {0: {(x, 9) for x in range(10, 16)}, 1: {(x, 9) for x in range(16, 22)}}


def test_a_base_can_keep_its_own_size_on_the_bigger_map(forest):
    s = two_bases()
    spread = placed(read(export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=2)[0])[3])
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=2, compact_bases=True)
    sections, size, tiles, units = read(data)
    taken = [(x + dx, y + dy) for x, y, kind, _, _ in units for dx in range(pud.UNIT_SIZE.get(kind, (1, 1))[0])
             for dy in range(pud.UNIT_SIZE.get(kind, (1, 1))[1])]
    assert len(taken) == len(set(taken)) and notes["dropped"] == 0
    at = placed(units)
    (hx, hy), = at[pud.TOWN_HALL, 0]
    (tx, ty), = at[pud.MAGE_TOWER, 0]
    (bx, by), = at[pud.HUMAN_BARRACKS, 0]
    (mx, my), = at[pud.GOLD_MINE, 15]
    farms = sorted(at[pud.FARM, 0])
    assert farms[-1] == spread[pud.FARM, 0][-1] == (101, 101)  # a farm on its own is no base: it moves like everything else
    # the base keeps its layout and the gaps between its buildings, with no room opening up between them
    assert tx + 3 <= hx <= tx + 5 and hy - 1 <= ty <= hy + 1                       # tower to the west
    assert all(hx + 4 <= fx <= hx + 6 for fx, _ in farms[:2]) and farms[0][1] < farms[1][1]  # two farms to the east
    assert hy + 4 <= by <= hy + 6 and abs(bx - hx) <= 1                            # barracks to the south
    assert my + 3 <= hy <= my + 5 and abs(mx - hx) <= 1                            # and the mine to the north
    assert abs((hx + 2) - 43) <= 2 and abs((hy + 2) - 42) <= 3  # around the middle of where the base stood (21.5, 21) x 2
    (px, py), = at[pud.PEASANT, 0]
    assert hx + 4 <= px < farms[0][0] and hy <= py < by  # the peasant moved along with his base: still on the road between
    spread_hall, = spread[pud.TOWN_HALL, 0]
    spread_farm = spread[pud.FARM, 0][0]
    assert spread_farm[0] - spread_hall[0] > farms[0][0] - hx  # without the option the base is spread out, as before
    (gx, _), = at[pud.GREAT_HALL, 1]
    (ox, _), = at[pud.PIG_FARM, 1]
    assert gx + 4 <= ox <= gx + 6  # the orc base keeps its size too


def compact_and_spread(forest, s):
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=2, compact_bases=True)
    spread = read(export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, scale=2)[0])
    return read(data), notes, spread


def overlap_free(units):
    taken = [(x + dx, y + dy) for x, y, kind, _, _ in units for dx in range(pud.UNIT_SIZE.get(kind, (1, 1))[0])
             for dy in range(pud.UNIT_SIZE.get(kind, (1, 1))[1])]
    return len(taken) == len(set(taken))


def test_buildings_touching_each_other_get_just_enough_room(forest):
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(10 + 2 * k, 10, TOWER_1, 0) for k in range(4)]  # four towers wall to wall; mage towers are bigger
    s.roads = [Segment(10, 9, 17, 9, 0)]
    (_, size, tiles, units), notes, (_, _, _, spread) = compact_and_spread(forest, s)
    xs = sorted(x for x, _, kind, _, _ in units if kind == pud.MAGE_TOWER)
    assert overlap_free(units) and notes["moved"] == 0
    assert all(b - a == 3 for a, b in zip(xs, xs[1:]))  # side by side, no gaps
    assert {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES} == {(x, 19) for x in range(22, 34)}
    assert xs[-1] - xs[0] < max(x for x, _, k, _, _ in spread if k == pud.MAGE_TOWER) - min(x for x, _, k, _, _ in spread if k == pud.MAGE_TOWER)


def test_a_base_never_crowds_out_what_stands_around_it(forest):
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(x, y, TOWER_1, 0) for x in (10, 13, 16) for y in (10, 13, 16) if (x, y) != (13, 13)]
    s.units += [Unit(13, 13, GREAT_HALL_1, 1), Unit(13, 18, PIG_FARM_1, 1)]  # in the middle of the ring, and below it
    s.walls = [Segment(8, 8, 20, 8, 0)]                                    # and a wall along the top
    (_, size, tiles, units), notes, (_, _, spread_tiles, _) = compact_and_spread(forest, s)
    assert notes["dropped"] == 0 and overlap_free(units)
    assert {(kind, player) for _, _, kind, player, _ in units} >= {(pud.GREAT_HALL, 1), (pud.ORC_START, 1), (pud.HUMAN_START, 0)}
    wall = sorted((i % size, i // size) for i, tile in enumerate(tiles) if pud.tile_movement_action(tile)[1] == 0xFFFB)
    xs, ys = [x for x, _ in wall], {y for _, y in wall}
    assert len(ys) == 1 and xs == list(range(xs[0], xs[0] + len(xs))) and len(xs) >= 13  # the wall came along, unbroken


def test_nobody_is_put_into_water_and_mines_join_only_near_bases(forest):
    s = Scenario.blank(117, 0, test_terrain.LAND)
    for x in range(12, 16):
        for y in range(18, 22):
            forest.paint(s, x, y, "water")
    s.units = [Unit(x, x, FARM_1, 0) for x in (10, 14, 18, 22)] + [Unit(10, 22, PEASANT_1, 0)]
    s.units += [Unit(30, 40, FARM_1, 0), Unit(34, 40, FARM_1, 0), Unit(39, 40, GOLD_MINE, 4, 5000), Unit(46, 40, GOLD_MINE, 4, 5000)]
    s.units += [Unit(32, 43, 99, 0)]  # a unit the export does not know: it changes nothing
    (_, size, tiles, units), notes, (_, _, _, spread) = compact_and_spread(forest, s)
    (px, py), = [(x, y) for x, y, kind, _, _ in units if kind == pud.PEASANT]
    assert kinds(tiles, size, px, py) == {pud.LIGHT_GRASS}
    far = lambda units: [(x, y) for x, y, kind, _, _ in units if kind == pud.GOLD_MINE and x > 85]
    assert far(units) == far(spread) == [(93, 81)]  # the mine seven cells further on stays out of the base


def walled_base():
    """A town with a wall around it two cells out, a gate in the south wall, soldiers inside and one outside."""
    s = Scenario.blank(117, 0, test_terrain.LAND)
    s.units = [Unit(20, 20, TOWN_HALL_1, 0), Unit(24, 20, FARM_1, 0), Unit(20, 24, BARRACKS_1, 0), Unit(24, 23, FARM_1, 0),
               Unit(18, 19, FOOTMAN, 0), Unit(26, 26, FOOTMAN, 0), Unit(22, 32, FOOTMAN, 0)]
    s.walls = [Segment(16, 17, 28, 17, 0), Segment(16, 18, 16, 29, 0), Segment(28, 18, 28, 29, 0),
               Segment(16, 29, 21, 29, 0), Segment(23, 29, 28, 29, 0)]
    return s


def test_the_wall_around_a_base_and_the_soldiers_inside_come_along(forest):
    s = walled_base()
    (sections, size, tiles, units), notes, (_, _, spread_tiles, spread) = compact_and_spread(forest, s)
    wall = {(i % size, i // size) for i, tile in enumerate(tiles) if pud.tile_movement_action(tile)[1] == 0xFFFB}
    spread_wall = {(i % size, i // size) for i, tile in enumerate(spread_tiles) if pud.tile_movement_action(tile)[1] == 0xFFFB}
    box = lambda cells: (min(x for x, _ in cells), min(y for _, y in cells), max(x for x, _ in cells), max(y for _, y in cells))
    x0, y0, x1, y1 = box(wall)
    assert x1 - x0 < box(spread_wall)[2] - box(spread_wall)[0]  # the ring is drawn in with its base
    buildings = [(x, y, kind) for x, y, kind, _, _ in units if kind in (pud.TOWN_HALL, pud.FARM, pud.HUMAN_BARRACKS)]
    soldiers = [(x, y) for x, y, kind, _, _ in units if kind == pud.FOOTMAN]
    inside = lambda x, y: x0 < x < x1 and y0 < y < y1
    assert all(inside(x, y) for x, y, _ in buildings) and sum(inside(x, y) for x, y in soldiers) == 2
    assert not wall & {cell for x, y, kind, _, _ in units for cell in
                       ((x + dx, y + dy) for dx in range(pud.UNIT_SIZE[kind][0]) for dy in range(pud.UNIT_SIZE[kind][1]))}
    # still a closed ring with one gate in the south side: walk round it from the north-west corner
    assert all((x, y0) in wall for x in range(x0, x1 + 1)) and all((x0, y) in wall and (x1, y) in wall for y in range(y0, y1 + 1))
    assert 1 <= sum((x, y1) not in wall for x in range(x0, x1 + 1)) <= 3
    assert notes["dropped"] == 0 and overlap_free(units)


def test_roads_follow_the_compacted_base_and_stop_at_buildings(forest):
    s = walled_base()
    s.roads = [Segment(16, 19, 23, 19, 0), Segment(20, 20, 21, 20, 0), Segment(45, 50, 45, 50, 0)]
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, 2, compact_bases=True)
    _, size, tiles, units = read(data)
    # The road starts at the west wall, passes under a footman, then runs just north of the town hall.
    expected = {(x, 42) for x in range(40, 47)} | {(x, y) for x in (90, 91) for y in (100, 101)}
    assert {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES} == expected
    assert (41, 42, pud.FOOTMAN, 0, 0) in units and pud.wall_side(tiles[42 * size + 39]) == pud.SIDE_HUMAN
    assert notes["roads"] == 3  # one original cell in the wall and two under the hall


@pytest.mark.parametrize("brush,blocked", [("water", pud.LIGHT_WATER), ("forest", pud.FOREST), ("rock", pud.MOUNTAINS)])
def test_compacting_a_road_preserves_impassable_ground(forest, cave, brush, blocked):
    terrain, looks = (cave, CAVE_LOOKS) if brush == "rock" else (forest, FOREST_LOOKS)
    s = Scenario.blank(123, 2, cave.land) if brush == "rock" else Scenario.blank(117, 0, forest.land)
    s.units = [Unit(20, 20, FARM_1, 0), Unit(24, 20, FARM_1, 0)]
    s.walls = [Segment(5, 18, 26, 18, 0)]
    s.roads = [Segment(5, 21, 5, 21, 0)]  # moves onto (28,42), the very corner of the wood or rock
    for y in range(21, 25):
        for x in range(14, 17):
            terrain.paint(s, x, y, brush)
    data, notes = export_pud(s, terrain, looks, FOOTPRINTS, 2, compact_bases=True)
    _, size, tiles, _ = read(data)
    corners = pud.tile_corners(tiles[42 * size + 28])
    assert corners and corners.count(blocked) == (4 if brush == "water" else 1)
    assert pud.RUBBLE_TILES.isdisjoint(tiles) and notes["roads"] == 1


def road_reaches(rubble, start, end, steps):
    reached = {start} & rubble
    for _ in range(steps):
        reached |= {(x + dx, y + dy) for x, y in reached for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} & rubble
    return end in reached


@pytest.mark.parametrize("barrier", ["forest", "wall"])
def test_road_leaving_a_compacted_gate(forest, barrier):
    s = walled_base()
    s.roads = [Segment(22, 29, 22, 30, 0)]
    if barrier == "forest":
        forest.paint(s, 22, 27, "forest")  # a clump between the moved gate and the road outside
    else:
        s.walls.append(Segment(0, 28, 63, 28, 1))
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, 2, compact_bases=True)
    _, size, tiles, _ = read(data)
    rubble = {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES}
    gate, outside = (45, 52), {(x, y) for x in (44, 45) for y in (60, 61)}
    assert notes["roads"] == 0 and {gate} | outside <= rubble
    if barrier == "forest":
        assert all(pud.FOREST in kinds(tiles, size, x, y) for x in range(44, 47) for y in range(54, 57))
        assert road_reaches(rubble, gate, (44, 60), 11)
    else:
        assert rubble == {gate} | outside


def test_road_between_two_compacted_bases(forest):
    s = Scenario.blank(117, 0, forest.land)
    s.units = [Unit(10, 10, FARM_1, 0), Unit(13, 10, FARM_1, 0),
               Unit(17, 10, PIG_FARM_1, 1), Unit(20, 10, PIG_FARM_1, 1)]
    s.roads = [Segment(15, 9, 16, 9, 0)]  # one cell belongs to each base
    data, notes = export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS, 2, compact_bases=True)
    _, size, tiles, _ = read(data)
    assert {(i % size, i // size) for i, t in enumerate(tiles) if t in pud.RUBBLE_TILES} == {(x, 20) for x in range(28, 37)}
    assert notes["roads"] == 0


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


def test_the_scenarios_own_races_and_passive_owners_go_to_warcraft_2(forest):
    s = scenario(forest)
    s.races, s.controllers = [1, 0], [2, 1, 1]  # the player leads orcs, player 1 has no strategy
    sections, _, _, units = read(export_pud(s, forest, FOREST_LOOKS, FOOTPRINTS)[0])
    assert list(sections["SIDE"][:2]) == [pud.SIDE_ORC, pud.SIDE_HUMAN]
    assert list(sections["OWNR"][:2]) == [pud.OWNR_PERSON, pud.OWNR_PASSIVE_COMPUTER]
    starts = {(kind, player) for _, _, kind, player, _ in units if kind in (pud.HUMAN_START, pud.ORC_START)}
    assert starts == {(pud.ORC_START, 0), (pud.HUMAN_START, 1)}

"""WarCraft II import on the terrain tests' made-up tilesets."""
import os
from dataclasses import replace
from pathlib import Path

import pytest

import test_cave
import test_terrain
from test_export import CAVE_LOOKS, FOOTPRINTS, FOREST_LOOKS, scenario
from war1edit import pud
from war1edit.export import export_pud
from war1edit.gfx import Assets
from war1edit.import_pud import import_pud, pud_tileset
from war1edit.install import check, original_levels
from war1edit.scenario import GOLD_MAX, GOLD_MINE, MAP, Scenario, Unit, expand
from war1edit.terrain import Terrain


@pytest.fixture(scope="module")
def forest():
    return Terrain.learn([test_terrain.original_level()] * 3)


@pytest.fixture(scope="module")
def cave():
    return Terrain.learn([test_cave.original_level(i) for i in (1, 2, 3)])


def solid(kind):
    return pud.terrain_tiles([[kind, kind], [kind, kind]])[0]


def map_data(size=MAP, era=pud.ERA_FOREST, tiles=None, units=(), players=None):
    return pud.build_pud(size=size, era=era, description="Test map",
                         tiles=tiles if tiles is not None else [solid(pud.LIGHT_GRASS)] * size ** 2,
                         units=units, players=players or {})


def test_ground_woods_and_walls(forest):
    grid = [[pud.LIGHT_GRASS] * (MAP + 1) for _ in range(MAP + 1)]
    for x0, kind in ((0, pud.DARK_WATER), (10, pud.LIGHT_WATER), (18, pud.LIGHT_COAST), (24, pud.DARK_COAST),
                     (32, pud.DARK_GRASS), (42, pud.FOREST), (55, pud.MOUNTAINS)):
        for y in range(10, 18):
            grid[y][x0:x0 + 6] = [kind] * 6
    tiles = pud.terrain_tiles(pud.legalize(grid))
    human = {(1, 4), (2, 4), (3, 4), (6, 6)}
    orc = {(8, 4), (9, 4), (10, 4)}
    for (x, y), tile in (pud.wall_tiles(human, False) | pud.wall_tiles(orc, True)).items():
        tiles[y * MAP + x] = tile
    players = {0: pud.PudPlayer(pud.OWNR_COMPUTER, pud.SIDE_ORC), 5: pud.PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN)}
    template = test_terrain.original_level()
    template.objectives = template.briefing = "Old text"
    template.allowed = 42
    before = template.to_json()
    s, notes = import_pud(map_data(tiles=tiles, players=players), template, forest, FOOTPRINTS, FOREST_LOOKS)
    assert template.to_json() == before and s.allowed == 42 and (s.objectives, s.briefing) == ("", "")
    assert not any(notes.values())
    assert s.tiles[14 * MAP + 2] == s.tiles[14 * MAP + 12] == test_terrain.WATER
    assert all(s.tiles[14 * MAP + x] == test_terrain.LAND for x in (20, 26, 39))
    assert s.tiles[14 * MAP + 34] == test_terrain.DARK
    assert {(44, 14), (57, 14)} <= test_terrain.wood_cells(s)
    assert test_terrain.woods_drawn_right(s) and test_terrain.seams_fit(forest, s)
    assert expand(s.walls) == {**dict.fromkeys(human, 0), **dict.fromkeys(orc, 1)}
    assert s.roads == []


@pytest.mark.parametrize("size", [32, 64, 96, 128])
def test_sizes_keep_units_and_walls_with_their_terrain(forest, size):
    tiles = [solid(pud.LIGHT_COAST)] * size ** 2
    for y in range(size // 4, size // 2):
        for x in range(size // 4, size // 2):
            tiles[y * size + x] = solid(pud.LIGHT_WATER)
    tiles[0] = pud.wall_tiles({(0, 0)}, False)[0, 0]
    players = {5: pud.PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN)}
    units = [pud.PudUnit(size - 1, size - 1, pud.FOOTMAN, 5)]
    data = map_data(size, pud.ERA_WINTER, tiles, units, players)
    s, _ = import_pud(data, test_terrain.blank(), forest, FOOTPRINTS)
    first, last = (16, 47) if size == 32 else (0, 63)
    assert expand(s.walls) == {(first, first): 0} and s.units == [Unit(last, last, 0, 0)]
    assert s.tiles[27 * MAP + 27] == test_terrain.WATER and s.tiles[34 * MAP + 34] == test_terrain.LAND
    assert test_terrain.seams_fit(forest, s)


def test_128_votes_over_all_sixteen_corners(forest):
    size = 128
    tiles = [solid(pud.LIGHT_GRASS)] * size ** 2
    # Three coast tiles have two water corners each. With a solid deep-water tile that makes
    # ten water corners to six dry ones, even though no individual shade has ten votes.
    half = pud.terrain_tiles([[pud.LIGHT_COAST, pud.LIGHT_WATER], [pud.LIGHT_COAST, pud.LIGHT_WATER]])[0]
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        tiles[(20 + dy) * size + 30 + dx] = half if dx * dy == 0 else solid(pud.DARK_WATER)
    s, _ = import_pud(map_data(size, tiles=tiles), test_terrain.blank(), forest, FOOTPRINTS)
    assert s.tiles[10 * MAP + 15] == test_terrain.WATER and test_terrain.seams_fit(forest, s)


def test_grass_without_inner_corner_tiles_leaves_woods_intact(forest):
    dark = forest.corners[test_terrain.DARK][0]
    terrain = replace(forest, plain={q: choices for q, choices in forest.plain.items()
                                     if not (q.count(dark) == 3 and 0 in q)})
    tiles = [solid(pud.LIGHT_GRASS)] * MAP ** 2
    for x in range(20, 31):
        tiles[(50 - x) * MAP + x] = solid(pud.DARK_GRASS)
    for y in (20, 21):
        for x in (24, 25):
            tiles[y * MAP + x] = solid(pud.FOREST)
    s, _ = import_pud(map_data(tiles=tiles), test_terrain.blank(), terrain, FOOTPRINTS)
    assert test_terrain.wood_cells(s) == {(x, y) for x in (24, 25) for y in (20, 21)}
    assert test_terrain.woods_drawn_right(s) and test_terrain.seams_fit(terrain, s)


def test_dungeon_rock_and_floor(cave):
    tiles = [solid(pud.MOUNTAINS)] * MAP ** 2
    for y in range(10, 22):
        for x in range(6, 30):
            tiles[y * MAP + x] = solid(pud.LIGHT_COAST)
    for y in (15, 16):
        for x in (13, 14):
            tiles[y * MAP + x] = solid(pud.MOUNTAINS)
    data = map_data(era=pud.ERA_WASTELAND, tiles=tiles)
    s, _ = import_pud(data, test_cave.blank(), cave, FOOTPRINTS)
    assert test_cave.cave_drawn_right(s)
    assert s.tiles[15 * MAP + 10] == test_cave.FLOOR and s.tiles[45 * MAP + 45] == test_cave.ROCK
    assert all(test_cave.is_rock(s, x, y) for x in (13, 14) for y in (15, 16))


def test_players_units_and_resources(forest):
    players = {i: pud.PudPlayer(pud.OWNR_PERSON if i == 7 else pud.OWNR_COMPUTER,
                                pud.SIDE_ORC, 100 + i, 500 - i) for i in (0, 2, 3, 4, 7)}
    units = [pud.PudUnit(45, 28, pud.ORC_START, 7), pud.PudUnit(3, 3, pud.HUMAN_START, 2),
             pud.PudUnit(9, 4, pud.PEASANT, 7), pud.PudUnit(7, 5, pud.OGRE, 0),
             pud.PudUnit(10, 5, pud.SKELETON, 2), pud.PudUnit(15, 5, pud.DAEMON, 3),
             pud.PudUnit(5, 6, pud.PEON, 4), pud.PudUnit(18, 8, pud.GOBLIN_SAPPER, 0),
             pud.PudUnit(22, 8, pud.OIL_PATCH, 15), pud.PudUnit(25, 30, pud.GOLD_MINE, 15, 5),
             pud.PudUnit(10, 12, pud.GOLD_MINE, 15, 255), pud.PudUnit(3, 4, pud.GRUNT, 15)]
    s, notes = import_pud(map_data(players=players, units=units), test_terrain.blank(), forest, FOOTPRINTS)
    assert sorted((u.type, u.player) for u in s.units) == sorted([(2, 0), (7, 1), (27, 2), (28, 3), (50, 4), (50, 4), (1, 4)])
    assert s.camera == (38, 23)
    assert s.gold == [107, 100, 102, 103, 0] and s.lumber == [493, 500, 498, 497, 0]
    assert [u.gold for u in s.units if u.type == GOLD_MINE] == [12500, GOLD_MAX]
    assert notes == {"players": 1, "dropped": 3, "moved": 0, "mines": 1, "terrain": 0, "over_limit": 0}
    s.validate()


def test_import_keeps_units_over_the_game_limit(forest):
    units = [pud.PudUnit(i % MAP, i // MAP, pud.FOOTMAN, 5) for i in range(207)]
    data = map_data(units=units, players={5: pud.PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN)})
    s, notes = import_pud(data, test_terrain.blank(), forest, FOOTPRINTS)
    assert notes["over_limit"] == 7 and notes["dropped"] == 0
    assert len(Scenario.from_bytes(s.to_json().encode()).units) == 207


def test_shrinking_makes_room_for_footprints(forest):
    units = [pud.PudUnit(x, 123, pud.HUMAN_BARRACKS, 5) for x in (122, 125)]
    units.append(pud.PudUnit(124, 126, pud.FOOTMAN, 5))
    data = map_data(128, units=units, players={5: pud.PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN)})
    s, notes = import_pud(data, test_terrain.blank(), forest, FOOTPRINTS)
    assert len(s.units) == 3 and notes["moved"] and not check(s, FOOTPRINTS)


@pytest.mark.parametrize("scale", [1, 2])
def test_round_trip(forest, scale):
    original = scenario(forest)
    data, _ = export_pud(original, forest, FOREST_LOOKS, FOOTPRINTS, scale)
    s, notes = import_pud(data, original, forest, FOOTPRINTS, FOREST_LOOKS)
    assert sorted((u.type, u.player, u.gold) for u in s.units) == sorted(
        (u.type, u.player, u.gold) for u in original.units if u.type != 99)
    assert s.tiles[6 * MAP + 15] == test_terrain.WATER and s.tiles[5 * MAP + 41] == test_terrain.DARK
    assert (30, 6) in test_terrain.wood_cells(s)
    assert test_terrain.woods_drawn_right(s) and test_terrain.seams_fit(forest, s)
    assert expand(s.walls) == expand(original.walls) and not notes["dropped"]


def test_rejects_bad_files_and_wrong_slot(forest):
    data = map_data(era=pud.ERA_SWAMP)
    assert pud_tileset(data) == 1
    for bad in (b"not a map", data[:-5], data):
        with pytest.raises(pud.PudError):
            import_pud(bad, test_terrain.blank(), forest, FOOTPRINTS)


def test_real_maps(forest, cave, request):
    folder = os.environ.get("WAR1EDIT_WAR2_MAPS")
    if not folder:
        pytest.skip("set WAR1EDIT_WAR2_MAPS to test real maps")
    files = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() == ".pud")
    assert files
    tilesets = [(forest, FOREST_LOOKS, FOOTPRINTS), (forest, FOREST_LOOKS, FOOTPRINTS), (cave, CAVE_LOOKS, FOOTPRINTS)]
    game = os.environ.get("WAR1EDIT_GAME")
    if game and Path(game).is_dir():
        archive = request.getfixturevalue("game_archive")
        for tileset in range(3):
            levels = original_levels(archive, tileset)
            assets = Assets.load(archive, archive.get(levels[0].slot))
            tilesets[tileset] = Terrain.learn(levels), assets.tiles, assets.footprints
    for path in files:
        data = path.read_bytes()
        tileset = pud_tileset(data)
        terrain, tiles, footprints = tilesets[tileset]
        template = Scenario.blank(117, tileset, terrain.land)
        s, _ = import_pud(data, template, terrain, footprints, tiles)
        s.validate()
        assert test_terrain.seams_fit(terrain, s), path
        if terrain is forest:
            assert test_terrain.woods_drawn_right(s), path

"""Export of a scenario to a WarCraft II map (.pud). A translation, not a copy: the two games differ.

What has no twin there becomes the nearest thing: a bridge is a ford of bare earth, a path a thin line
of it, roads are left out, a wolf raider is an ogre. WarCraft II draws terrain by tile corners and never
lets water touch grass, so shores get a band of coast; on a map twice the size (128x128) that band
is as wide as one Warcraft 1 cell, and buildings, which are often bigger there, have room.
"""
from collections import Counter

from . import pud
from .gfx import brightness, special_look
from .level import slot_race
from .scenario import GOLD_MINE, MAP, PLAYERS, Scenario, expand
from .terrain import BRIDGE_FLAG, FOREST_FLAG, LAND, SIDES, WATER, WATER_FLAG, Terrain

NEUTRAL = PLAYERS - 1
# Warcraft 1 unit type -> WarCraft II unit type. Types 0-13 and the buildings 32-49 are human when even, orc when odd.
UNITS = {
    0: pud.FOOTMAN, 1: pud.GRUNT, 2: pud.PEASANT, 3: pud.PEON, 4: pud.BALLISTA, 5: pud.CATAPULT, 6: pud.KNIGHT,
    7: pud.OGRE, 8: pud.ARCHER, 9: pud.AXETHROWER, 10: pud.MAGE, 11: pud.DEATH_KNIGHT, 12: pud.PALADIN, 13: pud.OGRE_MAGE,
    14: pud.KHADGAR, 15: pud.LOTHAR, 16: pud.PEASANT, 17: pud.PEON, 18: pud.GRUNT, 19: pud.OGRE,
    21: pud.SKELETON, 22: pud.SKELETON, 23: pud.DAEMON, 24: pud.SKELETON, 25: pud.FOOTMAN, 27: pud.SKELETON, 28: pud.DAEMON,
    32: pud.FARM, 33: pud.PIG_FARM, 34: pud.HUMAN_BARRACKS, 35: pud.ORC_BARRACKS, 36: pud.CHURCH, 37: pud.ALTAR_OF_STORMS,
    38: pud.MAGE_TOWER, 39: pud.TEMPLE_OF_THE_DAMNED, 40: pud.TOWN_HALL, 41: pud.GREAT_HALL,
    42: pud.ELVEN_LUMBER_MILL, 43: pud.TROLL_LUMBER_MILL, 44: pud.STABLES, 45: pud.OGRE_MOUND,
    46: pud.HUMAN_BLACKSMITH, 47: pud.ORC_BLACKSMITH, 48: pud.CASTLE, 49: pud.FORTRESS, GOLD_MINE: pud.GOLD_MINE,
}
HALLS = (pud.TOWN_HALL, pud.GREAT_HALL, pud.CASTLE, pud.FORTRESS)
ERAS = (pud.ERA_FOREST, pud.ERA_SWAMP, pud.ERA_WASTELAND)
# When the cells around a corner disagree evenly, the first of these wins: a path or a ford must not break up.
ON_A_TIE = (pud.LIGHT_COAST, pud.LIGHT_WATER, pud.DARK_COAST, pud.DARK_GRASS, pud.LIGHT_GRASS, pud.FOREST, pud.MOUNTAINS)
GOLD_PER_UNIT = 2500
NO_GOING = (pud.LIGHT_WATER, pud.DARK_WATER, pud.FOREST, pud.MOUNTAINS)


def _ground_kinds(terrain: Terrain, tiles) -> dict[int, int]:
    """What each ground of the tileset turns into. Underground the floor is bare earth, paving is 'grass'."""
    cave = bool(terrain.rock)
    kinds = {LAND: pud.LIGHT_COAST if cave else pud.LIGHT_GRASS, WATER: pud.LIGHT_WATER}
    for ground, tile in terrain.grounds.items():
        if ground in kinds:
            continue
        look = special_look(tiles[tile])
        darker = brightness(tiles[tile]) < brightness(tiles[terrain.land])
        if cave:
            kinds[ground] = {"paved": pud.LIGHT_GRASS, "carpet": pud.DARK_GRASS}.get(look, pud.DARK_COAST if darker else pud.LIGHT_COAST)
        else:
            kinds[ground] = pud.DARK_GRASS if darker else pud.LIGHT_GRASS
    return kinds


def _corners(s: Scenario, terrain: Terrain, kinds: dict[int, int]) -> list[list[int]]:
    """The kind of terrain at every corner of the 64x64 cells, as the cells around it see it."""
    block = pud.MOUNTAINS if terrain.rock else pud.FOREST
    land = kinds[LAND]

    def says(x, y, corner):
        tile, flag = s.tiles[y * MAP + x], s.flags[y * MAP + x]
        if flag == FOREST_FLAG:
            return block
        if flag == BRIDGE_FLAG:
            return pud.LIGHT_COAST
        shape = terrain.corners.get(tile)
        if shape is None:
            return pud.LIGHT_WATER if flag == WATER_FLAG else land
        return kinds.get(shape[corner], land)

    grid = []
    for vy in range(MAP + 1):
        row = []
        for vx in range(MAP + 1):
            votes = Counter(says(x, y, corner) for x, y, corner in ((vx - 1, vy - 1, 3), (vx, vy - 1, 2), (vx - 1, vy, 1), (vx, vy, 0))
                            if 0 <= x < MAP and 0 <= y < MAP)
            if len(votes) > 1:  # trees and rock give way at their edges: there the cell is half open in both games
                del votes[block]
            row.append(min(votes, key=lambda kind: (-votes[kind], ON_A_TIE.index(kind))))
        grid.append(row)
    return grid


def _race(s: Scenario, player: int) -> int:
    """Human or orc, by what the player owns; the one who plays the slot is of the slot's race."""
    mine = slot_race(s.slot) == 1
    if player == 0:
        return pud.SIDE_ORC if mine else pud.SIDE_HUMAN
    votes = Counter(u.type % 2 for u in s.units if u.player == player and (u.type <= 13 or 32 <= u.type <= 49))
    if votes[0] == votes[1]:
        return pud.SIDE_HUMAN if mine else pud.SIDE_ORC
    return pud.SIDE_ORC if votes[1] > votes[0] else pud.SIDE_HUMAN


def export_pud(s: Scenario, terrain: Terrain, tiles, footprints: dict[int, tuple[int, int]],
               scale: int = 1) -> tuple[bytes, dict[str, int]]:
    """The scenario as a WarCraft II map of 64x64 (scale 1) or 128x128 (scale 2), and counts of what could not be kept."""
    size = MAP * scale
    notes = {"roads": len(expand(s.roads)), "bridges": s.flags.count(BRIDGE_FLAG), "dropped": 0, "moved": 0}
    grid = _corners(s, terrain, _ground_kinds(terrain, tiles))
    if scale == 2:  # every corner twice: places stay where they were, and the shore's coast gets a cell of its own
        grid = [[grid[(y + 1) // 2][(x + 1) // 2] for x in range(size + 1)] for y in range(size + 1)]
    for cell, tile in enumerate(s.tiles):  # a path is a line of bare earth one corner wide, not a band
        if tile in terrain.path_links and s.flags[cell] == 0:
            x, y = cell % MAP, cell // MAP
            if scale == 1:
                grid[y][x] = pud.LIGHT_COAST  # no corner lies inside a cell: the line runs along its upper edge
            else:
                for dx, dy, side in ((0, 0, 0), *SIDES):  # the middle of the cell, and on towards where the path goes
                    if not side or terrain.path_links[tile] & side:
                        grid[2 * y + 1 + dy][2 * x + 1 + dx] = pud.LIGHT_COAST

    taken: set[tuple[int, int]] = set()
    fixed: set[tuple[int, int]] = set()
    units: list[pud.PudUnit] = []

    def nearby(reach: int) -> list[tuple[int, int]]:
        return sorted(((dx, dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)),
                      key=lambda d: (max(abs(d[0]), abs(d[1])), d))

    def place(kind: int, x: int, y: int, player: int, value: int = 0, start: bool = False) -> bool:
        """Puts a unit at the free spot nearest to x, y. A start location goes anywhere on the map, but on open ground."""
        w, h = pud.UNIT_SIZE.get(kind, (1, 1))
        for on_open_ground in (True, False) if start else (False,):
            for dx, dy in nearby(size if start else 3):
                px, py = min(max(x + dx, 0), size - w), min(max(y + dy, 0), size - h)
                cells = {(px + i, py + j) for i in range(w) for j in range(h)}
                if cells & taken or (on_open_ground and any(grid[py + j][px + i] in NO_GOING for i in (0, 1) for j in (0, 1))):
                    continue
                taken.update(cells)
                units.append(pud.PudUnit(px, py, kind, player, value))
                if w > 1:  # a building needs ground one may build on, whatever was there
                    fixed.update((px + i, py + j) for i in range(w + 1) for j in range(h + 1))
                notes["moved"] += not start and (px, py) != (x, y)
                return True
        return False

    for u in sorted(s.units, key=lambda u: u.type < 32):  # buildings first: they are the hardest to fit
        kind = UNITS.get(u.type)
        if kind is None:
            notes["dropped"] += 1
            continue
        w1, h1 = footprints.get(u.type, (1, 1))
        w2, h2 = pud.UNIT_SIZE.get(kind, (1, 1))
        x = u.x * scale + max(0, w1 * scale - w2) // 2 * (scale - 1)  # on the bigger map: in the middle of its old site
        y = u.y * scale + max(0, h1 * scale - h2) // 2 * (scale - 1)
        value = min(255, max(1, round((u.gold or 0) / GOLD_PER_UNIT))) if u.type == GOLD_MINE else 0
        if not place(kind, x, y, pud.NEUTRAL_PLAYER if u.player == NEUTRAL or u.type == GOLD_MINE else u.player, value):
            notes["dropped"] += 1

    players = {}
    for player in range(NEUTRAL):
        mine = [u for u in units if u.player == player]
        if not mine and player:
            continue
        side = _race(s, player)
        players[player] = pud.PudPlayer(pud.OWNR_PERSON if player == 0 else pud.OWNR_COMPUTER, side,
                                        s.gold[player], s.lumber[player], 0)
        home = next((u for u in mine if u.type in HALLS), mine[0] if mine else None)
        x, y = (home.x - 1, home.y) if home else ((s.camera[0] + 7) * scale, (s.camera[1] + 5) * scale)
        place(pud.ORC_START if side == pud.SIDE_ORC else pud.HUMAN_START, x, y, player, start=True)

    walls: dict[tuple[int, int], int] = {}
    for orc in (False, True):
        cells = set()
        for (x, y), owner in expand(s.walls).items():
            if (_race(s, owner) == pud.SIDE_ORC) == orc:
                cells.add((x * scale, y * scale))
                if scale == 2:  # a wall stays one piece thick; the gaps between its doubled cells are closed
                    cells.update((x * 2 + dx, y * 2 + dy) for dx, dy in ((1, 0), (0, 1)) if (x + dx, y + dy) in expand(s.walls))
        cells -= taken
        walls.update(pud.wall_tiles(cells, orc))
    fixed.update((x + i, y + j) for x, y in walls for i in (0, 1) for j in (0, 1))
    for vx, vy in fixed:
        grid[vy][vx] = pud.LIGHT_GRASS

    drawn = pud.terrain_tiles(pud.legalize(grid, fixed), strict=False)
    for (x, y), tile in walls.items():
        drawn[y * size + x] = tile
    race = "Orcs" if slot_race(s.slot) else "Humans"
    data = pud.build_pud(size=size, era=ERAS[s.tileset], description=f"Warcraft 1 {race} (war1edit)", tiles=drawn,
                         units=units, players=players)
    return data, notes

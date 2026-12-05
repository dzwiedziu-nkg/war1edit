"""Export of a scenario to a WarCraft II map (.pud). A translation, not a copy: the two games differ.

What has no twin there becomes the nearest thing: a bridge is a ford of bare earth, a path a thin line
of it, a road is a strip of wall rubble, a wolf raider is an ogre. WarCraft II draws terrain by tile
corners and never lets water touch grass, so shores get a band of coast; on a map twice the size (128x128) that band
is as wide as one Warcraft 1 cell, and buildings, which are often bigger there, have room.
"""
from collections import Counter, deque
from collections.abc import Callable, Iterable

from . import pud
from .gfx import FIRST_BUILDING, brightness, special_look
from .level import slot_race
from .scenario import GOLD_MINE, MAP, PLAYERS, Scenario, expand
from .terrain import BRIDGE_FLAG, FOREST_FLAG, LAND, ORTHOGONAL, SIDES, WATER, WATER_FLAG, Terrain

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
# buildings this close are one base: in the originals mostly a road apart, in the capitals of both last missions
# up to three cells (no two bases of one player are closer than seven); a mine this close is the base's mine
BASE_GAP, MINE_GAP = 3, 4
WALL_GAP = 4  # a wall of the base's owner this close to its buildings is its wall (in the originals 0-3 cells out)
STRETCH = (1, 1.25, 1.5, 1.75, 2)  # how much a base kept compact may still grow, to give its bigger buildings room

Cell = tuple[int, int]


def _spot(u, footprints: dict[int, tuple[int, int]], scale: int) -> tuple[int, int]:
    """Where a unit goes on the new map: where it stood, and on the bigger map in the middle of its old site."""
    w1, h1 = footprints.get(u.type, (1, 1))
    w2, h2 = pud.UNIT_SIZE.get(UNITS[u.type], (1, 1))
    return u.x * scale + max(0, w1 * scale - w2) // 2 * (scale - 1), u.y * scale + max(0, h1 * scale - h2) // 2 * (scale - 1)


def _cells(x: int, y: int, kind: int) -> set[tuple[int, int]]:
    w, h = pud.UNIT_SIZE.get(kind, (1, 1))
    return {(x + dx, y + dy) for dx in range(w) for dy in range(h)}


def _bases(s: Scenario, footprints: dict[int, tuple[int, int]], road_cells: Iterable[Cell]) -> list[tuple[list[int], set[Cell], set[Cell]]]:
    """Tight groups of one player's buildings, with the mine they use, the wall around them and the units on and
    around them, inside the wall included: (unit indices, wall cells, road cells). Each belongs to at most one base."""
    rect = {i: (u.x, u.y, *footprints.get(u.type, (1, 1))) for i, u in enumerate(s.units)
            if u.type in UNITS and FIRST_BUILDING <= u.type <= GOLD_MINE}

    def gap(a, b):
        (ax, ay, aw, ah), (bx, by, bw, bh) = rect[a], rect[b]
        return max(bx - ax - aw, ax - bx - bw, by - ay - ah, ay - by - bh, 0)

    group = {i: i for i in rect if s.units[i].type != GOLD_MINE}

    def find(i):
        while group[i] != i:
            i = group[i]
        return i

    for a in group:
        for b in group:
            if a < b and s.units[a].player == s.units[b].player and gap(a, b) <= BASE_GAP:
                group[find(a)] = find(b)
    found = {}
    for i in group:
        found.setdefault(find(i), []).append(i)
    bases = [members for members in found.values() if len(members) > 1]
    buildings = [list(base) for base in bases]  # mines are measured against these, never against other mines
    for i in rect:
        if s.units[i].type == GOLD_MINE and bases:
            distance, nearest = min((min(gap(i, b) for b in base), k) for k, base in enumerate(buildings))
            if distance <= MINE_GAP:
                bases[nearest].append(i)
    boxes = []  # the base's ground and the road around it
    for base in bases:
        boxes.append((min(rect[i][0] for i in base) - 1, min(rect[i][1] for i in base) - 1,
                      max(rect[i][0] + rect[i][2] for i in base), max(rect[i][1] + rect[i][3] for i in base)))
    walls = [set() for _ in bases]
    owner = expand(s.walls)
    left = set(owner)
    while left:  # each wall that hangs together goes with the nearest base of its owner, if that is near enough
        start = left.pop()
        player = owner[start]
        piece, edge = set(), [start]
        while edge:
            x, y = edge.pop()
            piece.add((x, y))
            for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if cell in left and owner[cell] == player:
                    left.remove(cell)
                    edge.append(cell)
        near = [(min(max(x0 + 1 - x, x - x1 + 1, y0 + 1 - y, y - y1 + 1, 0) for x, y in piece), k)
                for k, (x0, y0, x1, y1) in enumerate(boxes) if s.units[bases[k][0]].player == player]
        if near and min(near)[0] <= WALL_GAP:
            k = min(near)[1]
            walls[k] |= piece
            x0, y0, x1, y1 = boxes[k]  # what stands inside the wall belongs to the base too
            boxes[k] = (min(x0, *(x for x, _ in piece)), min(y0, *(y for _, y in piece)),
                        max(x1, *(x for x, _ in piece)), max(y1, *(y for _, y in piece)))

    def nearest(x, y):
        inside = [(abs(2 * x + 1 - x0 - x1) + abs(2 * y + 1 - y0 - y1), k)
                  for k, (x0, y0, x1, y1) in enumerate(boxes) if x0 <= x <= x1 and y0 <= y <= y1]
        return min(inside)[1] if inside else None

    for i, u in enumerate(s.units):
        if i not in rect and u.type in UNITS and (k := nearest(u.x, u.y)) is not None:
            bases[k].append(i)
    roads = [set() for _ in bases]
    for cell in road_cells:
        if (k := nearest(*cell)) is not None:
            roads[k].add(cell)
    return list(zip(bases, walls, roads))


def _compact(s: Scenario, footprints: dict[int, tuple[int, int]], base: list[int], walls: set[Cell],
             roads: set[Cell], blocked: set[Cell]) -> tuple[dict[int, Cell], dict[Cell, set[Cell]], dict[Cell, set[Cell]]]:
    """Places on the doubled map for a base kept at its own size, around where it stood and no further apart than
    needed, and the cells its walls and roads then take (per original cell). Its buildings and its wall must not
    land on each other or on anything in `blocked` (other walls, other buildings).
    Empty when no stretch fits: the base is then spread out like everything else."""
    def centre(i):
        w, h = footprints.get(s.units[i].type, (1, 1))
        return s.units[i].x + w / 2, s.units[i].y + h / 2

    buildings = [i for i in base if s.units[i].type >= FIRST_BUILDING]
    cx = (min(centre(i)[0] for i in buildings) + max(centre(i)[0] for i in buildings)) / 2
    cy = (min(centre(i)[1] for i in buildings) + max(centre(i)[1] for i in buildings)) / 2
    for stretch in STRETCH:
        def at(x, y):  # where the centre of a cell of the original lands
            return int(2 * cx + stretch * (x + 0.5 - cx)), int(2 * cy + stretch * (y + 0.5 - cy))

        wall = {}
        for x, y in walls:  # each piece of wall, and the line on to its neighbour east and south: no gaps open up
            (ax, ay) = at(x, y)
            wall[x, y] = {(ax, ay)}
            if (x + 1, y) in walls:
                wall[x, y] |= {(bx, ay) for bx in range(ax, at(x + 1, y)[0] + 1)}
            if (x, y + 1) in walls:
                wall[x, y] |= {(ax, by) for by in range(ay, at(x, y + 1)[1] + 1)}
        cells = set().union(*wall.values())
        if cells & blocked or not all(0 <= x < 2 * MAP and 0 <= y < 2 * MAP for x, y in cells):
            continue
        spot = {}
        for i in base:
            w, h = pud.UNIT_SIZE.get(UNITS[s.units[i].type], (1, 1))
            x, y = centre(i)
            spot[i] = (int(2 * cx + stretch * (x - cx) - w / 2 + 0.5), int(2 * cy + stretch * (y - cy) - h / 2 + 0.5))
            spot[i] = (min(max(spot[i][0], 0), 2 * MAP - 1), min(max(spot[i][1], 0), 2 * MAP - 1))
            if i in buildings:
                footprint = _cells(*spot[i], UNITS[s.units[i].type])
                if footprint & (cells | blocked) or not all(0 <= x < 2 * MAP and 0 <= y < 2 * MAP for x, y in footprint):
                    break
                cells |= footprint
        else:
            road = {}
            for x, y in roads:
                # Tile up to each mapped centre, so a stretch from 1 to 2 leaves no gaps in the paving.
                left, top = at(x - 1, y - 1)
                right, bottom = at(x, y)
                road[x, y] = {(u, v) for u in range(left + 1, right + 1) for v in range(top + 1, bottom + 1)}
            return spot, wall, road
    return {}, {}, {}


def _road_link(start: set[Cell], end: set[Cell], can_pave: Callable[[Cell], bool]) -> set[Cell]:
    """A shortest local path between the paved tiles of two neighbouring road cells."""
    gap = min(abs(x - u) + abs(y - v) for x, y in start for u, v in end)
    if gap <= 1:
        return set()
    queue = deque((cell, 0) for cell in sorted(start))
    previous = {cell: cell for cell in start}
    while queue:
        cell, steps = queue.popleft()
        if cell in end:
            path = set()
            while cell not in start:
                path.add(cell)
                cell = previous[cell]
            return path
        if steps == gap + 8:  # room to go four tiles around an obstacle and back
            continue
        x, y = cell
        for dx, dy in ORTHOGONAL:
            near = x + dx, y + dy
            if near not in previous and can_pave(near):
                previous[near] = cell
                queue.append((near, steps + 1))
    return set()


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
    """Human or orc: as the scenario sets it, or else by what the player owns; the player is of the slot's race."""
    if s.races is not None:
        return (pud.SIDE_HUMAN, pud.SIDE_ORC)[s.races[min(player, 1)]]
    mine = slot_race(s.slot) == 1
    if player == 0:
        return pud.SIDE_ORC if mine else pud.SIDE_HUMAN
    votes = Counter(u.type % 2 for u in s.units if u.player == player and (u.type <= 13 or 32 <= u.type <= 49))
    if votes[0] == votes[1]:
        return pud.SIDE_HUMAN if mine else pud.SIDE_ORC
    return pud.SIDE_ORC if votes[1] > votes[0] else pud.SIDE_HUMAN


def export_pud(s: Scenario, terrain: Terrain, tiles, footprints: dict[int, tuple[int, int]],
               scale: int = 1, compact_bases: bool = False) -> tuple[bytes, dict[str, int]]:
    """The scenario as a WarCraft II map of 64x64 (scale 1) or 128x128 (scale 2), and counts of what could not be kept.

    With compact_bases, on the bigger map a base keeps its own size instead of spreading out with the land around it.
    """
    size = MAP * scale
    roads = expand(s.roads)
    notes = {"roads": len(roads), "bridges": s.flags.count(BRIDGE_FLAG), "dropped": 0, "moved": 0}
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
    buildings: set[Cell] = set()
    fixed: set[tuple[int, int]] = set()
    units: list[pud.PudUnit] = []

    def nearby(reach: int) -> list[tuple[int, int]]:
        return sorted(((dx, dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)),
                      key=lambda d: (max(abs(d[0]), abs(d[1])), d))

    def open_ground(x: int, y: int) -> bool:
        return all(grid[y + j][x + i] not in NO_GOING for i in (0, 1) for j in (0, 1))

    wall_owner = expand(s.walls)
    road_at = {(x, y): {(x * scale + dx, y * scale + dy) for dx in range(scale) for dy in range(scale)}
               for x, y in roads if (x, y) not in wall_owner and s.flags[y * MAP + x] != WATER_FLAG}
    wall_at = {}  # wall cell of the original -> the cells it takes on the new map
    for x, y in wall_owner:
        wall_at[x, y] = {(x * scale, y * scale)}
        if scale == 2:  # a wall stays one piece thick; the gaps between its doubled cells are closed
            wall_at[x, y] |= {(x * 2 + dx, y * 2 + dy) for dx, dy in ((1, 0), (0, 1)) if (x + dx, y + dy) in wall_owner}

    def walled() -> dict[tuple[int, int], bool]:  # wall cell on the new map -> an orc wall?
        return {cell: _race(s, wall_owner[at]) == pud.SIDE_ORC for at, cells in wall_at.items() for cell in cells}

    def place(kind: int, x: int, y: int, player: int, value: int = 0, start: bool = False, ground: bool = False) -> bool:
        """Puts a unit at the free spot nearest to x, y. A start location goes anywhere on the map, but on open ground;
        with `ground`, so does any other unit, though only near x, y."""
        w, h = pud.UNIT_SIZE.get(kind, (1, 1))
        for on_open_ground in (True, False) if start else (ground,):
            for dx, dy in nearby(size if start else 3):
                px, py = min(max(x + dx, 0), size - w), min(max(y + dy, 0), size - h)
                cells = {(px + i, py + j) for i in range(w) for j in range(h)}
                if cells & taken or (compact_bases and cells & wall_cells) or (on_open_ground and not open_ground(px, py)):
                    continue
                taken.update(cells)
                units.append(pud.PudUnit(px, py, kind, player, value))
                if w > 1:  # a building needs ground one may build on, whatever was there
                    buildings.update(cells)
                    fixed.update((px + i, py + j) for i in range(w + 1) for j in range(h + 1))
                notes["moved"] += not start and (px, py) != (x, y)
                return True
        return False

    kept = {}
    if compact_bases and scale == 2:
        # Every building keeps its place on the doubled map until its base is drawn together, so a base never
        # takes the ground another base will need if it cannot be drawn together itself.
        where = {i: _spot(u, footprints, scale) for i, u in enumerate(s.units) if u.type in UNITS and u.type >= FIRST_BUILDING}
        for base, walls, base_roads in _bases(s, footprints, road_at):
            blocked = set().union(*(_cells(*where[i], UNITS[s.units[i].type]) for i in where if i not in base),
                                  *(cells for at, cells in wall_at.items() if at not in walls))
            spots, wall, road = _compact(s, footprints, base, walls, base_roads, blocked)
            kept.update(spots)
            where.update({i: spot for i, spot in spots.items() if i in where})
            wall_at.update(wall)
            road_at.update(road)
    wall_cells = set(walled())
    for i, u in sorted(enumerate(s.units), key=lambda item: item[1].type < FIRST_BUILDING):  # buildings first: hardest to fit
        kind = UNITS.get(u.type)
        if kind is None:
            notes["dropped"] += 1
            continue
        x, y = _spot(u, footprints, scale)
        value = min(255, max(1, round((u.gold or 0) / GOLD_PER_UNIT))) if u.type == GOLD_MINE else 0
        player = pud.NEUTRAL_PLAYER if u.player == NEUTRAL or u.type == GOLD_MINE else u.player
        if i in kept and u.type >= FIRST_BUILDING:
            x, y = kept[i]
        elif i in kept and place(kind, *kept[i], player, value, ground=True):  # never into water, a wood or a wall
            continue
        if not place(kind, x, y, player, value):
            notes["dropped"] += 1

    players = {}
    for player in range(NEUTRAL):
        mine = [u for u in units if u.player == player]
        if not mine and player:
            continue
        side = _race(s, player)
        passive = player and s.controllers is not None and s.controllers[player - 1] == 2
        kind = pud.OWNR_PERSON if player == 0 else pud.OWNR_PASSIVE_COMPUTER if passive else pud.OWNR_COMPUTER
        players[player] = pud.PudPlayer(kind, side,
                                        s.gold[player], s.lumber[player], 0)
        home = next((u for u in mine if u.type in HALLS), mine[0] if mine else None)
        x, y = (home.x - 1, home.y) if home else ((s.camera[0] + 7) * scale, (s.camera[1] + 5) * scale)
        place(pud.ORC_START if side == pud.SIDE_ORC else pud.HUMAN_START, x, y, player, start=True)

    walls: dict[tuple[int, int], int] = {}
    for orc in (False, True):
        walls.update(pud.wall_tiles({cell for cell, kind in walled().items() if kind == orc} - taken, orc))
    fixed.update((x + i, y + j) for x, y in walls for i in (0, 1) for j in (0, 1))
    for vx, vy in fixed:
        grid[vy][vx] = pud.LIGHT_GRASS

    drawn = pud.terrain_tiles(pud.legalize(grid, fixed), strict=False)
    blocked = buildings | walls.keys()
    impassable = set(NO_GOING)  # rubble must never open a way through woods, rock or water

    def can_pave(cell: Cell) -> bool:
        x, y = cell
        return (0 <= x < size and 0 <= y < size and cell not in blocked
                and impassable.isdisjoint(pud.tile_corners(drawn[y * size + x])))

    paved = {}
    for at, cells in road_at.items():
        free = {cell for cell in cells if can_pave(cell)}
        if free:
            paved[at] = free
    notes["roads"] -= len(paved)
    paving = set().union(*paved.values())
    if compact_bases and scale == 2:
        for (x, y), cells in paved.items():
            for other in ((x + 1, y), (x, y + 1)):
                if other in paved:
                    paving.update(_road_link(cells, paved[other], can_pave))
    for (x, y), tile in (walls | pud.rubble_tiles(paving)).items():
        drawn[y * size + x] = tile
    race = "Orcs" if slot_race(s.slot) else "Humans"
    data = pud.build_pud(size=size, era=ERAS[s.tileset], description=f"Warcraft 1 {race} (war1edit)", tiles=drawn,
                         units=units, players=players)
    return data, notes

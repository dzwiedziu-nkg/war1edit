"""Writer for WarCraft II map files (.pud). Standard library only.

Terrain is described as a grid of corner kinds; WarCraft II "boundary tiles" mix at most
two kinds, one per corner. Everything here is format knowledge or generated, no game data.
"""
from __future__ import annotations

import struct
import zlib
from collections import deque
from dataclasses import dataclass

DARK_WATER, LIGHT_WATER, LIGHT_COAST, DARK_COAST, LIGHT_GRASS, DARK_GRASS, FOREST, MOUNTAINS = range(8)
ERA_FOREST, ERA_WINTER, ERA_WASTELAND, ERA_SWAMP = 0, 1, 2, 3

# OWNR values (pud_format.txt, "Section OWNR")
OWNR_PASSIVE_COMPUTER, OWNR_NOBODY, OWNR_COMPUTER, OWNR_PERSON, OWNR_RESCUE_PASSIVE, OWNR_RESCUE_ACTIVE = 2, 3, 4, 5, 6, 7
# SIDE values (pud_format.txt, "Section SIDE")
SIDE_HUMAN, SIDE_ORC, SIDE_NEUTRAL = 0, 1, 2
NEUTRAL_PLAYER = 15

# Unit type numbers (pud_format.txt appendix A = libpud PUD_UNIT_*; checked on the sample maps).
FOOTMAN, GRUNT, PEASANT, PEON, BALLISTA, CATAPULT, KNIGHT, OGRE, ARCHER, AXETHROWER = range(10)
MAGE, DEATH_KNIGHT, PALADIN, OGRE_MAGE, DWARVES, GOBLIN_SAPPER = 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F
SKELETON, DAEMON, CRITTER = 0x37, 0x38, 0x39
FARM, PIG_FARM, HUMAN_BARRACKS, ORC_BARRACKS, CHURCH, ALTAR_OF_STORMS = 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F
HUMAN_SCOUT_TOWER, ORC_SCOUT_TOWER, STABLES, OGRE_MOUND = 0x40, 0x41, 0x42, 0x43
TOWN_HALL, GREAT_HALL, ELVEN_LUMBER_MILL, TROLL_LUMBER_MILL = 0x4A, 0x4B, 0x4C, 0x4D
MAGE_TOWER, TEMPLE_OF_THE_DAMNED, HUMAN_BLACKSMITH, ORC_BLACKSMITH = 0x50, 0x51, 0x52, 0x53
KHADGAR, LOTHAR = 0x18, 0x32  # heroes, one tile each like every creature (libpud PUD_UNIT_KHADGAR, PUD_UNIT_LOTHAR)
KEEP, STRONGHOLD, CASTLE, FORTRESS = 0x58, 0x59, 0x5A, 0x5B
GOLD_MINE, OIL_PATCH, HUMAN_START, ORC_START = 0x5C, 0x5D, 0x5E, 0x5F
HUMAN_GUARD_TOWER, ORC_GUARD_TOWER, HUMAN_CANNON_TOWER, ORC_CANNON_TOWER = 0x60, 0x61, 0x62, 0x63
HUMAN_WALL_UNIT, ORC_WALL_UNIT = 0x67, 0x68  # listed in the spec; no sample map uses them, walls are map tiles

# Footprints in tiles; x, y of a unit is its top-left tile (no overlaps on 153 sample maps).
UNIT_SIZE: dict[int, tuple[int, int]] = {
    **{t: (1, 1) for t in (*range(0x10), SKELETON, DAEMON, CRITTER, HUMAN_START, ORC_START, HUMAN_WALL_UNIT, ORC_WALL_UNIT)},
    FARM: (2, 2), PIG_FARM: (2, 2), HUMAN_SCOUT_TOWER: (2, 2), ORC_SCOUT_TOWER: (2, 2),
    HUMAN_GUARD_TOWER: (2, 2), ORC_GUARD_TOWER: (2, 2), HUMAN_CANNON_TOWER: (2, 2), ORC_CANNON_TOWER: (2, 2),
    HUMAN_BARRACKS: (3, 3), ORC_BARRACKS: (3, 3), CHURCH: (3, 3), ALTAR_OF_STORMS: (3, 3),
    STABLES: (3, 3), OGRE_MOUND: (3, 3), ELVEN_LUMBER_MILL: (3, 3), TROLL_LUMBER_MILL: (3, 3),
    HUMAN_BLACKSMITH: (3, 3), ORC_BLACKSMITH: (3, 3), GOLD_MINE: (3, 3), OIL_PATCH: (3, 3),
    MAGE_TOWER: (3, 3), TEMPLE_OF_THE_DAMNED: (3, 3),
    TOWN_HALL: (4, 4), GREAT_HALL: (4, 4), KEEP: (4, 4), STRONGHOLD: (4, 4), CASTLE: (4, 4), FORTRESS: (4, 4),
}

# ---------------------------------------------------------------- terrain tables
# Solid tile 0x0N0x: N per kind. Boundary tile 0xFSV: F family, S shape, V picture variant.
_SOLID = {LIGHT_WATER: 1, DARK_WATER: 2, LIGHT_COAST: 3, DARK_COAST: 4, LIGHT_GRASS: 5, DARK_GRASS: 6, FOREST: 7, MOUNTAINS: 8}
# family -> (kind on the corners set in the shape mask, kind on the others)
_FAMILY = {1: (DARK_WATER, LIGHT_WATER), 2: (LIGHT_WATER, LIGHT_COAST), 3: (DARK_COAST, LIGHT_COAST),
           4: (MOUNTAINS, LIGHT_COAST), 5: (LIGHT_COAST, LIGHT_GRASS), 6: (DARK_GRASS, LIGHT_GRASS), 7: (FOREST, LIGHT_GRASS)}
# shape nibble -> mask of corners (UL 8, UR 4, LL 2, LR 1); nibbles 0-8 as is, 9-d are the complements
_SHAPE = {0: 8, 1: 4, 2: 12, 3: 2, 4: 10, 7: 1, 8: 9,
          0xD: 7, 0xC: 11, 0xB: 3, 0xA: 13, 9: 5, 6: 14, 5: 6}
# kinds that may share a tile (a tree); LEGAL tells which pairs have boundary tiles
_EDGES = [(DARK_WATER, LIGHT_WATER), (LIGHT_WATER, LIGHT_COAST), (LIGHT_COAST, DARK_COAST), (LIGHT_COAST, MOUNTAINS),
          (LIGHT_COAST, LIGHT_GRASS), (LIGHT_GRASS, DARK_GRASS), (LIGHT_GRASS, FOREST)]
STRENGTH = (DARK_WATER, LIGHT_WATER, MOUNTAINS, DARK_COAST, LIGHT_COAST, DARK_GRASS, FOREST, LIGHT_GRASS)  # strongest first
_RANK = {k: i for i, k in enumerate(STRENGTH)}
_NEIGH = {k: {b if a == k else a for a, b in _EDGES if k in (a, b)} for k in range(8)}


def _step(a: int, w: int) -> int:
    """The kind next to `a` on the tree path from `a` to `w`."""
    seen, queue = {a: a}, deque([a])
    while queue:
        k = queue.popleft()
        for n in _NEIGH[k] - seen.keys():
            seen[n] = seen[k] if k != a else n
            queue.append(n)
    return seen[w]


_NEXT = {(a, w): _step(a, w) for a in range(8) for w in range(8) if a != w}

# corner kinds (UL, UR, LL, LR) -> tile number without variant; and the reverse
_BASE: dict[tuple[int, ...], int] = {(k,) * 4: n << 4 for k, n in _SOLID.items()}
for _f, (_x, _y) in _FAMILY.items():
    for _s, _m in _SHAPE.items():
        _BASE[tuple(_x if _m >> (3 - i) & 1 else _y for i in range(4))] = _f << 8 | _s << 4
_CORNERS = {v: k for k, v in _BASE.items()}


def _variants(base: int) -> int:
    """How many plain picture variants a tile has (the rest are rare decorations; measured on sample maps)."""
    f, s = base >> 8, base >> 4 & 15
    if f == 0:
        return 4 if s in (1, 2, 8) else 3
    if f == 7:
        return 2
    if f == 4:
        return 1 if s in (6, 10, 12, 13) else 2
    return 3 if s in (2, 4, 9, 11) else 2


def tile_corners(tile: int) -> tuple[int, int, int, int] | None:
    """Corner kinds (UL, UR, LL, LR) of a terrain tile, None for walls and anything unknown."""
    return _CORNERS.get(tile & ~15)


def _valid(kinds: set[int]) -> bool:
    return len(kinds) == 1 or (len(kinds) == 2 and (lambda a, b: b in _NEIGH[a])(*kinds))


def legalize(corners: list[list[int]], fixed: set[tuple[int, int]] = frozenset()) -> list[list[int]]:
    """Return a copy of `corners` in which every cell is drawable; `fixed` are (vx, vy) corners never changed.

    In a cell that no tile draws, the strongest kind stays and every other corner becomes the kind that lies
    beside it on the way to what the corner was: grass beside water turns to coast, dark grass beside coast to
    grass. Such a change only ever turns a corner into something stronger or into plain ground, so it cannot go
    round in circles. A fixed corner takes the place of the strongest kind in its cell, which may leave a cell
    between two fixed corners undrawable; `terrain_tiles(strict=False)` then draws the nearest thing.
    """
    g = [row[:] for row in corners]
    n = len(g) - 1
    queue = deque((x, y) for y in range(n) for x in range(n))
    queued = set(queue)
    budget = 50 * n * n  # only fixed corners pulling opposite ways could ever use this up
    while queue and budget:
        budget -= 1
        x, y = queue.popleft()
        queued.discard((x, y))
        pos = ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))
        if _valid({g[v][u] for u, v in pos}):
            continue
        held = [g[v][u] for u, v in pos if (u, v) in fixed]
        anchor = min(held or [g[v][u] for u, v in pos], key=_RANK.__getitem__)
        wanted = [_NEXT.get((anchor, g[v][u]), anchor) for u, v in pos]
        beside = min((kind for kind in wanted if kind != anchor), key=_RANK.__getitem__, default=anchor)
        for (u, v), kind in zip(pos, wanted):
            kind = kind if kind in (anchor, beside) else anchor  # two kinds beside a held one: the stronger stays
            if kind != g[v][u] and (u, v) not in fixed:
                g[v][u] = kind
                for cell in ((u - 1, v - 1), (u, v - 1), (u - 1, v), (u, v)):
                    if 0 <= cell[0] < n and 0 <= cell[1] < n and cell not in queued:
                        queue.append(cell)
                        queued.add(cell)
    return g


def _mix(x: int, y: int) -> int:
    return ((x * 0x9E3779B1) ^ (y * 0x85EBCA6B) ^ (x * y * 31)) >> 5 & 0xFFFF


def terrain_tiles(corners: list[list[int]], strict: bool = True) -> list[int]:
    """MTXM tile numbers, row by row. strict=False draws an undrawable cell as its nearest drawable one."""
    n = len(corners) - 1
    out = []
    for y in range(n):
        for x in range(n):
            cell = (corners[y][x], corners[y][x + 1], corners[y + 1][x], corners[y + 1][x + 1])
            if cell not in _BASE:
                if strict:
                    raise ValueError(f"cell {x},{y} has corners {cell} that no single tile can draw")
                cell = tuple(legalize([list(cell[:2]), list(cell[2:])])[r][c] for r in (0, 1) for c in (0, 1))
            base = _BASE[cell]
            out.append(base + _mix(x, y) % _variants(base))
    return out


# ---------------------------------------------------------------- walls
# neighbour bits up 8, right 4, down 2, left 1 -> shape nibble of 0x08S0 (human) / 0x09S0 (orc)
_WALL_SHAPE = {2: 0, 4: 1, 6: 2, 8: 3, 10: 4, 12: 5, 14: 6, 1: 7, 3: 8, 5: 9, 7: 10, 9: 11, 11: 12, 13: 13}
# In every tileset, rubble is the third group of variants after intact and damaged walls.
_RUBBLE = {t: t + 4 for t in (0x90, 0xA0, 0xB0, 0xC0, *range(0x800, 0x8E0, 16), *range(0x900, 0x9E0, 16))}
for _t in (0x840, 0x890, 0x940, 0x990):  # straight walls have two variants in each group
    _RUBBLE.update({_t: _t + 6, _t + 1: _t + 7})
RUBBLE_TILES = frozenset(_RUBBLE.values())


def wall_tiles(cells: set[tuple[int, int]], orc: bool) -> dict[tuple[int, int], int]:
    out = {}
    for x, y in cells:
        m = ((x, y - 1) in cells) * 8 + ((x + 1, y) in cells) * 4 + ((x, y + 1) in cells) * 2 + ((x - 1, y) in cells)
        if m in _WALL_SHAPE:
            out[x, y] = (0x900 if orc else 0x800) | _WALL_SHAPE[m] << 4 | (_mix(x, y) % 2 if m in (5, 10) else 0)
        else:  # isolated or crossing pieces are solid tiles 0x0N0
            out[x, y] = (0xA0 if orc else 0x90) + (0x20 if m else 0)
    return out


def rubble_tiles(cells: set[tuple[int, int]]) -> dict[tuple[int, int], int]:
    """Destroyed walls of the same shapes. Both races share the rubble artwork."""
    return {cell: _RUBBLE[tile] for cell, tile in wall_tiles(cells, orc=False).items()}


def wall_side(tile: int) -> int | None:
    """The race drawn by an MTXM wall tile."""
    if tile in RUBBLE_TILES:
        return None
    if tile >> 8 in (8, 9) or 0x90 <= tile <= 0xCF:
        return SIDE_ORC if tile >> 8 == 9 or tile >> 4 in (0xA, 0xC) else SIDE_HUMAN
    return None


def tile_movement_action(tile: int) -> tuple[int, int]:
    """(SQM, REGM) value for a map tile; derived from terrain."""
    if tile in RUBBLE_TILES:
        return 0x01, 0x4000
    side = wall_side(tile)
    if side is not None:
        return (0x89 if side == SIDE_ORC else 0x8D), 0xFFFB
    c = tile_corners(tile)
    kinds = set(c)
    if kinds <= {DARK_WATER, LIGHT_WATER}:
        return 0x40, 0
    if MOUNTAINS in kinds:
        return 0x81, 0xFFFD
    if FOREST in kinds:
        return 0x81, 0xFFFE
    if kinds == {LIGHT_WATER, LIGHT_COAST}:  # shore: 0x02 when one water corner or two diagonal ones
        w = [k == LIGHT_WATER for k in c]
        return (0x02 if sum(w) == 1 or w in ([1, 0, 0, 1], [0, 1, 1, 0]) else 0x82), 0x4000
    if kinds & {LIGHT_COAST, DARK_COAST}:
        return 0x11, 0x4000
    return 0x01, 0x4000


# ---------------------------------------------------------------- file
class PudError(ValueError):
    pass


@dataclass
class PudUnit:
    x: int
    y: int
    type: int
    player: int
    value: int = 0  # gold mine / oil patch: amount / 2500; others 0 passive, 1 active


@dataclass
class PudPlayer:
    kind: int  # OWNR_*
    side: int  # SIDE_*
    gold: int = 2000
    lumber: int = 1000
    oil: int = 1000
    ai: int = 0  # AIPL: 0 land attack, 1 passive, 25 sea attack, 26 air attack


_UDTA_LEN, _UGRD_LEN = 5696, 782


def _sec(name: bytes, data: bytes) -> bytes:
    return name + struct.pack("<I", len(data)) + data


def build_pud(*, size: int, era: int, description: str, tiles: list[int], units: list[PudUnit],
              players: dict[int, PudPlayer]) -> bytes:
    if size not in (32, 64, 96, 128):
        raise ValueError(f"map size {size} is not 32, 64, 96 or 128")
    if len(tiles) != size * size:
        raise ValueError(f"{len(tiles)} tiles for a {size}x{size} map")
    full = {i: PudPlayer(OWNR_NOBODY, SIDE_HUMAN, 0, 0, 0) for i in range(15)}
    full[NEUTRAL_PLAYER] = PudPlayer(OWNR_PASSIVE_COMPUTER, SIDE_NEUTRAL, 0, 0, 0)
    full.update(players)
    p = [full[i] for i in range(16)]
    pairs = [tile_movement_action(t) for t in tiles]
    words = lambda vals: struct.pack("<16H", *(min(max(v, 0), 0xFFFF) for v in vals))
    desc = description.encode("latin-1", "replace")[:31].ljust(32, b"\0")
    return b"".join([
        _sec(b"TYPE", b"WAR2 MAP\0\0\x0a\xff" + struct.pack("<I", zlib.crc32(bytes(map(lambda t: t & 255, tiles))))),
        _sec(b"VER ", struct.pack("<H", 0x11)),
        _sec(b"DESC", desc),
        _sec(b"OWNR", bytes(q.kind for q in p)),
        _sec(b"ERA ", struct.pack("<H", min(era, ERA_WASTELAND))),  # swamp is ERA 2 plus ERAX 3 on the sample maps
        *([_sec(b"ERAX", struct.pack("<H", era))] if era == ERA_SWAMP else []),
        _sec(b"DIM ", struct.pack("<HH", size, size)),
        # "use default data" = 1, table zero-filled: UNVERIFIED that the game ignores the table then
        _sec(b"UDTA", struct.pack("<H", 1).ljust(_UDTA_LEN, b"\0")),
        _sec(b"UGRD", struct.pack("<H", 1).ljust(_UGRD_LEN, b"\0")),
        _sec(b"SIDE", bytes(q.side for q in p)),
        _sec(b"SGLD", words(q.gold for q in p)),
        _sec(b"SLBR", words(q.lumber for q in p)),
        _sec(b"SOIL", words(q.oil for q in p)),
        _sec(b"AIPL", bytes(q.ai for q in p)),
        _sec(b"MTXM", struct.pack(f"<{len(tiles)}H", *tiles)),
        _sec(b"SQM ", struct.pack(f"<{len(tiles)}H", *(a for a, _ in pairs))),
        _sec(b"OILM", bytes(len(tiles))),
        _sec(b"REGM", struct.pack(f"<{len(tiles)}H", *(b for _, b in pairs))),
        _sec(b"UNIT", b"".join(struct.pack("<HHBBH", u.x, u.y, u.type, u.player, u.value) for u in units)),
        _sec(b"SIGN", struct.pack("<I", 1)),
    ])


def parse_pud(data: bytes) -> dict[str, bytes]:
    out, i = {}, 0
    while i < len(data):
        if i + 8 > len(data):
            raise PudError("truncated section header")
        name, n = data[i:i + 4].decode("latin-1"), struct.unpack_from("<I", data, i + 4)[0]
        if i + 8 + n > len(data):
            raise PudError(f"section {name!r} runs past the end of the file")
        out[name] = data[i + 8:i + 8 + n]
        i += 8 + n
    if not out.get("TYPE", b"").startswith(b"WAR2 MAP"):
        raise PudError("not a WarCraft II map (TYPE section missing)")
    return out

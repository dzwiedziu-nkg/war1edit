"""Import a WarCraft II map into a Warcraft 1 campaign slot."""
import struct
from collections import Counter, defaultdict

from . import pud
from .export import GOLD_PER_UNIT, UNITS
from .gfx import FIRST_BUILDING, brightness, special_look
from .i18n import t
from .level import UNITS_MAX
from .scenario import GOLD_MAX, GOLD_MINE, MAP, PLAYERS, Scenario, Unit, compress, expand
from .terrain import FOREST_FLAG, LAND, WATER, WATER_FLAG, Terrain

TILESETS = {pud.ERA_FOREST: 0, pud.ERA_WINTER: 0, pud.ERA_WASTELAND: 2, pud.ERA_SWAMP: 1}
# Prefer the ordinary unit over a hero or summoned creature with the same export.
UNIT_TYPES = {wc2: wc1 for wc1, wc2 in reversed(UNITS.items())}
UNIT_TYPES.update({pud.SKELETON: 27, pud.DAEMON: 28})
NEUTRAL = PLAYERS - 1
NEARBY = sorted(((dx, dy) for dx in range(-3, 4) for dy in range(-3, 4)),
                key=lambda d: (d[0] ** 2 + d[1] ** 2, d))
KINDS = {pud.DARK_WATER: "water", pud.LIGHT_WATER: "water", pud.LIGHT_COAST: "land", pud.DARK_COAST: "land",
         pud.LIGHT_GRASS: "land", pud.DARK_GRASS: "dark", pud.FOREST: "forest", pud.MOUNTAINS: "forest"}
ACTIVE_OWNERS = (pud.OWNR_PERSON, pud.OWNR_COMPUTER, pud.OWNR_PASSIVE_COMPUTER,
                 pud.OWNR_RESCUE_ACTIVE, pud.OWNR_RESCUE_PASSIVE)


def _sections(data: bytes) -> dict[str, bytes]:
    try:
        return pud.parse_pud(data)
    except pud.PudError:
        raise pud.PudError(t("err.pud_file")) from None


def _unpack(sections, name, fmt):
    try:
        return struct.unpack("<" + fmt, sections[name])
    except (KeyError, struct.error):
        raise pud.PudError(t("err.pud_section", section=name.strip())) from None


def _tileset(sections):
    era, = _unpack(sections, "ERAX" if "ERAX" in sections else "ERA ", "H")
    if era not in TILESETS:
        raise pud.PudError(t("err.pud_era", era=era))
    return TILESETS[era]


def pud_tileset(data: bytes) -> int:
    """The Warcraft 1 tileset needed by the slot chooser."""
    return _tileset(_sections(data))


def _dark_brush(terrain, tiles):
    shades = [tile for ground, tile in terrain.grounds.items() if ground not in (LAND, WATER)]
    if tiles is not None:
        land = brightness(tiles[terrain.land])
        shades = [tile for tile in shades if brightness(tiles[tile]) < land
                  and (not terrain.rock or special_look(tiles[tile]) is None)]
        shades.sort(key=lambda tile: brightness(tiles[tile]))
    return f"ground:{shades[0]}" if shades else "land"


def _cell(tiles, shrinking):
    """The terrain or wall that represents this group of source tiles."""
    votes, sides = Counter(), Counter()
    for tile in tiles:
        corners = pud.tile_corners(tile)
        if corners:
            votes.update(KINDS[k] for k in corners)
        elif (side := pud.wall_side(tile)) is not None:
            sides[side] += 1
        else:
            votes["unknown"] += 4
    if sides:
        return "land", sides.most_common(1)[0][0]
    if not shrinking and votes["forest"]:
        return "forest", None  # even a single wooded corner is a blocking WC2 tile
    return (votes.most_common(1)[0][0] if votes else "land"), None


def _terrain(s, terrain, tiles, size, coords, mtxm, wall_owners, notes):
    """Vote across the source tiles covering each cell, then let the brushes draw their borders."""
    sources = [[] for _ in range(MAP)]
    for src, dst in enumerate(coords):
        sources[dst].append(src)
    fallback = "rock" if terrain.rock else "land"
    brushes = {"forest": "forest" if terrain.forest else fallback,
               "water": "water" if terrain.water is not None else fallback,
               "land": "land", "dark": _dark_brush(terrain, tiles), "unknown": "land"}
    patches, walls = defaultdict(list), {}
    for y, rows in enumerate(sources):
        for x, cols in enumerate(sources):
            kind, side = _cell((mtxm[row * size + col] for row in rows for col in cols), size > MAP)
            if side is not None:
                walls[x, y] = wall_owners.get(side, NEUTRAL)
            brush = brushes[kind]
            if (brush == "land" and kind != "land") or (kind == "water" and brush != "water"):
                notes["terrain"] += 1
            patches[brush].append((x, y))
    s.walls = compress(walls)
    if terrain.rock:
        # Dig the floor first. A stroke opens 2x2, so some intended rock may need painting back.
        for brush, cells in patches.items():
            if brush != "rock":
                for x, y in cells:
                    if s.flags[y * MAP + x] == FOREST_FLAG:
                        terrain.paint(s, x, y, "land")
    # Grass borders can spread where the tileset lacks inner corners. Lay them before shores and woods.
    for brush in ("rock", brushes["dark"], "water", "forest"):
        if brush == "land":
            continue
        for x, y in patches[brush]:
            if brush in ("forest", "rock") and s.flags[y * MAP + x] == FOREST_FLAG:
                continue
            terrain.paint(s, x, y, brush)
    for x, y in walls:
        if s.flags[y * MAP + x] in (WATER_FLAG, FOREST_FLAG):
            terrain.paint(s, x, y, "land")


def _units(s, records, coords, players, footprints, notes):
    taken = {(i % MAP, i // MAP) for i, flag in enumerate(s.flags) if flag in (FOREST_FLAG, WATER_FLAG)}
    taken.update(expand(s.walls))
    for x, y, kind, owner, value in sorted(records, key=lambda u: UNIT_TYPES.get(u[2], 0) < FIRST_BUILDING):
        player = players.get(owner)
        if kind in (pud.HUMAN_START, pud.ORC_START):
            if player == 0 and x < len(coords) and y < len(coords):
                # The WC1 camera stores the upper left of the view. Centre it on the start.
                s.camera = max(0, coords[x] - 7), max(0, coords[y] - 5)
            continue
        unit = UNIT_TYPES.get(kind)
        if unit is None or player is None or x >= len(coords) or y >= len(coords):
            notes["dropped"] += 1
            continue
        w, h = footprints.get(unit, (1, 1))
        x, y = coords[x], coords[y]
        for dx, dy in NEARBY:
            px, py = min(x, MAP - w) + dx, min(y, MAP - h) + dy
            if not (0 <= px <= MAP - w and 0 <= py <= MAP - h):
                continue
            cells = {(px + i, py + j) for j in range(h) for i in range(w)}
            if not cells.isdisjoint(taken):
                continue
            gold = None
            if unit == GOLD_MINE:
                player, gold = NEUTRAL, min(GOLD_MAX, value * GOLD_PER_UNIT)
                notes["mines"] += gold != value * GOLD_PER_UNIT
            s.units.append(Unit(px, py, unit, player, gold))
            taken.update(cells)
            notes["moved"] += (px, py) != (x, y)
            break
        else:
            notes["dropped"] += 1


def import_pud(data: bytes, template: Scenario, terrain: Terrain, footprints: dict[int, tuple[int, int]],
               tiles=None, limit: int = UNITS_MAX) -> tuple[Scenario, dict[str, int]]:
    """Convert to a fresh scenario using the slot's permissions and, when supplied, tile pictures to identify dark ground."""
    sections = _sections(data)
    if _tileset(sections) != template.tileset:
        raise pud.PudError(t("err.pud_slot"))
    size, height = _unpack(sections, "DIM ", "HH")
    if size != height or size not in (32, 64, 96, 128):
        raise pud.PudError(t("err.pud_size", width=size, height=height))
    mtxm = _unpack(sections, "MTXM", f"{size * size}H")
    owners = _unpack(sections, "OWNR", "16B")
    sides = _unpack(sections, "SIDE", "16B")
    gold = _unpack(sections, "SGLD", "16H")
    lumber = _unpack(sections, "SLBR", "16H")
    try:
        records = struct.iter_unpack("<HHBBH", sections["UNIT"])
    except (KeyError, struct.error):
        raise pud.PudError(t("err.pud_section", section="UNIT")) from None

    active = [p for p, owner in enumerate(owners[:pud.NEUTRAL_PLAYER]) if owner in ACTIVE_OWNERS]
    active.sort(key=lambda p: owners[p] != pud.OWNR_PERSON)
    players = {p: i for i, p in enumerate(active[:NEUTRAL])}
    wall_owners = {}
    for p, i in players.items():
        wall_owners.setdefault(sides[p], i)  # MTXM records the wall's race only
    players[pud.NEUTRAL_PLAYER] = NEUTRAL
    notes = {"players": max(0, len(active) - NEUTRAL), "dropped": 0, "moved": 0, "mines": 0, "terrain": 0}
    ground = terrain.rock[0] if terrain.rock else terrain.land
    s = Scenario.blank(template.slot, template.tileset, ground, terrain.usual_flag.get(ground, 0))
    s.allowed = template.allowed
    for p, i in players.items():
        s.gold[i], s.lumber[i] = gold[p], lumber[p]
    coords = [i + (MAP - size) // 2 if size < MAP else i * MAP // size for i in range(size)]
    _terrain(s, terrain, tiles, size, coords, mtxm, wall_owners, notes)
    terrain.weave(s, [(x, y) for y in range(MAP) for x in range(MAP)])  # the ground no brush went over
    _units(s, records, coords, players, footprints, notes)
    notes["over_limit"] = max(0, len(s.units) - limit)
    return s, notes

import collections
import os
import random
import struct
from pathlib import Path

import pytest

from war1edit import pud
from war1edit.pud import (DARK_COAST, DARK_GRASS, DARK_WATER, FOREST, LIGHT_COAST, LIGHT_GRASS, LIGHT_WATER,
                          MOUNTAINS, PudPlayer, PudUnit, build_pud, legalize, parse_pud, terrain_tiles, wall_tiles)

MAPS = Path(os.environ["WAR1EDIT_WAR2_MAPS"]) if os.environ.get("WAR1EDIT_WAR2_MAPS") else None
needs_maps = pytest.mark.skipif(MAPS is None or not MAPS.is_dir(), reason="WAR1EDIT_WAR2_MAPS not set")


def flat(n, kind):
    return [[kind] * (n + 1) for _ in range(n + 1)]


# ---------------------------------------------------------------- terrain
def test_flat_terrain_uses_plain_solid_tiles():
    tiles = terrain_tiles(flat(6, LIGHT_GRASS))
    assert len(tiles) == 36 and {t >> 4 for t in tiles} == {0x05} and {t & 15 for t in tiles} <= {0, 1, 2}
    assert len({t & 15 for t in tiles}) > 1  # variants are mixed, not monotonous


def test_boundary_tile_is_found_and_reversible():
    g = flat(2, LIGHT_GRASS)
    g[0][0] = g[0][1] = g[0][2] = FOREST  # forest in the upper corners of row 0
    t = terrain_tiles(g)
    assert t[0] >> 4 == t[1] >> 4 == 0x072 and t[2] >> 4 == 0x005
    assert [pud.tile_corners(x) for x in t[:2]] == [(FOREST, FOREST, LIGHT_GRASS, LIGHT_GRASS)] * 2


def test_undrawable_cell_raises_unless_not_strict():
    g = flat(2, DARK_WATER)
    g[1][1] = LIGHT_GRASS
    with pytest.raises(ValueError):
        terrain_tiles(g)
    assert len(terrain_tiles(g, strict=False)) == 4


def test_legalize_builds_a_ring_between_incompatible_kinds():
    g = flat(8, LIGHT_GRASS)
    for y in range(9):
        for x in range(4):
            g[y][x] = DARK_WATER
    out = legalize(g)
    assert out[4][0] == DARK_WATER and out[4][8] == LIGHT_GRASS
    assert LIGHT_WATER in out[4] and LIGHT_COAST in out[4]
    terrain_tiles(out)


def test_legalize_touches_only_the_cells_that_cannot_be_drawn():
    """Dark grass, grass and coast may meet; where all three share one cell only that cell's corners give way."""
    g = flat(12, LIGHT_GRASS)
    for y in range(13):
        for x in range(13):
            if x + y < 9:
                g[y][x] = DARK_GRASS       # a patch of dark grass with a slanting edge ...
            elif x + y > 9:
                g[y][x] = LIGHT_COAST      # ... one corner of grass away from a slanting coast
    out = legalize(g)
    terrain_tiles(out)
    changed = sum(out[y][x] != g[y][x] for y in range(13) for x in range(13))
    assert 0 < changed <= 12 and sum(row.count(DARK_GRASS) for row in out) >= sum(row.count(DARK_GRASS) for row in g) - 12
    assert out[0][0] == DARK_GRASS and out[2][2] == DARK_GRASS and out[12][12] == LIGHT_COAST
    assert legalize(out) == out  # and what can be drawn is left alone


def test_a_fixed_corner_makes_even_water_give_way():
    g = flat(4, LIGHT_WATER)
    g[2][2] = LIGHT_GRASS
    out = legalize(g, {(2, 2)})
    terrain_tiles(out)
    assert out[2][2] == LIGHT_GRASS and all(out[y][x] == LIGHT_COAST for x in (1, 2, 3) for y in (1, 2, 3) if (x, y) != (2, 2))
    assert out[0][0] == LIGHT_WATER
    g = flat(2, LIGHT_GRASS)   # one cell with fixed grass, water and dark grass: both sit beside grass, one must go
    g[0][1], g[1][0] = LIGHT_WATER, DARK_GRASS
    out = legalize([row[:2] for row in g[:2]], {(0, 0)})
    terrain_tiles(out)
    assert out[0][0] == LIGHT_GRASS and LIGHT_WATER not in out[0] + out[1]


def test_a_long_description_is_cut_to_fit():
    data = build_pud(size=32, era=0, description="d" * 50, tiles=terrain_tiles(flat(32, LIGHT_GRASS)), units=[], players={})
    assert parse_pud(data)["DESC"] == b"d" * 31 + b"\0"


def test_legalize_random_grids_are_always_drawable():
    rng = random.Random(1)
    for _ in range(300):
        n = rng.randint(1, 12)
        g = [[rng.randrange(8) for _ in range(n + 1)] for _ in range(n + 1)]
        terrain_tiles(legalize(g))


def test_legalize_respects_fixed_corners_and_never_raises():
    rng = random.Random(2)
    for _ in range(100):
        n = rng.randint(2, 10)
        g = [[rng.randrange(8) for _ in range(n + 1)] for _ in range(n + 1)]
        fixed = {(rng.randrange(n + 1), rng.randrange(n + 1)) for _ in range(rng.randint(0, 6))}
        out = legalize(g, fixed)
        assert all(out[v][u] == g[v][u] for u, v in fixed)
        terrain_tiles(out, strict=False)


def test_two_conflicting_fixed_corners_fall_back():
    g = flat(2, DARK_WATER)
    g[1][1] = LIGHT_GRASS
    out = legalize(g, {(0, 0), (1, 1)})
    assert out[0][0] == DARK_WATER and out[1][1] == LIGHT_GRASS
    assert len(terrain_tiles(out, strict=False)) == 4


# ---------------------------------------------------------------- walls
def test_wall_pieces():
    cells = {(1, 1), (2, 1), (3, 1), (2, 2), (2, 0), (5, 5)}
    w = wall_tiles(cells, orc=False)
    assert w[2, 1] == 0x00B0 and w[5, 5] == 0x0090  # crossing, lone piece
    assert w[1, 1] >> 4 == 0x081 and w[3, 1] >> 4 == 0x087 and w[2, 0] >> 4 == 0x080 and w[2, 2] >> 4 == 0x083
    o = wall_tiles({(0, 0), (1, 0)}, orc=True)
    assert o[0, 0] >> 4 == 0x091 and o[1, 0] >> 4 == 0x097
    assert wall_tiles({(0, 0), (0, 1)}, orc=True)[0, 0] >> 4 == 0x090
    assert wall_tiles({(3, 3)}, orc=True)[3, 3] == 0x00A0


def test_wall_movement_values():
    assert pud.tile_movement_action(0x0840) == (0x8D, 0xFFFB)
    assert pud.tile_movement_action(0x0940) == (0x89, 0xFFFB)
    assert pud.tile_movement_action(0x00C0) == (0x89, 0xFFFB)


# ---------------------------------------------------------------- file
def make(size=32, **kw):
    args = dict(size=size, era=pud.ERA_WINTER, description="Test map",
                tiles=terrain_tiles(flat(size, LIGHT_GRASS)),
                units=[PudUnit(3, 4, pud.HUMAN_START, 0), PudUnit(10, 10, pud.GOLD_MINE, 15, 20)],
                players={0: PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN, 5000, 400, 70000),
                         1: PudPlayer(pud.OWNR_COMPUTER, pud.SIDE_ORC, ai=25)})
    args.update(kw)
    return build_pud(**args)


@pytest.mark.parametrize("size", [32, 64, 96, 128])
def test_build_and_parse_round_trip(size):
    s = parse_pud(make(size))
    assert list(s) == ["TYPE", "VER ", "DESC", "OWNR", "ERA ", "DIM ", "UDTA", "UGRD", "SIDE", "SGLD", "SLBR", "SOIL",
                       "AIPL", "MTXM", "SQM ", "OILM", "REGM", "UNIT", "SIGN"]
    assert struct.unpack("<HH", s["DIM "]) == (size, size)
    assert len(s["MTXM"]) == len(s["SQM "]) == len(s["REGM"]) == 2 * size * size and len(s["OILM"]) == size * size
    assert len(s["UDTA"]) == 5696 and len(s["UGRD"]) == 782 and s["UDTA"][:2] == b"\1\0"
    assert s["DESC"].rstrip(b"\0") == b"Test map" and len(s["DESC"]) == 32
    assert s["OWNR"] == bytes([5, 4] + [3] * 13 + [2]) and s["SIDE"] == bytes([0, 1] + [0] * 13 + [2])
    assert s["AIPL"][1] == 25
    assert struct.unpack("<16H", s["SGLD"])[:3] == (5000, 2000, 0) and struct.unpack("<16H", s["SOIL"])[0] == 65535
    assert s["UNIT"] == struct.pack("<HHBBH", 3, 4, 0x5E, 0, 0) + struct.pack("<HHBBH", 10, 10, 0x5C, 15, 20)
    assert struct.unpack(f"<{size * size}H", s["MTXM"])[0] >> 4 == 0x05


def test_swamp_is_written_as_wasteland_plus_erax():
    s = parse_pud(make(era=pud.ERA_SWAMP))
    assert s["ERA "] == b"\2\0" and s["ERAX"] == b"\3\0" and list(s).index("ERAX") == 5


def test_bad_input():
    with pytest.raises(ValueError):
        make(size=48)
    with pytest.raises(ValueError):
        make(tiles=[0x50])
    with pytest.raises(pud.PudError):
        parse_pud(b"TYPE\x10\0\0\0abc")
    with pytest.raises(pud.PudError):
        parse_pud(b"")


# ---------------------------------------------------------------- real maps (skipped without the game)
def sample_maps():
    for f in sorted(MAPS.rglob("*.pud")):
        s = parse_pud(f.read_bytes())
        n = struct.unpack("<H", s["DIM "][:2])[0]
        yield f, s, n, struct.unpack(f"<{n * n}H", s["MTXM"]), struct.unpack(f"<{n * n}H", s["SQM "][:2 * n * n]), \
            struct.unpack(f"<{n * n}H", s["REGM"][:2 * n * n])


@needs_maps
def test_every_sample_map_parses():
    assert sum(1 for _ in sample_maps()) >= 100


@needs_maps
def test_corner_table_agrees_between_neighbours():
    ok = bad = unknown = 0
    for _, _, n, m, _, _ in sample_maps():
        c = [pud.tile_corners(t) for t in m]
        for y in range(n):
            for x in range(n):
                a = c[y * n + x]
                if a is None:
                    unknown += 1
                    continue
                for b, pairs in ((c[y * n + x + 1] if x + 1 < n else None, ((1, 0), (3, 2))),
                                 (c[(y + 1) * n + x] if y + 1 < n else None, ((2, 0), (3, 1)))):
                    if b is not None:
                        good = all(a[i] == b[j] for i, j in pairs)
                        ok, bad = ok + good, bad + (not good)
    print(f"corner agreement {ok}/{ok + bad}, {unknown} cells without terrain corners")
    assert bad == 0 and ok > 1_000_000


@needs_maps
def test_terrain_tiles_reproduces_the_family_of_every_sample_cell():
    seen = set()
    for _, _, n, m, _, _ in sample_maps():
        c = [pud.tile_corners(t) for t in m]
        g = flat(n, LIGHT_GRASS)
        for y in range(n):
            for x in range(n):
                if c[y * n + x]:
                    g[y][x], g[y][x + 1], g[y + 1][x], g[y + 1][x + 1] = c[y * n + x]
        mine = terrain_tiles(g)
        for i, t in enumerate(m):
            if c[i]:
                assert mine[i] >> 4 == t >> 4, (i, hex(t), hex(mine[i]))
                seen.add(mine[i])
    assert len(seen) > 200


@needs_maps
def test_variants_chosen_exist_on_the_sample_maps():
    used = {t for _, _, _, m, _, _ in sample_maps() for t in m}
    rng = random.Random(3)
    g = [[rng.randrange(8) for _ in range(61)] for _ in range(61)]
    tiles = terrain_tiles(legalize(g))
    assert set(tiles) <= used


@needs_maps
def test_sqm_and_regm_follow_the_terrain_rule():
    wrong, island = collections.Counter(), 0
    for f, _, _, m, q, r in sample_maps():
        for t, sq, rg in zip(m, q, r):
            want_q, want_r = pud.tile_movement_action(t)
            if sq != want_q:
                wrong["sqm", hex(t)] += 1
            if want_r == 0:  # water: the maps number separate lakes 0, 1, 2 ...
                okr = rg < 0x4000
            elif want_r == 0x4000:  # land: region numbers, plus 0xfffa for enclosed shore cells
                okr = 0x4000 <= rg < 0x8000 or (rg == 0xFFFA and t >> 8 == 2)
            else:
                okr = rg == want_r
            if not okr:
                wrong["regm", hex(t)] += 1
    assert not wrong, wrong.most_common(5)


@needs_maps
def test_wall_rule_on_sample_maps():
    iswall = lambda t: t >> 8 in (8, 9) or 0x90 <= t <= 0xCF
    ok = bad = 0
    for _, _, n, m, _, _ in sample_maps():
        for orc in (False, True):
            cells = {(i % n, i // n) for i, t in enumerate(m) if iswall(t) and (t >> 8 == 9 or t >> 4 in (0xA, 0xC)) == orc}
            mine = wall_tiles(cells, orc)
            for (x, y), t in mine.items():
                got = m[y * n + x]
                good = got >> 4 == t >> 4
                ok, bad = ok + good, bad + (not good)
    print(f"wall rule {ok}/{ok + bad}")
    assert ok / (ok + bad) > 0.95


@needs_maps
def test_unit_constants_and_footprints_on_sample_maps():
    starts, mine_values = collections.Counter(), []
    for f, s, n, *_ in sample_maps():
        occ, mines = set(), []
        u = s["UNIT"]
        for i in range(0, len(u), 8):
            x, y, t, o, v = struct.unpack("<HHBBH", u[i:i + 8])
            if t in (pud.HUMAN_START, pud.ORC_START):
                starts[f, o] += 1
            if t == pud.GOLD_MINE:
                mines.append(v)
            if t >= 0x3A and t not in (pud.CRITTER, pud.HUMAN_START, pud.ORC_START) and t in pud.UNIT_SIZE:
                w, h = pud.UNIT_SIZE[t]
                cells = {(x + a, y + b) for a in range(w) for b in range(h)}
                assert not cells & occ, (f, t)
                occ |= cells
        assert all(v >= 1 for v in mines)  # "amount / 2500" words, never 0 or 1 meaning passive/active
        mine_values.extend(mines)
    assert set(starts.values()) == {1} and sorted(mine_values)[len(mine_values) // 2] >= 10


@needs_maps
def test_sample_maps_have_the_section_order_we_write():
    order = list(parse_pud(make()))
    for _, s, *_ in sample_maps():
        names = [k for k in s if k not in ("ERAX", "ALOW")]
        assert names == order

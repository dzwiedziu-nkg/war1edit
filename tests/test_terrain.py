"""Smart terrain painting, tested on a made-up tileset whose rules are known exactly.

Made-up rules: a shore tile is 100 + its corners read as bits (top-left 8, top-right 4,
bottom-left 2, bottom-right 1; 1 = water); a forest tile is 1000 + a mask of the forest
neighbours that matter; a bridge tile is 300/400 + its position. Dark grass borders ordinary
land the same way as water does (500 + bits); a glade exists only inside dark grass (600 + bits,
0 = dark grass); a path piece is 700 + the sides it leaves by (north 1, west 2, south 4, east 8);
there are pieces for three paths meeting, none for four. A signpost (950) often stands in the bend of a path.
The code under test is told none of this: it must work it out from the "original levels" below,
as it does for the real game.
"""
import random

import pytest

from war1edit.scenario import MAP, Scenario
from war1edit.terrain import Terrain

LAND, WATER, DARK, GLADE = 100, 115, 515, 615
PATH, SIGNPOST = 700, 950
N, W, S, E, NW, NE, SW, SE = 1, 2, 4, 8, 16, 32, 64, 128
H_BRIDGE = [[300 + r * 10 + c for c in range(7)] for r in range(3)]   # 7 long, 3 wide
V_BRIDGE = [[400 + r * 10 + c for c in range(3)] for r in range(7)]   # 3 wide, 7 long
JUNCTIONS = (N | W | S, N | W | E, N | S | E, W | S | E)
RUINS = ("ruin:2x2", "ruin:2x3", "ruin:3x2", "ruin:3x3", "ruin:4x4")
RUIN = 41  # burnt ground: nine tiles from here on, the same in every copy of the game (forest tileset)


def shore(tl, tr, bl, br):
    return 100 + tl * 8 + tr * 4 + bl * 2 + br


def forest_tile(cells, x, y):
    def has(dx, dy):
        return (x + dx, y + dy) in cells or not (0 <= x + dx < MAP and 0 <= y + dy < MAP)
    mask = has(0, -1) * N | has(-1, 0) * W | has(0, 1) * S | has(1, 0) * E
    mask |= (has(0, -1) and has(-1, 0) and has(-1, -1)) * NW | (has(0, -1) and has(1, 0) and has(1, -1)) * NE
    mask |= (has(0, 1) and has(-1, 0) and has(-1, 1)) * SW | (has(0, 1) and has(1, 0) and has(1, 1)) * SE
    return 1000 + mask


def grass(tl, tr, bl, br):
    """Corners: 0 land, 2 dark grass, 3 glade. A glade never touches plain land."""
    kinds = {tl, tr, bl, br}
    if kinds == {0}:
        return LAND
    assert kinds <= {0, 2} or kinds <= {2, 3}, kinds
    top = max(kinds)
    return (500 if top == 2 else 600) + (tl == top) * 8 + (tr == top) * 4 + (bl == top) * 2 + (br == top)


def path_tile(cells, x, y):
    return PATH + ((x, y - 1) in cells) * N + ((x - 1, y) in cells) * W + ((x, y + 1) in cells) * S + ((x + 1, y) in cells) * E


def original_level():
    """One hand-made 'original' map: lakes of several shapes, woods, and two bridges of each kind."""
    water = set()  # vertices under water
    for x0, y0, w, h in ((3, 3, 6, 5), (6, 6, 5, 6), (14, 4, 2, 2), (20, 3, 9, 3), (24, 5, 3, 7), (4, 16, 4, 4),
                         (7, 19, 4, 4), (36, 3, 12, 6), (38, 8, 4, 6), (44, 8, 3, 5), (30, 40, 20, 4), (50, 20, 4, 30)):
        water |= {(x, y) for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
    s = Scenario.blank(117, 0, LAND)
    for y in range(MAP):
        for x in range(MAP):
            sig = [(vx, vy) in water for vx, vy in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))]
            s.tiles[y * MAP + x] = shore(*sig)
            s.flags[y * MAP + x] = 0x40 if sum(sig) >= 2 else 0
    woods = {(x, y) for x in range(4, 9) for y in range(30, 35)}                           # a solid block
    woods |= {(x, y) for x in range(12, 15) for y in range(30, 33)} - {(13, 31)}           # a ring
    woods |= {(18, 30), (18, 31), (19, 31), (20, 31), (20, 32), (21, 32), (22, 30)}        # a ragged line and a lone tree
    woods |= {(x, y) for x in range(24, 28) for y in range(30, 34)} - {(24, 30), (25, 30), (24, 31), (25, 31)}  # an L
    woods |= {(x, y) for x in range(14, 20) for y in range(36, 38)} | {(x, y) for x in range(22, 24) for y in range(36, 41)}
    rng = random.Random(1)  # a ragged wood made of clumps: it shows all 23 shapes such woods can take
    for _ in range(60):
        x, y = rng.randrange(2, 26), rng.randrange(48, 61)
        woods |= {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
    woods |= {(x, y) for x in range(4, 12) for y in range(40, 46)} - {(6, 42), (9, 43), (9, 44)}
    for x, y in woods:
        s.tiles[y * MAP + x], s.flags[y * MAP + x] = forest_tile(woods, x, y), 0x80
    # dark grass in several shapes, glades inside the big ones (vertices, like the water above)
    dark, glade = set(), set()
    for x0, y0, w, h in ((30, 46, 10, 8), (36, 50, 8, 10), (44, 48, 4, 4), (56, 4, 6, 12), (54, 8, 4, 4),
                         (55, 50, 8, 12), (30, 58, 5, 4), (33, 56, 5, 4)):
        dark |= {(x, y) for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
    for x0, y0, w, h in ((32, 48, 5, 3), (35, 49, 3, 4), (38, 53, 4, 5), (40, 55, 3, 3), (57, 6, 3, 6), (56, 9, 2, 2),
                         (57, 52, 4, 6), (58, 55, 4, 5)):
        glade |= {(x, y) for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
    for y in range(MAP):
        for x in range(MAP):
            around = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
            if any(v in dark for v in around):
                s.tiles[y * MAP + x] = grass(*(3 if v in glade else 2 if v in dark else 0 for v in around))
    # winding paths on plain land: every straight piece and every bend, many times over
    paths = set()
    for x0, y0 in ((2, 24), (12, 24), (22, 24)):
        cells = [(x0 + dx, y0) for dx in range(4)] + [(x0 + 3, y0 + dy) for dy in range(1, 4)]
        cells += [(x0 + 3 - dx, y0 + 3) for dx in range(1, 4)] + [(x0, y0 + 3 + dy) for dy in range(1, 3)]
        cells += [(x0 + dx, y0 + 5) for dx in range(1, 6)] + [(x0 + 5, y0 + 5 - dy) for dy in range(1, 3)]
        cells += [(x0 + 5 + dx, y0 + 3) for dx in range(1, 3)]
        paths |= set(cells)
        s.tiles[(y0 + 4) * MAP + x0 + 1] = SIGNPOST  # paths pass it on three sides, none leads into it
    # each way three paths can meet occurs just once: the real maps are as stingy with junctions
    paths |= {(x, 18) for x in range(30, 47)} | {(38, y) for y in range(19, 22)}
    paths |= {(x, 26) for x in range(30, 47)} | {(38, y) for y in range(23, 26)}
    paths |= {(38, y) for y in range(29, 37)} | {(x, 31) for x in range(39, 42)} | {(x, 34) for x in range(35, 38)}
    for x, y in paths:
        sides = path_tile(paths, x, y) - PATH
        if sides in (N, S, W, E):  # where a path ends, the mappers used an ordinary straight piece
            sides = N | S if sides in (N, S) else W | E
        s.tiles[y * MAP + x] = PATH + sides
    for x0, y0 in ((33, 40), (41, 40)):
        for r in range(3):
            for c in range(7):
                s.tiles[(y0 + r) * MAP + x0 + c], s.flags[(y0 + r) * MAP + x0 + c] = H_BRIDGE[r][c], 0x10
    for x0, y0 in ((50, 22), (50, 35)):
        for r in range(7):
            for c in range(3):
                s.tiles[(y0 + r) * MAP + x0 + c], s.flags[(y0 + r) * MAP + x0 + c] = V_BRIDGE[r][c], 0x10
    return s


@pytest.fixture(scope="module")
def terrain():
    # three levels: the real game has dozens of examples of everything, and a single sighting is not trusted
    return Terrain.learn([original_level()] * 3)


def blank():
    return Scenario.blank(117, 0, LAND)


def block(s, x, y, w=3, h=3):
    return [[s.tiles[(y + r) * MAP + x + c] for c in range(w)] for r in range(h)]


def seams_fit(terrain, s):
    """Every pair of neighbouring cells agrees about the corners they share."""
    c = terrain.corners
    for y in range(MAP):
        for x in range(MAP):
            here = c.get(s.tiles[y * MAP + x])
            right = c.get(s.tiles[y * MAP + x + 1]) if x + 1 < MAP else None
            below = c.get(s.tiles[(y + 1) * MAP + x]) if y + 1 < MAP else None
            if here and right and (here[1], here[3]) != (right[0], right[2]):
                return False
            if here and below and (here[2], here[3]) != (below[0], below[1]):
                return False
    return True


def test_learns_what_the_tiles_mean(terrain):
    assert (terrain.land, terrain.water) == (LAND, WATER)
    assert terrain.kinds == ("land", "water", f"ground:{DARK}", f"ground:{GLADE}", "forest", "path", "bridge", *RUINS)
    assert terrain.corners[shore(0, 1, 0, 1)] == (0, 1, 0, 1) and terrain.corners[WATER] == (1, 1, 1, 1)
    assert terrain.corners[1000 + 255] == (0, 0, 0, 0)  # trees stand on land
    shapes = set(terrain.corners.values())
    assert len({sig for sig in shapes if set(sig) <= {0, 1}}) == 14  # every shore shape but the two diagonal ones
    dark, glade = terrain.corners[DARK][0], terrain.corners[GLADE][0]
    assert terrain.corners[grass(0, 2, 0, 2)] == (0, dark, 0, dark) and terrain.corners[grass(2, 3, 2, 2)] == (dark, glade, dark, dark)
    assert terrain.corners[PATH + (W | E)] == (0, 0, 0, 0)  # a path lies on plain land


def test_a_single_water_cell_gets_its_shore(terrain):
    s = blank()
    terrain.paint(s, 10, 10, "water")
    assert block(s, 9, 9) == [[shore(0, 0, 0, 1), shore(0, 0, 1, 1), shore(0, 0, 1, 0)],
                              [shore(0, 1, 0, 1), WATER,             shore(1, 0, 1, 0)],
                              [shore(0, 1, 0, 0), shore(1, 1, 0, 0), shore(1, 0, 0, 0)]]
    assert [s.flags[y * MAP + x] for x, y in ((10, 10), (10, 9), (9, 9))] == [0x40, 0x40, 0]
    assert s.tiles.count(LAND) == MAP * MAP - 9


def test_painting_land_takes_the_water_back(terrain):
    s = blank()
    terrain.paint(s, 10, 10, "water")
    terrain.paint(s, 11, 10, "water")
    terrain.paint(s, 10, 10, "land")
    terrain.paint(s, 11, 10, "land")
    assert s == blank()


def test_lakes_touching_at_a_corner_are_joined(terrain):
    s = blank()
    terrain.paint(s, 10, 10, "water")
    terrain.paint(s, 12, 12, "water")  # the cell between would need a tile the tileset does not have
    assert s.tiles[11 * MAP + 11] == WATER and seams_fit(terrain, s)
    assert all(tile in terrain.corners for tile in s.tiles)


def test_any_sequence_of_strokes_leaves_fitting_seams(terrain):
    s, rng = blank(), random.Random(7)
    kinds = [kind for kind in terrain.kinds if kind != "bridge"]
    for _ in range(600):
        terrain.paint(s, rng.randrange(20, 44), rng.randrange(20, 44), rng.choice(kinds))
    assert seams_fit(terrain, s) and all(tile in terrain.corners for tile in s.tiles)
    assert {WATER, DARK, GLADE} <= set(s.tiles) and any(tile >= PATH and tile < 800 for tile in s.tiles)
    for i, tile in enumerate(s.tiles):  # trees only on land, and marked as forest exactly where they are drawn
        assert (s.flags[i] == 0x80) == (tile >= 1000), i
    assert all(in_clump(s, x, y) for x, y in wood_cells(s)) and woods_drawn_right(s)
    assert paths_drawn_right(s)


def in_clump(s, x, y):
    def trees(cx, cy):
        return not (0 <= cx < MAP and 0 <= cy < MAP) or s.flags[cy * MAP + cx] == 0x80
    return any(all(trees(ox + dx, oy + dy) for dx in (0, 1) for dy in (0, 1))
               for ox, oy in ((x - 1, y - 1), (x, y - 1), (x - 1, y), (x, y)))


def wood_cells(s):
    return {(i % MAP, i // MAP) for i, flag in enumerate(s.flags) if flag == 0x80}


def woods_drawn_right(s):
    cells = wood_cells(s)
    return all(s.tiles[y * MAP + x] == forest_tile(cells, x, y) for x, y in cells)


def test_the_forest_brush_plants_a_clump_never_a_lone_tree(terrain):
    """The tilesets have no picture for a wood one cell wide, so one click plants 2x2."""
    s = blank()
    terrain.paint(s, 20, 20, "forest")
    assert wood_cells(s) == {(20, 20), (21, 20), (20, 21), (21, 21)} and woods_drawn_right(s)
    assert s.tiles.count(LAND) == MAP * MAP - 4
    s = blank()
    terrain.paint(s, 63, 63, "forest")  # at the map corner the clump is pulled inside
    assert wood_cells(s) == {(62, 62), (63, 62), (62, 63), (63, 63)}


def test_a_wood_gets_edges_and_loses_them_again(terrain):
    s = blank()
    for x, y in ((20, 20), (22, 20), (20, 22), (22, 22)):
        terrain.paint(s, x, y, "forest")
    assert wood_cells(s) == {(x, y) for x in range(20, 24) for y in range(20, 24)} and woods_drawn_right(s)
    assert s.tiles[21 * MAP + 21] == 1000 + 255
    terrain.paint(s, 21, 21, "land")
    # what is left thinner than a clump goes too: the corner beside the hole
    assert wood_cells(s) == {(x, y) for x in range(20, 24) for y in range(20, 24)} - {(20, 20), (21, 20), (20, 21), (21, 21)}
    assert woods_drawn_right(s) and block(s, 20, 20, 2, 2) == [[LAND, LAND], [LAND, LAND]]
    assert s.flags[20 * MAP + 20] == 0


def test_water_pushes_the_trees_back(terrain):
    s = blank()
    terrain.paint(s, 27, 30, "forest")
    terrain.paint(s, 29, 30, "forest")
    terrain.paint(s, 31, 30, "water")
    assert s.tiles[30 * MAP + 30] == shore(0, 1, 0, 1) and s.flags[30 * MAP + 30] != 0x80
    assert wood_cells(s) == {(x, y) for x in (27, 28, 29) for y in (30, 31)} and woods_drawn_right(s)


def test_trees_planted_in_water_get_dry_ground(terrain):
    s = blank()
    terrain.paint(s, 40, 40, "water")
    terrain.paint(s, 40, 40, "forest")
    assert wood_cells(s) == {(40, 40), (41, 40), (40, 41), (41, 41)} and woods_drawn_right(s)
    assert s.tiles.count(LAND) == MAP * MAP - 4


def path_cells(s):
    return {(i % MAP, i // MAP) for i, tile in enumerate(s.tiles) if PATH <= tile < 800}


def paths_drawn_right(s):
    """Every piece leaves by exactly the sides where the path goes on; ends and crossings of four may be any piece."""
    cells = path_cells(s)
    for x, y in cells:
        wanted = path_tile(cells, x, y) - PATH
        if bin(wanted).count("1") in (2, 3) and s.tiles[y * MAP + x] != PATH + wanted:
            return False
    return True


def test_dark_grass_gets_its_border_like_water_does(terrain):
    s = blank()
    terrain.paint(s, 10, 10, f"ground:{DARK}")
    assert block(s, 9, 9) == [[grass(0, 0, 0, 2), grass(0, 0, 2, 2), grass(0, 0, 2, 0)],
                              [grass(0, 2, 0, 2), DARK,              grass(2, 0, 2, 0)],
                              [grass(0, 2, 0, 0), grass(2, 2, 0, 0), grass(2, 0, 0, 0)]]
    assert s.tiles.count(LAND) == MAP * MAP - 9 and set(s.flags) == {0}
    terrain.paint(s, 10, 10, "land")
    assert s == blank()


def test_a_glade_brings_its_dark_grass_along(terrain):
    """A glade only exists inside dark grass, so painting one on plain land lays the dark ring too."""
    s = blank()
    terrain.paint(s, 10, 10, f"ground:{GLADE}")
    assert s.tiles[10 * MAP + 10] == GLADE
    assert block(s, 8, 10, 2, 1) == [[grass(0, 2, 0, 2), grass(2, 3, 2, 3)]]
    assert block(s, 8, 8, 2, 2) == [[grass(0, 0, 0, 2), grass(0, 0, 2, 2)], [grass(0, 2, 0, 2), grass(2, 2, 2, 3)]]
    assert s.tiles.count(LAND) == MAP * MAP - 25 and seams_fit(terrain, s)


def test_water_and_dark_grass_keep_plain_land_between_them(terrain):
    s = blank()
    for x in range(10, 14):
        for y in range(10, 14):
            terrain.paint(s, x, y, f"ground:{DARK}")
    terrain.paint(s, 14, 11, "water")
    dark = terrain.corners[DARK][0]
    assert seams_fit(terrain, s) and s.tiles[11 * MAP + 14] == WATER
    assert not any({1, dark} <= set(terrain.corners[tile]) for tile in s.tiles)
    assert s.tiles[11 * MAP + 11] == DARK  # only the edge of the dark grass gave way


def test_a_path_follows_its_neighbours(terrain):
    s = blank()
    line = [(10, 10), (11, 10), (12, 10), (12, 11), (12, 12)]
    for x, y in line:
        terrain.paint(s, x, y, "path")
    assert [s.tiles[y * MAP + x] - PATH for x, y in line[1:4]] == [W | E, W | S, N | S]
    assert path_cells(s) == set(line) and s.tiles.count(LAND) == MAP * MAP - 5
    assert s.tiles[10 * MAP + 10] == PATH + (W | E) and s.tiles[12 * MAP + 12] == PATH + (N | S)  # ends: straight pieces
    terrain.paint(s, 12, 10, "land")  # cut the path at its bend
    assert path_cells(s) == set(line) - {(12, 10)} and s.tiles[10 * MAP + 11] == PATH + (W | E)
    assert s.tiles[11 * MAP + 12] == PATH + (N | S)


def test_a_path_runs_on_plain_land_whatever_was_there(terrain):
    s = blank()
    for x in range(9, 13):
        terrain.paint(s, x, 10, f"ground:{DARK}")
    terrain.paint(s, 20, 10, "forest")
    terrain.paint(s, 30, 10, "water")
    for x in range(8, 34):
        terrain.paint(s, x, 10, "path")
    assert path_cells(s) == {(x, 10) for x in range(8, 34)} and paths_drawn_right(s) and seams_fit(terrain, s)
    assert all(terrain.corners[s.tiles[10 * MAP + x]] == (0, 0, 0, 0) for x in range(8, 34))
    terrain.paint(s, 15, 10, "water")  # water takes a path cell away, the neighbours become ends
    assert (15, 10) not in path_cells(s) and paths_drawn_right(s) and seams_fit(terrain, s)


def test_three_paths_meet_in_a_junction_piece(terrain):
    s = blank()
    for x in range(8, 13):
        terrain.paint(s, x, 10, "path")
    for y in range(11, 14):
        terrain.paint(s, 10, y, "path")
    assert s.tiles[10 * MAP + 10] == PATH + (W | S | E) and paths_drawn_right(s)
    for y in range(7, 10):  # a fourth arm: no piece joins four paths, so three of them stay joined
        terrain.paint(s, 10, y, "path")
    assert s.tiles[10 * MAP + 10] - PATH in JUNCTIONS and paths_drawn_right(s)
    terrain.paint(s, 10, 11, "land")
    assert s.tiles[10 * MAP + 10] == PATH + (N | W | E) and paths_drawn_right(s)
    terrain.paint(s, 9, 10, "land")
    assert s.tiles[10 * MAP + 10] == PATH + (N | E) and paths_drawn_right(s)
    terrain.paint(s, 40, 40, "path")  # a piece all alone lies west-east
    assert s.tiles[40 * MAP + 40] == PATH + (W | E)


def test_a_signpost_in_the_bend_of_a_path_is_not_taken_for_a_piece_of_it(terrain):
    assert SIGNPOST not in terrain.path_links and set(terrain.paths) == {N | S, W | E, N | W, N | E, W | S, S | E, *JUNCTIONS}
    s = blank()
    s.tiles[11 * MAP + 10] = SIGNPOST
    for x in range(8, 13):
        terrain.paint(s, x, 10, "path")
    assert s.tiles[11 * MAP + 10] == SIGNPOST and s.tiles[10 * MAP + 10] == PATH + (W | E)


def test_decoration_the_brush_does_not_understand_is_left_alone(terrain):
    s = blank()
    s.tiles[10 * MAP + 11] = 999
    terrain.paint(s, 10, 10, "water")
    assert s.tiles[10 * MAP + 11] == 999 and s.tiles[10 * MAP + 10] == WATER


def test_ruins_are_stamped_whole(terrain):
    s = blank()
    terrain.paint(s, 10, 10, "ruin:2x2")
    assert block(s, 10, 10, 2, 2) == [[RUIN, RUIN + 2], [RUIN + 6, RUIN + 8]]  # the four corners
    terrain.paint(s, 20, 10, "ruin:4x4")
    assert block(s, 20, 10, 4, 4) == [[RUIN, RUIN + 1, RUIN + 1, RUIN + 2], [RUIN + 3, RUIN + 4, RUIN + 4, RUIN + 5],
                                      [RUIN + 3, RUIN + 4, RUIN + 4, RUIN + 5], [RUIN + 6, RUIN + 7, RUIN + 7, RUIN + 8]]
    terrain.paint(s, 30, 10, "ruin:2x3")
    assert block(s, 30, 10, 2, 3) == [[RUIN, RUIN + 2], [RUIN + 3, RUIN + 5], [RUIN + 6, RUIN + 8]]
    assert s.tiles.count(LAND) == MAP * MAP - 4 - 16 - 6 and set(s.flags) == {0}
    terrain.paint(s, 63, 63, "ruin:3x3")  # at the map's edge it is moved inside
    assert block(s, 61, 61) == [[RUIN, RUIN + 1, RUIN + 2], [RUIN + 3, RUIN + 4, RUIN + 5], [RUIN + 6, RUIN + 7, RUIN + 8]]


def test_a_ruin_clears_what_it_is_stamped_on(terrain):
    s = blank()
    for x in range(8, 16):
        for y in range(8, 16):
            terrain.paint(s, x, y, "water")
    terrain.paint(s, 22, 10, "forest")
    terrain.paint(s, 14, 10, "ruin:3x3")   # half in the lake
    terrain.paint(s, 21, 9, "ruin:2x2")    # on a corner of the clump of trees: the rest is too thin to stay
    assert block(s, 14, 10) == [[RUIN, RUIN + 1, RUIN + 2], [RUIN + 3, RUIN + 4, RUIN + 5], [RUIN + 6, RUIN + 7, RUIN + 8]]
    assert seams_fit(terrain, s) and all(s.flags[y * MAP + x] == 0 for x in range(14, 17) for y in range(10, 13))
    assert wood_cells(s) == set() and woods_drawn_right(s)
    terrain.paint(s, 15, 11, "land")  # the right button takes a ruin away cell by cell
    assert s.tiles[11 * MAP + 15] == LAND and s.tiles[10 * MAP + 14] == RUIN


def test_bridges_of_any_length(terrain):
    s = blank()
    assert terrain.bridge(s, 10, 20, 16, 20)
    assert block(s, 10, 19, 7, 3) == H_BRIDGE and s.flags[20 * MAP + 13] == 0x10
    s = blank()
    assert terrain.bridge(s, 18, 20, 10, 20)  # dragged right to left, 9 long: the middle is stretched
    assert block(s, 10, 19, 9, 1) == [[300, 301, 302, 302, 302, 303, 304, 305, 306]]
    s = blank()
    assert terrain.bridge(s, 10, 20, 14, 20)  # 5 long: one middle piece
    assert block(s, 10, 19, 5, 1) == [[300, 301, 302, 305, 306]]
    s = blank()
    assert terrain.bridge(s, 20, 10, 20, 16)
    assert block(s, 19, 10, 3, 7) == V_BRIDGE


def test_bridges_that_cannot_be_built_change_nothing(terrain):
    s = blank()
    assert not terrain.bridge(s, 10, 20, 12, 20)   # too short to have two ends
    assert not terrain.bridge(s, 10, 0, 20, 0)     # would stick out of the map
    assert not terrain.bridge(s, 63, 10, 63, 20)
    assert s == blank()


def test_a_tileset_without_water_or_woods_offers_only_land():
    plain = Terrain.learn([blank()])
    assert plain.kinds == ("land", *RUINS)  # ruins are no matter of learning: the forest tileset always has them
    with pytest.raises(ValueError):
        plain.paint(blank(), 1, 1, "water")
    assert not plain.bridge(blank(), 10, 20, 16, 20)
    s = blank()
    s.tiles[0] = 7
    plain.paint(s, 0, 0, "land")
    plain.paint(s, 99, 99, "land")  # off the map: ignored
    assert s == blank()


def test_water_rules_without_wood_rules_do_not_trip_over_tree_marks():
    level = original_level()
    for i, flag in enumerate(level.flags):  # the same world with every tree felled: nothing to learn woods from
        if flag == 0x80:
            level.tiles[i], level.flags[i] = LAND, 0
    lakes_only = Terrain.learn([level] * 3)
    assert "forest" not in lakes_only.kinds and {"land", "water", "bridge"} <= set(lakes_only.kinds)
    s = blank()
    s.flags[10 * MAP + 10] = s.flags[10 * MAP + 11] = 0x80  # cells marked as wood by hand in the Passability tool
    s.tiles[10 * MAP + 11] = 999                            # ... one of them with a tile the brush cannot read
    lakes_only.paint(s, 10, 10, "water")
    assert s.tiles[10 * MAP + 10] == WATER
    assert (s.tiles[10 * MAP + 11], s.flags[10 * MAP + 11]) == (999, 0x80)

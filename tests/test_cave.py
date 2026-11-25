"""Smart painting underground, tested on a made-up dungeon tileset whose rules are known exactly.

Made-up rules: solid rock is 2000 + a mask of the neighbouring cells that are open (north 1,
west 2, south 4, east 8, then the diagonals NW 16, NE 32, SW 64, SE 128); the floor at the foot
of a rock wall to its north is 3000 + a mask of its rock neighbours; other floor is 100. Rock is
never thinner than two cells. Thin walls are built of a stone tile (900) that throws a shadow
(901) on the floor south of it. Paving borders the earthen floor the way dark grass borders land
(500 + corner bits). The code under test is told none of this.
"""
import random

import pytest

from war1edit.scenario import MAP, Scenario
from war1edit.terrain import Terrain

FLOOR, ROCK, FOOT, PAVED, STONE, SHADOW = 100, 2000, 3000, 515, 900, 901
AROUND = ((0, -1), (-1, 0), (0, 1), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1))


def blank():
    return Scenario.blank(123, 2, ROCK, 0x80)


def is_rock(s, x, y):
    return not (0 <= x < MAP and 0 <= y < MAP) or s.flags[y * MAP + x] == 0x80


def mask(s, x, y, rock):
    return sum(1 << i for i, (dx, dy) in enumerate(AROUND) if is_rock(s, x + dx, y + dy) == rock)


def in_clump(s, x, y):
    return any(all(is_rock(s, ox + dx, oy + dy) for dx in (0, 1) for dy in (0, 1))
               for ox, oy in ((x - 1, y - 1), (x, y - 1), (x - 1, y), (x, y)))


def cave_tile(s, x, y):
    """What the made-up rules put in a cell of cave rock or of earthen floor."""
    if is_rock(s, x, y):
        return ROCK + mask(s, x, y, False)
    return FOOT + mask(s, x, y, True) if is_rock(s, x, y - 1) else FLOOR


def cave_drawn_right(s, but=()):
    return all(s.tiles[y * MAP + x] == cave_tile(s, x, y) for y in range(MAP) for x in range(MAP) if (x, y) not in but)


def original_level(seed):
    s = blank()
    rng = random.Random(seed)
    opened = {(x, y) for x0, y0, w, h in ((3, 3, 14, 10), (20, 4, 6, 14), (30, 30, 20, 10), (4, 40, 9, 5), (17, 6, 3, 2))
              for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
    x, y = 40, 12
    for _ in range(500):  # winding caves, dug two cells wide
        opened |= {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
        x, y = max(32, min(60, x + rng.choice((-1, 0, 1)))), max(2, min(26, y + rng.choice((-1, 0, 1))))
    x, y = 30, 52
    for _ in range(300):
        opened |= {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
        x, y = max(2, min(60, x + rng.choice((-1, 0, 1)))), max(44, min(60, y + rng.choice((-1, 0, 1))))
    for x, y in opened:
        s.flags[y * MAP + x] = 0
    for x0, y0 in ((13, 9), (22, 15), (47, 33)):  # pillars of rock standing in rooms
        for x, y in ((x0, y0), (x0 + 1, y0), (x0, y0 + 1), (x0 + 1, y0 + 1)):
            s.flags[y * MAP + x] = 0x80
    thin = True
    while thin:  # the mappers never left rock one cell thick
        thin = [(x, y) for y in range(MAP) for x in range(MAP) if is_rock(s, x, y) and not in_clump(s, x, y)]
        for x, y in thin:
            s.flags[y * MAP + x] = 0
    for y in range(MAP):
        for x in range(MAP):
            s.tiles[y * MAP + x] = cave_tile(s, x, y)
    paved = {(x, y) for x0, y0, w, h in ((33, 33, 6, 4), (37, 34, 8, 2), (41, 32, 3, 3), (6, 6, 5, 3), (22, 6, 3, 4))
             for x in range(x0, x0 + w) for y in range(y0, y0 + h)}  # vertices, in the middle of rooms
    for y in range(MAP):
        for x in range(MAP):
            bits = [v in paved for v in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))]
            if any(bits):
                s.tiles[y * MAP + x] = 500 + bits[0] * 8 + bits[1] * 4 + bits[2] * 2 + bits[3]
    for x0, y0, length in ((32, 37, 14), (5, 43, 6), (21, 12, 4)):  # stone walls across rooms
        for x in range(x0, x0 + length):
            s.tiles[y0 * MAP + x], s.flags[y0 * MAP + x] = STONE, 0x80
            s.tiles[(y0 + 1) * MAP + x] = SHADOW
    return s


@pytest.fixture(scope="module")
def terrain():
    return Terrain.learn([original_level(seed) for seed in (1, 2, 3)])


def room(terrain, s, x0, y0, w, h, kind="land"):
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            terrain.paint(s, x, y, kind)


def test_learns_rock_floor_and_paving_without_any_water(terrain):
    assert (terrain.land, terrain.water) == (FLOOR, None)
    assert terrain.kinds == ("land", f"ground:{PAVED}", "rock")
    paved = terrain.corners[PAVED][0]
    assert terrain.corners[500 + 0b0101] == (0, paved, 0, paved) and terrain.inside == {paved: 0}
    assert STONE not in terrain.rock_tiles and SHADOW not in terrain.foot_tiles
    assert FOOT + 0b110001 not in terrain.corners  # the foot of a wall is no place for paving


def test_floor_is_dug_two_cells_wide_and_the_rock_around_follows(terrain):
    s = blank()
    terrain.paint(s, 10, 10, "land")
    opened = {(x, y) for y in range(MAP) for x in range(MAP) if not is_rock(s, x, y)}
    assert opened == {(10, 10), (11, 10), (10, 11), (11, 11)} and cave_drawn_right(s)
    assert s.tiles[9 * MAP + 10] == ROCK + 0b10000100 and s.tiles[10 * MAP + 10] == FOOT + 0b1110011


def test_a_room_and_a_corridor(terrain):
    s = blank()
    room(terrain, s, 8, 8, 9, 6)
    room(terrain, s, 17, 10, 8, 1)  # the brush widens it to two cells
    room(terrain, s, 25, 6, 6, 10)
    assert cave_drawn_right(s) and s.tiles.count(ROCK) > MAP * MAP - 300
    assert not is_rock(s, 20, 11) and is_rock(s, 20, 12) and is_rock(s, 20, 9)


def test_rock_painted_back_closes_the_cave(terrain):
    s = blank()
    room(terrain, s, 8, 8, 9, 6)
    terrain.paint(s, 12, 10, "rock")  # a pillar two cells wide in the middle of the room
    assert all(is_rock(s, x, y) for x in (12, 13) for y in (10, 11)) and cave_drawn_right(s)
    room(terrain, s, 8, 8, 9, 6, "rock")
    assert s == blank()


def test_rock_one_cell_thick_gives_way(terrain):
    s = blank()
    room(terrain, s, 8, 8, 6, 4)
    room(terrain, s, 15, 8, 6, 4)  # one column of rock is left between the two rooms: no tile draws that
    assert not any(is_rock(s, x, y) and not in_clump(s, x, y) for y in range(MAP) for x in range(MAP))
    assert not is_rock(s, 14, 9) and cave_drawn_right(s)


def test_a_stone_wall_built_by_hand_is_not_cave_rock(terrain):
    s = blank()
    room(terrain, s, 8, 8, 9, 6)
    for x in range(10, 14):
        s.tiles[11 * MAP + x], s.flags[11 * MAP + x] = STONE, 0x80
    before = list(s.tiles)
    terrain.paint(s, 14, 12, f"ground:{PAVED}")
    terrain.paint(s, 9, 12, "rock")
    assert [s.tiles[11 * MAP + x] for x in range(10, 14)] == [STONE] * 4
    terrain.paint(s, 9, 12, "land")
    terrain.paint(s, 14, 12, "land")
    assert s.tiles == before


def test_paving_stops_at_the_foot_of_a_wall(terrain):
    s = blank()
    room(terrain, s, 8, 8, 9, 6)
    room(terrain, s, 9, 9, 7, 4, f"ground:{PAVED}")
    assert s.tiles[10 * MAP + 12] == PAVED and s.tiles[9 * MAP + 12] == PAVED
    assert [s.tiles[8 * MAP + x] for x in range(9, 16)] == [FOOT + 0b110001] * 7  # the wall's foot is untouched
    paved_cells = {(x, y) for y in range(9, 13) for x in range(9, 16)}
    assert cave_drawn_right(s, but=paved_cells | {(x, y) for y in range(9, 14) for x in range(8, 17)})
    room(terrain, s, 9, 9, 7, 4)
    assert cave_drawn_right(s)


def test_paving_painted_on_rock_digs_its_own_floor(terrain):
    s = blank()
    terrain.paint(s, 20, 20, f"ground:{PAVED}")
    assert not is_rock(s, 21, 21) and s.tiles[21 * MAP + 20] == PAVED
    assert s.tiles[20 * MAP + 20] == FOOT + 0b1110011  # under the new wall there is its foot, not paving

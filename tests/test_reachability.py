import pytest

from war1edit.install import EXIT_FLAG, check
from war1edit.scenario import GOLD_MINE, MAP, Scenario, Segment, Unit


ENEMY = {"name": "Grunt", "x": 50, "y": 3}


def divided_map(tileset=0, barrier=0x40):
    s = Scenario.blank(117, tileset, 0)
    s.flags[31::MAP] = [barrier] * MAP
    return s


def test_workers_need_one_reachable_mine_per_player():
    s = divided_map()
    s.units = [Unit(5, 6, 2, 0), Unit(7, 8, 3, 0), Unit(2, 2, 3, 1), Unit(50, 5, 3, 1),
               Unit(8, 9, 2, 2), Unit(1, 2, 3, 3), Unit(1, 1, 2, 4), Unit(54, 6, GOLD_MINE, 4, 250)]
    assert check(s, {GOLD_MINE: (3, 3)}) == [
        ("warn.unreachable_mine", {"player": 0, "x": 5, "y": 6}),
        ("warn.unreachable_mine", {"player": 2, "x": 8, "y": 9}),
        ("warn.unreachable_mine", {"player": 3, "x": 1, "y": 2}),
    ]
    s.units.append(Unit(10, 4, GOLD_MINE, 4, 250))
    assert check(s, {GOLD_MINE: (3, 3)}) == []


def test_workers_without_a_mine():
    s = Scenario.blank(117, 0, 0)
    s.units = [Unit(0, 0, 3, 1), Unit(1, 0, 0, 0)]
    assert check(s, {}) == [("warn.unreachable_mine", {"player": 1, "x": 0, "y": 0})]


def test_worker_can_mine_from_the_far_corner_of_a_blocked_footprint():
    s = Scenario.blank(123, 2, 0, 0x80)
    s.units = [Unit(4, 4, 2, 0), Unit(1, 1, GOLD_MINE, 4, 250)]
    s.flags[4 * MAP + 4] = 0
    assert check(s, {GOLD_MINE: (3, 3)}) == []
    assert check(s, {GOLD_MINE: (2, 2)}) == [("warn.unreachable_mine", {"player": 0, "x": 4, "y": 4})]


@pytest.mark.parametrize("tileset", [0, 1, 2])
def test_only_permanent_terrain_separates_enemies(tileset):
    s = divided_map(tileset, 0x80)
    s.units = [Unit(3, 3, 0, 0), Unit(50, 3, 1, 2)]
    rule = (0x42, 0)
    assert check(s, {}, rule) == ([("warn.unreachable_enemies", ENEMY)] if tileset == 2 else [])
    s.flags[31::MAP] = [0x40] * MAP
    assert check(s, {}, rule) == [("warn.unreachable_enemies", ENEMY)]
    s.flags[5 * MAP + 31] = 0x0C if tileset == 2 else 0x10  # a door or a bridge
    s.walls = [Segment(30, 0, 30, MAP - 1, 0)]
    s.units.append(Unit(31, 5, 32, 4))
    assert check(s, {}, rule) == []


def test_elimination_needs_a_route_to_every_enemy_unit_and_building():
    s = divided_map()
    s.units = [Unit(2, 4, 0, 0), Unit(45, 4, 33, 3), Unit(3, 4, 1, 4), Unit(48, 4, 32, 0)]  # a farm trains nobody
    s.victory = 2
    farm = ("warn.unreachable_enemies", {"name": "Farm (orc)", "x": 45, "y": 4})
    assert check(s, {}) == [farm]
    s.units.append(Unit(3, 3, 33, 1))
    assert check(s, {}) == [farm]  # one enemy within reach is not enough: all must go
    s.units.pop()
    s.victory = 1  # overrides the slot's elimination rule
    assert check(s, {}, (2, 0)) == []
    s.victory = 2
    s.units.pop(1)  # no enemies left to defeat
    assert check(s, {}) == []


def test_rescue_checks_only_player_zero_heroes_and_marked_exits():
    s = divided_map()
    s.units = [Unit(4, 4, 15, 0), Unit(50, 4, 18, 4), Unit(50, 5, 0, 0), Unit(60, 2, 1, 3)]
    rule = (6, 1)
    s.flags[4 * MAP + 48] = EXIT_FLAG | 0x10
    s.flags[4 * MAP + 31] |= EXIT_FLAG  # an exit in water cannot be entered
    assert check(s, {}, rule) == [("warn.unreachable_exit", {})]
    s.victory = 2
    assert check(s, {}, rule) == []
    s.victory = 6
    s.units[1].player = 0
    assert check(s, {}) == []
    s.units[1].player = 4
    s.flags[4 * MAP + 4] = EXIT_FLAG | 0x40  # a hero already on an exit needs no steps
    assert check(s, {}) == []


def test_diagonal_route_to_exit_and_no_wrap_at_map_edges():
    s = Scenario.blank(123, 2, 0, 0x80)
    s.units = [Unit(63, 0, 18, 0)]
    s.victory = 4
    s.flags[63], s.flags[MAP] = 0, EXIT_FLAG
    assert check(s, {}) == [("warn.unreachable_exit", {})]
    s.flags[2 * MAP + 61] = EXIT_FLAG
    s.flags[MAP + 62] = 0
    assert check(s, {}) == []


def test_every_enemy_must_be_reachable_to_be_eliminated():
    s = divided_map()
    s.units = [Unit(2, 4, 0, 0), Unit(10, 4, 33, 1), Unit(45, 4, 33, 3)]
    s.victory = 2
    assert check(s, {}) == [("warn.unreachable_enemies", {"name": "Farm (orc)", "x": 45, "y": 4})]
    s.units.append(Unit(40, 10, 34, 0))  # units trained in a barracks over there can reach it
    assert check(s, {}) == []


def test_a_rescue_needs_as_many_heroes_at_the_exits_as_it_asks_for():
    s = divided_map()
    s.flags[4 * MAP + 10] = EXIT_FLAG
    s.units = [Unit(4, 4, 15, 0), Unit(50, 4, 18, 0)]
    s.victory, s.heroes = 4, 2
    assert check(s, {}) == [("warn.unreachable_exit", {})]
    s.heroes = 1
    assert check(s, {}) == []

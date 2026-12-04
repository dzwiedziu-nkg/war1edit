import struct

import pytest

from war1edit.i18n import set_language
from war1edit.level import (BRIEFING_MAX, OBJECTIVES_MAX, LevelError, briefing_entry, build_briefing,
                            build_info, build_passable, build_terrain, decode_level, encode_text, refs,
                            slot_number, slot_race, tileset_of)
from war1edit.scenario import GOLD_MINE, Route, ScenarioError, Segment, Unit

UNITS = bytes.fromhex("62283204fe0c" "522c2800" "46140101")  # mine 3000 gold, human town hall, grunt
ROADS = bytes.fromhex("502a582a00")
AI = struct.pack("<12H", 70, 5, 30, 9, 0xffff, 0, 51, 9, 0xffff, 0, 5, 7)
TERRAIN = struct.pack("<4096H", *range(4096))
PASSABLE = struct.pack("<4096H", *([0x80] * 4096))


def decode(info, briefing=b"Go.\0"):
    return decode_level(119, info, TERRAIN, PASSABLE, briefing)


@pytest.mark.parametrize("text_first", [True, False])
@pytest.mark.parametrize("ai", [b"", AI])
def test_build_is_identity(fake_level, text_first, ai):
    info = fake_level(units=UNITS, roads=ROADS, text_first=text_first, ai=ai)
    s = decode(info, b"Brief text. \0")
    assert build_info(info, s) == info
    assert build_terrain(s) == TERRAIN and build_passable(s) == PASSABLE
    assert build_briefing(s) == b"Brief text. \0"


def test_palette_cycle_can_start_at_index_zero(fake_level):
    info = bytearray(fake_level(ai=AI))
    info[0xDD] = 0  # first palette index of the first cycle
    template = bytes(info)
    s = decode(template)
    assert s.routes == [Route(70, [(51, 9)]), Route(30, [(5, 7)])]
    assert build_info(template, s) == template


@pytest.mark.parametrize("original,choice,expected", [(0x42, 6, (0x46, 2)), (0x12, 2, (0x02, 3))])
def test_write_victory_word_and_quota(fake_level, original, choice, expected):
    info = bytearray(fake_level())
    struct.pack_into("<H2xH", info, 0x8E, original, 3)
    template = bytes(info)
    s = decode(template)
    assert build_info(template, s) == template
    s.victory, s.heroes = choice, 2
    built = build_info(template, s)
    assert struct.unpack_from("<H2xH", built, 0x8E) == expected


def test_decoded_values(fake_level):
    s = decode(fake_level(units=UNITS, roads=ROADS))
    assert (s.slot, s.tileset, s.allowed) == (119, 0, 0x00200983)
    assert s.units == [Unit(49, 20, GOLD_MINE, 4, gold=3000), Unit(41, 22, 40, 0), Unit(35, 10, 1, 1)]
    assert s.roads == [Segment(40, 21, 44, 21, 0)] and s.walls == []
    assert s.lumber == [400, 1000, 0, 0, 0] and s.gold == [1000, 1000, 0, 0, 0]
    assert s.camera == (35, 16) and s.objectives == "destroy\nall" and s.briefing == "Go."
    assert s.tiles[5] == 5 and s.flags[5] == 0x80


@pytest.mark.parametrize("text_first", [True, False])
def test_edit_survives_rebuild(fake_level, text_first):
    info = fake_level(units=UNITS, roads=ROADS, text_first=text_first, ai=AI)
    s = decode(info)
    s.units += [Unit(1, 2, 0, 0), Unit(60, 60, GOLD_MINE, 4, gold=30000)]
    s.roads.append(Segment(3, 3, 3, 9, 1))
    s.walls.append(Segment(5, 5, 8, 5, 2))
    s.objectives += "\nand hold the bridge now"
    s.briefing = "A much longer briefing than before."
    s.gold[0], s.lumber[1], s.allowed, s.camera = 1234, 77, 0x7FFFFF, (10, 20)
    s.tiles[7], s.flags[7] = 300, 0x40
    rebuilt = build_info(info, s)
    assert decode_level(119, rebuilt, build_terrain(s), build_passable(s), build_briefing(s)) == s
    head_end = info.index(b"\xff" * 4, 0xDC) + 10
    known = {*range(4), *range(0x5C, 0x84), 0x94, 0x95, *range(0xCC, 0xD0), head_end - 6, head_end - 5}
    assert all(rebuilt[i] == info[i] for i in range(head_end) if i not in known)


def test_polish_and_other_accented_letters_become_plain_ones():
    """The game's font has no Polish letters: they are written without their marks instead of being refused."""
    assert encode_text("Zażółć gęślą jaźń. ŁÓDŹ", 100, "text.objectives") == b"Zazolc gesla jazn. LODZ"
    assert encode_text("Café „Orków” — 3…", 100, "text.objectives") == b'Cafe "Orkow" - 3...'


def test_text_unencodable():
    with pytest.raises(ScenarioError, match="Ж"):
        encode_text("Жуть", 100, "text.objectives")
    set_language("pl")
    with pytest.raises(ScenarioError, match="Cele misji.*Ж"):
        encode_text("Жуть", 100, "text.objectives")


@pytest.mark.parametrize("text_first", [False, True])
def test_route_edit_moves_both_pointers(fake_level, text_first):
    info = fake_level(units=UNITS, roads=ROADS, text_first=text_first, ai=AI)
    s = decode(info)
    assert s.routes == [Route(70, [(51, 9)]), Route(30, [(5, 7)])]
    s.routes[0].points.append((3, 62))
    s.routes[1] = Route(17, [(63, 1)])
    rebuilt = build_info(info, s)
    start = info.index(AI, 0xDC)
    marker = start + len(AI)
    assert rebuilt[start:marker + 6] == struct.pack(
        "<15H", 70, 5, 17, 12, 0xffff, 0, 51, 9, 0, 3, 62, 0xffff, 0, 63, 1)
    for old, new in [(0x94, 0x94), (marker + 4, marker + 10)]:
        assert struct.unpack_from("<H", rebuilt, new)[0] == struct.unpack_from("<H", info, old)[0] + 6
    assert decode(rebuilt) == s


def test_add_routes_to_empty_table_and_drop_empty_routes(fake_level):
    info = fake_level()
    s = decode(info)
    path = Route(0, [(3, 2)])
    s.routes = [Route(25, []), path, Route(100, [])]
    rebuilt = build_info(info, s)
    start = info.index(b"\xff" * 4, 0xDC)
    assert rebuilt[start:start + 16] == struct.pack("<8H", 0, 3, 0xffff, 0, 3, 2, 0xffff, 0xffff)
    assert decode(rebuilt).routes == [path]
    s.routes = [Route(100, [])]
    assert build_info(rebuilt, s) == info


def test_route_index_must_point_to_a_route_start(fake_level):
    damaged = bytearray(AI)
    struct.pack_into("<H", damaged, 6, 8)
    with pytest.raises(LevelError):
        decode(fake_level(ai=damaged))


@pytest.mark.parametrize("routes", [None, [Route(20, [(37, 12)] * n) for n in (82, 8, 1, 1, 1)]])
def test_level_size_limit_includes_text_and_lists(fake_level, routes):
    info = fake_level(objectives=b"")
    s = decode(info)
    s.routes = routes
    space = 3000 - len(build_info(info, s))
    s.units = [Unit(0, 0, 0, 0)] * (space // 4)
    s.objectives = "x" * (space % 4)
    built = build_info(info, s)
    assert len(built) == 3000 and decode(built).routes == (routes or [])
    s.objectives += "x"
    with pytest.raises(ScenarioError, match="3000"):
        build_info(info, s)


def test_text_length_and_newlines():
    assert encode_text("a\nb", 3, "text.objectives") == b"a\nb"
    assert len(encode_text("x" * OBJECTIVES_MAX, OBJECTIVES_MAX, "text.objectives")) == 39
    with pytest.raises(ScenarioError, match="40"):
        encode_text("x" * (OBJECTIVES_MAX + 1), OBJECTIVES_MAX, "text.objectives")
    with pytest.raises(ScenarioError):
        encode_text("a\nb", BRIEFING_MAX, "text.briefing", newlines=False)
    with pytest.raises(ScenarioError):
        encode_text("a\tb", 100, "text.objectives")


def test_build_rejects_bad_scenario(fake_level):
    info = fake_level(units=UNITS)
    s = decode(info)
    s.objectives = "this objective text is far longer than any original"
    with pytest.raises(ScenarioError):
        build_info(info, s)
    s = decode(info)
    s.units[0].gold = None
    with pytest.raises(ScenarioError):
        build_info(info, s)


def test_slot_helpers(fake_level):
    assert [slot_race(117), slot_race(118), slot_number(117), slot_number(139), slot_number(140)] == [0, 1, 1, 12, 12]
    assert [briefing_entry(s) for s in (117, 118, 139, 140)] == [444, 432, 455, 443]
    assert refs(fake_level()) == (63, 64, 189, 190, 191)
    assert tileset_of(fake_level(tileset=2)) == 2


@pytest.mark.parametrize("damage", [
    lambda b: b[:0x60],                       # cut inside the fixed part
    lambda b: b[:0xDC] + bytes(40),           # no markers
    lambda b: b + b"junk",                    # bytes nobody accounts for
    lambda b: b[:-3],                         # cut inside the lists
    lambda b: b[:0xD4] + b"\x10\x00" + b[0xD6:],  # unknown tileset
])
def test_damaged_level_rejected(fake_level, damage):
    with pytest.raises(LevelError):
        decode(damage(fake_level(units=UNITS, roads=ROADS)))


@pytest.mark.parametrize("units", ["03040000", "62283204000c", "0204000a"])  # odd x, mine marker, player 10
def test_bad_unit_rejected(fake_level, units):
    with pytest.raises(LevelError):
        decode(fake_level(units=bytes.fromhex(units)))


def test_wrong_map_size_rejected(fake_level):
    with pytest.raises(LevelError):
        decode_level(119, fake_level(), TERRAIN[:-2], PASSABLE, b"\0")

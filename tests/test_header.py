"""Header settings a scenario may override; left unset, the slot's own values stay."""
import json
import struct

import pytest

from war1edit.level import AI_PRESETS, LevelError, build_info, decode_level
from war1edit.scenario import Scenario, ScenarioError

TERRAIN = struct.pack("<4096H", *range(4096))
PASSABLE = struct.pack("<4096H", *([0] * 4096))


def decode(info, original=None):
    return decode_level(119, info, TERRAIN, PASSABLE, b"Go.\0", original)


def words(info, *offsets):
    return [struct.unpack_from("<H", info, at)[0] for at in offsets]


def test_a_computer_opponent_preset_writes_production_and_rally_words_only(fake_level):
    template = fake_level()
    s = decode(template)
    assert s.ai is None and build_info(template, s) == template
    s.ai = "hard"
    built = build_info(template, s)
    # barracks, church/temple, tower: both race words each; then rally start, growth interval, phase, cap
    assert words(built, 0x3A, 0x3C, 0x3E, 0x40, 0x42, 0x44) == [310, 310, 620, 620, 760, 760]
    assert words(built, 0xA2, 0xAC, 0xB6, 0xC0) == [4, 2, 0, 12]
    changed = {at for at in range(len(built)) if built[at] != template[at]}
    assert changed <= {*range(0x3A, 0x46), 0xA2, 0xA3, 0xAC, 0xAD, 0xB6, 0xB7, 0xC0, 0xC1}
    assert decode(built, template).ai == "hard" and decode(built).ai is None  # known only against the slot's own


def test_presets_come_from_the_original_missions():
    assert AI_PRESETS["easy"] == (1000, 2400, 2400, 1, 3, 6)      # H12's delays with H3's small parties
    assert AI_PRESETS["normal"] == (600, 1200, 1600, 2, 3, 9)     # H9/O9
    assert AI_PRESETS["hard"] == (310, 620, 760, 4, 2, 12)        # H7/O7 production, H12/O12 rallies


def test_the_opponent_is_kept_in_the_file_which_older_editors_refuse():
    s = Scenario.blank(117, 0, 1)
    assert "ai" not in s.to_json()
    s.ai = "easy"
    assert json.loads(s.to_json())["version"] == 3 and Scenario.from_bytes(s.to_json().encode()) == s
    s.ai = "brutal"
    with pytest.raises(ScenarioError):
        s.validate()


UPGRADES = [[(row + owner) % (3 if row in (0, 1, 2, 9) else 2) for owner in range(5)]
            for row in range(10)]
HEADER_FIELDS = ("races", "upgrades", "next_slot", "controllers", "music")


@pytest.mark.parametrize("field,value,offset,encoded", [
    ("races", [1, 0], 0x84, b"\x01\x00\x00\x00"),
    ("upgrades", UPGRADES, 0x04, b"".join(bytes(row) for row in UPGRADES)),
    ("next_slot", 117, 0xCA, b"\x77\x00"),
    ("next_slot", 140, 0xCA, b"\x8e\x00"),
    ("next_slot", 0, 0xCA, b"\xff\xff"),
    ("controllers", [2, 1, 2], 0x89, b"\x02\x01\x02"),
    ("music", 2, 0xC8, b"\x02\x00"),
    ("music", 7, 0xC8, b"\x07\x00"),
])
def test_header_field_round_trip(fake_level, field, value, offset, encoded):
    template = fake_level()
    s = decode(template)
    assert getattr(s, field) is None and field not in s.to_dict()
    assert build_info(template, s) == template
    setattr(s, field, value)
    assert s.to_dict()["version"] == 3 and Scenario.from_json(s.to_json()) == s
    built = build_info(template, s)
    assert built == template[:offset] + encoded + template[offset + len(encoded):]
    assert decode(built, template) == s
    for inherited in (decode(built), decode(built, built)):
        assert all(getattr(inherited, name) is None for name in HEADER_FIELDS)


@pytest.mark.parametrize("field,bad", [
    ("races", []), ("races", [0, 2]), ("races", [-1, 0]),
    ("controllers", [1] * 5), ("controllers", [1, 0, 2]), ("controllers", [3, 1, 2]),
    ("upgrades", 1), ("upgrades", UPGRADES[:-1]), ("upgrades", [[0] * 4] + UPGRADES[1:]),
    ("next_slot", 116), ("next_slot", 141), ("next_slot", 65535),
    ("next_slot", False), ("next_slot", 117.0), ("music", 1), ("music", 8), ("music", 2.0),
])
def test_invalid_header_values(field, bad):
    s = Scenario.blank(117, 0, 1)
    setattr(s, field, bad)
    with pytest.raises(ScenarioError):
        s.validate()


@pytest.mark.parametrize("row", range(10))
def test_only_finished_upgrade_levels_fit_each_row(row):
    s = Scenario.blank(117, 0, 1)
    s.upgrades = [r.copy() for r in UPGRADES]
    for bad in (-1, 3 if row in (0, 1, 2, 9) else 2, 0x80):
        s.upgrades[row][4] = bad
        with pytest.raises(ScenarioError):
            s.validate()


@pytest.mark.parametrize("bad", [True, 1.0, "1"])
def test_header_fields_require_whole_numbers(bad):
    s = Scenario.blank(117, 0, 1)
    for field, value in (("races", [bad, 0]), ("controllers", [1, bad, 2]),
                         ("upgrades", [[bad] * 5] + UPGRADES[1:]), ("next_slot", bad), ("music", bad)):
        with pytest.raises(ScenarioError):
            Scenario.from_dict(s.to_dict() | {field: value})


def test_unknown_successor_can_be_inherited_but_cannot_be_an_override(fake_level):
    template = fake_level()
    unknown = bytearray(template)
    struct.pack_into("<H", unknown, 0xCA, 2)  # subtracting 2 alone would mistake this for the finale
    assert decode(unknown, unknown).next_slot is None
    with pytest.raises(LevelError):
        decode(unknown, template)

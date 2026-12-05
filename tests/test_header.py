"""Header settings a scenario may override; left unset, the slot's own values stay."""
import json
import struct

import pytest

from war1edit.level import AI_PRESETS, build_info, decode_level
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

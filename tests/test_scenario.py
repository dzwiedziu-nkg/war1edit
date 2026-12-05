import json

import pytest

from war1edit.scenario import GOLD_MINE, Route, Scenario, ScenarioError, Segment, Unit, compress, expand


def sample():
    s = Scenario.blank(slot=121, tileset=1, tile=7)
    s.units += [Unit(3, 4, 2, 0), Unit(10, 10, GOLD_MINE, 4, gold=25000)]
    s.roads = [Segment(1, 2, 4, 2, 0)]
    s.gold[0] = 1500
    s.allowed = 0b111
    s.camera = (5, 6)
    s.objectives = "Destroy all"
    return s


def test_blank():
    s = Scenario.blank(117, 0, 9)
    assert len(s.tiles) == 4096 and set(s.tiles) == {9}
    assert s.gold == [0] * 5 and s.lumber == [0] * 5 and s.units == []
    assert s.flags == [0] * 4096 and Scenario.blank(117, 0, 9, flag=0x80).flags[4095] == 0x80


def test_json_roundtrip():
    s = sample()
    assert Scenario.from_json(s.to_json()) == s
    assert json.loads(s.to_json())["format"] == "war1edit-scenario"


def test_optional_routes_roundtrip():
    s = sample()
    assert "routes" not in json.loads(s.to_json())
    assert Scenario.from_json(s.to_json()).routes is None
    for routes in ([], [Route(100, []), Route(0, [(0, 0), (63, 63)])]):
        s.routes = routes
        assert Scenario.from_json(s.to_json()) == s


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(version=4),  # a format newer than this editor
    lambda d: d.update(format="x"),
    lambda d: d["tiles"].pop(),
    lambda d: d["tiles"].__setitem__(0, 70000),
    lambda d: d["units"][0].update(x=64),
    lambda d: d["units"][0].update(player=5),
    lambda d: d["units"][0].update(type=256),
    lambda d: d["units"][1].update(gold=-1),
    lambda d: d.update(gold=[1, 2]),
    lambda d: d.update(allowed=2**32),
    lambda d: d.update(objectives=5),
    lambda d: d.update(camera=[64, 0]),
    lambda d: d.update(routes=[{"weight": 100, "points": [[64, 0]]}]),
    lambda d: d.update(routes=[{"weight": 101, "points": []}]),
    lambda d: d.update(routes=[{"weight": True, "points": []}]),
    lambda d: d.update(routes=[{"weight": 100, "points": [[5]]}]),
    lambda d: d.update(routes=[""]),
    lambda d: d.update(tileset=3),
    lambda d: d.update(slot=5),
    lambda d: d["roads"][0].update(x2=99),
    lambda d: d.pop("walls"),
    lambda d: d.update(units="none"),
    lambda d: d["tiles"].__setitem__(0, True),
    lambda d: d["flags"].pop(),
    lambda d: d.pop("flags"),
    lambda d: d["units"][1].update(gold=None),   # a mine needs its gold
    lambda d: d["units"][0].update(gold=250),    # only mines hold gold
    lambda d: d["units"][1].update(gold=1001),   # the game stores gold in steps of 250
    lambda d: d["units"][1].update(gold=64000),
])
def test_from_json_rejects(mutate):
    d = json.loads(sample().to_json())
    mutate(d)
    with pytest.raises(ScenarioError):
        Scenario.from_json(json.dumps(d))


@pytest.mark.parametrize("text", ["{nope", "[]", "null", ""])
def test_from_json_rejects_non_scenario(text):
    with pytest.raises(ScenarioError):
        Scenario.from_json(text)


def test_from_bytes_copes_with_what_text_editors_write():
    s = sample()
    assert Scenario.from_bytes(b"\xef\xbb\xbf" + s.to_json().encode()) == s  # UTF-8 with a byte-order mark
    for other in (b"\xff\xfe{\x00", s.to_json().encode("utf-16")):
        with pytest.raises(ScenarioError):
            Scenario.from_bytes(other)


def test_segments():
    assert len(expand([Segment(1, 1, 2, 2, 3)])) == 4
    assert expand([Segment(4, 2, 1, 2, 0)]) == expand([Segment(1, 2, 4, 2, 0)])
    assert compress(expand([Segment(1, 2, 4, 2, 0)])) == [Segment(1, 2, 4, 2, 0)]
    assert compress({(5, 5): 0, (6, 5): 1}) == [Segment(5, 5, 5, 5, 0), Segment(6, 5, 6, 5, 1)]
    assert compress({(1, 3): 0, (1, 2): 0}) == [Segment(1, 2, 1, 2, 0), Segment(1, 3, 1, 3, 0)]


def test_victory_is_kept_in_the_file_and_checked():
    s = Scenario.blank(117, 0, 1)
    assert s.victory is None and "victory" not in s.to_json()  # older files and the default: the slot's goal
    s.victory, s.heroes = 4, 2
    assert Scenario.from_bytes(s.to_json().encode()) == s
    for victory, heroes in ((3, 1), (2, 0), (4, 300)):
        s.victory, s.heroes = victory, heroes
        with pytest.raises(ScenarioError):
            s.validate()


def test_files_with_new_fields_say_so_so_that_older_editors_refuse_them():
    """An older war1edit would open such a file and drop the fields on its next save."""
    s = Scenario.blank(117, 0, 1)
    assert json.loads(s.to_json())["version"] == 1  # nothing new in it: older editors read it as before
    s.victory = 2
    assert json.loads(s.to_json())["version"] == 2 and Scenario.from_bytes(s.to_json().encode()) == s


def test_victory_must_be_a_whole_number():
    s = Scenario.blank(117, 0, 1)
    for wrong in (4.0, True, "2"):
        text = json.loads(s.to_json())
        text.update(version=2, victory=wrong)
        with pytest.raises(ScenarioError):
            Scenario.from_json(json.dumps(text))

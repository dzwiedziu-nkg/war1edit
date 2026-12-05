import pytest

from war1edit.archive import Archive
from war1edit.install import (InstallError, backup_path, check, install, original_levels, restore_all,
                              restore_slot, slot_infos)
from war1edit.level import read_level
from war1edit.scenario import GOLD_MINE, Route, Scenario, ScenarioError, Segment, Unit


def disk(path):
    return Archive.from_bytes(path.read_bytes())


def edited(path, slot=117):
    s = read_level(disk(path), slot)
    s.units.append(Unit(7, 9, 2, 0))
    s.roads.append(Segment(1, 1, 5, 1, 0))
    s.tiles[100], s.flags[100] = 3, 0x40
    s.objectives, s.briefing = "hold the\nford", "A new briefing."
    s.allowed, s.gold[0] = 0x7, 4321
    return s


def test_slot_infos(fake_game):
    infos = slot_infos(fake_game)
    assert len(infos) == 24
    first = infos[0]
    assert (first.slot, first.race, first.number, first.tileset, first.modified) == (117, 0, 1, 0, False)
    assert first.objectives == "destroy\nall"
    assert (infos[1].slot, infos[1].race, infos[23].number, infos[23].tileset) == (118, 1, 12, 1)


def test_slot_infos_rejects_short_archive(tmp_path, make_archive):
    path = tmp_path / "DATA.WAR"
    path.write_bytes(make_archive([b"x"] * 10))
    with pytest.raises(InstallError):
        slot_infos(path)


def test_install_roundtrip(fake_game):
    original = fake_game.read_bytes()
    before = disk(fake_game)
    s = edited(fake_game)
    install(fake_game, s)
    after = disk(fake_game)
    assert read_level(after, 117) == s
    changed = {i for i in range(len(after)) if after.raw[i] != before.raw[i]}
    assert changed == {117, 45, 46, 444}
    assert all(after.raw[i][3] == 0x20 for i in changed)  # still stored the way the game stored them
    assert backup_path(fake_game).read_bytes() == original
    info = slot_infos(fake_game)[0]
    assert info.modified and info.objectives == "destroy\nall"  # the slot's own goal, not the scenario's text


def test_two_installs_coexist_and_restore_slot(fake_game):
    original = disk(fake_game)
    first, second = edited(fake_game, 117), edited(fake_game, 119)
    install(fake_game, first)
    install(fake_game, second)
    now = disk(fake_game)
    assert read_level(now, 117) == first and read_level(now, 119) == second
    restore_slot(fake_game, 117)
    now = disk(fake_game)
    assert all(now.raw[i] == original.raw[i] for i in (117, 45, 46, 444))
    assert read_level(now, 119) == second
    assert [i.modified for i in slot_infos(fake_game)[:3]] == [False, False, True]
    restore_all(fake_game)
    assert fake_game.read_bytes() == original.to_bytes()


def test_install_into_another_slot_of_the_same_kind(fake_game):
    s = edited(fake_game, 117)
    s.routes = [Route(100, [(4, 9)])]
    install(fake_game, s, slot=119)
    moved = read_level(disk(fake_game), 119)
    assert moved.slot == 119 and moved.units == s.units and moved.objectives == s.objectives
    assert moved.routes == [] and s.routes == [Route(100, [(4, 9)])]
    assert not slot_infos(fake_game)[0].modified


@pytest.mark.parametrize("target", [118, 125])  # other race; other tileset
def test_install_into_mismatched_slot_refused(fake_game, target):
    original = fake_game.read_bytes()
    with pytest.raises(InstallError):
        install(fake_game, edited(fake_game, 117), slot=target)
    assert fake_game.read_bytes() == original and not backup_path(fake_game).exists()


def test_install_with_unusable_text_changes_nothing(fake_game):
    original = fake_game.read_bytes()
    s = edited(fake_game)
    s.objectives = "жуть"  # Polish letters lose their marks; Cyrillic has no plain form
    with pytest.raises(ScenarioError):
        install(fake_game, s)
    assert fake_game.read_bytes() == original and not backup_path(fake_game).exists()


def test_install_refuses_oversized_level_before_writing(fake_game):
    original = fake_game.read_bytes()
    s = edited(fake_game)
    s.routes = [Route(100, [(1, 2)] * 500)]
    with pytest.raises(ScenarioError, match="3000"):
        install(fake_game, s)
    assert fake_game.read_bytes() == original and list(fake_game.parent.iterdir()) == [fake_game]


def test_install_entity_limit(fake_game):
    original = fake_game.read_bytes()
    s = Scenario.blank(117, 0, 5)
    s.units = [Unit(i % 64, i // 64, 0, 0) for i in range(200)]
    s.units.append(Unit(10, 10, GOLD_MINE, 4, gold=250))
    assert check(s, {}) == [("err.too_many_units", {"count": 201, "limit": 200})]
    with pytest.raises(InstallError, match="201.*200"):
        install(fake_game, s)
    assert fake_game.read_bytes() == original and list(fake_game.parent.iterdir()) == [fake_game]

    s.units.pop()
    assert check(s, {}) == []
    install(fake_game, s)
    assert read_level(disk(fake_game), s.slot).units == s.units


def test_a_patched_game_takes_more_units(fake_game):
    s = Scenario.blank(117, 0, 5)
    s.units = [Unit(i % 64, i // 64, 0, 0) for i in range(300)]
    assert check(s, {}, limit=712) == []
    install(fake_game, s, limit=712)
    assert read_level(disk(fake_game), s.slot).units == s.units
    s.units += [Unit(i % 64, 10 + i // 64, 0, 0) for i in range(413)]
    assert check(s, {}, limit=712)[0] == ("err.too_many_units", {"count": 713, "limit": 712})


def test_install_refuses_tiles_the_tileset_lacks(fake_game):
    original = fake_game.read_bytes()
    s = edited(fake_game)
    s.tiles[0] = 30  # the stand-in tileset has tiles 0-29
    with pytest.raises(InstallError):
        install(fake_game, s)
    assert fake_game.read_bytes() == original and not backup_path(fake_game).exists()


def test_restore_slot_needs_backup(fake_game):
    with pytest.raises(InstallError):
        restore_slot(fake_game, 117)


def test_original_levels_by_tileset(fake_game):
    from war1edit.terrain import Terrain
    levels = original_levels(disk(fake_game), 0)
    assert [level.slot for level in levels] == [117, 118, 119, 120]
    assert Terrain.learn(levels).usual_flag == {5: 0x80, 0: 0, 1: 0, 2: 0, 3: 0}
    assert original_levels(disk(fake_game), 2) == []


def test_check_warnings():
    footprints = {40: (3, 3), 2: (1, 1), GOLD_MINE: (3, 3)}
    s = Scenario.blank(117, 0, 1)
    assert [key for key, _ in check(s, footprints)] == ["warn.no_player_units"]
    s.units = [Unit(10, 10, 40, 0), Unit(11, 11, 2, 0), Unit(62, 62, 40, 1), Unit(30, 30, 2, 0),
               Unit(40, 40, GOLD_MINE, 4, gold=250)]
    s.flags[30 * 64 + 30] = 0x80                      # a peasant in the trees
    s.flags[40 * 64 + 40] = 0x80                      # a mine may sit on rock or trees
    found = check(s, footprints)
    assert [key for key, _ in found] == ["warn.overlap", "warn.out_of_map", "warn.on_blocked"]
    assert found[0][1] == {"name": "Peasant", "x": 11, "y": 11}
    s.flags[30 * 64 + 30] = 0x10                      # a bridge is fine
    assert "warn.on_blocked" not in [key for key, _ in check(s, footprints)]
    s.units.append(Unit(1, 1, 200, 0))                # a type the game does not have
    assert ("warn.unknown_unit", {"type": 200, "x": 1, "y": 1}) in check(s, footprints)


def test_a_level_patched_game_takes_bigger_level_descriptions(fake_game):
    from war1edit.scenario import Segment
    s = Scenario.blank(117, 0, 5)
    s.units = [Unit(i % 64, i // 64, 0, 0) for i in range(700)]
    s.roads = [Segment(x, 20, x, 20, 0) for x in range(64)]
    with pytest.raises(ScenarioError, match="3000"):
        install(fake_game, s, limit=712)
    install(fake_game, s, limit=712, level_limit=8192)
    assert read_level(disk(fake_game), s.slot).units == s.units

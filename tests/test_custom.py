"""A unit of the author's own in one of the game's unused unit types: written into a copy of the user's game."""
import shutil
import struct

import pytest

from war1edit import custom
from war1edit.archive import Archive
from war1edit.custom import Custom
from war1edit.install import InstallError, backup_path, find_data_war
from war1edit.patch import patch_state, read_stats, restore, set_patches, set_stats


@pytest.fixture
def game(game_dir, tmp_path):
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    return copy / "WAR.EXE", find_data_war(copy)


def bank(data_war, kind):
    """Where a unit type's animations start in the game's animation programs (DATA.WAR entry 212)."""
    return struct.unpack_from("<H", Archive.from_bytes(data_war.read_bytes()).get(212), 2 * kind)[0]


def test_the_game_as_sold_has_no_unit_of_the_authors(game):
    exe, data_war = game
    assert custom.read(exe) == {} and 19 in custom.DONORS and 2 not in custom.DONORS


def test_a_custom_unit_takes_the_look_and_the_numbers_of_the_unit_it_is_made_from(game):
    exe, data_war = game
    stock = read_stats(exe)
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    assert custom.read(exe) == {20: Custom("Warden", 19)}
    assert patch_state(exe) == {"custom", "pictures"}  # the picture needs the patch that shows every unit
    now = read_stats(exe)
    for key in ("hp", "armor", "damage", "piercing", "range"):
        assert now[key][20] == stock[key][19] and now[key][30] == stock[key][30], key
    assert bank(data_war, 20) == bank(data_war, 19) and not backup_path(data_war).exists()  # an ogre's already
    custom.write(exe, data_war, {20: Custom("Lancer", 6), 30: Custom("Bones", 27)})
    assert custom.read(exe) == {20: Custom("Lancer", 6), 30: Custom("Bones", 27)}
    assert bank(data_war, 20) == bank(data_war, 6) != bank(data_war, 19) and bank(data_war, 30) == bank(data_war, 27)
    assert bank(backup_path(data_war), 20) == bank(data_war, 19)  # the game's own archive is kept first
    assert read_stats(exe)["hp"][20] == stock["hp"][6] and read_stats(exe)["hp"][30] == stock["hp"][27]


def test_a_new_name_keeps_the_numbers_and_another_look_brings_its_own(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    numbers = read_stats(exe)
    numbers["hp"][20], numbers["damage"][20] = 99, 21
    set_stats(exe, numbers)
    custom.write(exe, data_war, {20: Custom("Guard", 19)})
    assert custom.read(exe) == {20: Custom("Guard", 19)} and read_stats(exe)["hp"][20] == 99
    custom.write(exe, data_war, {20: Custom("Guard", 8)})  # an archer now: his hit points, range and arrows
    now = read_stats(exe)
    assert (now["hp"][20], now["range"][20], now["damage"][20]) == (now["hp"][8], now["range"][8], now["damage"][8])


def test_taking_the_custom_units_away_leaves_the_game_as_it_was(game):
    exe, data_war = game
    stock_exe, stock_data = exe.read_bytes(), data_war.read_bytes()
    set_patches(exe, {"pictures", "heroes"})
    patched = exe.read_bytes()
    custom.write(exe, data_war, {20: Custom("Lancer", 6), 30: Custom("Bones", 27)})
    custom.write(exe, data_war, {30: Custom("Bones", 27)})
    assert custom.read(exe) == {30: Custom("Bones", 27)} and bank(data_war, 20) == bank(backup_path(data_war), 20)
    custom.write(exe, data_war, {})
    assert exe.read_bytes() == patched and custom.read(exe) == {}  # the other patches stay as they were
    assert Archive.from_bytes(data_war.read_bytes()).get(212) == Archive.from_bytes(stock_data).get(212)
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    restore(exe)  # the original game: no patches, no unit of the author's
    assert exe.read_bytes() == stock_exe


@pytest.mark.parametrize("unit", [Custom("", 19), Custom("Elevenchars", 19), Custom("Zażółć", 19), Custom("@1W@2ar", 19),
                                  Custom("Worker", 2), Custom("Hurt", 16), Custom("Dragon", 20)])
def test_a_name_or_a_look_the_game_cannot_take_is_refused(game, unit):
    exe, data_war = game
    stock_exe, stock_data = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {20: unit})
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {29: Custom("Sentry", 19)})  # the type the Medivh patch borrows from
    assert exe.read_bytes() == stock_exe and data_war.read_bytes() == stock_data


def test_custom_units_live_with_every_patch_and_keep_their_names_through_them(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Lancer", 6), 30: Custom("Bones", 27)})
    everything = {"pictures", "medivh", "heroes", "castle", "custom", "units", "level"}
    set_patches(exe, everything)
    assert patch_state(exe) == everything and custom.read(exe) == {20: Custom("Lancer", 6), 30: Custom("Bones", 27)}
    set_patches(exe, {"medivh"})  # what the unit needs cannot be switched off under it
    assert patch_state(exe) == {"medivh", "custom", "pictures"}


def test_the_editor_draws_a_custom_unit_as_the_unit_it_is_made_from(game_dir):
    from war1edit import gfx
    from war1edit.gfx import UNIT_NAMES, Assets, sprite_entry
    arc = Archive.from_bytes(find_data_war(game_dir).read_bytes())
    try:
        gfx.set_custom({20: ("Lancer", 6)})
        assert UNIT_NAMES[20] == "Lancer" and sprite_entry(20) == sprite_entry(6) and 30 not in UNIT_NAMES
        assets = Assets.load(arc, arc.get(117))
        assert assets.sprites[20].tobytes() == assets.sprites[6].tobytes() and assets.footprints[20] == (1, 1)
    finally:
        gfx.set_custom({})
    assert 20 not in UNIT_NAMES and sprite_entry(20) is None


def test_every_unit_a_custom_unit_can_be_made_from_has_a_picture_in_the_editor(game_dir):
    from war1edit import gfx
    from war1edit.gfx import Assets
    arc = Archive.from_bytes(find_data_war(game_dir).read_bytes())
    try:
        for donor in custom.DONORS:
            gfx.set_custom({20: ("Test", donor)})
            assert Assets.load(arc, arc.get(117)).sprites[20].size[0] > 0, donor
    finally:
        gfx.set_custom({})


def test_custom_units_go_away_cleanly_without_the_copies_beside_the_game(game):
    from war1edit.patch import backup_path as exe_backup
    exe, data_war = game
    stock_exe, stock_programs = exe.read_bytes(), Archive.from_bytes(data_war.read_bytes()).get(212)
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    exe_backup(exe).unlink()  # somebody tidied up
    backup_path(data_war).unlink()
    custom.write(exe, data_war, {})
    assert custom.read(exe) == {} and Archive.from_bytes(data_war.read_bytes()).get(212) == stock_programs
    set_patches(exe, set())
    assert exe.read_bytes() == stock_exe  # the gold warning and the Dragon are the game's again
    custom.write(exe, data_war, {30: Custom("Bones", 27)})
    exe_backup(exe).unlink()
    restore(exe)
    assert exe.read_bytes() == stock_exe


def test_the_animations_follow_the_game_file_when_the_archive_is_restored_under_it(game):
    from war1edit.install import restore_all
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    restore_all(data_war)  # the archive as sold, WAR.EXE still with the unit
    assert bank(data_war, 20) != bank(data_war, 6)
    custom.sync(exe, data_war)
    assert bank(data_war, 20) == bank(data_war, 6)
    restore(exe)
    custom.sync(exe, data_war)
    assert bank(data_war, 20) == bank(data_war, 29) == bank(data_war, 19)


def test_a_write_that_fails_half_way_leaves_both_files_as_they_were(game, monkeypatch):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    before = exe.read_bytes(), data_war.read_bytes()

    def fail(*args, **kwargs):
        raise InstallError("err.io", path=data_war, reason="disk full")
    monkeypatch.setattr("war1edit.custom.write_archive", fail)
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    assert (exe.read_bytes(), data_war.read_bytes()) == before and custom.read(exe) == {20: Custom("Warden", 19)}


def test_units_another_window_defined_meanwhile_are_not_swept_away(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    seen = custom.read(exe)
    custom.write(exe, data_war, {**seen, 30: Custom("Bones", 27)})  # another window
    with pytest.raises(InstallError) as refused:
        custom.write(exe, data_war, {20: Custom("Guard", 19)}, seen)
    assert refused.value.key == "err.exe_changed" and custom.read(exe) == {20: Custom("Warden", 19), 30: Custom("Bones", 27)}


def test_the_patch_of_the_names_is_switched_with_the_units_only(game):
    exe, data_war = game
    set_patches(exe, {"custom", "heroes"})  # asked for by name: not without a unit
    assert patch_state(exe) == {"heroes"}
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    numbers = read_stats(exe)
    numbers["hp"][20] = 77
    set_stats(exe, numbers)
    set_stats(exe, None)  # the game's own numbers again: the unit stays, with what it was given
    assert custom.read(exe) == {20: Custom("Lancer", 6)} and read_stats(exe)["hp"][20] == 77
    assert read_stats(exe)["hp"][0] == 60


@pytest.mark.parametrize("programs", [b"", bytes(40), b"\xff" * 64])  # empty, short, starts outside itself
def test_a_damaged_animation_entry_stops_the_change_before_the_game_file_is_touched(game, programs):
    exe, data_war = game
    arc = Archive.from_bytes(data_war.read_bytes())
    arc.put(212, programs)  # cut short: no room for every type's word
    data_war.write_bytes(arc.to_bytes())
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    assert (exe.read_bytes(), data_war.read_bytes()) == before

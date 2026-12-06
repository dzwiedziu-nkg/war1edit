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
    assert custom.read(exe, data_war) == {} and 19 in custom.DONORS and 2 not in custom.DONORS


def test_a_custom_unit_takes_the_look_and_the_numbers_of_the_unit_it_is_made_from(game):
    exe, data_war = game
    stock = read_stats(exe)
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    assert custom.read(exe, data_war) == {20: Custom("Warden", 19)}
    assert patch_state(exe) == {"custom", "pictures"}  # the picture needs the patch that shows every unit
    now = read_stats(exe)
    for key in ("hp", "armor", "damage", "piercing", "range"):
        assert now[key][20] == stock[key][19] and now[key][30] == stock[key][30], key
    assert bank(data_war, 20) == bank(data_war, 19) and not backup_path(data_war).exists()  # an ogre's already
    custom.write(exe, data_war, {20: Custom("Lancer", 6), 30: Custom("Bones", 27)})
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6), 30: Custom("Bones", 27)}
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
    assert custom.read(exe, data_war) == {20: Custom("Guard", 19)} and read_stats(exe)["hp"][20] == 99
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
    assert custom.read(exe, data_war) == {30: Custom("Bones", 27)} and bank(data_war, 20) == bank(backup_path(data_war), 20)
    custom.write(exe, data_war, {})
    assert exe.read_bytes() == patched and custom.read(exe, data_war) == {}  # the other patches stay as they were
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
    assert patch_state(exe) == everything and custom.read(exe, data_war) == {20: Custom("Lancer", 6), 30: Custom("Bones", 27)}
    set_patches(exe, {"medivh"})  # what the unit needs cannot be switched off under it
    assert patch_state(exe) == {"medivh", "custom", "pictures"}


def test_the_editor_draws_a_custom_unit_as_the_unit_it_is_made_from(game_dir):
    from war1edit import gfx
    from war1edit.gfx import UNIT_NAMES, Assets, sprite_entry
    arc = Archive.from_bytes(find_data_war(game_dir).read_bytes())
    try:
        gfx.set_custom({20: ("Lancer", 6, None)})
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
            gfx.set_custom({20: ("Test", donor, None)})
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
    assert custom.read(exe, data_war) == {} and Archive.from_bytes(data_war.read_bytes()).get(212) == stock_programs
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
    assert (exe.read_bytes(), data_war.read_bytes()) == before and custom.read(exe, data_war) == {20: Custom("Warden", 19)}


def test_units_another_window_defined_meanwhile_are_not_swept_away(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Warden", 19)})
    seen = custom.read(exe, data_war)
    custom.write(exe, data_war, {**seen, 30: Custom("Bones", 27)})  # another window
    with pytest.raises(InstallError) as refused:
        custom.write(exe, data_war, {20: Custom("Guard", 19)}, seen)
    assert refused.value.key == "err.exe_changed" and custom.read(exe, data_war) == {20: Custom("Warden", 19), 30: Custom("Bones", 27)}


def test_the_patch_of_the_names_is_switched_with_the_units_only(game):
    exe, data_war = game
    set_patches(exe, {"custom", "heroes"})  # asked for by name: not without a unit
    assert patch_state(exe) == {"heroes"}
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    numbers = read_stats(exe)
    numbers["hp"][20] = 77
    set_stats(exe, numbers)
    set_stats(exe, None)  # the game's own numbers again: the unit stays, with what it was given
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6)} and read_stats(exe)["hp"][20] == 77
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


# --- a picture of the unit's own -------------------------------------------------------------------------------

def painted(data_war, donor, colour=250):
    """The donor's picture with one pixel of every frame's corner repainted, as the game keeps a sprite."""
    from war1edit import gfx
    from war1edit.scenario import SLOTS
    arc = Archive.from_bytes(data_war.read_bytes())
    palette, steady = gfx.unit_colours(arc, arc.get(SLOTS[0]))
    data = arc.get(gfx.sprite_entry(donor))
    sheet = gfx.sprite_sheet(data, palette)
    _, width, height = gfx.sprite_size(data)
    for x in range(0, sheet.width, width):
        for y in range(0, sheet.height, height):
            sheet.putpixel((x, y), colour)
    return gfx.sheet_sprite(sheet, data, palette, steady)


def test_a_custom_unit_wears_a_picture_of_its_own_kept_after_the_games_entries(game):
    exe, data_war = game
    stock = exe.read_bytes()
    lancer, bones = painted(data_war, 6), painted(data_war, 27, 251)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6, lancer)}
    arc = Archive.from_bytes(data_war.read_bytes())
    # each type has its place, kept empty while it has no picture, and the editor's mark ends them
    assert len(arc) == 586 and arc.get(583) == lancer and arc.raw[584] == b"" and b"war1edit" in arc.get(585)
    assert read_stats(exe)["picture"][0] & 0xFFF == 583 + 2  # the game counts its entries from 2
    assert bank(data_war, 20) == bank(data_war, 6)  # and it still moves as a knight
    custom.write(exe, data_war, {20: Custom("Lancer", 6), 30: Custom("Bones", 27, bones)})
    arc = Archive.from_bytes(data_war.read_bytes())
    assert len(arc) == 586 and arc.raw[583] == b"" and arc.get(584) == bones
    assert read_stats(exe)["picture"][1] & 0xFFF == 584 + 2
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6), 30: Custom("Bones", 27, bones)}
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer), 30: Custom("Bones", 27, bones)})
    arc = Archive.from_bytes(data_war.read_bytes())
    assert [len(arc), arc.get(583), arc.get(584)] == [586, lancer, bones]
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6, lancer), 30: Custom("Bones", 27, bones)}
    custom.write(exe, data_war, {})
    arc, kept = Archive.from_bytes(data_war.read_bytes()), Archive.from_bytes(backup_path(data_war).read_bytes())
    assert len(arc) == 583 and [arc.get(i) for i in range(583)] == [kept.get(i) for i in range(583)]
    set_patches(exe, set())  # the patch that shows every unit came with the first unit and stays until taken off
    assert exe.read_bytes() == stock


def test_a_change_that_stopped_between_the_two_files_gives_no_unit_anothers_picture(game, monkeypatch):
    exe, data_war = game
    bones, other = painted(data_war, 27, 251), painted(data_war, 27, 252)
    custom.write(exe, data_war, {30: Custom("Bones", 27, bones)})
    archive = data_war.read_bytes()
    custom.write(exe, data_war, {20: Custom("Ghoul", 27, other), 30: Custom("Bones", 27, bones)})
    data_war.write_bytes(archive)  # as if the editor had stopped after WAR.EXE: the archive is the old one
    assert custom.read(exe, data_war) == {20: Custom("Ghoul", 27), 30: Custom("Bones", 27, bones)}
    custom.sync(exe, data_war)
    assert custom.read(exe, data_war) == {20: Custom("Ghoul", 27), 30: Custom("Bones", 27, bones)}


@pytest.mark.parametrize("tail", [[b"\4\0\0\0abcd", b""], [b"\4\0\0\0abcd", b"\4\0\0\0efgh", b""]])
def test_entries_after_the_games_that_only_look_like_the_editors_are_left_alone(game, tail):
    exe, data_war = game
    arc = Archive.from_bytes(data_war.read_bytes())
    arc.raw += tail  # another tool's: a picture or two and an empty entry, but no mark of the editor's
    data_war.write_bytes(arc.to_bytes())
    before = data_war.read_bytes()
    custom.sync(exe, data_war)  # as on opening the game
    assert data_war.read_bytes() == before and not backup_path(data_war).exists()
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {20: Custom("Lancer", 6, painted(data_war, 6))})
    assert data_war.read_bytes() == before


def test_a_picture_that_is_not_drawn_like_the_donors_is_refused_before_anything_is_written(game):
    exe, data_war = game
    before = exe.read_bytes(), data_war.read_bytes()
    lancer = painted(data_war, 6)  # 75 frames of 32 by 32
    cut_short = lancer[:len(lancer) - 40]
    outside = bytearray(lancer)
    outside[4 + 2] = 40  # the first frame is said to be wider than the canvas
    for sprite, donor in ((lancer, 0), (cut_short, 6), (bytes(outside), 6), (b"", 6), (lancer[:3], 6)):
        with pytest.raises(InstallError) as refused:
            custom.write(exe, data_war, {20: Custom("Odd", donor, sprite)})
        assert refused.value.key == "err.custom_picture" and (exe.read_bytes(), data_war.read_bytes()) == before


def test_missions_installed_and_restored_afterwards_leave_the_picture_where_it_is(game):
    from war1edit.install import install, restore_slot
    from war1edit.level import read_level
    exe, data_war = game
    lancer = painted(data_war, 6)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    s = read_level(Archive.from_bytes(backup_path(data_war).read_bytes()), 117)
    s.units = s.units[:-1]
    install(data_war, s)
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6, lancer)}
    assert len(read_level(Archive.from_bytes(data_war.read_bytes()), 117).units) == len(s.units)
    restore_slot(data_war, 117)
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6, lancer)}


def test_a_picture_lost_with_the_archive_gives_way_to_the_donors(game):
    from war1edit.install import restore_all
    exe, data_war = game
    lancer = painted(data_war, 6)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    restore_all(data_war)  # the archive as sold, WAR.EXE still asking for entry 583
    assert custom.read(exe, data_war) == {20: Custom("Lancer", 6)}  # what can still be had of the unit
    custom.sync(exe, data_war)
    knight = read_stats(exe)["picture"][0] & 0xFFF
    assert knight == gfx_entry(6) + 2 and bank(data_war, 20) == bank(data_war, 6)
    written = exe.read_bytes(), data_war.read_bytes()
    custom.sync(exe, data_war)  # nothing out of step: nothing written
    assert (exe.read_bytes(), data_war.read_bytes()) == written


def gfx_entry(kind):
    from war1edit.gfx import sprite_entry
    return sprite_entry(kind)


def test_a_picture_changed_in_another_window_meanwhile_is_not_overwritten(game):
    exe, data_war = game
    lancer, other = painted(data_war, 6), painted(data_war, 6, 251)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    seen = custom.read(exe, data_war)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, other)})
    with pytest.raises(InstallError) as refused:
        custom.write(exe, data_war, {20: Custom("Rider", 6, lancer)}, seen)
    assert refused.value.key == "err.exe_changed" and custom.read(exe, data_war) == {20: Custom("Lancer", 6, other)}


def test_an_archive_with_entries_that_are_not_the_editors_takes_no_picture(game):
    exe, data_war = game
    arc = Archive.from_bytes(data_war.read_bytes())
    arc.raw.append(arc.raw[0])  # somebody else's entry after the game's
    data_war.write_bytes(arc.to_bytes())
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        custom.write(exe, data_war, {20: Custom("Lancer", 6, painted(data_war, 6))})
    assert (exe.read_bytes(), data_war.read_bytes()) == before
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})  # a unit without a picture of its own leaves them alone
    assert len(Archive.from_bytes(data_war.read_bytes())) == 584
    assert backup_path(data_war).read_bytes() == before[1]  # and the file as it was is kept first, as ever


def test_a_donor_whose_own_picture_cannot_be_read_gives_no_measure_for_a_picture(game):
    exe, data_war = game
    lancer = painted(data_war, 6)
    arc = Archive.from_bytes(data_war.read_bytes())
    arc.raw[285] = arc.raw[285][:40]  # the knight's picture, cut short
    data_war.write_bytes(arc.to_bytes())
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError) as refused:
        custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    assert refused.value.key == "err.custom_picture" and (exe.read_bytes(), data_war.read_bytes()) == before


def test_the_editor_draws_a_custom_unit_in_its_own_picture(game):
    from war1edit import gfx
    exe, data_war = game
    lancer = painted(data_war, 6)
    arc = Archive.from_bytes(data_war.read_bytes())
    try:
        gfx.set_custom({20: ("Lancer", 6, lancer)})
        assets = gfx.Assets.load(arc, arc.get(117))
        assert assets.sprites[20].getpixel((0, 0))[3] == 255 and assets.sprites[6].getpixel((0, 0))[3] == 0
        gfx.set_custom({20: ("Lancer", 6, None)})
        assert gfx.Assets.load(arc, arc.get(117)).sprites[20].tobytes() == assets.sprites[6].tobytes()
    finally:
        gfx.set_custom({})


def test_a_sheet_that_cannot_be_written_leaves_the_one_already_there(game, tmp_path, monkeypatch):
    exe, data_war = game
    arc = Archive.from_bytes(data_war.read_bytes())
    sheet = tmp_path / "sheet.png"
    custom.save_sheet(sheet, arc, Custom("Lancer", 6))
    painted_over = sheet.read_bytes()

    def full(self, target, *args, **kwargs):  # half a picture gets out before the disk is full
        target.write(b"half") if hasattr(target, "write") else open(target, "wb").write(b"half")
        raise OSError("disk full")
    monkeypatch.setattr("PIL.Image.Image.save", full)
    with pytest.raises(InstallError) as refused:
        custom.save_sheet(sheet, arc, Custom("Lancer", 6))
    assert refused.value.key == "err.io" and sheet.read_bytes() == painted_over


def test_opening_a_game_changes_nothing_of_a_program_file_that_is_in_step(game):
    from war1edit.stats import TABLES
    exe, data_war = game
    blob = bytearray(exe.read_bytes())
    at = TABLES["hp"].at[20]
    blob[at:at + 2] = (123).to_bytes(2, "little")  # another tool's number for the unused type
    exe.write_bytes(blob)
    custom.sync(exe, data_war)
    assert exe.read_bytes() == bytes(blob) and not backup_path(data_war).exists()
    custom.write(exe, data_war, {30: Custom("Bones", 27)})
    written = exe.read_bytes(), data_war.read_bytes()
    custom.sync(exe, data_war)
    assert (exe.read_bytes(), data_war.read_bytes()) == written


def test_a_picture_left_from_another_donor_by_a_change_that_stopped_is_not_worn(game):
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Bowman", 8, painted(data_war, 8))})  # 50 frames
    archive = data_war.read_bytes()
    custom.write(exe, data_war, {20: Custom("Rider", 6, painted(data_war, 6))})  # 75 frames
    data_war.write_bytes(archive)  # stopped after WAR.EXE: a knight with the archer's picture and animations
    assert custom.read(exe, data_war) == {20: Custom("Rider", 6)}
    custom.sync(exe, data_war)
    assert custom.read(exe, data_war) == {20: Custom("Rider", 6)} and bank(data_war, 20) == bank(data_war, 6)
    assert read_stats(exe)["picture"][0] & 0xFFF == gfx_entry(6) + 2


def test_a_picture_with_more_in_it_than_its_frames_can_show_is_refused(game):
    exe, data_war = game
    before = exe.read_bytes(), data_war.read_bytes()
    padded = painted(data_war, 6) + bytes(200_000)  # the game would hold all of it in memory, twice
    with pytest.raises(InstallError) as refused:
        custom.write(exe, data_war, {20: Custom("Lancer", 6, padded)})
    assert refused.value.key == "err.custom_picture" and (exe.read_bytes(), data_war.read_bytes()) == before


def test_a_program_file_that_asks_for_a_picture_among_somebody_elses_entries_is_said(game):
    exe, data_war = game
    stock = Archive.from_bytes(data_war.read_bytes())
    custom.write(exe, data_war, {30: Custom("Bones", 27, painted(data_war, 27))})
    stock.raw.append(stock.raw[0])  # another archive under the program file: 584 entries, none the editor's
    data_war.write_bytes(stock.to_bytes())
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        custom.sync(exe, data_war)
    assert (exe.read_bytes(), data_war.read_bytes()) == before


def test_defining_one_unit_leaves_the_other_types_numbers_to_whoever_set_them(game):
    from war1edit.stats import TABLES
    exe, data_war = game
    blob = bytearray(exe.read_bytes())
    at = TABLES["hp"].at[30]
    blob[at:at + 2] = (123).to_bytes(2, "little")  # another tool's number for the unused type
    exe.write_bytes(blob)
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    custom.write(exe, data_war, {20: Custom("Rider", 6)})
    assert read_stats(exe)["hp"][30] == 123
    custom.write(exe, data_war, {20: Custom("Rider", 6), 30: Custom("Bones", 27)})
    custom.write(exe, data_war, {20: Custom("Rider", 6)})  # a unit that goes takes its numbers with it
    assert read_stats(exe)["hp"][30] == read_stats(exe)["hp"][29]


def test_nothing_is_put_in_step_over_a_change_that_could_not_be_taken_back(game):
    exe, data_war = game
    lancer = painted(data_war, 6)
    custom.write(exe, data_war, {20: Custom("Lancer", 6, lancer)})
    with_picture = data_war.read_bytes()
    restore(exe)  # as a change left it: no unit in the program file, its picture still in the archive ...
    data_war.write_bytes(with_picture)
    left = exe.with_name(exe.name + ".war1edit-undo")
    left.write_bytes(b"the program file from before")  # ... and the way back still lying beside the game
    with pytest.raises(InstallError) as refused:
        custom.sync(exe, data_war)
    assert refused.value.key == "err.undo_left" and data_war.read_bytes() == with_picture
    left.unlink()
    custom.sync(exe, data_war)
    assert len(Archive.from_bytes(data_war.read_bytes())) == 583


@pytest.mark.parametrize("cut", [True, False])
def test_a_donor_that_cannot_be_read_says_nothing_against_the_picture_kept_for_its_unit(game, cut):
    from war1edit.gfx import sprite_entry
    exe, data_war = game
    custom.write(exe, data_war, {20: Custom("Lancer", 6, painted(data_war, 6))})
    arc = Archive.from_bytes(data_war.read_bytes())
    if cut:  # the game's own knight, cut short
        arc.raw[sprite_entry(6)] = arc.raw[sprite_entry(6)][:5]
    else:  # or said to have 32768 frames more than it has
        knight = bytearray(arc.get(sprite_entry(6)))
        knight[1] ^= 0x80
        arc.put(sprite_entry(6), bytes(knight))
    data_war.write_bytes(arc.to_bytes())
    before = exe.read_bytes(), data_war.read_bytes()
    with pytest.raises(InstallError):
        custom.sync(exe, data_war)  # not: the painting thrown out for not fitting
    assert (exe.read_bytes(), data_war.read_bytes()) == before

import os

import pytest

from war1edit.archive import Archive
from war1edit.i18n import set_language
from war1edit.install import (InstallError, backup_path, ensure_backup, find_data_war,
                              restore_all, write_archive)


@pytest.fixture
def game(fake_game):
    return fake_game.rename(fake_game.with_name("data.war"))  # lower case: the name must not matter


def test_find_case_insensitive(game):
    assert find_data_war(game.parent.parent) == game
    assert find_data_war(game.parent) == game


def test_find_none(tmp_path):
    with pytest.raises(InstallError):
        find_data_war(tmp_path)
    with pytest.raises(InstallError):
        find_data_war(tmp_path / "no-such-folder")


def test_find_ambiguous(game):
    (game.parent.parent / "DATA.WAR").write_bytes(game.read_bytes())
    with pytest.raises(InstallError):
        find_data_war(game.parent.parent)


def test_find_ignores_backup_and_temp_files(game):
    ensure_backup(game)
    (game.parent / "data.war.tmp").write_bytes(b"leftover")
    assert find_data_war(game.parent.parent) == game


def test_error_message_is_localized(tmp_path):
    with pytest.raises(InstallError) as e:
        find_data_war(tmp_path)
    english = str(e.value)
    set_language("pl")
    assert str(tmp_path) in english and str(tmp_path) in str(e.value) and english != str(e.value)


def test_backup_once(game, make_archive):
    orig = game.read_bytes()
    b = ensure_backup(game)
    assert b == backup_path(game) and b.name == "data.war.war1edit-orig" and b.read_bytes() == orig
    game.write_bytes(make_archive([b"changed", b"two", b"three"], packed={1}))
    ensure_backup(game)
    assert b.read_bytes() == orig


def test_backup_refuses_non_archive(tmp_path):
    p = tmp_path / "DATA.WAR"
    p.write_bytes(b"not an archive")
    with pytest.raises(InstallError):
        ensure_backup(p)
    assert not backup_path(p).exists()


def test_write_requires_backup(game):
    orig = game.read_bytes()
    arc = Archive.from_bytes(orig)
    arc.put(0, b"X")
    with pytest.raises(InstallError):
        write_archive(game, arc, {0})
    assert game.read_bytes() == orig


def test_write_and_restore(game):
    orig = game.read_bytes()
    ensure_backup(game)
    arc = Archive.from_bytes(orig)
    arc.put(1, b"TWO!")
    write_archive(game, arc, {1})
    now = Archive.from_bytes(game.read_bytes())
    assert now.get(1) == b"TWO!" and now.raw[0] == arc.raw[0] and now.raw[2] == arc.raw[2]
    assert not list(game.parent.glob("*.tmp"))
    assert backup_path(game).read_bytes() == orig
    restore_all(game)
    assert game.read_bytes() == orig


def test_write_rejects_undeclared_change(game):
    orig = game.read_bytes()
    ensure_backup(game)
    arc = Archive.from_bytes(orig)
    arc.put(0, b"X")
    arc.put(2, b"Y")
    with pytest.raises(InstallError):
        write_archive(game, arc, {0})
    arc.raw.append(b"")
    with pytest.raises(InstallError):
        write_archive(game, arc, {0, 2})
    assert game.read_bytes() == orig


def test_write_failure_leaves_original(game, monkeypatch):
    orig = game.read_bytes()
    ensure_backup(game)
    arc = Archive.from_bytes(orig)
    arc.put(0, b"X")

    def locked(*args):
        raise PermissionError("locked")

    monkeypatch.setattr(os, "replace", locked)
    with pytest.raises(InstallError):
        write_archive(game, arc, {0})
    assert game.read_bytes() == orig and not list(game.parent.glob("*.tmp"))


def test_restore_without_backup(game):
    with pytest.raises(InstallError):
        restore_all(game)


def test_restore_refuses_backup_cut_inside_its_last_entry(game):
    orig = game.read_bytes()
    ensure_backup(game)
    backup_path(game).write_bytes(orig[:-5])
    with pytest.raises(InstallError):
        restore_all(game)
    assert game.read_bytes() == orig


def test_restore_refuses_backup_that_is_some_other_archive(game, make_archive):
    orig = game.read_bytes()
    ensure_backup(game)
    backup_path(game).write_bytes(make_archive([b"x"] * 10))
    with pytest.raises(InstallError):
        restore_all(game)
    assert game.read_bytes() == orig


def test_restore_refuses_damaged_backup(game):
    orig = game.read_bytes()
    ensure_backup(game)
    backup_path(game).write_bytes(orig[:10])
    with pytest.raises(InstallError):
        restore_all(game)
    assert game.read_bytes() == orig


def test_bringing_heroes_out_needs_heroes_and_an_exit():
    from war1edit.install import check
    from war1edit.scenario import Scenario, Unit
    s = Scenario.blank(117, 0, 0)
    s.units = [Unit(5, 5, 0, 0)]
    s.victory = 4
    keys = [key for key, _ in check(s, {})]
    assert "warn.no_exit" in keys and "warn.no_heroes" in keys
    s.units.append(Unit(6, 6, 15, 0))  # Lothar
    s.flags[10 * 64 + 10] = 0x20
    keys = [key for key, _ in check(s, {})]
    assert "warn.no_exit" not in keys and "warn.no_heroes" not in keys


def test_inherited_hero_quota_and_combined_exit_flag(fake_level):
    import struct
    from war1edit.install import check
    from war1edit.level import victory_rule
    from war1edit.scenario import Scenario, Unit
    template = bytearray(fake_level())
    struct.pack_into("<H2xH", template, 0x8E, 0x46, 2)
    rule = victory_rule(bytes(template))
    s = Scenario.blank(117, 0, 0)
    s.units = [Unit(1, 2, 15, 0), Unit(2, 2, 18, 1)]
    assert check(s, {}, rule) == [("warn.no_exit", {}), ("warn.no_heroes", {"n": 2})]
    s.flags[7] = 0x30
    assert check(s, {}, rule) == [("warn.no_heroes", {"n": 2})]
    s.victory, s.heroes = 4, 1
    assert check(s, {}, rule) == []
    s.flags[7], s.victory = 0, 2
    assert check(s, {}, rule) == []


def test_units_the_game_cannot_draw_for_their_side_are_reported():
    """WAR.EXE keeps pictures for player 0's race and for the computer players' race (with the shared creatures);
    a unit without a picture on its side is in the game all the same, invisible."""
    from war1edit.install import check
    from war1edit.scenario import Scenario, Unit
    ogre, spider, grunt, footman, keep, spire = 19, 21, 1, 0, 48, 49
    s = Scenario.blank(117, 0, 1)  # Humans 1: player 0 human, computer players orcs
    s.units = [Unit(1, 1, ogre, 0), Unit(3, 1, ogre, 1), Unit(5, 1, spider, 0), Unit(7, 1, grunt, 0),
               Unit(9, 1, footman, 1), Unit(11, 1, keep, 0), Unit(20, 1, ogre, 4), Unit(17, 1, ogre, 0)]
    invisible = lambda s, races: [(d["name"], d["player"], d["count"], d["x"], d["y"])
                                  for key, d in check(s, {}, races=races) if key == "warn.invisible"]
    assert invisible(s, (0, 1)) == [("Ogre", 0, 2, 1, 1), ("Grunt", 0, 1, 7, 1), ("Footman", 1, 1, 9, 1),
                                    ("Stormwind Keep", 0, 1, 11, 1)]  # the castles only exist in the last missions
    assert not invisible(s, None) and "warn.invisible" not in [key for key, _ in check(s, {})]
    s.slot, s.units = 139, [Unit(1, 1, keep, 0), Unit(9, 1, spire, 0), Unit(20, 1, spire, 1)]
    assert invisible(s, (0, 1)) == [("Blackrock Spire", 0, 1, 9, 1)]  # player 0 gets the capital of his own race


def test_characters_have_their_pictures_only_in_their_missions_whoever_owns_them():
    from war1edit.install import check
    from war1edit.scenario import Scenario, Unit
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(1, 1, 0, 0), Unit(3, 1, 15, 4)]  # a footman and a captive (neutral) Lothar in Humans 1
    assert [d["name"] for key, d in check(s, {}, races=(0, 1)) if key == "warn.invisible"] == ["Lothar"]
    s.slot = 123  # Humans 4, where the game has his picture
    assert "warn.invisible" not in [key for key, _ in check(s, {}, races=(0, 1))]


def test_an_unwinnable_goal_is_warned_about_before_invisible_units():
    """The install dialog shows the first twelve warnings only."""
    from war1edit.install import check
    from war1edit.scenario import Scenario, Unit
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(2 * k, 1, kind, 0) for k, kind in enumerate((1, 3, 5, 7, 9, 11, 13, 19, 22, 23, 25, 27, 28))]
    s.victory = 4  # bring heroes to an exit: there are neither
    keys = [key for key, _ in check(s, {}, races=(0, 1))]
    assert keys[:2] == ["warn.no_exit", "warn.no_heroes"] and keys.count("warn.invisible") == 13


def test_a_race_the_game_does_not_know_raises_no_picture_warnings():
    from war1edit.install import check
    from war1edit.scenario import Scenario, Unit
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(1, 1, 0, 0)]
    assert check(s, {}, races=(2, 1)) == []


def test_a_change_that_fails_goes_back_without_needing_room_on_the_disk(tmp_path, monkeypatch):
    from war1edit import install
    from war1edit.install import InstallError, undoable
    game, first_copy = tmp_path / "DATA.WAR", tmp_path / "DATA.WAR.war1edit-orig"
    game.write_bytes(b"as it was")
    with undoable(game):  # a change that ends well stays, and leaves nothing lying about
        game.write_bytes(b"changed")
    assert game.read_bytes() == b"changed" and sorted(tmp_path.iterdir()) == [game]

    def full(path, blob):
        raise InstallError("err.io", path=path, reason="disk full")
    with pytest.raises(RuntimeError):
        with undoable(game):
            with undoable(game):  # a part of the change that is a change itself: the whole goes back together
                game.write_bytes(b"half done")
            first_copy.write_bytes(b"changed")  # the first copy, made on the way
            monkeypatch.setattr(install, "_replace_file", full)  # and now nothing more can be written
            raise RuntimeError("stopped")
    assert game.read_bytes() == b"changed" and sorted(tmp_path.iterdir()) == [game]
    with pytest.raises(InstallError):  # no room even for keeping the file as it was: nothing is begun
        with undoable(game):
            game.write_bytes(b"never")
    assert game.read_bytes() == b"changed" and sorted(tmp_path.iterdir()) == [game]


def test_a_file_that_cannot_be_put_back_keeps_its_copy_and_the_others_go_back(tmp_path, monkeypatch):
    import os
    from war1edit.install import InstallError, undoable
    exe, archive = tmp_path / "WAR.EXE", tmp_path / "DATA.WAR"
    exe.write_bytes(b"program")
    archive.write_bytes(b"archive")
    real = os.replace

    def refuse(source, target):  # the program file is held by something: no renaming over it
        if str(target) == str(exe):
            raise PermissionError("in use")
        real(source, target)
    with pytest.raises(RuntimeError):
        with undoable(exe, archive):
            archive.write_bytes(b"changed")  # the program file is not touched: nothing of it to put back
            monkeypatch.setattr(os, "replace", refuse)
            raise RuntimeError("stopped")
    assert (exe.read_bytes(), archive.read_bytes()) == (b"program", b"archive")
    assert sorted(tmp_path.iterdir()) == [archive, exe]
    with pytest.raises(RuntimeError):
        with undoable(exe, archive):
            exe.write_bytes(b"changed too")
            archive.write_bytes(b"changed")
            raise RuntimeError("stopped")
    kept = tmp_path / "WAR.EXE.war1edit-undo"
    assert archive.read_bytes() == b"archive" and exe.read_bytes() == b"changed too" and kept.read_bytes() == b"program"
    monkeypatch.setattr(os, "replace", real)
    with pytest.raises(InstallError) as refused:  # the copy is the only way back: no new change over it
        with undoable(exe, archive):
            archive.write_bytes(b"never")
    assert refused.value.key == "err.undo_left" and kept.read_bytes() == b"program" and archive.read_bytes() == b"archive"


def test_no_archive_is_written_over_a_change_that_could_not_be_taken_back(game):
    orig = game.read_bytes()
    left = game.with_name(game.name + ".war1edit-undo")
    left.write_bytes(b"the archive from before")  # the only way back from a change that stopped half-way
    with pytest.raises(InstallError) as refused:
        ensure_backup(game)  # what lies here now is not the game's own file to keep a first copy of
    assert refused.value.key == "err.undo_left" and not backup_path(game).exists()
    left.unlink()
    ensure_backup(game)
    left.write_bytes(b"the archive from before")
    arc = Archive.from_bytes(orig)
    arc.put(1, b"TWO!")
    for change in (lambda: write_archive(game, arc, {1}), lambda: restore_all(game)):
        with pytest.raises(InstallError) as refused:
            change()
        assert refused.value.key == "err.undo_left" and game.read_bytes() == orig


def test_a_change_knows_its_own_file_under_another_spelling_of_the_path(game):
    from war1edit.install import undoable
    again = game.parent / ".." / game.parent.name / game.name
    with undoable(game):
        ensure_backup(again)  # a part of the same change: not stopped by the copy that change keeps
    assert backup_path(game).exists()


def test_a_change_knows_its_own_file_when_it_is_a_link_that_a_write_replaces(game):
    from war1edit.install import _replace_file, undoable
    link = game.with_name("LINK.WAR")
    try:
        link.symlink_to(game)
    except OSError:
        pytest.skip("no links to files here")
    with undoable(link):
        _replace_file(link, game.read_bytes())  # the link gives way to a file of its own
        ensure_backup(link)
    assert backup_path(link).exists() and not link.is_symlink()

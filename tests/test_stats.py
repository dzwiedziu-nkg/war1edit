"""The numbers of units and buildings, kept in WAR.EXE: read and changed on a copy of the user's game."""
import shutil

import pytest

from war1edit.install import InstallError
from war1edit.patch import (PATCHES, backup_path, original_stats, patch_state, read_stats, set_patches, set_stats)
from war1edit.stats import TABLES


@pytest.fixture
def exe(game_dir, tmp_path):
    copy = tmp_path / "game" / "WAR.EXE"
    copy.parent.mkdir()
    shutil.copy(game_dir / "WAR.EXE", copy)
    return copy


def test_the_game_as_sold_gives_its_own_numbers(exe):
    stats = read_stats(exe)
    assert stats["hp"][0] == 60 and stats["hp"][40] == 2500  # footman, town hall
    assert stats["gold"][0] == 400 and stats["lumber"][8] == 50  # footman; archer: kept in tens, shown whole
    assert original_stats(exe) == stats and not backup_path(exe).exists()  # looking changes nothing


@pytest.mark.parametrize("patches", [set(), set(PATCHES) - {"custom"}])  # that one comes with a custom unit
def test_a_changed_number_is_written_kept_and_taken_back(exe, patches):
    stock = exe.read_bytes()
    set_patches(exe, patches)
    patched = exe.read_bytes()
    stats = read_stats(exe)
    stats["hp"][0], stats["gold"][0] = 61, 450
    set_stats(exe, stats)
    assert read_stats(exe)["hp"][0] == 61 and read_stats(exe)["gold"][0] == 450
    assert patch_state(exe) == patches and backup_path(exe).read_bytes() == stock
    assert original_stats(exe)["hp"][0] == 60  # from the copy made before the first change
    set_patches(exe, set(patches) - {"medivh"})  # the patches change, the numbers stay
    assert read_stats(exe)["hp"][0] == 61
    set_patches(exe, patches)
    set_stats(exe, None)  # the game's own numbers again
    assert exe.read_bytes() == patched


def test_a_number_the_game_cannot_hold_is_refused(exe):
    stock = exe.read_bytes()
    for key, value in (("hp", 32001), ("hp", 0), ("gold", 405), ("gold", 2560), ("time", 255), ("range", 21)):
        stats = read_stats(exe)
        stats[key][0] = value
        with pytest.raises(InstallError):
            set_stats(exe, stats)
        assert exe.read_bytes() == stock


def test_numbers_changed_by_another_tool_count_as_the_games_own(exe):
    from war1edit.patch import restore
    blob = bytearray(exe.read_bytes())
    at = TABLES["hp"].at[0]
    blob[at:at + 2] = (77).to_bytes(2, "little")
    exe.write_bytes(blob)
    assert read_stats(exe)["hp"][0] == 77 and original_stats(exe)["hp"][0] == 77
    stats = read_stats(exe)
    stats["hp"][0] = 98
    set_patches(exe, {"castle"})
    set_stats(exe, stats)
    assert backup_path(exe).read_bytes() == blob and original_stats(exe)["hp"][0] == 77
    restore(exe)  # the game as it was before the editor: the other tool's number, not ours
    assert exe.read_bytes() == blob
    other = bytearray(blob)
    other[0x20000] ^= 1  # a byte of the program itself is not a number of ours
    exe.write_bytes(other)
    with pytest.raises(InstallError):
        read_stats(exe)


def test_a_number_outside_the_dialogs_limits_stays_and_comes_back(exe):
    from war1edit.patch import restore
    stock = exe.read_bytes()
    set_patches(exe, {"castle"})  # the copy beside the game is made
    assert read_stats(exe)["reach"][4] == 255 and read_stats(exe)["time"][14] == 0  # no spell; never trained
    blob = bytearray(exe.read_bytes())
    for key, i, value in (("reach", 4, 8), ("time", 32, 255)):  # another tool: an order's range, a farm's time
        blob[TABLES[key].at[i]] = value
    exe.write_bytes(blob)
    stats = read_stats(exe)
    stats["gold"][32] = 600  # the farm's price alone: its time of 255 is not ours to refuse
    set_stats(exe, stats)
    assert read_stats(exe)["time"][32] == 255 and read_stats(exe)["gold"][32] == 600
    set_stats(exe, None)  # the game's own 255 for that order is outside what the dialog takes, and still comes back
    assert read_stats(exe)["reach"][4] == 255 and patch_state(exe) == {"castle"}
    exe.write_bytes(blob)
    restore(exe)
    assert exe.read_bytes() == stock


def test_the_dialog_offers_no_number_the_game_does_not_read():
    from war1edit.stats import views
    units = views()[0].columns
    # a catapult's shot does the damage of the human catapult's row whoever fired it, and nothing pierces
    assert 4 in units["damage"] and 5 not in units["damage"] and not {4, 5} & set(units["piercing"])
    for view in views({20: "Warden", 30: "Bones"}):
        for key, cells in view.columns.items():
            assert set(cells) <= set(view.rows) and all(0 <= i < len(TABLES[key].at) for i in cells.values())


def test_no_patch_touches_a_table_of_numbers():
    spans = [(at, at + t.width) for t in TABLES.values() for at in t.at]
    for name, edits in PATCHES.items():
        for at, old, _ in edits:
            assert all(at + len(old) <= a or at >= b for a, b in spans), name
    spans.sort()
    assert all(b <= a for (_, b), (a, _) in zip(spans, spans[1:]))  # and no two tables share a byte


def test_restoring_the_game_brings_its_own_numbers_back_with_the_patches_off(exe):
    from war1edit.patch import restore
    stock = exe.read_bytes()
    set_patches(exe, {"pictures", "heroes"})
    stats = read_stats(exe)
    stats["hp"][15] = 500
    set_stats(exe, stats)
    restore(exe)
    assert exe.read_bytes() == stock


def test_a_damaged_copy_beside_the_game_stops_the_editor_before_it_writes(exe):
    from war1edit.patch import restore
    set_patches(exe, {"castle"})
    stats = read_stats(exe)
    stats["gold"][0] = 550
    set_stats(exe, stats)
    written = exe.read_bytes()
    backup_path(exe).write_bytes(backup_path(exe).read_bytes()[:1000])  # cut short: no longer the game's file
    for attempt in (lambda: original_stats(exe), lambda: set_stats(exe, None), lambda: restore(exe),
                    lambda: set_patches(exe, {"castle", "heroes"}), lambda: set_patches(exe, set())):
        with pytest.raises(InstallError):
            attempt()
        assert exe.read_bytes() == written


def test_numbers_are_written_only_over_the_ones_the_dialog_was_opened_with(exe):
    seen = read_stats(exe)
    other = read_stats(exe)
    other["hp"][0] = 75
    set_stats(exe, other)  # another window, meanwhile
    mine = {key: list(column) for key, column in seen.items()}
    mine["gold"][1] = 500
    with pytest.raises(InstallError) as refused:
        set_stats(exe, mine, seen)
    assert refused.value.key == "err.exe_changed" and read_stats(exe) == other
    set_stats(exe, {**other, "gold": mine["gold"]}, other)
    assert read_stats(exe)["hp"][0] == 75 and read_stats(exe)["gold"][1] == 500


def test_a_copy_that_cannot_be_read_is_an_error_the_editor_can_say(exe, monkeypatch):
    from pathlib import Path
    set_patches(exe, {"castle"})
    real = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes",
                        lambda self: (_ for _ in ()).throw(PermissionError("no")) if self == backup_path(exe) else real(self))
    with pytest.raises(InstallError) as refused:
        set_stats(exe, None)
    assert refused.value.key == "err.io"


def test_restoring_without_the_copy_says_that_the_numbers_are_not_known(exe):
    from war1edit.patch import restore
    stats = read_stats(exe)
    stats["hp"][0] = 77
    set_patches(exe, {"castle"})
    set_stats(exe, stats)
    assert restore(exe) is True and read_stats(exe)["hp"][0] == 60  # with the copy: the game's own again
    set_stats(exe, stats)
    backup_path(exe).unlink()
    assert restore(exe) is False and read_stats(exe)["hp"][0] == 77 and patch_state(exe) == set()

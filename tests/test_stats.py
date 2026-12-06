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


@pytest.mark.parametrize("patches", [set(), set(PATCHES)])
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


def test_numbers_changed_by_another_tool_are_read_but_the_originals_are_then_unknown(exe):
    blob = bytearray(exe.read_bytes())
    at = TABLES["hp"].at[0]
    blob[at:at + 2] = (77).to_bytes(2, "little")
    exe.write_bytes(blob)
    assert read_stats(exe)["hp"][0] == 77 and original_stats(exe) is None
    with pytest.raises(InstallError):
        set_stats(exe, None)
    other = bytearray(blob)
    other[0x20000] ^= 1  # a byte of the program itself is not a number of ours
    exe.write_bytes(other)
    with pytest.raises(InstallError):
        read_stats(exe)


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

"""Optional changes to WAR.EXE: made on a copy of the user's game, never on the game itself."""
import hashlib
import shutil

import pytest

from war1edit.install import InstallError
from war1edit.patch import backup_path, find_exe, patch_state, set_patches

ALL_PICTURES = "343ca5178f30d7e3b79c0caf4bd14d8e6e7c4efb4f948313a798048aacd29b3b"  # verified in DOSBox


@pytest.fixture
def exe(game_dir, tmp_path):
    copy = tmp_path / "game" / "WAR.EXE"
    copy.parent.mkdir()
    shutil.copy(game_dir / "WAR.EXE", copy)
    return copy


def test_the_game_as_sold_has_no_patches(exe):
    assert find_exe(exe.parent) == exe and patch_state(exe) == set()


def test_all_pictures_is_three_bytes_that_come_off_again(exe):
    stock = exe.read_bytes()
    set_patches(exe, {"pictures"})
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_PICTURES and patch_state(exe) == {"pictures"}
    assert backup_path(exe).read_bytes() == stock
    set_patches(exe, set())
    assert exe.read_bytes() == stock and patch_state(exe) == set()


def test_the_backup_is_made_once_and_never_overwritten(exe):
    backup_path(exe).write_bytes(b"somebody's own copy")
    set_patches(exe, {"pictures"})
    assert backup_path(exe).read_bytes() == b"somebody's own copy"


def test_an_unknown_war_exe_is_left_alone(tmp_path):
    exe = tmp_path / "war.exe"  # another version of the game, or somebody else's patch
    exe.write_bytes(b"MZ" + bytes(400_000))
    assert find_exe(tmp_path) == exe
    with pytest.raises(InstallError) as caught:
        set_patches(exe, {"pictures"})
    assert caught.value.key == "err.unknown_exe" and exe.read_bytes() == b"MZ" + bytes(400_000)
    assert not backup_path(exe).exists()
    with pytest.raises(InstallError):
        patch_state(exe)


def test_a_game_folder_without_war_exe_is_reported(tmp_path):
    with pytest.raises(InstallError) as caught:
        find_exe(tmp_path)
    assert caught.value.key == "err.no_war_exe"


@pytest.mark.parametrize("on", [{0}, {1}, {2}, {0, 1}, {0, 2}, {1, 2}])
def test_a_patch_only_partly_on_is_somebody_elses_change_and_left_alone(exe, on):
    from war1edit.patch import PATCHES
    blob = bytearray(exe.read_bytes())
    for i in on:
        at, _, new = PATCHES["pictures"][i]
        blob[at:at + len(new)] = new
    exe.write_bytes(blob)
    for action in (lambda: patch_state(exe), lambda: set_patches(exe, set()), lambda: set_patches(exe, {"pictures"})):
        with pytest.raises(InstallError):
            action()
    assert exe.read_bytes() == blob and not backup_path(exe).exists()

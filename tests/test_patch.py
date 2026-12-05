"""Optional changes to WAR.EXE: made on a copy of the user's game, never on the game itself."""
import hashlib
import shutil

import pytest

from war1edit.install import InstallError
from war1edit.patch import backup_path, find_exe, outdated, patch_state, set_patches

ALL_PICTURES = "633becab594f3076b37a0d8f461ca11f58827366b46b546b58f3e813b1f04953"  # both verified in DOSBox
# what war1edit 0.3.0 put in: every opponent's unit came out in exchanged colours
OLD_PICTURES = ((0x1F63E, b"\x74", b"\xEB"), (0x47C15, b"\x40", b"\xE0"), (0x47C17, b"\x80", b"\xE0"))
OLD_PICTURES_HASH = "343ca5178f30d7e3b79c0caf4bd14d8e6e7c4efb4f948313a798048aacd29b3b"
OLD_ALL_THREE = "0a210c5c78c7cba41ed7e9f351576e3aeca73f6e85c641f0301780d3d1113e86"
MORE_UNITS = "45da31e02acdb5898856948370f5136ade3f50ff76983c064d039cdd2b002810"  # before the network version byte


@pytest.fixture
def exe(game_dir, tmp_path):
    copy = tmp_path / "game" / "WAR.EXE"
    copy.parent.mkdir()
    shutil.copy(game_dir / "WAR.EXE", copy)
    return copy


def test_the_game_as_sold_has_no_patches(exe):
    assert find_exe(exe.parent) == exe and patch_state(exe) == set()


def test_all_pictures_goes_on_and_comes_off_again(exe):
    stock = exe.read_bytes()
    set_patches(exe, {"pictures"})
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_PICTURES and patch_state(exe) == {"pictures"}
    assert backup_path(exe).read_bytes() == stock and not outdated(exe)
    set_patches(exe, set())
    assert exe.read_bytes() == stock and patch_state(exe) == set()


@pytest.mark.parametrize("others", [set(), {"units", "level"}])
def test_the_pictures_patch_of_an_earlier_editor_is_known_and_brought_up_to_date(exe, others):
    stock = exe.read_bytes()
    set_patches(exe, others)
    blob = bytearray(exe.read_bytes())
    for at, old, new in OLD_PICTURES:
        assert blob[at:at + len(old)] == old
        blob[at:at + len(old)] = new
    exe.write_bytes(blob)
    assert hashlib.sha256(blob).hexdigest() == (OLD_ALL_THREE if others else OLD_PICTURES_HASH)
    assert patch_state(exe) == others | {"pictures"} and outdated(exe)
    set_patches(exe)  # as they are, in their present form
    assert patch_state(exe) == others | {"pictures"} and not outdated(exe)
    if not others:
        assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_PICTURES
    exe.write_bytes(blob)
    set_patches(exe, set())  # and it comes off as well as the current one
    assert exe.read_bytes() == stock


def test_no_two_patches_change_the_same_bytes():
    from war1edit.patch import OLDER, PATCHES
    taken = {}
    for name, edits in [*PATCHES.items(), *((name, e) for name, older in OLDER.items() for e in older)]:
        for at, old, _ in edits:
            for i in range(at, at + max(len(old), 1)):
                assert taken.setdefault(i, name) == name, hex(i)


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


def test_more_units_and_all_pictures_go_on_and_off_together_or_alone(exe):
    stock = exe.read_bytes()
    set_patches(exe, {"units"})
    assert patch_state(exe) == {"units"}
    verified = bytearray(exe.read_bytes())
    assert verified[0x2694B] == 0x26  # a stock game refuses to play a network game with a patched one
    verified[0x2694B] = 0x25
    assert hashlib.sha256(verified).hexdigest() == MORE_UNITS
    set_patches(exe, {"units", "pictures"})
    assert patch_state(exe) == {"units", "pictures"} and len(exe.read_bytes()) == len(stock)
    set_patches(exe, {"pictures"})
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_PICTURES
    set_patches(exe, set())
    assert exe.read_bytes() == stock


def test_a_units_patch_missing_one_field_is_not_recognised(exe):
    from war1edit.patch import PATCHES
    set_patches(exe, {"units"})
    blob = bytearray(exe.read_bytes())
    at, old, new = next(edit for edit in PATCHES["units"] if edit[2] == b"\xC8\x02\x00\x00")
    blob[at:at + 4] = old  # one pool bound back at 200
    exe.write_bytes(blob)
    with pytest.raises(InstallError):
        patch_state(exe)


UNITS_AND_LEVEL = "0301ac3ce194c91e078e98a0041e7fef6058f511e39f25f78b8af346ccae575a"  # both verified in DOSBox
ALL_THREE = "c6946f6d4d834748af79b5025adf6fb5a91ea8aa2e4d5194c641a0605e24cfe0"  # verified in DOSBox


def test_bigger_levels_need_and_bring_the_units_patch(exe):
    stock = exe.read_bytes()
    set_patches(exe, {"level"})
    assert patch_state(exe) == {"units", "level"}
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == UNITS_AND_LEVEL
    set_patches(exe, {"level", "pictures"})
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_THREE
    set_patches(exe, {"level", "pictures"} - {"units"})  # level without units cannot be: units stay
    assert patch_state(exe) == {"units", "level", "pictures"}
    set_patches(exe, {"pictures"})
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == ALL_PICTURES
    set_patches(exe, set())
    assert exe.read_bytes() == stock


def test_bigger_levels_without_the_units_patch_are_not_ours(exe):
    from war1edit.patch import PATCHES, _put
    blob = bytearray(exe.read_bytes())
    _put(blob, PATCHES["level"])  # nothing to hold the bigger level: the game would break
    exe.write_bytes(blob)
    with pytest.raises(InstallError):
        patch_state(exe)

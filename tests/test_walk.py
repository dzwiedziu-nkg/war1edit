"""How fast units walk: the waits of their walking programs in DATA.WAR, on the user's own game."""
import pytest

from war1edit import walk
from war1edit.install import InstallError


@pytest.fixture
def programs(game_archive):
    return game_archive.get(walk.ENTRY)


def test_the_game_as_sold_walks_at_its_own_pace(programs):
    pace = walk.read(programs)
    # footman, grunt, peasant, peon, the catapults, knight, raider, archer, spearman, the four casters
    assert pace[:14] == [48, 48, 41, 41, 89, 89, 41, 41, 41, 41, 57, 57, 57, 57]
    assert pace[14] == 32 and pace[22] == 55 and len(pace) == 32 and all(pace)  # Medivh, the slime


def test_a_changed_pace_is_spread_over_the_waits_and_the_old_one_comes_back_to_the_byte(programs):
    new, pace = bytearray(programs), walk.read(programs)
    pace[0], pace[4], pace[22] = 24, 200, 40  # a footman twice as fast, a crawling catapult, a brisk slime
    walk.write(new, pace, programs)
    assert walk.read(new) == pace and len(new) == len(programs)
    changed = [at for at, (a, b) in enumerate(zip(new, programs)) if a != b]
    assert changed and all(programs[at - 1] in (1, 7, 10) and new[at] for at in changed)  # waits only, none of 0
    assert new[0xDF7] > new[0xE58] == 1  # the slime still gathers itself slowly and then leaps
    walk.write(new, walk.read(programs), programs)
    assert new == programs


def test_a_wait_that_a_faster_mount_shortens_keeps_enough_to_shorten(programs):
    new, pace = bytearray(programs), walk.read(programs)
    least = walk.least(programs)
    assert least[0] == 17 and least[6] == 26  # sixteen waits and a tick; the knight has five of the mounts' kind
    pace[6] = 26
    walk.write(new, pace, programs)
    assert [new[at] for at in (0x7DE, 0x7EB, 0x7F8, 0x805, 0x812)] == [3] * 5 and walk.read(new)[6] == 26
    for value in (25, 256):
        pace[6] = value
        with pytest.raises(InstallError) as refused:
            walk.write(bytearray(programs), pace, programs)
        assert refused.value.key == "err.walk_value"


def test_units_that_share_a_walk_change_together_and_cannot_differ(programs):
    new, pace = bytearray(programs), walk.read(programs)
    pace[17] = 40  # Griselda; Garona walks by the same program
    walk.write(new, pace, programs)
    assert walk.read(new)[17] == walk.read(new)[18] == 40
    pace[18] = 50
    with pytest.raises(InstallError):
        walk.write(bytearray(programs), pace, programs)


def test_a_program_the_editor_cannot_follow_has_no_pace_and_takes_none(programs):
    odd = bytearray(programs)
    odd[0x506 + 3] = 0x0E  # an instruction that is none of a walk's
    assert walk.read(odd)[0] == 0 and walk.read(odd)[1] == 48
    pace = walk.read(odd)
    pace[0] = 30
    with pytest.raises(InstallError):
        walk.write(odd, pace, programs)
    walk.write(odd, walk.read(odd), programs)  # nothing asked: nothing refused


def test_a_walk_made_by_hand_is_read_and_changed_without_the_game():
    import struct
    # every type has the one directory at 64, whose fourth program, the walk, starts at 72: a picture, a tick
    # for the order, a plain wait, a wait the mounts shorten and a wait a load lengthens, a pixel after each
    walk_at = 72
    made = (struct.pack("<32H", *[64] * 32) + struct.pack("<4H", 0, 0, 0, walk_at)
            + bytes([4, 0, 0, 1, 2, 5, 1, 7, 3, 5, 1, 10, 2, 5, 1, 3]) + struct.pack("<H", walk_at))
    assert walk.read(made) == [8] * 32 and walk.least(made) == [6] * 32
    new = bytearray(made)
    walk.write(new, [14] * 32, made)
    assert [new[walk_at + at] for at in (4, 8, 12)] == [3, 6, 4] and walk.read(new) == [14] * 32
    walk.write(new, [6] * 32, made)
    assert [new[walk_at + at] for at in (4, 8, 12)] == [1, 3, 1]  # the mounts' wait keeps its three
    walk.write(new, [8] * 32, made)
    assert new == made
    with pytest.raises(InstallError):
        walk.write(new, [5] * 32, made)
    assert walk.read(made[:80]) == [0] * 32  # cut short: no walk to follow


def test_a_walk_with_a_wait_of_nothing_is_one_the_editor_does_not_follow():
    import struct
    made = bytearray(struct.pack("<32H", *[64] * 32) + struct.pack("<4H", 0, 0, 0, 72)
                     + bytes([4, 0, 0, 1, 0, 5, 1, 1, 0, 5, 1, 3]) + struct.pack("<H", 72))  # the game reads 0 as 256
    assert walk.read(made) == [0] * 32
    with pytest.raises(InstallError):
        walk.write(made, [20] * 32, bytes(made))

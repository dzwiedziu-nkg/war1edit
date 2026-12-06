"""How fast units walk. The game has no number for it: a unit's walk is a small program in DATA.WAR (entry 212,
with every other animation) that waits a few ticks, moves a pixel, waits again, sixteen pixels to the cell. The
pace here is the ticks one such cell takes, so less is faster; changing it changes the waits, where they are, and
moves nothing. Codex's research of 2026-12-06: docs/research/stats/REPORT.md."""
import struct

from .install import InstallError
from .stats import Table

ENTRY = 212
TYPES = 32   # the types that have a walk
_WALK = 3    # which of a type's programs it is
# a walk's instructions and their length: a tick for the unit's order, wait, picture, move, move and picture, wait
# less the speed of the mount, wait one more when carrying
_SIZES = {0: 1, 1: 2, 4: 2, 5: 2, 6: 3, 7: 2, 10: 2}
_JUMP = 3    # back to the start: the end of the loop
_MOUNTS = 2  # how many ticks the fastest mount takes off a wait of its kind; none left is read as 256
LIMITS = Table((), 1, 1, 255)  # the dialog's bounds; what a walk can really take is in least()


def _loop(programs: bytes, kind: int) -> tuple[list[tuple[int, int]], int] | None:
    """Where the waits of a type's walk are, each with the least it may be, and the ticks the loop takes besides.
    None for a program that is not a plain loop of the instructions above."""
    try:
        (directory,) = struct.unpack_from("<H", programs, 2 * kind)
        (start,) = struct.unpack_from("<H", programs, directory + 2 * _WALK)
        at, waits, rest = start, [], 0
        while programs[at] != _JUMP:
            if programs[at] in (1, 7, 10):
                if not programs[at + 1]:
                    return None  # the game reads a wait of 0 as 256: nobody's walk, and no rhythm to keep
                waits.append((at + 1, 1 + _MOUNTS if programs[at] == 7 else 1))
            rest += programs[at] == 0
            at += _SIZES[programs[at]]
            if at - start > 1024:
                return None
        if struct.unpack_from("<H", programs, at + 1) != (start,) or not waits or max(w for w, _ in waits) >= at:
            return None
    except (struct.error, IndexError, KeyError):
        return None
    return waits, rest


def read(programs: bytes) -> list[int]:
    """The pace of every type; 0 where the editor cannot follow the program."""
    loops = (_loop(programs, kind) for kind in range(TYPES))
    return [sum(programs[at] for at, _ in loop[0]) + loop[1] if loop else 0 for loop in loops]


def least(programs: bytes) -> list[int]:
    """The fastest pace each type's walk can take."""
    loops = (_loop(programs, kind) for kind in range(TYPES))
    return [sum(low for _, low in loop[0]) + loop[1] if loop else 0 for loop in loops]


def write(programs: bytearray, pace: list[int], base: bytes) -> None:
    """Gives the types whose pace differs from the one they have the pace asked; all or nothing. The waits keep
    the rhythm they have in `base`, the programs as the game came with them, so that its own pace gives its own
    bytes back."""
    if len(pace) != TYPES:
        raise ValueError(len(pace))
    asked: dict[int, tuple[int, int]] = {}  # by where the walk's first wait is: the pace, and a type that asks it
    for kind, (value, now) in enumerate(zip(pace, read(programs))):
        if value == now:
            continue
        loop = _loop(programs, kind)
        if loop is None or asked.setdefault(loop[0][0][0], (value, kind))[0] != value:
            raise InstallError("err.walk_shared", kind=kind)  # no walk to change, or two paces for one program
    new = bytearray(programs)
    for value, kind in asked.values():
        waits, rest = _loop(programs, kind)
        low = sum(least for _, least in waits) + rest
        if not low <= value <= LIMITS.hi:
            raise InstallError("err.walk_value", value=value, lo=low, hi=LIMITS.hi)
        like = _loop(base, kind)
        rhythm = [(base if like and like[0] == waits else programs)[at] for at, _ in waits]
        total = running = 0
        for (at, _), wait in zip(waits, rhythm):  # each wait in proportion, the rounding carried along
            running += wait
            new[at] = running * (value - rest) // sum(rhythm) - total
            total += new[at]
        for at, least_here in waits:  # a wait that came out too short takes from the one with the most to spare
            while new[at] < least_here:
                spare = max(waits, key=lambda wait: (new[wait[0]] - wait[1], wait[0]))[0]
                new[spare] -= 1
                new[at] += 1
    programs[:] = new

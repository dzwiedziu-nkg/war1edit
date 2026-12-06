"""A unit of the author's own. The game has unit types no mission uses, each with a name ("Dragon"), buttons
and 250 hit points, but no picture. One becomes a real unit by taking the look, the animations and the attack of
an existing unit (its donor), a name of its own and numbers of its own, all kept in WAR.EXE and, for the
animations, in one word of DATA.WAR. Codex's research of 2026-12-06: docs/research/unit/REPORT.md."""
import struct
from pathlib import Path
from typing import NamedTuple

from . import patch, stats
from .archive import Archive, ArchiveError
from .install import InstallError, _read_archive, _replace_file, backup_path, ensure_backup, write_archive

TYPES = stats.CUSTOM
# Whom a custom unit can be made from: those who walk and fight with one plain attack. Not the workers (their
# pictures are of harvesting), the catapults (their shot is counted apart), Medivh (his spells are his alone),
# nor the wounded, Griselda and Garona, who have no attack at all.
DONORS = tuple(kind for kind in stats.UNITS if kind not in (2, 3, 4, 5, 14, 16, 17, 18))
_PROGRAMS = 212  # the entry of DATA.WAR with every unit's animation programs: a word per type says where its start


class Custom(NamedTuple):
    name: str
    donor: int


def _check(kind: int, unit: Custom) -> None:
    if kind not in TYPES or unit.donor not in DONORS:
        raise InstallError("err.custom_donor")
    if not (1 <= len(unit.name) < stats.NAME_ROOM and unit.name.isascii() and unit.name.isprintable()
            and "@" not in unit.name and unit.name == unit.name.strip()):  # the game reads @ as a colour mark
        raise InstallError("err.custom_name", name=unit.name, most=stats.NAME_ROOM - 1)


def _name(numbers: dict[str, list[int]], kind: int) -> str:
    at = TYPES.index(kind) * stats.NAME_ROOM
    return bytes(numbers["name"][at:at + stats.NAME_ROOM]).split(b"\0")[0].decode("ascii", "replace")


def _units(blob: bytes) -> dict[int, Custom]:
    donors = {stats.look(blob, "picture", donor) & 0xFFF: donor for donor in DONORS}
    numbers = stats.read(blob)
    return {kind: Custom(_name(numbers, kind), donors[numbers["picture"][i] & 0xFFF])
            for i, kind in enumerate(TYPES) if numbers["picture"][i] & 0xFFF in donors}


def read(exe: Path) -> dict[int, Custom]:
    """The custom units the game has now, by unit type."""
    blob, on, _ = patch._read(exe)
    return _units(blob) if "custom" in on else {}


def write(exe: Path, data_war: Path, units: dict[int, Custom], seen: dict[int, Custom] | None = None) -> None:
    """Gives the game exactly these custom units. A unit that is new, or made from another donor than before,
    starts with its donor's numbers; a renamed one keeps the numbers it has. `seen` is what the units were when
    the choice was made: the game must still have just those."""
    for kind, unit in units.items():
        _check(kind, unit)
    _programs(data_war)  # that DATA.WAR can take its part is found out before WAR.EXE is touched
    before, on, _ = patch._read(exe)
    now, was = stats.read(before), _units(before) if "custom" in on else {}
    if seen is not None and was != seen:
        raise InstallError("err.exe_changed")
    new = {key: list(column) for key, column in now.items()}
    for i, kind in enumerate(TYPES):
        unit = units.get(kind)
        if unit is None:
            stats.uncustom(before, new, [kind])
            if units:  # the patch stays for the other unit: this type's name is read from its room too
                new["name"][i * stats.NAME_ROOM:(i + 1) * stats.NAME_ROOM] = b"Dragon".ljust(stats.NAME_ROOM, b"\0")
            continue
        new["name"][i * stats.NAME_ROOM:(i + 1) * stats.NAME_ROOM] = unit.name.encode("ascii").ljust(
            stats.NAME_ROOM, b"\0")
        for key in stats.LOOK:
            new[key][i] = stats.look(before, key, unit.donor)
        # with the patch that shows every unit a picture wears its own race's colours; a creature's are the orcs'
        picture = stats.look(before, "picture", unit.donor)
        new["picture"][i] = picture & 0x0FFF | (picture & 0xC000 or 0x8000)
        if kind not in was or was[kind].donor != unit.donor:
            for key in stats.CUSTOM_NUMBERS:
                new[key][kind] = now[key][unit.donor]
    plain = bytearray(before)
    stats.write(plain, new, new)  # every value is one the game holds elsewhere: a donor's, or an unused type's
    wanted = on - {"custom"} | ({"custom"} if units else set())
    old = exe.read_bytes()
    patch._write(exe, before, plain, wanted | {patch.NEEDS[name] for name in wanted if name in patch.NEEDS})
    try:
        _set_programs(data_war, {kind: units[kind].donor if kind in units else None for kind in TYPES})
    except InstallError:
        _replace_file(exe, old)  # the animations are the old ones: so must the pictures in WAR.EXE be
        raise


def sync(exe: Path, data_war: Path) -> None:
    """Makes the animations in DATA.WAR those of the units WAR.EXE defines: after the archive was restored under
    them, or after a change that stopped between the two files."""
    units = read(exe)
    _set_programs(data_war, {kind: units[kind].donor if kind in units else None for kind in TYPES})


def _programs(data_war: Path) -> tuple[Archive, bytearray]:
    """DATA.WAR and its animation programs, which must hold a word for every unit type."""
    _, arc = _read_archive(data_war, "err.not_archive")
    try:
        programs = bytearray(arc.get(_PROGRAMS))
    except (ArchiveError, IndexError) as e:
        raise InstallError("err.not_archive", path=data_war, reason=e) from None
    if len(programs) < 2 * 32 or any(int.from_bytes(programs[2 * kind:2 * kind + 2], "little") >= len(programs)
                                     for kind in range(32)):  # a start outside the programs: a damaged entry
        raise InstallError("err.not_archive", path=data_war, reason=f"entry {_PROGRAMS}")
    return arc, programs


def _set_programs(data_war: Path, donors: dict[int, int | None]) -> None:
    """Makes each custom type use the animation programs of its donor, None for those of an unused type. DATA.WAR
    is written only if something changes."""
    arc, programs = _programs(data_war)
    ours = any(programs[2 * kind:2 * kind + 2] != programs[2 * stats.SPARE:2 * stats.SPARE + 2] for kind in TYPES)
    for kind, donor in donors.items():
        at = 2 * (stats.SPARE if donor is None else donor)
        programs[2 * kind:2 * kind + 2] = programs[at:at + 2]
    if bytes(programs) == arc.get(_PROGRAMS):
        return
    arc.put(_PROGRAMS, bytes(programs))
    if ours and not backup_path(data_war).exists():
        # the file at hand already has our change and its copy is gone: it is not the game's own to keep a copy of
        _replace_file(data_war, arc.to_bytes())
    else:
        ensure_backup(data_war)
        write_archive(data_war, arc, {_PROGRAMS})

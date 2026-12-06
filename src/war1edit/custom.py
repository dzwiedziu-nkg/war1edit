"""A unit of the author's own. The game has unit types no mission uses, each with a name ("Dragon"), buttons
and 250 hit points, but no picture. One becomes a real unit by taking the look, the animations and the attack of
an existing unit (its donor), a name of its own and numbers of its own, all kept in WAR.EXE and, for the
animations, in one word of DATA.WAR. Codex's research of 2026-12-06: docs/research/unit/REPORT.md."""
import contextlib
import io
import struct
from pathlib import Path
from typing import NamedTuple

from PIL import Image

from . import patch, stats
from .archive import Archive, ArchiveError
from .gfx import GfxError, sheet_sprite, sprite_entry, sprite_sheet, sprite_size, unit_colours
from .install import (InstallError, _read_archive, _replace_file, backup_path, ensure_backup, undo_left, undoable,
                      write_archive)
from .scenario import SLOTS

TYPES = stats.CUSTOM
# Whom a custom unit can be made from: those who walk and fight with one plain attack. Not the workers (their
# pictures are of harvesting), the catapults (their shot is counted apart), Medivh (his spells are his alone),
# nor the wounded, Griselda and Garona, who have no attack at all.
DONORS = tuple(kind for kind in stats.UNITS if kind not in (2, 3, 4, 5, 14, 16, 17, 18))
_PROGRAMS = 212  # the entry of DATA.WAR with every unit's animation programs: a word per type says where its start
# The entries DATA.WAR is sold with. The pictures of custom units are kept after them: an entry for each custom
# type in turn, empty while that type wears its donor's, and last an entry that says whose these are. The game
# finds where an entry ends by where the next one starts, and never asks for the last.
ENTRIES = 583
_MARK = b"war1edit: pictures of custom units"
_MARK = struct.pack("<I", len(_MARK)) + _MARK


class Custom(NamedTuple):
    name: str
    donor: int
    sprite: bytes | None = None  # a picture of its own, as the game keeps a sprite; None for the donor's


def _check(kind: int, unit: Custom) -> None:
    if kind not in TYPES or unit.donor not in DONORS:
        raise InstallError("err.custom_donor")
    if not (1 <= len(unit.name) < stats.NAME_ROOM and unit.name.isascii() and unit.name.isprintable()
            and "@" not in unit.name and unit.name == unit.name.strip()):  # the game reads @ as a colour mark
        raise InstallError("err.custom_name", name=unit.name, most=stats.NAME_ROOM - 1)


def _name(numbers: dict[str, list[int]], kind: int) -> str:
    at = TYPES.index(kind) * stats.NAME_ROOM
    return bytes(numbers["name"][at:at + stats.NAME_ROOM]).split(b"\0")[0].decode("ascii", "replace")


def _units(blob: bytes, arc: Archive) -> dict[int, Custom]:
    """The custom units a program file defines. The donor is told by everything of its look but the picture, which
    may be the unit's own: then it is read from `arc`, and is None when the archive no longer has it."""
    numbers, rest = stats.read(blob), [key for key in stats.LOOK if key != "picture"]
    units = {}
    for i, kind in enumerate(TYPES):
        entry = (numbers["picture"][i] & 0xFFF) - 2  # the game counts the archive's entries from 2
        for donor in DONORS:
            if all(stats.look(blob, key, donor) == numbers[key][i] for key in rest):
                if entry == (stats.look(blob, "picture", donor) & 0xFFF) - 2:
                    units[kind] = Custom(_name(numbers, kind), donor)
                elif entry >= ENTRIES:
                    units[kind] = Custom(_name(numbers, kind), donor, _sprite(arc, kind, donor) if entry == _entry(kind) else None)
    return units


def _entry(kind: int) -> int:
    """Where a custom type's own picture is kept: always the same place, whichever types have one."""
    return ENTRIES + TYPES.index(kind)


def _sprite(arc: Archive, kind: int, donor: int) -> bytes | None:
    """The picture kept for a custom type, if it is one this donor's animations can show: a change that stopped
    between the two files can leave the picture of the donor before."""
    if len(arc) > ENTRIES and _ours(arc) and arc.raw[_entry(kind)]:
        try:
            sprite = arc.get(_entry(kind))
            _check_picture(arc, Custom("", donor, sprite))
            return sprite
        except ArchiveError:
            pass
        except InstallError as e:
            if not e.details.get("count"):  # the donor's own picture cannot be read: that says nothing against this one
                raise
    return None


def _ours(arc: Archive) -> bool:
    """Whether what follows the game's own entries is the editor's to keep pictures in: nothing, or a place for
    each custom type and the editor's mark."""
    return len(arc) == ENTRIES or (len(arc) == ENTRIES + len(TYPES) + 1 and arc.raw[-1] == _MARK)


def _check_picture(arc: Archive, unit: Custom) -> None:
    """A picture has to be drawn like the donor's, whose animations show it: as many frames on as big a canvas,
    each frame inside the canvas and inside the data, and no more data than such frames can fill: the game holds
    all of it in memory, twice."""
    count = width = height = 0  # what is said of a donor whose own picture cannot be read
    try:
        count, width, height = size = _frames(arc.get(sprite_entry(unit.donor)))
        if sprite_size(unit.sprite) != size or len(unit.sprite) > 4 + count * (8 + width * height):
            raise GfxError("another size")
        _frames(unit.sprite)
    except (GfxError, ArchiveError, IndexError, struct.error):
        raise InstallError("err.custom_picture", count=count, width=width, height=height) from None


def _frames(sprite: bytes) -> tuple[int, int, int]:
    """The size of a sprite whose every frame lies inside the canvas and inside the data."""
    count, width, height = sprite_size(sprite)
    for frame in range(count):
        x, y, w, h, start = struct.unpack_from("<4BI", sprite, 4 + 8 * frame)
        if x + w > width or y + h > height or not 4 + 8 * count <= start <= len(sprite) - w * h:
            raise GfxError(f"frame {frame}")
    return count, width, height


def save_sheet(path: Path, arc: Archive, unit: Custom) -> None:
    """Writes the frames the unit shows, its own picture or its donor's, as a PNG to paint over: five to a row,
    in the game's colours. `arc` is the game's archive."""
    made = io.BytesIO()  # whole before it replaces a sheet that may hold somebody's painting
    try:
        palette, _ = unit_colours(arc, arc.get(SLOTS[0]))
        sprite_sheet(unit.sprite or arc.get(sprite_entry(unit.donor)), palette).save(made, format="PNG")
    except (GfxError, ArchiveError, IndexError) as e:
        raise InstallError("err.bad_game_data", path=path, reason=e) from None
    except OSError as e:
        raise InstallError("err.io", path=path, reason=e) from None
    _replace_file(path, made.getvalue())


def load_sheet(path: Path, arc: Archive, donor: int) -> bytes:
    """The picture painted on such a sheet, as the game keeps a sprite: for a unit made from this donor."""
    try:
        like = arc.get(sprite_entry(donor))
        palette, steady = unit_colours(arc, arc.get(SLOTS[0]))
        count, width, height = sprite_size(like)
    except (GfxError, ArchiveError, IndexError) as e:
        raise InstallError("err.bad_game_data", path=path, reason=e) from None
    try:
        with Image.open(path) as sheet:
            return sheet_sprite(sheet, like, palette, steady)
    except GfxError:
        raise InstallError("err.custom_sheet", width=5 * width, height=-(-count // 5) * height, count=count,
                           frame_width=width, frame_height=height) from None
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:  # not a picture at all
        raise InstallError("err.io", path=path, reason=e) from None


def pictures(data_war: Path) -> bool:
    """Whether the archive keeps pictures of custom units: a WAR.EXE that stays as it is may go on asking for
    them. One that cannot be read gives the game no picture either way."""
    with contextlib.suppress(InstallError):
        arc = _read_archive(data_war, "err.not_archive")[1]
        return len(arc) > ENTRIES and _ours(arc)
    return False


def _lost(blob: bytes, units: dict[int, Custom]) -> bool:
    """Whether WAR.EXE asks, for one of these units, for a picture of its own that the archive did not give."""
    pictures = stats.read(blob)["picture"]
    return any((pictures[i] & 0xFFF) - 2 >= ENTRIES and kind in units and units[kind].sprite is None
               for i, kind in enumerate(TYPES))


def read(exe: Path, data_war: Path, whole: bool = False) -> dict[int, Custom]:
    """The custom units the game has now, by unit type. `whole` is for what carries them elsewhere: a unit whose
    own picture cannot be had is then refused, not given in its donor's."""
    blob, on, _ = patch._read(exe)
    units = _units(blob, _read_archive(data_war, "err.not_archive")[1]) if "custom" in on else {}
    if whole and _lost(blob, units):
        raise InstallError("err.not_archive", path=data_war, reason="a custom unit's own picture cannot be read")
    return units


def write(exe: Path, data_war: Path, units: dict[int, Custom], seen: dict[int, Custom] | None = None) -> None:
    """Gives the game exactly these custom units. A unit that is new, or made from another donor than before,
    starts with its donor's numbers; a renamed or repainted one keeps the numbers it has. `seen` is what the
    units were when the choice was made: the game must still have just those. A file that already is as it
    should be is not written."""
    for kind, unit in units.items():
        _check(kind, unit)
    arc, _ = _programs(data_war)  # that DATA.WAR can take its part is found out before WAR.EXE is touched
    for unit in units.values():
        if unit.sprite is not None:
            _check_picture(arc, unit)
    entries = {kind: _entry(kind) for kind in TYPES if kind in units and units[kind].sprite}
    if entries and not _ours(arc):
        raise InstallError("err.not_archive", path=data_war, reason=f"{len(arc)} entries")
    before, on, _ = patch._read(exe)
    now, was = stats.read(before), _units(before, arc) if "custom" in on else {}
    if seen is not None and was != seen:
        raise InstallError("err.exe_changed")
    new = {key: list(column) for key, column in now.items()}
    for i, kind in enumerate(TYPES):
        unit = units.get(kind)
        if unit is None:
            if kind in was:  # a unit that goes takes its look and numbers with it
                stats.uncustom(before, new, [kind])
            else:  # a type that was no unit of ours: only the room of its name is ours to put right
                stats.unname(before, new, kind)
            if units:  # the patch stays for the other unit: this type's name is read from its room too
                new["name"][i * stats.NAME_ROOM:(i + 1) * stats.NAME_ROOM] = b"Dragon".ljust(stats.NAME_ROOM, b"\0")
            continue
        new["name"][i * stats.NAME_ROOM:(i + 1) * stats.NAME_ROOM] = unit.name.encode("ascii").ljust(
            stats.NAME_ROOM, b"\0")
        for key in stats.LOOK:
            new[key][i] = stats.look(before, key, unit.donor)
        # with the patch that shows every unit a picture wears its own race's colours; a creature's are the orcs'
        picture = stats.look(before, "picture", unit.donor)
        new["picture"][i] = (entries[kind] + 2 if kind in entries else picture & 0x0FFF) | (picture & 0xC000 or 0x8000)
        if kind not in was or was[kind].donor != unit.donor:
            for key in stats.CUSTOM_NUMBERS:
                new[key][kind] = now[key][unit.donor]
    plain = bytearray(before)
    stats.write(plain, new, new)  # every value is one the game holds elsewhere: a donor's, or an unused type's
    wanted = on - {"custom"} | ({"custom"} if units else set())
    wanted |= {patch.NEEDS[name] for name in wanted if name in patch.NEEDS}
    with undoable(exe, data_war):  # the animations and pictures with the program file that asks for them, or neither
        if plain != before or wanted != on:
            patch._write(exe, before, plain, wanted)
        _set_archive(data_war, {kind: units[kind].donor if kind in units else None for kind in TYPES},
                     {kind: units[kind].sprite for kind in entries})


def sync(exe: Path, data_war: Path) -> None:
    """Makes the two files agree on the units WAR.EXE defines: after the archive was restored under them, or
    after a change that stopped between the two files. The archive follows the program file. Only where that
    asks for a picture the archive cannot give is the program file written: a picture is not to be had back,
    and its unit goes on in its donor's."""
    undo_left(exe, data_war)
    blob, on, _ = patch._read(exe)
    arc = _read_archive(data_war, "err.not_archive")[1]
    units = _units(blob, arc) if "custom" in on else {}
    if _lost(blob, units):
        if not _ours(arc):  # somebody else's entries where the pictures were: neither file is the editor's to bend
            raise InstallError("err.not_archive", path=data_war, reason=f"{len(arc)} entries")
        write(exe, data_war, units)
    else:
        _set_archive(data_war, {kind: units[kind].donor if kind in units else None for kind in TYPES},
                     {kind: unit.sprite for kind, unit in units.items() if unit.sprite})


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


def _set_archive(data_war: Path, donors: dict[int, int | None], pictures: dict[int, bytes]) -> None:
    """Makes each custom type use the animation programs of its donor, None for those of an unused type, and
    keeps exactly these pictures after the game's own entries. DATA.WAR is written only if something changes."""
    arc, programs = _programs(data_war)
    ours = _ours(arc) and len(arc) > ENTRIES or any(
        programs[2 * kind:2 * kind + 2] != programs[2 * stats.SPARE:2 * stats.SPARE + 2] for kind in TYPES)
    for kind, donor in donors.items():
        at = 2 * (stats.SPARE if donor is None else donor)
        programs[2 * kind:2 * kind + 2] = programs[at:at + 2]
    changed = set()
    if bytes(programs) != arc.get(_PROGRAMS):
        arc.put(_PROGRAMS, bytes(programs))
        changed.add(_PROGRAMS)
    if _ours(arc):  # entries after the game's that are somebody else's stay as they are
        extra = [struct.pack("<I", len(pictures[kind])) + pictures[kind] if kind in pictures else b""
                 for kind in TYPES] + [_MARK] if pictures else []
        if arc.raw[ENTRIES:] != extra:
            changed |= set(range(ENTRIES, ENTRIES + max(len(extra), len(arc) - ENTRIES)))
            arc.raw[ENTRIES:] = extra
    if not changed:
        return
    if ours and not backup_path(data_war).exists():
        # the file at hand already has our change and its copy is gone: it is not the game's own to keep a copy of
        _replace_file(data_war, arc.to_bytes())
    else:
        ensure_backup(data_war)
        write_archive(data_war, arc, changed)

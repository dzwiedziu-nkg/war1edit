"""The game's rules as the editor changes them, as one thing: the numbers kept in WAR.EXE (stats.py) together
with the pace of the walks kept in DATA.WAR (walk.py), read and written together; and, with the custom units,
as a document that goes with a campaign and makes another copy of the game play alike."""
import base64
import binascii
from pathlib import Path

from . import custom, stats, walk
from .archive import ArchiveError
from .install import InstallError, _archives, backup_path, ensure_backup, undoable, write_archive
from .patch import original_stats, read_stats, set_stats

TABLES = {**stats.TABLES, "walk": walk.LIMITS}  # what a number may be, by the name of its column


def _programs(data_war: Path):
    """DATA.WAR, its animation programs, and those the game came with: the copy's, and the file's own while there
    is no copy. Each type's programs are those it uses now: a custom unit's own pace is that of its donor."""
    arc, programs = custom._programs(data_war)
    try:
        base = bytearray(_archives(data_war)[0].get(walk.ENTRY))
    except (ArchiveError, IndexError) as e:
        raise InstallError("err.backup_damaged", path=backup_path(data_war), reason=e) from None
    if len(base) != len(programs):  # the editor changes the programs in place: another length is a damaged copy
        raise InstallError("err.backup_damaged", path=backup_path(data_war), reason=f"entry {walk.ENTRY}")
    base[:2 * walk.TYPES] = programs[:2 * walk.TYPES]
    return arc, programs, bytes(base)


def read(exe: Path, data_war: Path) -> dict[str, list[int]]:
    return {**read_stats(exe), "walk": walk.read(custom._programs(data_war)[1])}


def originals(exe: Path, data_war: Path) -> dict[str, list[int]]:
    """The numbers the game had before the editor first changed it."""
    _, programs, base = _programs(data_war)
    # a walk the copy does not show has no pace of the game's own but the one it has now
    return {**original_stats(exe), "walk": [own or now for own, now in zip(walk.read(base), walk.read(programs))]}


def write(exe: Path, data_war: Path, numbers: dict[str, list[int]] | None,
          seen: dict[str, list[int]] | None = None) -> None:
    """Writes the numbers into the game; None brings the game's own back. `seen` is what they were when they were
    read to be changed: the game must still hold them. Both files change or neither."""
    arc, programs, base = _programs(data_war)
    if seen is not None and walk.read(programs) != seen["walk"]:
        raise InstallError("err.exe_changed")
    new = bytearray(programs)
    walk.write(new, originals(exe, data_war)["walk"] if numbers is None else numbers["walk"], base)
    rest, now = None if numbers is None else {key: column for key, column in numbers.items() if key != "walk"}, None
    if seen is not None or rest is not None:
        now = read_stats(exe)
        if seen is not None and {key: column for key, column in seen.items() if key != "walk"} != now:
            raise InstallError("err.exe_changed")
    with undoable(exe, data_war):  # the walks with the numbers, or neither
        if rest is None or rest != now:  # a pace alone leaves the program file alone
            set_stats(exe, rest)
        if new != programs:
            try:
                arc.put(walk.ENTRY, bytes(new))
            except ArchiveError as e:
                raise InstallError("err.not_archive", path=data_war, reason=e) from None
            ensure_backup(data_war)
            write_archive(data_war, arc, {walk.ENTRY})


def _cells() -> set[tuple[str, int]]:
    """The numbers of the game's own units, buildings, spells and researches: what the dialog shows of them."""
    return {(key, i) for view in stats.views() for key, column in view.columns.items() for i in column.values()}


def pack(exe: Path, data_war: Path) -> dict | None:
    """What the game's rules differ in from the game as it came, as plain data for a file: the changed numbers
    and the custom units with their own numbers and pictures. None when nothing differs."""
    now, game = read(exe, data_war), originals(exe, data_war)
    numbers: dict[str, dict[str, int]] = {}
    for key, i in sorted(_cells()):
        if now[key][i] != game[key][i]:
            numbers.setdefault(key, {})[str(i)] = now[key][i]
    units = {str(kind): {"name": unit.name, "donor": unit.donor,
                         "numbers": {key: now[key][kind] for key in stats.CUSTOM_NUMBERS},
                         **({"picture": base64.b64encode(unit.sprite).decode("ascii")} if unit.sprite else {})}
             for kind, unit in custom.read(exe, data_war, whole=True).items()}
    return {"numbers": numbers, "custom": units} if numbers or units else None


def _parse(doc) -> tuple[dict[str, dict[int, int]], dict[int, custom.Custom], dict[int, dict[str, int]]]:
    """The changed numbers, the custom units and their own numbers of such a document, its shape checked; what
    the values may be is for the game's files to say."""
    try:
        if set(doc) - {"numbers", "custom"}:
            raise ValueError  # a part this editor does not know: a later editor's document
        numbers = {key: {int(i): value for i, value in column.items()} for key, column in doc.get("numbers", {}).items()}
        cells = _cells()
        if any((key, i) not in cells or type(value) is not int
               for key, column in numbers.items() for i, value in column.items()):
            raise ValueError
        units, own = {}, {}
        for kind, unit in doc.get("custom", {}).items():
            if type(unit["name"]) is not str or type(unit["donor"]) is not int:
                raise ValueError
            picture = unit.get("picture")
            units[int(kind)] = custom.Custom(unit["name"], unit["donor"],
                                             None if picture is None else base64.b64decode(picture, validate=True))
            own[int(kind)] = {key: unit["numbers"][key] for key in stats.CUSTOM_NUMBERS}
            if any(type(value) is not int for value in own[int(kind)].values()):
                raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError, binascii.Error):
        raise InstallError("err.rules_file") from None
    return numbers, units, own


def summary(doc) -> tuple[int, list[tuple[str, int]]]:
    """How many numbers such a document changes, and its custom units by name and donor."""
    numbers, units, _ = _parse(doc)
    return sum(map(len, numbers.values())), [(unit.name, unit.donor) for _, unit in sorted(units.items())]


def apply(exe: Path, data_war: Path, doc, then=lambda: None) -> None:
    """Makes the game's rules those of such a document: its custom units and no others, the game's own numbers
    but for the ones it changes. `then` is what is to follow in the same breath, the missions the rules came
    with: if it or the rules fail, both files are as they were."""
    numbers, units, own = _parse(doc)
    with undoable(exe, data_war):
        custom.write(exe, data_war, units)
        now, game = read(exe, data_war), originals(exe, data_war)
        for key, i in _cells():
            now[key][i] = game[key][i]
        for key, column in numbers.items():
            for i, value in column.items():
                now[key][i] = value
        for kind, values in own.items():
            for key, value in values.items():
                now[key][kind] = value
        write(exe, data_war, now)
        then()

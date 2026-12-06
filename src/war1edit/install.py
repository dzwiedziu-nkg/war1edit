"""Backup, verified writes and restore of the game's DATA.WAR.

DATA.WAR is only ever replaced by a complete, re-read file; the backup is made once
and never overwritten.
"""
import contextlib
import os
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path

from .archive import Archive, ArchiveError
from .campaign import check_slots
from .gfx import FIRST_BUILDING, UNIT_NAMES
from .i18n import t
from .level import (LEVEL_MAX, UNITS_MAX, LevelError, briefing_entry, build_briefing, build_info, build_passable,
                    build_terrain, read_level, refs, slot_number, slot_race, tileset_of)
from .scenario import GOLD_MINE, MAP, SLOTS, Routes, Scenario, Unit
from .terrain import AROUND, FOREST_FLAG, WATER_FLAG

BACKUP_SUFFIX = ".war1edit-orig"
EXIT_FLAG, HEROES = 0x20, (15, 18)  # cells the heroes must reach; Lothar and Garona
TRAINERS = (34, 35, 36, 37, 38, 39, 40, 41, 48, 49)  # barracks, church/temple, tower, halls, capitals
# Unit pictures, from the table in WAR.EXE (GOG 1.22h, file offset 0x47C18): the game loads one set for player 0's
# race and one for the computer players' race plus the shared creatures. A unit whose picture is missing from its
# side's set is in the game all the same, only invisible. A few pictures load only in the slots that use them.
HUMAN_ART, ORC_ART, SHARED_ART = 0x4, 0x8, 0x2
ART = {**{kind: (HUMAN_ART, ORC_ART)[kind % 2] for kind in (*range(14), *range(32, 48))},
       14: ORC_ART, 15: HUMAN_ART, 16: HUMAN_ART, 17: HUMAN_ART, 18: ORC_ART, 28: ORC_ART, 48: HUMAN_ART, 49: ORC_ART,
       **dict.fromkeys((19, 21, 22, 23, 24, 25, 27), SHARED_ART)}
ART_SLOTS = {14: {131}, 15: {123}, 16: {123}, 17: {124, 132}, 18: {124, 132}, 48: {139, 140}, 49: {139, 140}}
PLAYER_SHARED_ART = (21, 24)  # player 0's spiders and scorpions are drawn from the computer players' set


class InstallError(Exception):
    """Carries an i18n key and its details; str() gives the text in the current language."""

    def __init__(self, key: str, **details):
        super().__init__(key, details)
        self.key, self.details = key, details

    def __str__(self) -> str:
        return t(self.key, **self.details)


def find_data_war(game_dir: Path) -> Path:
    game_dir = Path(game_dir)
    try:
        # shortcut: looks three folders deep (GOG keeps it in DATA/), not the whole tree
        hits = sorted(p for pattern in ("*", "*/*", "*/*/*") for p in game_dir.glob(pattern)
                      if p.name.lower() == "data.war" and p.is_file())
    except OSError as e:
        raise InstallError("err.io", path=game_dir, reason=e) from None
    if not hits:
        raise InstallError("err.no_data_war", dir=game_dir)
    if len(hits) > 1:
        raise InstallError("err.many_data_war", dir=game_dir, paths=", ".join(map(str, hits)))
    return hits[0]


def backup_path(data_war: Path) -> Path:
    return data_war.with_name(data_war.name + BACKUP_SUFFIX)


def _read_archive(path: Path, bad_key: str) -> tuple[bytes, Archive]:
    try:
        blob = path.read_bytes()
    except OSError as e:
        raise InstallError("err.io", path=path, reason=e) from None
    try:
        return blob, Archive.from_bytes(blob)
    except ArchiveError as e:
        raise InstallError(bad_key, path=path, reason=e) from None


def _replace_file(path: Path, blob: bytes) -> None:
    """Writes blob beside path, checks it landed intact, then swaps it in. On failure path is untouched."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        if tmp.read_bytes() != blob:
            raise InstallError("err.verify_failed", path=path)
        os.replace(tmp, path)
    except OSError as e:
        raise InstallError("err.io", path=path, reason=e) from None
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)


_undoing: set[Path] = set()  # the files an unfinished change keeps as they were


def _undo(path: Path) -> Path:
    return path.with_name(path.name + ".war1edit-undo")


def _key(path: Path) -> Path:
    """One name for a file however its folder is spelled. The file itself may be a link, which a write replaces."""
    return path.parent.resolve() / path.name


def undo_left(*paths: Path) -> None:
    """Stops what was about to change these files while one has, beside it, the copy a change that could not be
    taken back left of it: that copy is the only way back."""
    for path in paths:
        if _key(path) not in _undoing and _undo(path).exists():
            raise InstallError("err.undo_left", path=_undo(path))


@contextlib.contextmanager
def undoable(*paths: Path):
    """Whatever is written to these files inside goes back if it ends in an exception, and a first copy
    (`.war1edit-orig`) made of one of them on the way goes with it. The files as they were are kept beside them
    before anything changes, so that going back takes no room on a disk that has just run out. A file that
    cannot be put back keeps that copy beside it, and no new change is begun over such a copy. Inside another
    such change of the same file this one does nothing: the whole goes back together."""
    mine = [path for path in paths if _key(path) not in _undoing]
    undo_left(*mine)
    kept = {path: _undo(path) for path in mine}
    fresh = [copy for path in mine if not (copy := path.with_name(path.name + BACKUP_SUFFIX)).exists()]
    made = []
    try:
        for path, as_it_was in kept.items():
            try:
                blob = path.read_bytes()
            except OSError as e:
                raise InstallError("err.io", path=path, reason=e) from None
            made.append(as_it_was)
            _replace_file(as_it_was, blob)
        _undoing.update(_key(path) for path in mine)
        try:
            yield
        except BaseException:
            for path, as_it_was in kept.items():
                try:
                    if path.read_bytes() != as_it_was.read_bytes():
                        os.replace(as_it_was, path)
                except OSError:
                    made.remove(as_it_was)  # stays: the file as it was, for whoever sets this right
            for copy in fresh:
                with contextlib.suppress(OSError):
                    copy.unlink(missing_ok=True)
            raise
    finally:
        _undoing.difference_update(_key(path) for path in mine)
        for as_it_was in made:
            with contextlib.suppress(OSError):
                as_it_was.unlink(missing_ok=True)


def ensure_backup(data_war: Path) -> Path:
    backup = backup_path(data_war)
    if not backup.exists():
        undo_left(data_war)  # what a change left half-way is not the game's own file
        blob, _ = _read_archive(data_war, "err.not_archive")
        _replace_file(backup, blob)
    return backup


def _require_backup(data_war: Path) -> Path:
    backup = backup_path(data_war)
    if not backup.exists():
        raise InstallError("err.no_backup", path=backup)
    return backup


def write_archive(data_war: Path, arc: Archive, changed: set[int]) -> None:
    """Replaces DATA.WAR with arc, which may differ from the file on disk only in `changed` entries; those may
    also be entries only one of the two has."""
    undo_left(data_war)
    _require_backup(data_war)
    _, current = _read_archive(data_war, "err.not_archive")
    for i in range(max(len(arc), len(current))):
        if (arc.raw[i:i + 1] != current.raw[i:i + 1]) and i not in changed:
            raise InstallError("err.unexpected_change", index=i)
    blob = arc.to_bytes()
    try:
        reread = Archive.from_bytes(blob)
        for i in changed:
            if i < len(reread):
                reread.get(i)
    except ArchiveError as e:
        raise InstallError("err.not_archive", path=data_war, reason=e) from None
    if reread.raw != arc.raw:
        raise InstallError("err.verify_failed", path=data_war)
    _replace_file(data_war, blob)


def restore_all(data_war: Path) -> None:
    undo_left(data_war)
    backup = _require_backup(data_war)
    blob, arc = _read_archive(backup, "err.backup_damaged")
    _check_game(arc, backup, "err.backup_damaged")
    _replace_file(data_war, blob)


# --- campaign slots -------------------------------------------------------------------------

BLOCKED_FLAGS = (0x80, 0x40)  # forest or walls, water; in the original maps nothing but gold mines stands there


@dataclass
class SlotInfo:
    slot: int
    race: int          # 0 humans, 1 orcs
    number: int        # mission 1-12
    tileset: int
    objectives: str    # the ORIGINAL mission's goal text: a reminder of the slot's built-in win condition
    modified: bool     # the slot currently holds something else than the original
    routes: Routes     # routes inherited by scenarios without their own edits


def _archives(data_war: Path) -> tuple[Archive, Archive]:
    """(original, current): the backup when there is one, otherwise the game file is its own original."""
    _, current = _read_archive(data_war, "err.not_archive")
    backup = backup_path(data_war)
    if not backup.exists():
        return current, current
    return _read_archive(backup, "err.backup_damaged")[1], current


def _check_game(arc: Archive, path: Path, bad_key: str) -> None:
    """Every campaign level reads and the file is not cut short (its last entry decodes)."""
    try:
        for slot in SLOTS:
            read_level(arc, slot)
        arc.get(len(arc) - 1)
    except (LevelError, ArchiveError, IndexError) as e:
        raise InstallError(bad_key, path=path, reason=e) from None


def _slot_entries(original: Archive, slot: int) -> list[int]:
    r = refs(original.get(slot))
    return [slot, r.terrain, r.passable, briefing_entry(slot)]


def slot_infos(data_war: Path) -> list[SlotInfo]:
    """The 24 campaign slots. Also proves that every original level is readable."""
    return _slot_infos(data_war, *_archives(data_war))


def installed_scenarios(data_war: Path) -> list[Scenario]:
    """Read the modified slots and their contents from the same copy of DATA.WAR."""
    original, current = _archives(data_war)
    found = []
    for info in _slot_infos(data_war, original, current):
        if info.modified:
            s = read_level(current, info.slot, original.get(info.slot))
            if s.routes == info.routes:  # never edited: the slot's own, not the author's to hand on
                s.routes = None
            found.append(s)
    return found


def _slot_infos(data_war: Path, original: Archive, current: Archive) -> list[SlotInfo]:
    try:
        infos = []
        for slot in SLOTS:
            level = read_level(original, slot)
            modified = any(original.get(i) != current.get(i) for i in _slot_entries(original, slot))
            infos.append(SlotInfo(slot, slot_race(slot), slot_number(slot), level.tileset, level.objectives,
                                  modified, level.routes))
        return infos
    except (LevelError, ArchiveError, IndexError) as e:
        raise InstallError("err.bad_game_data", path=data_war, reason=e) from None


def original_levels(original: Archive, tileset: int) -> list[Scenario]:
    """The original campaign levels that use a tileset: what the smart brushes learn from."""
    return [level for slot in SLOTS if (level := read_level(original, slot)).tileset == tileset]


def invisible(kind: int, player: int, slot: int, races: tuple[int, int]) -> bool:
    """Whether the game lacks the picture of a unit type for that player in that slot (see ART)."""
    if slot not in ART_SLOTS.get(kind, {slot}):  # whoever owns it
        return True
    if player == 4 or kind not in ART:  # otherwise neutral units follow rules of their own, not worked out
        return False
    if player == 0 and kind not in PLAYER_SHARED_ART:
        return not ART[kind] & (HUMAN_ART, ORC_ART)[races[0]]
    return not ART[kind] & ((HUMAN_ART, ORC_ART)[races[1]] | SHARED_ART)


def _walking_regions(s: Scenario) -> list[int]:
    """Label connected land once for all players and goals. Zero marks permanent obstacles."""
    # Passability can be painted independently of the tile. Outdoors 0x80 is wood that can be chopped.
    # Underground it marks solid rock or a dungeon wall. Placed walls and buildings can be destroyed.
    blocked = (WATER_FLAG | FOREST_FLAG) if s.tileset == 2 else WATER_FLAG
    regions = [0 if flag & blocked else -1 for flag in s.flags]
    for start, label in enumerate(regions):
        if label != -1:
            continue
        region = start + 1
        regions[start] = region
        queue = deque([start])
        while queue:
            y, x = divmod(queue.popleft(), MAP)
            # WAR.EXE (GOG 1.22h, 0x46980) has eight direction offsets. Allow even tight diagonal
            # corners so an uncertain move cannot make us report a route as impossible.
            for dx, dy in AROUND:
                nx, ny = x + dx, y + dy
                if 0 <= nx < MAP and 0 <= ny < MAP:
                    cell = ny * MAP + nx
                    if regions[cell] == -1:
                        regions[cell] = region
                        queue.append(cell)
    return regions


def _reachability_warnings(s: Scenario, footprints: dict[int, tuple[int, int]], victory: int,
                           quota: int) -> list[tuple[str, dict]]:
    regions = _walking_regions(s)

    def regions_at(u: Unit) -> set[int]:
        if u.type < FIRST_BUILDING:
            here = regions[u.y * MAP + u.x]
            if here:
                return {here}
            # Some original units start on blocked cells. Allow any adjacent way out.
        w, h = footprints.get(u.type, (1, 1))
        left, top, right, bottom = u.x - 1, u.y - 1, u.x + w, u.y + h
        return {regions[y * MAP + x] for y in range(max(0, top), min(MAP, bottom + 1))
                for x in range(max(0, left), min(MAP, right + 1))
                if x in (left, right) or y in (top, bottom)} - {0}

    found = []
    mines = {region for u in s.units if u.type == GOLD_MINE for region in regions_at(u)}
    for player in range(4):
        workers = [u for u in s.units if u.player == player and u.type in (2, 3)]
        if workers and all(mines.isdisjoint(regions_at(u)) for u in workers):
            found.append(("warn.unreachable_mine", {"player": player, "x": workers[0].x, "y": workers[0].y}))

    army = [u for u in s.units if u.player == 0 and u.type < FIRST_BUILDING]
    if victory & 2:  # every enemy must go; units trained later step out next to the building that trains them
        reach = {region for u in s.units if u.player == 0 and (u.type < FIRST_BUILDING or u.type in TRAINERS)
                 for region in regions_at(u)}
        cut_off = next((u for u in s.units if 1 <= u.player <= 3 and reach.isdisjoint(regions_at(u))), None)
        if reach and cut_off:
            found.append(("warn.unreachable_enemies", {"name": UNIT_NAMES.get(cut_off.type, f"#{cut_off.type}"),
                                                        "x": cut_off.x, "y": cut_off.y}))
    if victory & 4:
        exits = {region for region, flag in zip(regions, s.flags) if flag & EXIT_FLAG}
        heroes = [u for u in army if u.type in HEROES]
        arriving = sum(bool(s.flags[u.y * MAP + u.x] & EXIT_FLAG) or not exits.isdisjoint(regions_at(u))
                       for u in heroes)
        if heroes and exits and arriving < min(quota, len(heroes)):  # too few heroes at all: warn.no_heroes
            found.append(("warn.unreachable_exit", {}))
    return found


def check(s: Scenario, footprints: dict[int, tuple[int, int]], slot_rule: tuple[int, int] = (0, 0),
          races: tuple[int, int] | None = None, limit: int = UNITS_MAX) -> list[tuple[str, dict]]:
    """Warnings before installing, using the slot's goal, the effective picture races and the game's unit limit."""
    found = []
    if len(s.units) > limit:
        found.append(("err.too_many_units", {"count": len(s.units), "limit": limit}))
    taken: set[tuple[int, int]] = set()
    for u in s.units:
        w, h = footprints.get(u.type, (1, 1))
        cells = {(u.x + dx, u.y + dy) for dx in range(w) for dy in range(h)}
        inside = {(x, y) for x, y in cells if x < MAP and y < MAP}
        details = {"name": UNIT_NAMES.get(u.type, f"#{u.type}"), "x": u.x, "y": u.y}
        if inside != cells:
            found.append(("warn.out_of_map", details))
        if inside & taken:
            found.append(("warn.overlap", details))
        if u.type != GOLD_MINE and any(s.flags[y * MAP + x] in BLOCKED_FLAGS for x, y in inside):
            found.append(("warn.on_blocked", details))
        if u.type not in UNIT_NAMES:
            found.append(("warn.unknown_unit", {"type": u.type, "x": u.x, "y": u.y}))
        taken |= inside
    if not any(u.player == 0 for u in s.units):
        found.append(("warn.no_player_units", {}))
    victory, heroes = slot_rule if s.victory is None else (s.victory, s.heroes)
    if victory & 4:  # bringing heroes out needs heroes and somewhere to bring them
        if not any(flag & EXIT_FLAG for flag in s.flags):
            found.append(("warn.no_exit", {}))
        if sum(u.player == 0 and u.type in HEROES for u in s.units) < heroes:
            found.append(("warn.no_heroes", {"n": heroes}))
    found.extend(_reachability_warnings(s, footprints, victory, heroes))
    unseen: dict[tuple[int, int], dict] = {}  # last: the dialog shows the first twelve warnings only
    for u in s.units:
        if races is not None and {*races} <= {0, 1} and invisible(u.type, u.player, s.slot, races):
            unseen.setdefault((u.type, u.player), {"name": UNIT_NAMES[u.type], "player": u.player, "count": 0,
                                                   "x": u.x, "y": u.y})["count"] += 1
    return found + [("warn.invisible", details) for details in unseen.values()]


def install(data_war: Path, s: Scenario, slot: int | None = None, limit: int = UNITS_MAX,
            level_limit: int = LEVEL_MAX) -> None:
    """Puts the scenario into a campaign slot (its own by default), making the backup first if needed."""
    if slot is not None and slot != s.slot:
        if slot_race(slot) != slot_race(s.slot):
            raise InstallError("err.slot_mismatch")
        s = replace(s, slot=slot, routes=None)  # changing slots loads the new slot's routes
    install_many(data_war, [s], limit, level_limit)


def install_many(data_war: Path, scenarios: list[Scenario], limit: int = UNITS_MAX,
                 level_limit: int = LEVEL_MAX) -> None:
    """Build every replacement before making the backup and writing DATA.WAR once."""
    for s in scenarios:
        s.validate()
        if len(s.units) > limit:
            raise InstallError("err.too_many_units", count=len(s.units), limit=limit)
    check_slots(scenarios)
    original, current = _archives(data_war)
    if original is current:  # no backup yet: this file is about to become "the original"
        _check_game(current, data_war, "err.bad_game_data")
    changed = set()
    try:
        for s in scenarios:
            template = original.get(s.slot)
            if tileset_of(template) != s.tileset:
                raise InstallError("err.slot_mismatch")
            tile_count = len(original.get(refs(template).tileset)) // 8
            if max(s.tiles) >= tile_count:
                raise InstallError("err.bad_tile", tile=max(s.tiles), count=tile_count)
            entries = _slot_entries(original, s.slot)
            contents = [build_info(template, s, level_limit), build_terrain(s), build_passable(s), build_briefing(s)]
            for entry, data in zip(entries, contents):
                if current.get(entry) != data:
                    current.put(entry, data)
                    changed.add(entry)
    except (LevelError, ArchiveError, IndexError) as e:
        raise InstallError("err.bad_game_data", path=data_war, reason=e) from None
    ensure_backup(data_war)
    write_archive(data_war, current, changed)


def restore_slot(data_war: Path, slot: int) -> None:
    _require_backup(data_war)
    original, current = _archives(data_war)
    try:
        entries = set(_slot_entries(original, slot))
    except (LevelError, ArchiveError, IndexError) as e:
        raise InstallError("err.bad_game_data", path=data_war, reason=e) from None
    for entry in entries:
        current.raw[entry] = original.raw[entry]
    write_archive(data_war, current, entries)

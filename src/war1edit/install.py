"""Backup, verified writes and restore of the game's DATA.WAR.

DATA.WAR is only ever replaced by a complete, re-read file; the backup is made once
and never overwritten.
"""
import contextlib
import os
from pathlib import Path

from .archive import Archive, ArchiveError
from .i18n import t

BACKUP_SUFFIX = ".war1edit-orig"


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


def ensure_backup(data_war: Path) -> Path:
    backup = backup_path(data_war)
    if not backup.exists():
        blob, _ = _read_archive(data_war, "err.not_archive")
        _replace_file(backup, blob)
    return backup


def _require_backup(data_war: Path) -> Path:
    backup = backup_path(data_war)
    if not backup.exists():
        raise InstallError("err.no_backup", path=backup)
    return backup


def write_archive(data_war: Path, arc: Archive, changed: set[int]) -> None:
    """Replaces DATA.WAR with arc, which may differ from the file on disk only in `changed` entries."""
    _require_backup(data_war)
    _, current = _read_archive(data_war, "err.not_archive")
    if len(arc) != len(current):
        raise InstallError("err.unexpected_change", index=min(len(arc), len(current)))
    for i, (new, old) in enumerate(zip(arc.raw, current.raw)):
        if new != old and i not in changed:
            raise InstallError("err.unexpected_change", index=i)
    blob = arc.to_bytes()
    try:
        reread = Archive.from_bytes(blob)
        for i in changed:
            reread.get(i)
    except ArchiveError as e:
        raise InstallError("err.not_archive", path=data_war, reason=e) from None
    if reread.raw != arc.raw:
        raise InstallError("err.verify_failed", path=data_war)
    _replace_file(data_war, blob)


def restore_all(data_war: Path) -> None:
    # shortcut: a backup counts as intact if it parses as an archive; store a checksum beside it if that proves too weak
    blob, _ = _read_archive(_require_backup(data_war), "err.backup_damaged")
    _replace_file(data_war, blob)

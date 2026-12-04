"""Optional byte changes to the game's WAR.EXE (GOG 1.22h only), each one switched on and off on its own.

A file is recognised when, with every change below put back, it is exactly the stock WAR.EXE; anything else is
left alone. The stock file is kept beside it once, the first time it is changed, and never overwritten.
"""
import hashlib
from pathlib import Path

from .install import BACKUP_SUFFIX, InstallError, _replace_file

STOCK = "1e966220bf09ab007c49c5ea5ebc42eb494f5cf2f74f894d3969b6115df8d8a9"
# name -> (file offset, stock bytes, changed bytes); worked out in docs/war-exe-notes.md, verified in DOSBox
PATCHES = {
    # every unit picture for every side in every mission: no slot check, both race flags on both picture sets
    "pictures": ((0x1F63E, b"\x74", b"\xEB"), (0x47C15, b"\x40", b"\xE0"), (0x47C17, b"\x80", b"\xE0")),
}


def find_exe(game_dir: Path) -> Path:
    """WAR.EXE in the game folder itself: the one DOSBox starts."""
    hits = [p for p in Path(game_dir).glob("*") if p.name.lower() == "war.exe" and p.is_file()]
    if len(hits) != 1:
        raise InstallError("err.no_war_exe", dir=game_dir)
    return hits[0]


def backup_path(exe: Path) -> Path:
    return exe.with_name(exe.name + BACKUP_SUFFIX)


def _read(exe: Path) -> tuple[bytearray, set[str]]:
    """The stock bytes of a recognised file and the changes it has on."""
    try:
        blob = bytearray(exe.read_bytes())
    except OSError as e:
        raise InstallError("err.io", path=exe, reason=e) from None
    on = set()
    for name, edits in PATCHES.items():
        states = {blob[at:at + len(old)] == new for at, old, new in edits}
        if states == {True}:
            on.add(name)
            for at, old, _ in edits:
                blob[at:at + len(old)] = old
        elif states != {False}:  # partly on: somebody else's change, not ours to undo
            raise InstallError("err.unknown_exe", path=exe)
    if hashlib.sha256(blob).hexdigest() != STOCK:
        raise InstallError("err.unknown_exe", path=exe)
    return blob, on


def patch_state(exe: Path) -> set[str]:
    return _read(exe)[1]


def set_patches(exe: Path, wanted: set[str]) -> None:
    stock, _ = _read(exe)
    backup = backup_path(exe)
    if not backup.exists():
        _replace_file(backup, bytes(stock))
    blob = bytearray(stock)
    for name in wanted:
        for at, old, new in PATCHES[name]:
            blob[at:at + len(old)] = new
    _replace_file(exe, bytes(blob))

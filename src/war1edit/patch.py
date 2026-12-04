"""Optional changes to the game's WAR.EXE (GOG 1.22h only), each one switched on and off on its own.

A file is recognised when, with some of the changes below taken out, it is exactly the stock WAR.EXE; anything
else is left alone. The stock file is kept beside it once, the first time it is changed, and never overwritten.
"""
import hashlib
from itertools import combinations
from pathlib import Path
from struct import pack

from .install import BACKUP_SUFFIX, InstallError, _replace_file

STOCK = "1e966220bf09ab007c49c5ea5ebc42eb494f5cf2f74f894d3969b6115df8d8a9"
UNITS_PATCHED = 712  # entity slots with the units patch: 712 records of 92 bytes fill the game's 16-bit save block
_CODE = 0x12A00      # file offset of the LE code object


def _units() -> tuple:
    """The entity pool grows from 200 to 712 records; worked out and verified in DOSBox by Codex (see the notes),
    the network version byte added after his review."""
    edits = [(0x2B9C, b"", pack("<6I", 0xA490 + 4 * (UNITS_PATCHED + 1), 0x70000, 0x2043, 61, 0, 0)),
             (0x12830, bytes(24), b"")]  # a new zero-fill LE object for the draw list, in 24 bytes of padding
    for field, before in ((0x38, 0xFCC2), (0x48, 0xF4), (0x50, 0x1E4), (0x58, 0x1E4), (0x5C, 0x1EB), (0x68, 0x1EC),
                          (0x6C, 0x2E0), (0x70, 0xFD85), (0x78, 0xFD85)):  # LE header offsets moved by those 24
        edits.append((0x2AA8 + field, pack("<I", before), pack("<I", before + 24)))
    edits.append((0x2AEC, b"\x02", b"\x03"))  # object count
    for record in (0xB544, 0xB54B, 0xB552, 0xB559, 0xB743, 0xB74A, 0xB751, 0xB758, 0xBA70, 0xBB1F, 0xBB26, 0xBB7A,
                   0xBB81):  # the draw list's fixups now point at the new object
        edits.append((record + 4, b"\x02", b"\x03"))
    for at in (0x9E3D, 0xB13B, 0xE456, 0xEDC1, 0x14AAE, 0x15BE4, 0x178D5, 0x19668, 0x19825, 0x19964, 0x19AF7,
               0x19B3A, 0x1A013, 0x1A3DC, 0x1AC53, 0x1AD55, 0x1D060, 0x1D16D, 0x1D20F, 0x1D3A9, 0x1D537, 0x1D65E,
               0x1DFEA, 0x1E337, 0x1E3F5, 0x1E710, 0x1EC1B, 0x1F20C, 0x1F436):  # loops over the pool
        skip = {0xE456: 2, 0x178D5: 3, 0x1D65E: 3}.get(at, 1)
        edits.append((_CODE + at + skip, pack("<I", 200), pack("<I", UNITS_PATCHED)))
    for at in (0xB264, 0xB273, 0x14D8C, 0x14DA0, 0x14DB3, 0x1D4F1):  # the pool's size in bytes
        edits.append((_CODE + at + 1, pack("<I", 200 * 92), pack("<I", UNITS_PATCHED * 92)))
    edits.append((_CODE + 0x1D4C6, pack("<I", 201 * 4), pack("<I", (UNITS_PATCHED + 1) * 4)))  # clearing the draw list
    edits.append((_CODE + 0x1494B, pack("<I", 70000), pack("<I", 68078 + (UNITS_PATCHED - 200) * 92)))  # save size
    # references to entities are 16-bit byte offsets into the pool: read them unsigned, as the pool is now over 32 KB
    edits.append((_CODE + 0x148FA, bytes.fromhex("01d0c38d4000"), bytes.fromhex("0fb7c001d0c3")))
    for at in (0x141CB + 4, 0x14226 + 4, 0x14C0D + 3):  # another save version: old saves are refused, not misread
        edits.append((_CODE + at, b"\x43", b"\x44"))
    edits.append((_CODE + 0x13F4B, b"\x25", b"\x26"))  # and network version: a stock game will not play with it
    return tuple(sorted(edits))


# name -> (stock file offset, stock bytes, new bytes), sorted by offset; see docs/war-exe-notes.md
PATCHES = {
    # every unit picture for every side in every mission: no slot check, both race flags on both picture sets
    "pictures": ((0x1F63E, b"\x74", b"\xEB"), (0x47C15, b"\x40", b"\xE0"), (0x47C17, b"\x80", b"\xE0")),
    "units": _units(),
}
# shortcut: patches are put in and taken out one after another, which holds only while no patch changes the file's
# length where another has bytes (the units patch moves just the LE header); check this when adding a patch


def find_exe(game_dir: Path) -> Path:
    """WAR.EXE in the game folder itself: the one DOSBox starts."""
    hits = [p for p in Path(game_dir).glob("*") if p.name.lower() == "war.exe" and p.is_file()]
    if len(hits) != 1:
        raise InstallError("err.no_war_exe", dir=game_dir)
    return hits[0]


def backup_path(exe: Path) -> Path:
    return exe.with_name(exe.name + BACKUP_SUFFIX)


def _put(blob: bytearray, edits) -> None:
    for at, old, new in reversed(edits):  # from the end, so that a change of length leaves earlier offsets valid
        blob[at:at + len(old)] = new


def _take_out(blob: bytearray, edits) -> bool:
    """Puts the stock bytes back; False, changing nothing, when the patch is not wholly in the file."""
    shift, moved = 0, []
    for at, old, new in edits:
        moved.append((at + shift, old, new))
        shift += len(new) - len(old)
    if any(blob[at:at + len(new)] != new for at, _, new in moved):
        return False
    for at, old, new in reversed(moved):
        blob[at:at + len(new)] = old
    return True


def _read(exe: Path) -> tuple[bytearray, set[str]]:
    """The stock bytes of a recognised file and the patches it has on."""
    try:
        blob = exe.read_bytes()
    except OSError as e:
        raise InstallError("err.io", path=exe, reason=e) from None
    for count in range(len(PATCHES) + 1):
        for on in combinations(PATCHES, count):
            stock = bytearray(blob)
            if all(_take_out(stock, PATCHES[name]) for name in on) and hashlib.sha256(stock).hexdigest() == STOCK:
                return stock, set(on)
    raise InstallError("err.unknown_exe", path=exe)  # also a patch only partly on: somebody else's change


def patch_state(exe: Path) -> set[str]:
    return _read(exe)[1]


def set_patches(exe: Path, wanted: set[str]) -> None:
    stock, _ = _read(exe)
    backup = backup_path(exe)
    if not backup.exists():
        _replace_file(backup, bytes(stock))
    blob = bytearray(stock)
    for name in PATCHES:
        if name in wanted:
            _put(blob, PATCHES[name])
    _replace_file(exe, bytes(blob))

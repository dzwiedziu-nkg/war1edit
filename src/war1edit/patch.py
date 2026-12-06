"""Optional changes to the game's WAR.EXE (GOG 1.22h only), each one switched on and off on its own.

A file is recognised when, with some of the changes below taken out, it is exactly the stock WAR.EXE; anything
else is left alone. The stock file is kept beside it once, the first time it is changed, and never overwritten.
"""
import hashlib
from itertools import combinations, product
from pathlib import Path
from struct import pack

from . import stats
from .install import BACKUP_SUFFIX, InstallError, _replace_file, undo_left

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


# The bigger level description (8,192 bytes instead of 3,000) lives in the units patch's new LE object; a short
# routine in the code object's last padding moves it there on load and back on save (assembly in the notes).
_LEVEL_CODE = bytes.fromhex(
    "51e800000000592b815575fdff0381bcb7feff2d90a4000059c350e815000000"
    "e8ef05ffff89c25853bbdc000000e82af6feff5bc3e8c6ffffff50525331d2bb"
    "00200000e8dbeafeff5b5a58c35081b8aca0000070bc01007405ba00200000e8"
    "d1ffffff50e80e28feff5a870424e8b5ffffff58c350e885ffffff5ae8a7ffff"
    "ffba00200000e94128feffe870ffffffe963c5fdffe80300000089c1c30fb7c1"
    "e95bffffffe856ffffffe9bdc5fdff740c81fa36d601000f85b427feff89d0e8"
    "6803ffffe96327feffc6420a27e98bf5feffe8000000005a8b924227feff813a"
    "36d601007503fe4801e98a1ffeff")
_LEVEL = (
    (0x02B6C, bytes.fromhex("2b210300"), bytes.fromhex("1a220300")),  # extend code through the stubs
    (0x1BFE0, bytes.fromhex("e8bfb30000"), bytes.fromhex("e8948b0200")),  # restore old or wide save block
    (0x1C071, bytes.fromhex("b80b0000"), bytes.fromhex("00200000")),  # decoded archive ceiling
    (0x1C08B, bytes.fromhex("e8b0900100"), bytes.fromhex("e8b68a0200")),  # load archive and publish header
    (0x211BB, bytes.fromhex("e864ffffff"), bytes.fromhex("e8f7390200")),  # palette and route base
    (0x21220, bytes.fromhex("81e1ffff0000"), bytes.fromhex("e89c39020090")),  # primary list offset
    (0x2125C, bytes.fromhex("e837ffffff"), bytes.fromhex("e870390200")),  # first network list
    (0x2128D, bytes.fromhex("e806ffffff"), bytes.fromhex("e83f390200")),  # second network list
    (0x2696C, bytes.fromhex("e818d80000"), bytes.fromhex("e884e20100")),  # advertise network revision 27h
    (0x2734F, bytes.fromhex("774c89d0e800dc0000"), bytes.fromhex("e987d8010090909090")),  # check the payload size
    (0x27376, bytes.fromhex("e829f8ffff"), bytes.fromhex("e883d80100")),  # check revision against size
    (0x27611, bytes.fromhex("00"), bytes.fromhex("01")),  # wide save version 0144h
    (0x276D3, bytes.fromhex("e820fdffff"), bytes.fromhex("e8c9d40100")),  # save current header and mutable tail
    (0x28042, bytes.fromhex("31c06689c8"), bytes.fromhex("e882cb0100")),  # objectives offset
    (0x44B2C, bytes(238), _LEVEL_CODE),  # the routine itself, in zero padding
)


# The end of the game's picture loader, rewritten in place. Each kind of unit gets its picture twice, once for the
# player and once for the opponents, one of the two with red and blue exchanged: the opponents' copy for art of the
# player's race, the player's copy for everything else. So the stock missions look as they did, and what the stock
# game never drew comes out in its side's colours. The two copies are always two blocks: the game frees each.
_PICTURES_CODE = bytes.fromhex(
    "0fb711"        # cc73 movzx edx, word [ecx]   the kind's row in the table
    "894304"        # cc76 mov [ebx+4], eax        the player's copy
    "8903"          # cc79 mov [ebx], eax          the opponents' copy
    "6685542404"    # cc7b test [esp+4], dx        art of the player's race?
    "53"            # cc80 push ebx
    "7503"          # cc81 jnz cc86                yes: the opponents' copy changes colour
    "83c304"        # cc83 add ebx, 4              no: the player's copy does
    "89f2"          # cc86 mov edx, esi
    "e8f7fdffff"    # cc88 call ca84               the game's own copy-in-the-other-colours
    "6683ff0e"      # cc8d cmp di, 14              Medivh? His row says Orc, his robe is in the Human colour:
    "7511"          # cc91 jne cca4                both of his copies keep it
    "50"            # cc93 push eax
    "89f2"          # cc94 mov edx, esi
    "e8e9fdffff"    # cc96 call ca84               the colours exchanged back, in a block of its own (the game
    "870424"        # cc9b xchg eax, [esp]         frees every copy separately)
    "e8dd5a0100"    # cc9e call 22780              the first copy is not needed
    "58"            # cca3 pop eax
    "8903"          # cca4 mov [ebx], eax
    "5b"            # cca6 pop ebx
    "eb11")         # cca7 jmp ccba                on to the next row
# "Is this spell's button shown?", one routine per spell, rewritten in place: yes for one selected unit whose player
# has learned the spell, as before, and now also for one selected Medivh, who like the computer's needs no research.
# The two addresses the loader fills in (the number of selected units, the player's byte for the spell) stay where
# they were; the selected unit's type is the word 0x1CC after the first.
_SPELL_STOCK = "31c066a110a1000083f801751231c0a0{:02x}00000083f8017506b801000000c331c0c38bc0"
_SPELL_SHOWN = ("31c0"                # xor eax, eax
                "90"                  # nop
                "ba10a10000"          # mov edx, offset selected   edx is restored by the caller, C+0x18434
                "66833a01"            # cmp word [edx], 1          one unit selected?
                "7514"                # jne no
                "803d{:02x}00000001"  # cmp byte [learned], 1      its player knows the spell?
                "740a"                # je yes
                "6683bacc0100000e"    # cmp word [edx+0x1CC], 14   or it is Medivh?
                "7501"                # jne no
                "40"                  # yes: inc eax
                "c3"                  # no: ret
                "90")


def _spell_shown(routine: str, learned: int) -> bytes:
    return bytes.fromhex(routine.format(learned))


# name -> (stock file offset, stock bytes, new bytes), sorted by offset; see docs/war-exe-notes.md
PATCHES = {
    # every unit picture for every side in every mission: every row of the table wanted, no slot check, both copies
    "pictures": ((0x1F616, b"\x09\xD0", b"\xB4\xE0"), (0x1F63E, b"\x74", b"\xEB"),
                 (0x1F673, bytes.fromhex("31d2668b110fb76c240885ea74140fb76c240485ea740789f2e8f3fdffff8903"
                                         "eb06c7030000000031d2668b1131c0668b44240485c2"), _PICTURES_CODE)),
    # Medivh has no command buttons of his own. His row of the command table gets the warlock's list, found
    # through a relocation: the one of unit type 29 now fills his row instead, and type 29 is left as Medivh was.
    # It is one of three placeholders the game calls Dragon (20, 29, 30): no picture, in no mission, not in the
    # editor's list. He also gets a magic bar. Before the units patch, which moves the relocations along.
    "medivh": ((0x119E0, bytes.fromhex("5c0b028c3b"), bytes.fromhex("8a0a021841")),
               (0x2A99C, _spell_shown(_SPELL_STOCK, 0x17), _spell_shown(_SPELL_SHOWN, 0x17)),  # summon spiders
               (0x2A9E4, _spell_shown(_SPELL_STOCK, 0x21), _spell_shown(_SPELL_SHOWN, 0x21)),  # summon daemon
               (0x4A488, bytes(6), bytes.fromhex("060018410000")),
               (0x4A55A, bytes.fromhex("07008c3b0000"), bytes(6)),
               (0x4A8C6, b"\x00", b"\x01")),
    # The death of Lothar or Garona is the player's defeat whoever they belonged to. Rewritten in place, the
    # question "Lothar or Garona?" goes on to "and not of a computer player (owner 1, 2 or 3)?".
    "heroes": ((0x30BC5, bytes.fromhex("31c08a431b83f80f740583f812750ae863150000e9a0010000"), bytes.fromhex(
        "0fb6431b"     # e1c5 movzx eax, byte [ebx+0x1B]  the type of what has died
        "3c0f"         # e1c9 cmp al, 15                  Lothar?
        "7404"         # e1cb je e1d1
        "3c12"         # e1cd cmp al, 18                  Garona?
        "750d"         # e1cf jne e1de                    neither: on as before
        "f6431e03"     # e1d1 test byte [ebx+0x1E], 3     the player's (0) or nobody's (4)?
        "7507"         # e1d5 jnz e1de                    a computer's: an ordinary death
        "e860150000"   # e1d7 call 1f73c                  the defeat, as before
        "31c0")),),    # e1dc xor eax, eax                and on, past the question about Griselda
    # A worker rebuilds a destroyed hall as a Town Hall, even where a Stormwind Keep or a Blackrock Spire stood.
    # Now the game remembers, in a spare byte per owner of the block a saved game holds (D+0E7C), whether the
    # player's last hall was a castle, and the rebuild button and the worker's order add 8 to the type then.
    # The helpers sit in the zeros after the version text and reach data from an address a stock routine
    # returns, so no relocation is added. Codex's research of 2026-12-06, with the assembly in the notes.
    "castle": ((0x165C7, bytes.fromhex("31db8a581e"), bytes.fromhex("e8b0460000")),  # a hall is finished
               (0x1AC7C, bytes(95), bytes.fromhex(
                   # 827c remember: for a player's hall (controller 0), 0 for a town hall and 8 for a castle
                   "508a481be88f9a010080bc180c56ffff00750c80e110d0e9888c18fc63ffff58c3"
                   # 829d a new game clears the five bytes, a restored one keeps what its save held
                   "85c07513e86e9a01008990fc63ffff88900064ffff31c0e94bbaffff"
                   # 82b9 the rebuild button is shown: its two parameters become 40 and 41 plus player 0's byte
                   "52e8559a01008a90fc63ffff80c22888908e95fffffec288900696ffff5a6a0158c3")),
               (0x1C118, bytes.fromhex("e8e7a5ffff"), bytes.fromhex("e880ebffff")),  # a new or restored game
               # the worker's order: 40, plus 1 for a Peon, plus the byte of the worker's owner
               (0x23D7C, bytes.fromhex("8a461b240125ff0000000f95c025ff00000083c0288804240fb6f831c08a461e89fbba01000000"),
                bytes.fromhex("e8930901000fb6561e8a8410fc63ffff04288a5e1b80e30100d80fb6f888042489d089fb6a015a")),
               (0x2A5AA, bytes.fromhex("b801000000"), bytes.fromhex("e90a07ffff")),  # the button is shown
               # a castle being built is drawn with the town hall's scaffolding instead of a footman
               (0x4726E, bytes(3), bytes.fromhex("400041"))),
    # Unit types 20 and 30 get a name of their own each instead of the "Dragon" they share with type 29. The
    # game has the warning "Not enough gold...mine more gold" twice: its one reader of the first copy is sent to
    # the second, and the freed 33 bytes hold the names (custom.py writes them, with the units' look and
    # numbers). The relocation records are changed where they are, before the units patch moves them along.
    "custom": ((0x07B65, bytes.fromhex("5871"), bytes.fromhex("a071")),      # the warning's relocation
               (0x1151E, bytes.fromhex("e34d"), bytes.fromhex("6e71")),      # type 30's name, its relocation
               (0x11564, bytes.fromhex("e34d"), bytes.fromhex("5871")),      # type 20's
               (0x2374C, bytes.fromhex("58710000"), bytes.fromhex("a0710000")),
               (0x4A8F8, bytes.fromhex("e34d0000"), bytes.fromhex("58710000")),
               (0x4A948, bytes.fromhex("e34d0000"), bytes.fromhex("6e710000"))),
    "units": _units(),
    "level": _LEVEL,
}
MEDIVH = 14
# name -> what earlier editors put in under it: still recognised and taken out, replaced when patches are next set.
# 0.3.0 set both race flags on both picture sets, which exchanged the colours of every opponent's unit.
OLDER = {"pictures": (((0x1F63E, b"\x74", b"\xEB"), (0x47C15, b"\x40", b"\xE0"), (0x47C17, b"\x80", b"\xE0")),),
         # between 0.3.2 and the next release Medivh had move, stop and attack only
         "medivh": (((0x119E0, bytes.fromhex("5c0b028c3b"), bytes.fromhex("8a0a021841")),
                     (0x4A488, bytes(6), bytes.fromhex("030018410000")),
                     (0x4A55A, bytes.fromhex("07008c3b0000"), bytes(6))),)}
# the bigger level lives in the object the units patch adds; a custom unit's picture is loaded by the pictures patch
NEEDS = {"level": "units", "custom": "pictures"}
HIDDEN = {"custom"}  # switched by custom.py together with the units it names, never on its own
LEVEL_PATCHED = 8192
# shortcut: patches are put in one after another at stock offsets and taken out in the opposite order, which holds
# only while a patch that moves bytes (units: the LE header's tables) comes after every patch with bytes among
# them (medivh); check this when adding a patch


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


def _read(exe: Path) -> tuple[bytearray, set[str], bool]:
    """A recognised file with its patches taken out (stock but for the numbers of units, which stay as they are),
    the patches it has on, and whether any is an earlier editor's."""
    try:
        blob = exe.read_bytes()
    except OSError as e:
        raise InstallError("err.io", path=exe, reason=e) from None
    for count in range(len(PATCHES) + 1):
        for on in combinations(PATCHES, count):
            if any(name in NEEDS and NEEDS[name] not in on for name in on):
                continue  # e.g. bigger levels without the object the units patch adds: a broken game, not ours
            for edits in product(*((PATCHES[name], *OLDER.get(name, ())) for name in on)):
                stock = bytearray(blob)
                if all(_take_out(stock, e) for e in reversed(edits)) and stats.program(stock) == stats.PROGRAM:
                    return stock, set(on), any(e is not PATCHES[name] for name, e in zip(on, edits))
    raise InstallError("err.unknown_exe", path=exe)  # also a patch only partly on: somebody else's change


def patch_state(exe: Path) -> set[str]:
    return _read(exe)[1]


def outdated(exe: Path) -> bool:
    """Whether a patch in the file was put in by an earlier editor: setting the patches again renews it."""
    return _read(exe)[2]


def set_patches(exe: Path, wanted: set[str] | None = None, seen: set[str] | None = None) -> None:
    """Puts on exactly the wanted patches, in their present form; None renews the ones that are on. `seen` is
    what was on when the choice was made: the file must still have just those."""
    stock, on, _ = _read(exe)
    if seen is not None and on != seen:
        raise InstallError("err.exe_changed")
    wanted = on if wanted is None else wanted - HIDDEN | on & HIDDEN
    _write(exe, stock, stock, wanted | {NEEDS[name] for name in wanted if name in NEEDS})


def _write(exe: Path, before: bytearray, plain: bytearray, wanted: set[str]) -> None:
    """Keeps the file as it was without patches beside it, once, then writes it anew with the wanted patches."""
    undo_left(exe)
    if _kept(exe) is None:
        _replace_file(backup_path(exe), bytes(before))
    blob = bytearray(plain)
    for name in PATCHES:
        if name in wanted:
            _put(blob, PATCHES[name])
    _replace_file(exe, bytes(blob))


def restore(exe: Path) -> bool:
    """The game as it was before the editor: no patches, no custom units, and the numbers of units it had
    then. False when those numbers are not known: the copy beside the game is gone and what is left is not the
    file as sold, so the numbers stay as they are."""
    before, _, _ = _read(exe)
    known = _kept(exe) is not None
    numbers = original_stats(exe)
    stats.uncustom(before, numbers)  # whatever the copy beside the game says: the custom units go with the patches
    plain = bytearray(before)
    stats.write(plain, numbers, numbers)
    _write(exe, before, plain, set())
    return known or hashlib.sha256(plain).hexdigest() == STOCK


def _kept(exe: Path) -> bytes | None:
    """The copy kept beside the game, None while there is none. One that is not the game's file stops whatever
    was about to be written: there would be nothing to go back to.
    shortcut: only the program around the numbers is checked, the copy's numbers are taken as they are."""
    backup = backup_path(exe)
    if not backup.exists():
        return None
    try:
        blob = backup.read_bytes()
    except OSError as e:
        raise InstallError("err.io", path=backup, reason=e) from None
    if stats.program(blob) != stats.PROGRAM:
        raise InstallError("err.unknown_exe", path=backup)
    return blob


def read_stats(exe: Path) -> dict[str, list[int]]:
    return stats.read(_read(exe)[0])


def original_stats(exe: Path) -> dict[str, list[int]]:
    """The numbers the game had before the editor first changed it: those of the copy kept beside it, and the
    file's own while there is no copy yet."""
    blob = _kept(exe)
    return read_stats(exe) if blob is None else stats.read(blob)


def set_stats(exe: Path, numbers: dict[str, list[int]] | None, seen: dict[str, list[int]] | None = None) -> None:
    """Writes the numbers into the game, leaving its patches as they are; None brings the game's own back.
    `seen` is what the numbers were when they were read to be changed: the file must still hold them."""
    before, on, _ = _read(exe)
    # shortcut: compared with the very bytes the new file is made from, not under a lock; two editors writing
    # within the same instant can still cross
    if seen is not None and stats.read(before) != seen:
        raise InstallError("err.exe_changed")
    own = original_stats(exe)
    if numbers is None:
        numbers = {key: list(column) for key, column in own.items()}
        stats.carry_custom(stats.read(before), numbers)  # the custom units are not numbers to take back
    plain = bytearray(before)
    stats.write(plain, numbers, own)
    _write(exe, before, plain, on)

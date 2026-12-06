"""The numbers of units, buildings, spells and research. The game keeps them in tables of WAR.EXE, the ones
Blizzard's own unit editor changes, and in a few operands of its code; the offsets are those of the file as sold
(GOG 1.22h). Which number is where, and what was seen to work in the game: docs/war-exe-notes.md."""
import hashlib
from typing import NamedTuple

from .gfx import UNIT_NAMES
from .install import InstallError

_DATA = 0x45A00  # file offset of the data object: D+x of the notes is x further


class Table(NamedTuple):
    at: tuple[int, ...]  # file offset of each value
    width: int           # bytes a value takes
    lo: int              # what a changed value may be, as shown: the game or its own editor allows no more
    hi: int
    scale: int = 1       # the game multiplies what it keeps: gold and lumber are kept in tens

    def check(self, value: int) -> None:
        if value % self.scale or not self.lo <= value <= self.hi:
            raise InstallError("err.stat_value", value=value, lo=self.lo, hi=self.hi, step=self.scale)


def _row(at: int, width: int, count: int, lo: int, hi: int, scale: int = 1) -> Table:
    return Table(tuple(at + i * width for i in range(count)), width, lo, hi, scale)


TABLES = {
    # by unit type
    "hp": _row(_DATA + 0x1978, 2, 52, 1, 32000),
    "armor": _row(_DATA + 0x1C8C, 1, 52, 0, 255),
    "damage": _row(_DATA + 0x1D5C, 1, 32, 0, 255),    # the part armour takes away from
    "piercing": _row(_DATA + 0x1D7C, 1, 32, 0, 255),  # the part that always gets through
    "range": _row(_DATA + 0x1C6C, 1, 32, 1, 20),
    "time": _row(_DATA + 0x1A14, 1, 56, 1, 254),      # at 255 the game's counter of a training never ends
    "gold": _row(_DATA + 0x1A4C, 1, 56, 0, 2550, 10),
    "lumber": _row(_DATA + 0x1A84, 1, 56, 0, 2550, 10),
    "decay": _row(_DATA + 0x1DF0, 1, 52, 0, 255),
    # by order: 17 healing … 27 cloud of poison
    "reach": _row(_DATA + 0x2B04, 1, 32, 1, 32),
    # by research: 0 arrows, 1 swords, 2 mounts, 3–8 the spells, 9 shields
    "research": _row(_DATA + 0x1876, 1, 10, 1, 254),
    "spell_gold": Table((0x2B6B4, 0x2B6CC, 0x2B6E4, 0x2B6FC, 0x2B714, 0x2B72C), 4, 0, 65530, 10),
    # by the level of a weapon or shield research: none, first, second
    "weapon": _row(_DATA + 0x1098, 1, 3, 0, 255),
    "shield": _row(_DATA + 0x109B, 1, 3, 0, 255),
    "step_gold": _row(_DATA + 0x1880, 1, 2, 0, 2550, 10),  # the first and the second purchase of such a research
}
# The unused unit types that can be given a look, a name and numbers: a unit of the author's own (custom.py).
# Type 29 is unused too, but the Medivh patch borrows its buttons.
CUSTOM = (20, 30)
# What makes a unit type look and fight as it does besides its numbers: (where type 0's is, bytes, bytes from one
# type's to the next). picture: the entry of DATA.WAR and whose colours it wears; portrait: the frame in the
# panel; sound: of its attack; corpse: what is left of it; extent: the box drawn round it when selected; effect:
# what its attack sends (12 a blow, 2 an arrow, 0 a fireball).
LOOK = {"picture": (_DATA + 0x2218, 2, 2), "portrait": (_DATA + 0x4E54, 2, 8), "sound": (_DATA + 0x20F0, 2, 2),
        "corpse": (_DATA + 0x156C, 1, 1), "extent_x": (_DATA + 0x1B9C, 2, 4), "extent_y": (_DATA + 0x1B9E, 2, 4),
        "effect": (_DATA + 0x1D9C, 1, 1)}
NAME_ROOM = 11  # ten letters and the end of the text
# the names lie in the first of two identical warnings about gold: the custom patch sends the game to the second
_NAMES = {20: _DATA + 0x7158, 30: _DATA + 0x716E}
TABLES.update({key: Table(tuple(at + step * kind for kind in CUSTOM), width, 0, 256 ** width - 1)
               for key, (at, width, step) in LOOK.items()})
TABLES["name"] = Table(tuple(_NAMES[kind] + i for kind in CUSTOM for i in range(NAME_ROOM)), 1, 0, 255)


SPARE = 29  # the third unused type: nothing changes it, so it shows what the other two are like untouched
CUSTOM_NUMBERS = ("hp", "armor", "damage", "piercing", "range")  # a custom unit's own, kept with its look


def uncustom(blob: bytes, numbers: dict[str, list[int]], kinds=CUSTOM) -> None:
    """Gives these types, in `numbers`, what the game has for an unused type; the room of each one's name gets
    the warning's text back, read from the game's second copy of it. Needs no copy of the original file."""
    for kind in kinds:
        i = CUSTOM.index(kind)
        for key in LOOK:
            numbers[key][i] = look(blob, key, SPARE)
        for key in CUSTOM_NUMBERS:
            numbers[key][kind] = numbers[key][SPARE]
        at = _NAMES[kind] - _NAMES[CUSTOM[0]] + _DATA + 0x71A0
        numbers["name"][i * NAME_ROOM:(i + 1) * NAME_ROOM] = blob[at:at + NAME_ROOM]


def carry_custom(now: dict[str, list[int]], numbers: dict[str, list[int]]) -> None:
    """Keeps in `numbers` what the custom units have `now`: their look, names and own numbers."""
    for key in (*LOOK, "name"):
        numbers[key][:] = now[key]
    for key in CUSTOM_NUMBERS:
        for kind in CUSTOM:
            numbers[key][kind] = now[key][kind]


def look(blob: bytes, key: str, kind: int) -> int:
    """What any unit type has in one of the LOOK tables."""
    at, width, step = LOOK[key]
    return int.from_bytes(blob[at + step * kind:at + step * kind + width], "little")


# SHA-256 of the file as sold with every number above zeroed: the program itself, whatever the numbers
PROGRAM = "6554117b7ec44eae7c8f26482313f8d261457750424176695f2ab7af5c71302b"

# the game's own units, whatever custom ones the editor has learnt of meanwhile
UNITS = {**{kind: name for kind, name in UNIT_NAMES.items() if kind < 32 and kind not in (20, 30)},
         26: "Skeleton (raised)", 31: "Water Elemental"}
_UNARMED = (2, 3, 16, 17, 18)  # no attack to give numbers to
_BUILDINGS = {kind: name for kind, name in UNIT_NAMES.items() if 32 <= kind < 50}
_SPELLS = {17: "Healing", 18: "Far Seeing / Dark Vision", 19: "Invisibility", 20: "Raise Dead", 21: "Unholy Armor",
           22: "Water Elemental", 23: "Daemon", 24: "Spiders", 25: "Scorpions", 26: "Rain of Fire",
           27: "Cloud of Poison"}
_RESEARCH = {0: "Arrows / Spears", 1: "Swords / Axes", 2: "Horses / Wolves", 9: "Shields",
             3: "Scorpions / Spiders", 4: "Rain of Fire / Cloud of Poison", 5: "Water Elemental / Daemon",
             6: "Healing / Raise Dead", 7: "Far Seeing / Dark Vision", 8: "Invisibility / Unholy Armor"}


def _same(rows) -> dict[int, int]:
    return {row: row for row in rows}


class View(NamedTuple):
    """A tab of the dialog: its rows by name, and for each column the table and where each row's value is in it.
    A row a column does not list has no such number: a footman has no range to change, a hero no price."""
    name: str
    rows: dict[int, str]
    columns: dict[str, dict[int, int]]


def views(custom: dict[int, str] | None = None) -> tuple[View, ...]:
    """The dialog's tabs. `custom` names the custom units the game has: each gets a row among the units."""
    units = dict(sorted({**UNITS, **(custom or {})}.items()))
    # A catapult's shot does the damage of the human catapult's row whichever race fired it, and nothing of it
    # pierces: that row alone has the number.
    armed = [kind for kind in units if kind not in (*_UNARMED, 4, 5)]
    return (
        View("units", units, {
            "hp": _same(units), "armor": _same(units), "damage": _same((4, *armed)), "piercing": _same(armed),
            "range": _same((4, 5, 8, 9, 10, 11, 12, 13, 14, 31, *(custom or ()))), "time": _same(range(14)),
            "gold": _same(range(14)), "lumber": _same(range(14)), "decay": _same((21, 24, 26, 28, 31))}),
        View("buildings", {**_BUILDINGS, 52: "Road", 53: "Wall"}, {
            "hp": _same(_BUILDINGS), "armor": _same(_BUILDINGS), "time": _same(_BUILDINGS),
            "gold": _same((*_BUILDINGS, 52, 53)), "lumber": _same((*_BUILDINGS, 52, 53))}),
        View("spells", _SPELLS, {"reach": _same((17, 19, 20, 21, 26, 27))}),
        View("research", _RESEARCH,
             {"research": _same(_RESEARCH), "spell_gold": {tech: tech - 3 for tech in range(3, 9)}}),
        View("upgrades", {0: "—", 1: "1", 2: "2"}, {
            "weapon": _same(range(3)), "shield": _same(range(3)), "step_gold": {1: 0, 2: 1}}),
    )


def read(blob: bytes) -> dict[str, list[int]]:
    return {key: [int.from_bytes(blob[at:at + t.width], "little") * t.scale for at in t.at]
            for key, t in TABLES.items()}


def write(blob: bytearray, stats: dict[str, list[int]], own: dict[str, list[int]]) -> None:
    """Puts the numbers into the file's bytes; all or nothing. A number that changes has to be one its table
    takes or the game's `own` one there; what the file already holds stays, whatever it is."""
    now = read(blob)
    for key, t in TABLES.items():
        if len(stats[key]) != len(t.at):
            raise ValueError(key)
        for value, old, original in zip(stats[key], now[key], own[key]):
            if value not in (old, original):
                t.check(value)
    for key, t in TABLES.items():
        for at, value in zip(t.at, stats[key]):
            blob[at:at + t.width] = (value // t.scale).to_bytes(t.width, "little")


def program(blob: bytes) -> str:
    """What identifies the program whatever its numbers are."""
    blank = bytearray(blob)
    for t in TABLES.values():
        for at in t.at:
            blank[at:at + t.width] = bytes(t.width)
    return hashlib.sha256(blank).hexdigest()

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
# SHA-256 of the file as sold with every number above zeroed: the program itself, whatever the numbers
PROGRAM = "e5532aecfb674e9d833a92ecc9d251dca90fc37e8ce4322041fb81d67b56a3f2"

_UNITS = {**{kind: name for kind, name in UNIT_NAMES.items() if kind < 32}, 26: "Skeleton (raised)",
          31: "Water Elemental"}
# who has an attack to give numbers to. A catapult's shot does the damage of the human catapult's row whichever
# race fired it, and nothing of it pierces.
_ATTACKERS = [kind for kind in _UNITS if kind not in (2, 3, 4, 5, 16, 17, 18)]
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


VIEWS = (
    View("units", dict(sorted(_UNITS.items())), {
        "hp": _same(_UNITS), "armor": _same(_UNITS), "damage": _same((4, *_ATTACKERS)),
        "piercing": _same(_ATTACKERS),
        "range": _same((4, 5, 8, 9, 10, 11, 12, 13, 14, 31)), "time": _same(range(14)), "gold": _same(range(14)),
        "lumber": _same(range(14)), "decay": _same((21, 24, 26, 28, 31))}),
    View("buildings", {**_BUILDINGS, 52: "Road", 53: "Wall"}, {
        "hp": _same(_BUILDINGS), "armor": _same(_BUILDINGS), "time": _same(_BUILDINGS),
        "gold": _same((*_BUILDINGS, 52, 53)), "lumber": _same((*_BUILDINGS, 52, 53))}),
    View("spells", _SPELLS, {"reach": _same((17, 19, 20, 21, 26, 27))}),
    View("research", _RESEARCH, {"research": _same(_RESEARCH), "spell_gold": {tech: tech - 3 for tech in range(3, 9)}}),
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

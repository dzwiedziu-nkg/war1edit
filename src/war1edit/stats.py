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
    codes: tuple[tuple[int, int], ...] = ()  # (shown, kept): the only values there are, where the game has a few

    def check(self, value: int) -> None:
        if self.codes and value not in dict(self.codes):
            raise InstallError("err.stat_choice", value=value, values=", ".join(str(shown) for shown, _ in self.codes))
        if value % self.scale or not self.lo <= value <= self.hi:
            raise InstallError("err.stat_value", value=value, lo=self.lo, hi=self.hi, step=self.scale)

    def shown(self, kept: int) -> int:
        """What the dialog shows for what the file keeps; a kept value the editor does not know shows as it is."""
        return {kept: shown for shown, kept in self.codes}.get(kept, kept) * self.scale

    def kept(self, shown: int) -> int:
        return dict(self.codes).get(shown, shown) // self.scale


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
    # What a unit or building sees: the game has a routine for each square it can uncover, and a table of which
    # one each type calls. The table is filled in when the program is loaded, from records that say where each
    # routine is: the numbers here are those addresses, in runs of records seven bytes apart, last type first.
    "sight": Table(tuple(first - 7 * i for first, count in ((0x10245, 3), (0x10052, 28), (0x10292, 11), (0x10098, 10))
                         for i in range(count)), 2, 5, 11,
                   codes=((5, 0xEA18), (6, 0xEA58), (7, 0xEA98), (8, 0xEAD8), (9, 0xEB18), (11, 0xEB58))),
    # by order: 17 healing … 27 cloud of poison
    "reach": _row(_DATA + 0x2B04, 1, 32, 1, 32),
    "mana": _row(_DATA + 0x3434, 2, 32, 0, 255),  # what the button asks for; the cast has its own copies, below
    # far seeing, invisibility, raise dead twice, unholy armor, rain, cloud: compared as signed bytes
    "mana_check": Table((0x2A14B, 0x2A1A8, 0x2A2BC, 0x2A2E8, 0x2A1DE, 0x2A256, 0x2A22C), 1, 0, 127),
    "mana_pay": Table((0x2A15C, 0x2A1BA, 0x2A395, 0x2A1F0, 0x2A272, 0x2A23C), 1, 0, 255),  # the same without the twice
    "mana_summon": Table((0x2A3DE, 0x2A3F2, 0x2A40E), 2, 0, 255),  # water elemental, daemon, spiders and scorpions
    # when the computer casts invisibility, unholy armor, raise dead, cloud, Medivh's spiders: at the spell's cost
    "mana_ai": Table((0x2D314, 0x2D405, 0x2D423, 0x2D48C, 0x2D4E6), 1, 0, 127),
    # Healing costs by the hit point, the "mana" of its order: the game multiplies by a shift and a subtraction,
    # which can make 1, 3 or 7 and nothing else (the first cell is that shift); then how much the mana at hand
    # heals, what a healed point takes, and from how much the computer's cleric heals.
    "heal": Table((0x2A0E7,), 1, 1, 7, codes=((1, 0x7D), (3, 0xBD), (7, 0xFD))),
    "heal_copies": Table((0x2A0F3, 0x2A117, 0x2D336), 1, 1, 7),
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


# The copies of a spell's cost, each with the order whose "mana" it repeats. The computer's own thresholds for a
# summons and for rain (255 and 150) are no copies of a cost and stay.
_FOLLOW = {**{("mana_check", i): order for i, order in enumerate((18, 19, 20, 20, 21, 26, 27))},
           **{("mana_pay", i): order for i, order in enumerate((18, 19, 20, 21, 26, 27))},
           **{("mana_summon", i): order for i, order in enumerate((22, 23, 24))},
           **{("mana_ai", i): order for i, order in enumerate((19, 21, 20, 27, 24))},
           ("heal", 0): 17, **{("heal_copies", i): 17 for i in range(3)},
           ("mana", 25): 24}  # scorpions: the game has one cost for both small summons

SPARE = 29  # the third unused type: nothing changes it, so it shows what the other two are like untouched
CUSTOM_NUMBERS = ("hp", "armor", "damage", "piercing", "range", "sight")  # a custom unit's own, kept with its look


def uncustom(blob: bytes, numbers: dict[str, list[int]], kinds=CUSTOM) -> None:
    """Gives these types, in `numbers`, what the game has for an unused type; the room of each one's name gets
    the warning's text back, read from the game's second copy of it. Needs no copy of the original file."""
    for kind in kinds:
        i = CUSTOM.index(kind)
        for key in LOOK:
            numbers[key][i] = look(blob, key, SPARE)
        for key in CUSTOM_NUMBERS:
            numbers[key][kind] = numbers[key][SPARE]
        unname(blob, numbers, kind)


def unname(blob: bytes, numbers: dict[str, list[int]], kind: int) -> None:
    """Gives the room of one type's name, in `numbers`, the warning's text back."""
    i, at = CUSTOM.index(kind), _NAMES[kind] - _NAMES[CUSTOM[0]] + _DATA + 0x71A0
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
PROGRAM = "098dc472d1f0b1c909ac536a013874ff75e65695e26632b5bdd440394de9102c"

# the game's own units, whatever custom ones the editor has learnt of meanwhile
UNITS = {**{kind: name for kind, name in UNIT_NAMES.items() if kind < 32 and kind not in (20, 30)},
         26: "Skeleton (raised)", 31: "Water Elemental"}
_UNARMED = (2, 3, 16, 17, 18)  # no attack to give numbers to
_BUILDINGS = {kind: name for kind, name in UNIT_NAMES.items() if 32 <= kind < 50}
_SPELLS = {17: "Healing", 18: "Far Seeing / Dark Vision", 19: "Invisibility", 20: "Raise Dead", 21: "Unholy Armor",
           22: "Water Elemental", 23: "Daemon", 24: "Scorpions / Spiders", 26: "Rain of Fire",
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
            "range": _same((4, 5, 8, 9, 10, 11, 12, 13, 14, 31, *(custom or ()))), "sight": _same(units),
            # by the type whose walking program it is: Garona walks by Griselda's, the wounded do not walk
            "walk": {**_same(kind for kind in UNITS if kind != 16), 18: 17}, "time": _same(range(14)),
            "gold": _same(range(14)), "lumber": _same(range(14)), "decay": _same((21, 24, 26, 28, 31))}),
        View("buildings", {**_BUILDINGS, 52: "Road", 53: "Wall"}, {
            "hp": _same(_BUILDINGS), "armor": _same(_BUILDINGS), "sight": _same(_BUILDINGS),
            "time": _same(_BUILDINGS),
            "gold": _same((*_BUILDINGS, 52, 53)), "lumber": _same((*_BUILDINGS, 52, 53))}),
        View("spells", _SPELLS, {"reach": _same((17, 19, 20, 21, 26, 27)),
                                 "mana": _same(_SPELLS)}),
        View("research", _RESEARCH,
             {"research": _same(_RESEARCH), "spell_gold": {tech: tech - 3 for tech in range(3, 9)}}),
        View("upgrades", {0: "—", 1: "1", 2: "2"}, {
            "weapon": _same(range(3)), "shield": _same(range(3)), "step_gold": {1: 0, 2: 1}}),
    )


def read(blob: bytes) -> dict[str, list[int]]:
    return {key: [t.shown(int.from_bytes(blob[at:at + t.width], "little")) for at in t.at]
            for key, t in TABLES.items()}


def write(blob: bytearray, stats: dict[str, list[int]], own: dict[str, list[int]]) -> None:
    """Puts the numbers into the file's bytes; all or nothing. A number that changes has to be one its table
    takes or the game's `own` one there; what the file already holds stays, whatever it is."""
    now = read(blob)
    stats = {key: list(column) for key, column in stats.items()}
    for (key, i), order in _FOLLOW.items():
        # A copy goes with its cost when that changes, and is the game's own copy again when the cost is. Under a
        # cost that stays, the copy is the caller's to say: the file's as it was read, or the game's in a restore.
        cost = stats["mana"][order]
        if cost != now["mana"][order]:
            stats[key][i] = own[key][i] if cost == own["mana"][order] else cost
    for key, t in TABLES.items():
        if len(stats[key]) != len(t.at):
            raise ValueError(key)
        for value, old, original in zip(stats[key], now[key], own[key]):
            if value not in (old, original):
                t.check(value)
    for key, t in TABLES.items():
        for at, value in zip(t.at, stats[key]):
            blob[at:at + t.width] = t.kept(value).to_bytes(t.width, "little")


def program(blob: bytes) -> str:
    """What identifies the program whatever its numbers are."""
    blank = bytearray(blob)
    for t in TABLES.values():
        for at in t.at:
            blank[at:at + t.width] = bytes(t.width)
    return hashlib.sha256(blank).hexdigest()

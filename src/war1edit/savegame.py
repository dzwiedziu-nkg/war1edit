"""A saved game of the DOS game (one player), stock or patched by this editor: read whole, changed in a few known
ways.

The layout and the rule for each change come from Codex's research (private notes), which loaded every change in
DOSBox. The changes that touch several places at once were seen to work on idle ordinary units, so anything else
is refused here; the editor still marks them "to be checked".
"""
import functools
import struct
from typing import NamedTuple

from .install import InstallError
from .level import OBJECTIVES_MAX, VICTORY_BITS, decode_text, encode_text
from .scenario import MAP

# The file: a header, the live level description, 512 bytes of the game's state, four maps of 64x64 cells
# (tiles, passability, who stands where, what is explored), the entities and 100 effects. The units patch has
# 712 entities instead of 200, the level patch on top of it 8,192 bytes of level description instead of 3,000;
# each writes its own format number, with the game mode (0, one player) after it.
_FORMATS = {b"\x43\0\0\0": (3000, 200), b"\x44\0\0\0": (3000, 712), b"\x44\x01\0\0": (8192, 712)}
_LEVEL, _ENTITY, _EFFECT, _NONE = 0x5AA, 92, 38, 0xFFFFFFFF
SIZE = _LEVEL + 3000 + 512 + 10 * MAP * MAP + _ENTITY * 200 + _EFFECT * 100  # the stock game's: 68,122 bytes
_UNIT, _BUILDING, _PLAYERS, _OPPONENTS = 0x100, 0x200, 0x1000, 0x800  # in a cell's flags: what stands there
_TERRAIN = 0xE0  # exit, water, forest or rock: all that natural ground has
# the stock game's hit points per type (WAR.EXE, D+0x1978); a game with other numbers passes its own to Save
MAX_HP = (60, 60, 40, 40, 120, 120, 90, 90, 60, 60, 40, 40, 40, 40, 150, 50,
          40, 30, 30, 60, 250, 30, 150, 200, 30, 40, 40, 30, 300, 250, 250, 250)
# where the idle animation of each ordinary unit starts in the game's animation scripts (DATA.WAR entry 212)
_IDLE_SCRIPT = (1281, 161, 1693, 581, 1829, 717, 1997, 885, 2125, 1013, 1425, 297, 1559, 439)
ORDINARY = len(_IDLE_SCRIPT)  # footman to necrolyte: the types a change of place or side was tried with
CASTERS = range(10, 15)
FARMS = (32, 33)


class SaveUnit(NamedTuple):
    slot: int
    type: int
    owner: int
    x: int
    y: int
    hp: int
    mana: int | None  # casters only


def checksum(data) -> int:
    """The game's own, over the whole dwords from 0x2C on: each is added and the sum doubled."""
    total = 0
    for (word,) in struct.iter_unpack("<I", memoryview(data)[0x2C:len(data) - (len(data) - 0x2C) % 4]):
        total = (total + word) * 2 & 0xFFFFFFFF
    return total


def _need(holds: bool, key: str, **details) -> None:
    if not holds:
        raise InstallError(key, **details)


def _whole(change):
    """A change is made whole or not at all: when it is refused half-way, every byte is put back."""
    @functools.wraps(change)
    def run(self, *args, **kwargs):
        before = bytes(self._raw)
        try:
            return change(self, *args, **kwargs)
        except Exception:
            self._raw[:] = before
            raise
    return run


class Save:
    def __init__(self, data: bytes, max_hp=MAX_HP):
        _need(data[0x28:0x2C] == b"War1" and bytes(data[0x2C:0x30]) in _FORMATS, "err.save_format")
        self._level_size, self._slots = _FORMATS[bytes(data[0x2C:0x30])]
        self._state_at = _LEVEL + self._level_size
        self._tiles_at = self._state_at + 512
        self._flags_at = self._tiles_at + 2 * MAP * MAP
        self._grid_at = self._flags_at + 2 * MAP * MAP
        self._fog_at = self._grid_at + 4 * MAP * MAP
        self._pool_at = self._fog_at + 2 * MAP * MAP
        self._effects_at = self._pool_at + _ENTITY * self._slots
        _need(len(data) == self._effects_at + _EFFECT * 100
              and struct.unpack_from("<I", data, 0x20)[0] == checksum(data), "err.save_format")
        self._raw = bytearray(data)
        self._max_hp = tuple(hp or stock for hp, stock in zip(max_hp, MAX_HP))  # none at all: a broken file
        _need(self.race in (0, 1), "err.save_format")
        # the objectives as the game wrote them: where they start and how long they are. Offset 0 is the game's
        # built-in text, and a text lies after the level's header and ends inside the level description
        text = self._u16(_LEVEL + 0x94)
        end = self._raw.find(0, _LEVEL + text, _LEVEL + self._level_size) if 0xDC <= text < self._level_size else -1
        self._text = (_LEVEL + text, end - _LEVEL - text) if end >= 0 else None

    def to_bytes(self) -> bytes:
        struct.pack_into("<I", self._raw, 0x20, checksum(self._raw))
        return bytes(self._raw)

    def _u16(self, at: int) -> int:
        return struct.unpack_from("<H", self._raw, at)[0]

    def _u32(self, at: int) -> int:
        return struct.unpack_from("<I", self._raw, at)[0]

    def _put16(self, at: int, value: int) -> None:
        struct.pack_into("<H", self._raw, at, value)

    def _put32(self, at: int, value: int) -> None:
        struct.pack_into("<I", self._raw, at, value)

    # ---- what the save holds -----------------------------------------------------------------

    @property
    def name(self) -> str:
        return bytes(self._raw[:32]).split(b"\0")[0].decode("cp437")

    @property
    def slot(self) -> int:
        return self._u16(self._state_at + 6) - 2  # the mission's number in the game is its DATA.WAR entry plus two

    @property
    def level(self) -> bytes:
        """The level description as the game holds it while playing: the same layout as in DATA.WAR."""
        return bytes(self._raw[_LEVEL:_LEVEL + self._level_size])

    @property
    def race(self) -> int:
        return self._u16(_LEVEL + 0x84)

    @property
    def gold(self) -> int:
        return self._u32(_LEVEL + 0x70)

    @property
    def lumber(self) -> int:
        return self._u32(_LEVEL + 0x5C)

    @property
    def tiles(self) -> list[int]:
        return [word & 0x7FF for word in struct.unpack_from(f"<{MAP * MAP}H", self._raw, self._tiles_at)]

    @property
    def flags(self) -> list[int]:
        return [word & 0xFF for word in struct.unpack_from(f"<{MAP * MAP}H", self._raw, self._flags_at)]

    @property
    def objectives(self) -> str:
        return decode_text(bytes(self._raw[self._text[0]:_LEVEL + self._level_size])) if self._text else ""

    @property
    def victory(self) -> tuple[int, int]:
        return self._u16(_LEVEL + 0x8E) & VICTORY_BITS, self._u16(_LEVEL + 0x92)

    def units(self) -> list[SaveUnit]:
        """Everything in play: units, buildings and mines."""
        found = []
        for slot in range(self._slots):
            at = self._pool_at + _ENTITY * slot
            kind = self._raw[at + 0x1B]
            if self._in_play(at):
                found.append(SaveUnit(slot, kind, self._raw[at + 0x1E], self._u16(at + 0x0A), self._u16(at + 0x0C),
                                      self._u16(at + 0x16), self._raw[at + 0x1A] if kind in CASTERS else None))
        return found

    def _in_play(self, at: int) -> bool:
        return not self._u16(at + 0x10) & 0x207 and self._raw[at + 0x1B] <= 50 and self._raw[at + 0x1E] < 5

    @_whole
    def together(self, change) -> None:
        """Several changes as one: all of them, or none."""
        change()

    # ---- changes seen to be safe -------------------------------------------------------------

    @_whole
    def set_resources(self, gold: int, lumber: int) -> None:
        _need(0 <= gold <= 0x7FFFFFFF and 0 <= lumber <= 0x7FFFFFFF, "err.save_value")
        self._put32(_LEVEL + 0x70, gold)
        self._put32(_LEVEL + 0x5C, lumber)

    def _entity(self, slot: int) -> int:
        """Where the record of a slot in play starts."""
        at = self._pool_at + _ENTITY * slot
        _need(0 <= slot < self._slots and self._in_play(at), "err.save_unit")
        return at

    @_whole
    def set_hp(self, slot: int, hp: int) -> None:
        at = self._entity(slot)
        kind = self._raw[at + 0x1B]
        _need(kind < len(self._max_hp), "err.save_building")
        _need(1 <= hp <= self._max_hp[kind], "err.save_hp", limit=self._max_hp[kind])
        self._put16(at + 0x16, hp)

    @_whole
    def set_mana(self, slot: int, mana: int) -> None:
        at = self._entity(slot)
        _need(self._raw[at + 0x1B] in CASTERS and 0 <= mana <= 255, "err.save_mana")
        self._raw[at + 0x1A] = mana

    @_whole
    def reveal(self) -> None:
        """The whole map explored for the player; the other half of each word is the opponent's view."""
        for at in range(self._fog_at, self._fog_at + 2 * MAP * MAP, 2):
            self._raw[at] &= 0xE0

    @_whole
    def set_objectives(self, text: str) -> None:
        """In place: what is left of the old text stays behind the new end, as in the save the game loaded."""
        new = encode_text(text, OBJECTIVES_MAX, "text.objectives")
        _need(self._text is not None and len(new) <= self._text[1], "err.save_text",
              limit=self._text[1] if self._text else 0)
        at = self._text[0]
        self._raw[at:at + len(new) + 1] = new + b"\0"

    # ---- changes to be checked in the game ---------------------------------------------------

    @_whole
    def set_victory(self, rule: int, heroes: int) -> None:
        _need(rule in (1, 2, 4, 6) and 0 <= heroes <= 0xFFFF, "err.save_value")
        old = self._u16(_LEVEL + 0x8E)
        _need(not old & 0x20, "err.save_victory")  # a custom game's two-sided rule would go before the new one
        self._put16(_LEVEL + 0x8E, old & ~VICTORY_BITS | rule)  # the rest is the computer's
        if rule & 4:
            self._put16(_LEVEL + 0x92, heroes)

    def _references(self, at: int) -> tuple[int, ...]:
        """Where a record in use names other entities: who hit it, and for units what they work on and their target."""
        if self._u16(at + 0x10) & 1:
            return ()
        return (0x3A, 0x42, 0x52) if self._raw[at + 0x1B] < 32 else (0x3A,)

    def _unreferenced(self, slot: int) -> bool:
        ref = _ENTITY * slot
        entities = (self._u32(at + field) for at in range(self._pool_at, self._effects_at, _ENTITY)
                    for field in self._references(at))
        effects = (self._u32(at + field) for at in range(self._effects_at, len(self._raw), _EFFECT)
                   if not self._raw[at + 1] & 1
                   for field in (0x1E, 0x22))
        return ref not in entities and ref not in effects

    def _idle(self, slot: int) -> int:
        """Where the record of a finished entity starts that does nothing, has no orders and is nobody's business:
        the only kind the changes below were tried with."""
        at = self._entity(slot)
        raw, kind, status = self._raw, self._raw[at + 0x1B], self._u16(at + 0x10)
        x, y = self._u16(at + 0x0A), self._u16(at + 0x0C)
        _need(bool(status & 0x80) and not status & ~0x5F0  # finished; nothing but selection and vision marks
              and raw[at + 0x1F:at + 0x22] == b"\x02\x1f\x1f" and not self._u16(at + 0x14)  # no order, no route
              and not raw[at + 0x0E] & 0x10 and not self._u16(at + 0x36) and not self._u16(at + 0x38)  # no spell on it
              and all(self._u32(at + field) == _NONE for field in self._references(at))
              and (kind >= 32 or kind < ORDINARY and not raw[at + 0x49] and self._u16(at + 0x12) in (0, 8)
                   and (self._u16(at), self._u16(at + 2)) == (16 * x, 16 * y)  # standing still in its cell
                   and (self._u16(at + 0x3E), self._u16(at + 0x40)) == (x, y))
              and self._unreferenced(slot), "err.save_busy")
        return at

    def _footprint(self, slot: int, at: int) -> list[int]:
        """The cells the entity stands on, checked against both maps that say so."""
        kind, x, y = self._raw[at + 0x1B], self._u16(at + 0x0A), self._u16(at + 0x0C)
        side = 1 if kind < 32 else 2
        cells = [(y + dy) * MAP + x + dx for dy in range(side) for dx in range(side)]
        mark = _UNIT if kind < 32 else _BUILDING | self._side(self._raw[at + 0x1E])
        _need(x + side <= MAP and y + side <= MAP
              and [cell for cell in range(MAP * MAP) if self._u32(self._grid_at + 4 * cell) == _ENTITY * slot] == cells
              and all(self._u16(self._flags_at + 2 * cell) & (0x300 if kind < 32 else 0x1B00) == mark
                      for cell in cells),
              "err.save_odd")
        return cells

    @staticmethod
    def _side(owner: int) -> int:
        return (_PLAYERS, _OPPONENTS, _OPPONENTS, _OPPONENTS, 0)[owner]

    def _free_cell(self, x: int, y: int) -> int:
        _need(0 <= x < MAP and 0 <= y < MAP, "err.save_cell")
        cell = y * MAP + x
        _need(self._u32(self._grid_at + 4 * cell) == _NONE and not self._u16(self._flags_at + 2 * cell) & 0x3CC,
              "err.save_cell")
        return cell

    def _stand(self, cell: int, slot: int | None) -> None:
        at = self._flags_at + 2 * cell
        self._put16(at, self._u16(at) & ~_UNIT | (0 if slot is None else _UNIT))
        self._put32(self._grid_at + 4 * cell, _NONE if slot is None else _ENTITY * slot)

    def _place(self, at: int, x: int, y: int) -> None:
        struct.pack_into("<HH", self._raw, at, 16 * x, 16 * y)  # where it is drawn
        struct.pack_into("<HH", self._raw, at + 0x0A, x, y)
        struct.pack_into("<HH", self._raw, at + 0x3E, x, y)  # where it belongs
        self._put16(at + 0x10, self._u16(at + 0x10) & ~0x120)  # it has not looked around from here yet

    def _ordinary(self, slot: int) -> tuple[int, int]:
        """The record and the cell of an idle ordinary unit."""
        at = self._idle(slot)
        _need(self._raw[at + 0x1B] < ORDINARY, "err.save_busy")
        return at, self._footprint(slot, at)[0]

    @_whole
    def move(self, slot: int, x: int, y: int) -> None:
        at, old = self._ordinary(slot)
        _need(0 <= x < MAP and 0 <= y < MAP, "err.save_cell")
        if y * MAP + x != old:
            new = self._free_cell(x, y)
            self._stand(old, None)
            self._place(at, x, y)
            self._stand(new, slot)

    @_whole
    def remove(self, slot: int) -> None:
        at, old = self._ordinary(slot)
        self._stand(old, None)
        self._raw[at:at + _ENTITY] = bytes(_ENTITY)
        self._put16(at + 0x10, 1)

    @_whole
    def add_unit(self, kind: int, x: int, y: int) -> int:
        """A new idle unit of the player's, as the game's own constructor leaves one. Returns its slot."""
        _need(0 <= kind < ORDINARY and kind % 2 == self.race, "err.save_kind")  # the pictures loaded for his race
        cell = self._free_cell(x, y)
        slot = next((slot for slot in range(self._slots) if self._u16(self._pool_at + _ENTITY * slot + 0x10) & 1), None)
        _need(slot is not None, "err.save_full")
        _need(self._unreferenced(slot)
              and _ENTITY * slot not in struct.unpack_from(f"<{MAP * MAP}I", self._raw, self._grid_at),
              "err.save_odd")  # the free slot is still somebody's target or on the map
        at = self._pool_at + _ENTITY * slot
        self._raw[at:at + _ENTITY] = bytes(_ENTITY)
        self._put16(at + 4, _IDLE_SCRIPT[kind])
        self._raw[at + 6] = 1
        self._put16(at + 0x0E, 0x300)
        self._put16(at + 0x10, 0x480)
        self._put16(at + 0x16, self._max_hp[kind])
        self._raw[at + 0x1B:at + 0x22] = bytes((kind, kind, 2 * kind + 1, 0, 2, 31, 31))
        for field in (0x3A, 0x42, 0x52):
            self._put32(at + field, _NONE)
        self._put16(at + 0x46, kind)
        if kind in CASTERS:
            self._raw[at + 0x1A], self._raw[at + 0x48] = 85, 40  # mana, and the wait for its next point
        self._place(at, x, y)
        self._stand(cell, slot)
        return slot

    @_whole
    def take_over(self, slot: int) -> None:
        """An opponent's idle ordinary unit or farm becomes the player's."""
        at = self._idle(slot)
        kind = self._raw[at + 0x1B]
        _need(self._raw[at + 0x1E] in (1, 2, 3) and (kind < ORDINARY or kind in FARMS) and kind % 2 == self.race
              and (kind < 32 or self._u32(at + 0x46) == self._u32(at + 0x58) == _NONE), "err.save_owner")
        cells = self._footprint(slot, at)
        if kind >= 32:
            for cell in cells:
                self._put16(self._flags_at + 2 * cell, self._u16(self._flags_at + 2 * cell) & ~0x1800 | _PLAYERS)
            self._put16(at + 0x4A, 0)  # the computer's wait before the building decides what to make
        self._raw[at + 0x1D:at + 0x1F] = bytes((2 * kind + 1, 0))  # the player's picture of it, and the owner
        self._put16(at + 0x10, self._u16(at + 0x10) & ~0x160 | 0x400)
        self._put16(at + 0x12, 0)

    @_whole
    def set_cell(self, x: int, y: int, tile: int, flags: int, tile_count: int) -> None:
        """Another tile and passability for one cell of natural ground with nothing on it."""
        _need(0 <= x < MAP and 0 <= y < MAP and 0 <= tile < tile_count and not flags & ~_TERRAIN, "err.save_terrain")
        cell = y * MAP + x
        _need(self._u32(self._grid_at + 4 * cell) == _NONE and not self._u16(self._flags_at + 2 * cell) & ~_TERRAIN,
              "err.save_terrain")
        self._put16(self._tiles_at + 2 * cell, self._u16(self._tiles_at + 2 * cell) & 0xF800 | tile)
        self._put16(self._flags_at + 2 * cell, flags)

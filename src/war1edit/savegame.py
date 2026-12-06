"""Read and edit the three single-player DOS save layouts, including the editor's patches."""
import functools
import struct
from typing import NamedTuple

from .install import InstallError
from .level import OBJECTIVES_MAX, VICTORY_BITS, decode_text, encode_text
from .scenario import MAP, ScenarioError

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
# Building constructors also need HP when the caller supplies only the game's unit statistics.
_BUILDING_HP = (400, 400, 800, 800, 700, 700, 900, 900, 2500, 2500, 600, 600, 500, 500, 800, 800, 5000, 5000, 25500)
_BUILD_TIME = (100, 100, 150, 150, 200, 200, 200, 200, 100, 100, 150, 150, 150, 150, 150, 150, 200, 200, 150)
_BUILDING_SIZE = ((2, 2), (2, 2), (3, 3), (3, 3), (3, 3), (3, 3), (2, 2), (2, 2), (3, 3), (3, 3),
                  (3, 3), (3, 3), (3, 3), (3, 2), (2, 2), (2, 2), (4, 4), (4, 4), (3, 3))
# Blank sprite rows need no idle cursor because the editor cannot place those types.
_IDLE_SCRIPT = (1281, 161, 1693, 581, 1829, 717, 1997, 885, 2125, 1013, 1425, 297, 1559, 439,
                3183, 3043, 161, 4857, 4857, 2903, None, 3333, 3442, 3693, 3896, 4039, 4202, 4359, 4511,
                None, None, 4651)
ORDINARY = 14
CASTERS = range(10, 15)
FARMS = (32, 33)
_HALLS = (40, 41, 48, 49)
_SUMMONS = (21, 24, 26, 28, 31)
_FINALES = (0x8D, 0x8E)
_MISSIONS = {14: (0x85,), 15: (0x7D,), 16: (0x7D,), 17: (0x7E, 0x86), 18: (0x7E, 0x86), 48: _FINALES, 49: _FINALES}
_SHARED_ART = (19, 21, 22, 23, 24, 25, 27, 50)
_ART_RACE = {14: 1, 15: 0, 16: 0, 17: 0, 18: 1, 26: 1, 28: 1, 31: 0}


class _Record:
    """A view of one entity. Offsets in orders and in the grid are relative to the start of the pool."""

    def __init__(self, raw: memoryview, slot: int):
        self.raw = raw
        self.slot = slot

    def word(self, offset):
        return struct.unpack_from("<H", self.raw, offset)[0]

    def dword(self, offset):
        return struct.unpack_from("<I", self.raw, offset)[0]

    def put16(self, offset, value):
        struct.pack_into("<H", self.raw, offset, value)

    def put32(self, offset, value):
        struct.pack_into("<I", self.raw, offset, value)

    @property
    def kind(self):
        return self.raw[0x1B]

    @property
    def owner(self):
        return self.raw[0x1E]

    @property
    def cell(self):
        return struct.unpack_from("<HH", self.raw, 0x0A)

    @property
    def status(self):
        return self.word(0x10)

    @property
    def in_play(self):
        return not self.status & 0x207 and self.kind <= 50 and self.owner < 5

    @property
    def size(self):
        return (1, 1) if self.kind < 32 else _BUILDING_SIZE[self.kind - 32]

    @property
    def unassigned(self):
        task = self.word(0x12)
        return task in (0, 8) or task == 4 and self.kind in _SUMMONS and not self.status & 0x400

    def targets(self):
        fields = (0x3A, 0x42, 0x52) if self.kind < 32 else (0x3A,)
        return (self.dword(field) for field in fields)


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
            result = change(self, *args, **kwargs)
            self._check_references()
            return result
        except Exception:
            self._raw[:] = before
            raise
    return run


def _plain(change):
    """Whole or not at all, like _whole, for a change that touches no reference: it is not held up by something
    odd the game itself left in the save."""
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
    def __init__(self, data: bytes, max_hp=MAX_HP, every_picture=False):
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
        self._every_picture = every_picture  # the game is patched to draw any unit for anybody anywhere
        view = memoryview(self._raw)
        self._records = [_Record(view[at:at + _ENTITY], slot)
                         for slot, at in enumerate(range(self._pool_at, self._effects_at, _ENTITY))]
        supplied = tuple(max_hp)
        self._max_hp = tuple(supplied[i] if i < len(supplied) and supplied[i] else stock
                             for i, stock in enumerate(MAX_HP + _BUILDING_HP))
        _need(all(isinstance(hp, int) and 1 <= hp <= 0xFFFF for hp in self._max_hp), "err.save_value")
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
        return [SaveUnit(e.slot, e.kind, e.owner, *e.cell, e.word(0x16), e.raw[0x1A] if e.kind in CASTERS else None)
                for e in self._records if e.in_play]

    @_plain
    def together(self, change) -> None:
        """Several changes as one: all of them, or none."""
        change()

    @_plain
    def set_resources(self, gold: int, lumber: int) -> None:
        _need(all(isinstance(n, int) and 0 <= n <= 0x7FFFFFFF for n in (gold, lumber)), "err.save_value")
        self._put32(_LEVEL + 0x70, gold)
        self._put32(_LEVEL + 0x5C, lumber)

    def _entity(self, slot: int) -> _Record:
        _need(isinstance(slot, int) and 0 <= slot < self._slots and self._records[slot].in_play, "err.save_unit")
        return self._records[slot]

    @_plain
    def set_hp(self, slot: int, hp: int) -> None:
        e = self._entity(slot)
        _need(e.kind < 32, "err.save_building")
        limit = self._max_hp[e.kind]
        _need(isinstance(hp, int) and 1 <= hp <= limit, "err.save_hp", limit=limit)
        e.put16(0x16, hp)

    @_plain
    def set_mana(self, slot: int, mana: int) -> None:
        e = self._entity(slot)
        _need(e.kind in CASTERS and isinstance(mana, int) and 0 <= mana <= 255, "err.save_mana")
        e.raw[0x1A] = mana

    @_plain
    def reveal(self) -> None:
        """The whole map explored for the player; the other half of each word is the opponent's view."""
        for at in range(self._fog_at, self._fog_at + 2 * MAP * MAP, 2):
            self._raw[at] &= 0xE0

    @_plain
    def set_objectives(self, text: str) -> None:
        """In place: what is left of the old text stays behind the new end, as in the save the game loaded."""
        _need(isinstance(text, str), "err.save_value")
        try:
            new = encode_text(text, OBJECTIVES_MAX, "text.objectives")
        except ScenarioError as exc:
            raise InstallError("err.save_objectives", reason=str(exc)) from exc
        _need(self._text is not None and len(new) <= self._text[1], "err.save_text",
              limit=self._text[1] if self._text else 0)
        at = self._text[0]
        self._raw[at:at + len(new) + 1] = new + b"\0"

    @_plain
    def set_victory(self, rule: int, heroes: int) -> None:
        _need(isinstance(rule, int) and rule in (1, 2, 4, 6) and isinstance(heroes, int) and 0 <= heroes <= 0xFFFF,
              "err.save_value")
        old = self._u16(_LEVEL + 0x8E)
        _need(not old & 0x20, "err.save_victory")  # a custom game's two-sided rule would go before the new one
        self._put16(_LEVEL + 0x8E, old & ~VICTORY_BITS | rule)  # the rest is the computer's
        if rule & 4:
            self._put16(_LEVEL + 0x92, heroes)

    def _occupied(self) -> dict[int, list[int]]:
        grid = struct.unpack_from(f"<{MAP * MAP}I", self._raw, self._grid_at)
        cells = {}
        for cell, ref in enumerate(grid):
            if ref != _NONE:
                cells.setdefault(ref, []).append(cell)
        return cells

    def _effect_targets(self):
        for at in range(self._effects_at, len(self._raw), _EFFECT):
            if not self._raw[at + 1] & 1:
                yield self._u32(at + 0x1E)
                yield self._u32(at + 0x22)

    def _check_references(self) -> None:
        occupied = self._occupied()
        records = [e for e in self._records if not e.status & 1]
        valid = {_ENTITY * e.slot for e in records}
        _need(occupied.keys() <= valid, "err.save_odd")
        valid.add(_NONE)
        _need(all(ref in valid for ref in self._effect_targets()), "err.save_odd")
        for e in records:
            _need(e.kind <= 51 and e.owner < 5 and all(ref in valid for ref in e.targets()), "err.save_odd")
            if 32 <= e.kind <= 50:
                fire = e.dword(0x58)
                _need((fire == _NONE or fire < _EFFECT * 100 and fire % _EFFECT == 0
                       and not self._raw[self._effects_at + fire + 1] & 1)
                      and (e.dword(0x46) == _NONE or e.dword(0x46) < 50), "err.save_odd")
            if e.in_play and not e.status & 8:
                self._footprint(e, occupied)
            elif e.status & 0x208:  # Hidden workers and retained rebuild records have no grid cells.
                _need(_ENTITY * e.slot not in occupied, "err.save_odd")

    def _unreferenced(self, slot: int) -> bool:
        ref = _ENTITY * slot
        return (all(ref not in e.targets() for e in self._records if not e.status & 1)
                and ref not in self._effect_targets())

    @staticmethod
    def _cells(x, y, width, height, key) -> list[int]:
        _need(isinstance(x, int) and isinstance(y, int) and 0 <= x <= MAP - width and 0 <= y <= MAP - height, key)
        return [(y + dy) * MAP + x + dx for dy in range(height) for dx in range(width)]

    @staticmethod
    def _side(owner: int) -> int:
        return (_PLAYERS, _OPPONENTS, _OPPONENTS, _OPPONENTS, 0)[owner]

    def _footprint(self, e, occupied=None) -> list[int]:
        cells = self._cells(*e.cell, *e.size, "err.save_odd")
        if occupied is None:
            occupied = self._occupied()
        mark = _UNIT if e.kind < 32 else _BUILDING | self._side(e.owner)
        mask = 0x300 if e.kind < 32 else 0x1B00
        _need(occupied.get(_ENTITY * e.slot) == cells
              and all(self._u16(self._flags_at + 2 * c) & mask == mark for c in cells), "err.save_odd")
        return cells

    def _free_cell(self, x, y) -> int:
        cell, = self._cells(x, y, 1, 1, "err.save_cell")
        _need(self._u32(self._grid_at + 4 * cell) == _NONE and not self._u16(self._flags_at + 2 * cell) & 0x3CC,
              "err.save_cell")
        return cell

    def _building_cells(self, kind, x, y, old=()) -> list[int]:
        w, h = _BUILDING_SIZE[kind - 32]
        cells = self._cells(x, y, w, h, "err.save_cell")
        for cell in cells:
            flags = self._u16(self._flags_at + 2 * cell)
            if cell in old:
                flags &= ~0x1A00
            else:
                _need(self._u32(self._grid_at + 4 * cell) == _NONE, "err.save_cell")
            _need(not flags & 0x1BDC, "err.save_cell")
        for other in self._records:
            if other.status & 0x201 == 0x200 and 32 <= other.kind <= 50:
                ox, oy = other.cell  # An erased computer building can still reserve its old site for rebuilding.
                ow, oh = other.size
                _need(x + w <= ox or ox + ow <= x or y + h <= oy or oy + oh <= y, "err.save_cell")
        return cells

    def _mark(self, e, cells, present: bool) -> None:
        mask = _UNIT if e.kind < 32 else 0x1A00
        mark = _UNIT if e.kind < 32 else _BUILDING | self._side(e.owner)
        for cell in cells:
            at = self._flags_at + 2 * cell
            self._put16(at, self._u16(at) & ~mask | (mark if present else 0))
            self._put32(self._grid_at + 4 * cell, _ENTITY * e.slot if present else _NONE)

    @staticmethod
    def _place(e, x, y) -> None:
        struct.pack_into("<HH", e.raw, 0, 16 * x, 16 * y)
        struct.pack_into("<HH", e.raw, 0x0A, x, y)
        if e.kind < 32:  # The same bytes hold production orders in a building.
            struct.pack_into("<HH", e.raw, 0x3E, x, y)
        e.put16(0x10, e.status & ~0x120)

    def _sprite(self, kind, owner, key="err.save_kind") -> int:
        _need(isinstance(kind, int) and 0 <= kind <= 50 and kind not in (20, 29, 30), key)
        _need(isinstance(owner, int) and 0 <= owner < 5, "err.save_owner")
        row = 16 if kind == 15 and owner == 4 else kind
        second = owner == 0 and kind not in (21, 24) or owner == 4 and kind != 50
        if not self._every_picture:
            _need(kind not in _MISSIONS or self._u16(self._state_at + 6) in _MISSIONS[kind], key)
            race = self._u16(_LEVEL + (0x84 if second else 0x86))
            _need(not second if row in _SHARED_ART else race == _ART_RACE.get(row, row % 2), key)
        return 2 * row + int(second)

    def _free_slot(self, slot) -> _Record:
        if slot is None:
            slot = next((e.slot for e in self._records if e.status & 1), None)
        _need(isinstance(slot, int) and 0 <= slot < self._slots and self._records[slot].status & 1, "err.save_full")
        _need(self._unreferenced(slot) and _ENTITY * slot not in self._occupied(), "err.save_odd")
        return self._records[slot]

    def _check_hall(self, kind, owner, skip=None) -> None:
        if kind in _HALLS:
            for e in self._records:
                if e.status & 1 or e.owner != owner or e.slot == skip:
                    continue
                _need(e.kind not in _HALLS, "err.save_hall")
                if e.kind in (2, 3):
                    _need(e.raw[31] == 2 and not e.raw[0x49] and not e.word(0x12) and not e.status & 8,
                          "err.save_hall")

    def _hall_site(self, e) -> None:
        if e.kind in _HALLS:
            offsets = (0xEC, 0x90, 0xA4) if self._raw[_LEVEL + 0x88 + e.owner] == 1 else (0xEC,)
            for offset in offsets:
                struct.pack_into("<HH", self._raw, self._state_at + offset + 4 * e.owner, *e.cell)

    def _structure(self, slot) -> _Record:
        e = self._entity(slot)
        order = 29 if e.owner == 4 and e.kind < 32 else 2
        _need(e.status & 0x80 and not e.status & ~0x5F0 and 0 < e.word(0x16) <= self._max_hp[e.kind]
              and tuple(e.raw[31:34]) == (order, 31, 31) and not e.word(0x14) and not e.raw[0x0E] & 0x10
              and all(ref == _NONE for ref in e.targets()) and self._unreferenced(slot), "err.save_busy")
        if e.kind < 32:
            x, y = e.cell
            _need((not e.raw[0x49] or e.kind in (2, 3) and e.raw[0x49] in (0x60, 0xA0)) and e.unassigned
                  and struct.unpack_from("<HH", e.raw) == (16 * x, 16 * y)
                  and struct.unpack_from("<HH", e.raw, 0x3E) == (x, y), "err.save_busy")
        else:
            tech = e.dword(0x46)
            _need(tech == _NONE or tech < 50 and tech == 5 * e.raw[0x3E] + e.owner
                  and not self._raw[_LEVEL + 4 + tech] & 0x80, "err.save_job")
            _need(not e.raw[0x0E] & 0x30 and not e.raw[0x4E] and e.dword(0x58) == _NONE, "err.save_busy")
            self._check_hall(e.kind, e.owner, slot)
        return e

    def _computer_state(self, e, timed=False) -> None:
        if self._raw[_LEVEL + 0x88 + e.owner] == 1:
            if e.kind in (2, 3, 48, 49) or e.kind in (4, 5) and self._u16(self._state_at + 6) not in _FINALES:
                e.put16(0x10, e.status & ~0x400)
            if 19 <= e.kind < 32:
                e.put16(0x12, 4 if timed else 8)
            elif e.kind < 32 and e.kind not in (2, 3, 4, 5) and self._raw[_LEVEL + 0x8E] & 1:
                e.put16(0x12, 8)

    def _init_record(self, slot, kind, owner, sprite, x, y) -> _Record:
        e = self._free_slot(slot)
        e.raw[:] = bytes(_ENTITY)
        e.raw[0x1B:0x22] = bytes((kind, kind, sprite, owner, 2, 31, 31))
        e.put16(4, _IDLE_SCRIPT[kind] if kind < 32 else 4940)
        e.raw[6] = 1
        e.put16(0x0E, 0x300)
        e.put16(0x10, 0x480)
        e.put16(0x16, self._max_hp[kind])
        e.put32(0x3A, _NONE)
        self._place(e, x, y)
        return e

    @_whole
    def add_unit(self, kind: int, x: int, y: int, owner=None, *, summoned=False, slot=None) -> int:
        """Place an idle unit, a neutral captive or a timed summon. Return its slot."""
        _need(isinstance(kind, int) and 0 <= kind < 32, "err.save_kind")
        owner = 0 if owner is None else owner
        sprite = self._sprite(kind, owner)
        _need(not summoned or kind in _SUMMONS and owner != 4, "err.save_kind")
        cell = self._free_cell(x, y)
        e = self._init_record(slot, kind, owner, sprite, x, y)
        e.put32(0x42, _NONE)
        e.put32(0x52, _NONE)
        e.put16(0x46, kind)
        if kind in CASTERS:
            e.raw[0x1A], e.raw[0x48] = 85, 40
        if summoned:
            e.put16(0x10, 0x80)
            e.raw[0x1A], e.raw[0x48] = 255, 45
        if owner == 4:
            e.put16(0x16, 5)
            e.raw[31] = 29
        self._computer_state(e, summoned)
        self._mark(e, [cell], True)
        return e.slot

    @_whole
    def add_building(self, kind: int, x: int, y: int, owner=None, gold=None, *, slot=None) -> int:
        """Place a finished building. A new mine needs a positive gold reserve and defaults to neutral."""
        _need(isinstance(kind, int) and 32 <= kind <= 50, "err.save_kind")
        if owner is None:
            owner = 4 if kind == 50 else 0
        sprite = self._sprite(kind, owner)
        _need((isinstance(gold, int) and 0 < gold <= 0x7FFFFFFF) if kind == 50 else gold is None, "err.save_gold")
        self._check_hall(kind, owner)
        cells = self._building_cells(kind, x, y)
        e = self._init_record(slot, kind, owner, sprite, x, y)
        e.put32(0x46, _NONE)
        e.put16(0x4C, 10)
        e.put16(0x50, _BUILD_TIME[kind - 32])
        e.put32(0x54, gold or 0)
        e.put32(0x58, _NONE)
        self._computer_state(e)
        self._mark(e, cells, True)
        self._hall_site(e)
        return e.slot

    @_whole
    def move(self, slot: int, x: int, y: int) -> None:
        e = self._structure(slot)
        old = self._footprint(e)
        _need(isinstance(x, int) and isinstance(y, int), "err.save_cell")
        if (x, y) == e.cell:
            return
        if e.kind < 32:  # it keeps the picture it has, whatever drew it
            cells = [self._free_cell(x, y)]
        else:
            cells = self._building_cells(e.kind, x, y, old)
        self._mark(e, old, False)
        self._place(e, x, y)
        self._mark(e, cells, True)
        self._hall_site(e)

    @_whole
    def remove(self, slot: int) -> None:
        e = self._structure(slot)
        self._mark(e, self._footprint(e), False)
        e.raw[:] = bytes(_ENTITY)
        e.put16(0x10, 1)

    def take_over(self, slot: int) -> None:
        """Transfer an opposing placement to the player."""
        _need(self._entity(slot).owner in (1, 2, 3), "err.save_owner")
        self.set_owner(slot, 0)

    @_whole
    def set_owner(self, slot: int, owner: int) -> None:
        e = self._structure(slot)
        cells = self._footprint(e)
        _need(isinstance(owner, int) and 0 <= owner < 5, "err.save_owner")
        if e.kind < 32 and e.owner == 4 and owner == 0:
            self._rescue(e)
            return
        _need(e.kind >= 32 or not e.raw[0x49], "err.save_cargo")
        sprite = self._sprite(e.kind, owner, "err.save_owner")
        if e.owner == owner:
            return
        _need(e.kind >= 32 or 4 not in (owner, e.owner), "err.save_owner")
        self._check_hall(e.kind, owner, slot)
        timed = e.kind in _SUMMONS and not e.status & 0x400
        e.raw[0x1D:0x1F] = bytes((sprite, owner))
        e.put16(0x10, e.status & ~0x2160 | (0 if timed else 0x400))
        e.put16(0x12, 0)
        self._computer_state(e, timed)
        if e.kind >= 32:
            e.raw[0x3E:0x46] = bytes(8)
            e.put32(0x46, _NONE)
            e.raw[0x1A] = 0
            e.put16(0x4A, 0)
            self._mark(e, cells, True)
            self._hall_site(e)

    def _rescue(self, e) -> None:
        kind = 8 if e.kind == 16 else e.kind
        sprite = self._sprite(kind, 0, "err.save_owner")
        if kind not in (2, 3):
            struct.pack_into("<5H", self._raw, self._state_at + 0xD8, *([0xFFFF] * 5))
            self._put32(self._state_at + 0xCE, 1)
        self._raw[_LEVEL + 0xDA] |= 1
        e.raw[0x1B:0x20] = bytes((kind, kind, sprite, 0, 2))
        e.put16(4, _IDLE_SCRIPT[kind])
        e.raw[6:8] = bytes((1, 0))
        e.put16(0x10, e.status & ~0x2160)

    @_whole
    def change_type(self, slot: int, kind: int) -> None:
        """Replace an independent placement in its own slot with a fresh, full-health one."""
        e = self._structure(slot)
        _need(isinstance(kind, int) and 0 <= kind <= 50, "err.save_kind")
        if e.kind == kind:
            return
        _need((e.kind < 32) == (kind < 32) and 50 not in (kind, e.kind) and e.owner != 4, "err.save_kind")
        _need(not e.word(0x36) and not e.word(0x38), "err.save_busy")
        _need(e.kind >= 32 or not e.raw[0x49], "err.save_cargo")
        owner, (x, y) = e.owner, e.cell
        self.remove(slot)
        add = self.add_unit if kind < 32 else self.add_building
        add(kind, x, y, owner, slot=slot)

    @_whole
    def make_idle(self, slot: int) -> None:
        """Stop a supported outdoor order on the unit's grid cell, keeping mana and enchantments."""
        e = self._entity(slot)
        order, pending, follow = e.raw[31:34]
        harvest = (e.kind in (2, 3) and e.owner == 0 and order in (3, 10)
                   and e.raw[0x49] in (0x40, 0x80) and follow in (10, 31))
        casting = e.kind in CASTERS and 17 <= order <= 27
        _need(e.kind < 32 and e.owner != 4 and (order in range(3, 9) or harvest or casting)
              and e.status & 0x80 and not e.status & ~0xC5F0 and not e.raw[0x0E] & 0x30
              and 0 < e.word(0x16) <= self._max_hp[e.kind], "err.save_busy")
        _need(not e.word(0x14) and e.unassigned and (harvest or not e.raw[0x49])
              and (pending == 31 or casting and pending == 2) and (follow == 31 or harvest)
              and e.dword(0x42) == _NONE and self._unreferenced(slot), "err.save_busy")
        self._footprint(e)
        if harvest:
            e.raw[0x48:0x4A] = bytes(2)
        self._stop_record(e, *e.cell)

    def _stop_record(self, e, x, y) -> None:
        script = _IDLE_SCRIPT[e.kind]
        _need(script is not None, "err.save_kind")
        e.put16(4, script)
        e.raw[6:8] = bytes((1, 0))
        e.raw[9] = 0
        e.raw[31:34] = bytes((2, 31, 31))
        e.raw[0x22:0x36] = bytes(20)
        e.raw[0x4C:0x52] = bytes(6)
        e.put32(0x3A, _NONE)
        e.put32(0x52, _NONE)
        e.put16(0x10, e.status & ~0xC000)
        self._place(e, x, y)

    @_whole
    def cancel_job(self, slot: int) -> None:
        """Request cancellation. Resume and save in the game to settle the job and its refund."""
        e = self._entity(slot)
        order, pending, follow = e.raw[31:34]
        _need(32 <= e.kind < 50 and e.owner == 0 and e.status & 0x80 and e.raw[0x0E] & 0x10
              and order in (15, 16) and pending == follow == 31, "err.save_job")
        product, tech = e.raw[0x3E], e.dword(0x46)
        if order == 16:
            _need(product < 10 and tech == 5 * product and self._raw[_LEVEL + 4 + tech] & 0x80, "err.save_job")
        else:
            _need(product < 14 and tech == _NONE and self._u16(self._state_at + 8) > 0, "err.save_job")
        e.raw[0x0E] |= 0x20

    request_job_cancel = cancel_job

    @_whole
    def release_worker(self, slot: int, x: int, y: int) -> None:
        """Release an attached player miner or sole builder onto a free cell beside the host."""
        e = self._entity(slot)
        _need(e.kind in (2, 3) and e.owner == 0 and e.status & 8 and e.status & 0x80 and not e.status & ~0x5B8
              and not e.word(0x12) and not e.word(0x14) and e.word(0x16) > 0, "err.save_worker")
        ref = e.dword(0x52)
        _need(ref != _NONE, "err.save_worker")
        host_slot, remainder = divmod(ref, _ENTITY)
        _need(not remainder and host_slot < self._slots, "err.save_odd")
        host = self._entity(host_slot)
        _need(host.kind >= 32 and host.cell == e.cell, "err.save_worker")
        occupied = self._occupied()
        self._footprint(host, occupied)
        _need(_ENTITY * slot not in occupied, "err.save_odd")
        _need(self._unreferenced(slot), "err.save_busy")
        hx, hy = host.cell
        w, h = host.size
        cell = self._free_cell(x, y)
        _need(hx - 1 <= x <= hx + w and hy - 1 <= y <= hy + h, "err.save_cell")
        if host.kind == 50:
            _need(host.status & 0x80 and not host.raw[0x4E] and tuple(e.raw[31:34]) == (13, 31, 31)
                  and e.raw[0x49] == 0xB8 and e.dword(0x42) == ref, "err.save_worker")
            e.raw[0x49] = 0xA0
        else:
            _need(host.owner == e.owner and not host.status & 0x80 and host.raw[0x4E] == 1
                  and e.raw[31] in (9, 13) and e.raw[32] in (9, 31) and e.raw[33] == 31
                  and not e.raw[0x49] & ~0x10 and e.dword(0x42) == _NONE, "err.save_worker")
            _need(all(other is e or other.status & 9 != 8 or other.dword(0x52) != ref for other in self._records),
                  "err.save_worker")
            host.raw[0x4E] = 0
            e.raw[0x49] = 0
        e.raw[0x48] = 0
        e.put32(0x42, _NONE)
        e.put16(0x10, e.status & ~8)
        self._stop_record(e, x, y)
        self._mark(e, [cell], True)

    @_whole
    def set_cell(self, x: int, y: int, tile: int, flags: int, tile_count: int) -> None:
        """Another tile and passability for one cell of natural ground with nothing on it."""
        _need(all(isinstance(n, int) for n in (x, y, tile, tile_count, flags)) and 0 <= x < MAP and 0 <= y < MAP
              and 0 <= tile < tile_count and tile <= 0x7FF and not flags & ~_TERRAIN, "err.save_terrain")
        cell = y * MAP + x
        _need(self._u32(self._grid_at + 4 * cell) == _NONE and not self._u16(self._flags_at + 2 * cell) & ~_TERRAIN,
              "err.save_terrain")
        self._put16(self._tiles_at + 2 * cell, self._u16(self._tiles_at + 2 * cell) & 0xF800 | tile)
        self._put16(self._flags_at + 2 * cell, flags)

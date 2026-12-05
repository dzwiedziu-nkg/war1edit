"""A campaign level as stored in DATA.WAR <-> Scenario."""
import struct
import unicodedata
from typing import NamedTuple

from .archive import Archive, ArchiveError
from .i18n import t
from .scenario import GOLD_MINE, GOLD_STEP, MAP, SLOTS, Route, Routes, Scenario, ScenarioError, Segment, Unit

VICTORY_BITS = 0x97  # build 0x01, destroy 0x02, heroes out 0x04, "one building left" 0x10, "anyone out" 0x80

# The game's own text limits are unknown, so the longest original texts are the safe bound.
OBJECTIVES_MAX = 39
BRIEFING_MAX = 629
# Computer opponent presets: delays of the computer's barracks, church/temple and tower before each training
# decision (header words 0x3A/0x3C, 0x3E/0x40, 0x42/0x44, the same for both races), then how many troops gather
# before leaving on an attack route (0xA2), after how many departures that grows by one (0xAC) and up to what
# (0xC0). Taken from the original missions and measured in DOSBox; see docs/war-exe-notes.md.
AI_PRESETS = {"easy": (1000, 2400, 2400, 1, 3, 6), "normal": (600, 1200, 1600, 2, 3, 9),
              "hard": (310, 620, 760, 4, 2, 12)}
LEVEL_MAX = 3000  # decoded level description, including the header
UNITS_MAX = 200  # the game's entity slots, shared by units, buildings and mines
TILESET_ENTRIES = (189, 192, 195)  # forest, swamp, dungeon
MARK = b"\xff\xff\xff\xff"
END = b"\xff\xff"
CELLS = MAP * MAP
MINE_MARK = 0xFE


class LevelError(Exception):
    """The level data in the archive is not laid out the way this editor understands."""


class Refs(NamedTuple):
    terrain: int
    passable: int
    tileset: int
    tiles: int
    palette: int


class _Layout(NamedTuple):
    routes: int    # first weight word; route indices count words from here
    marker: int    # first FFFFFFFF of the pair that frames the unit-list pointer
    head_end: int
    lists: int
    text: int


def slot_race(slot: int) -> int:
    """0 humans, 1 orcs."""
    return (slot - SLOTS[0]) % 2


def slot_number(slot: int) -> int:
    return (slot - SLOTS[0]) // 2 + 1


def briefing_entry(slot: int) -> int:
    return (443, 431)[slot_race(slot)] + slot_number(slot)


def refs(info: bytes) -> Refs:
    try:
        return Refs(*(value - 2 for value in struct.unpack_from("<5H", info, 0xD0)))
    except struct.error:
        raise LevelError("level description is too short") from None


def tileset_of(info: bytes) -> int:
    entry = refs(info).tileset
    if entry not in TILESET_ENTRIES:
        raise LevelError(f"level uses an unknown tileset (entry {entry})")
    return TILESET_ENTRIES.index(entry)


def _halve(*values: int) -> list[int]:
    if any(value % 2 for value in values):
        raise LevelError(f"odd map coordinate in {values}")
    return [value // 2 for value in values]


def _take(info: bytes, pos: int, count: int) -> bytes:
    chunk = info[pos:pos + count]
    if len(chunk) != count:
        raise LevelError("level description is cut short")
    return chunk


def races(info: bytes) -> tuple[int, int]:
    """Race of player 0 and of the computer players (0 human, 1 orc): which pictures the game loads for each."""
    return struct.unpack("<2H", _take(info, 0x84, 4))


def victory_rule(info: bytes) -> tuple[int, int]:
    """The slot's victory flags and required number of heroes."""
    return struct.unpack("<H2xH", _take(info, 0x8E, 6))


def header_settings(info: bytes, original: bytes | None = None) -> dict:
    """Starting sides, technology and campaign settings, omitting inherited fields when comparing."""
    def changed(start, end):
        return original is None or info[start:end] != original[start:end]

    fields = {}
    if changed(0x84, 0x88):
        fields["races"] = list(races(info))
    if changed(0x89, 0x8C):
        fields["controllers"] = list(info[0x89:0x8C])
    if changed(0x04, 0x36):
        fields["upgrades"] = [list(row) for row in struct.iter_unpack("5B", info[0x04:0x36])]
    if changed(0xC8, 0xCA):
        fields["music"], = struct.unpack_from("<H", info, 0xC8)
    if changed(0xCA, 0xCC):
        successor, = struct.unpack_from("<H", info, 0xCA)
        if successor != 0xFFFF and successor - 2 not in SLOTS:
            raise LevelError(t("err.next_slot"))
        fields["next_slot"] = 0 if successor == 0xFFFF else successor - 2
    return fields


def _parse(info: bytes) -> tuple[_Layout, list[Unit], list[Segment], list[Segment]]:
    try:
        (text,) = struct.unpack_from("<H", info, 0x94)
        intervals = info[0xDC:text:3]  # each palette cycle is (interval, first index, last index)
        routes = 0xDC + 3 * intervals.index(0) + 1
        marker = info.index(MARK, routes, text)
        if info[marker + 6:marker + 10] != MARK:
            raise LevelError("unit list pointer is not framed by markers")
        (lists,) = struct.unpack_from("<H", info, marker + 4)
        pos = lists
        units = []
        while info[pos:pos + 2] != END:
            x, y, kind, player = _take(info, pos, 4)
            pos += 4
            gold = None
            if kind == GOLD_MINE:
                mark, gold = _take(info, pos, 2)
                if mark != MINE_MARK:
                    raise LevelError(f"gold mine record has {mark:#x} where {MINE_MARK:#x} is expected")
                gold *= GOLD_STEP
                pos += 2
            units.append(Unit(*_halve(x, y), kind, player, gold))
        segments: list[list[Segment]] = []
        for _ in range(2):  # roads, then walls
            pos += 2
            found = []
            while info[pos:pos + 2] != END:
                *corners, owner = _take(info, pos, 5)
                found.append(Segment(*_halve(*corners), owner))
                pos += 5
            segments.append(found)
        blocks = sorted([(lists, pos + 2), (text, info.index(b"\0", text) + 1)])
    except (ValueError, struct.error):  # index() found no marker or terminator, or a pointer lies outside
        raise LevelError("level description is cut short or laid out differently") from None
    head_end = marker + 10
    if (blocks[0][0], blocks[0][1], blocks[1][1]) != (head_end, blocks[1][0], len(info)):
        raise LevelError("level description has parts this editor does not know")
    return _Layout(routes, marker, head_end, lists, text), units, segments[0], segments[1]


def _decode_routes(data: bytes) -> Routes:
    if not data:
        return []
    pairs, *records = data.split(END)
    if not pairs or len(pairs) != 4 * len(records):
        raise LevelError(t("err.routes"))
    points_at = {}
    start = len(pairs) // 2 + 1
    for record in records:
        if not record or len(record) % 6:
            raise LevelError(t("err.routes"))
        points = []
        for counter, x, y in struct.iter_unpack("<3H", record):
            if counter != 0:
                raise LevelError(t("err.routes"))
            points.append((x, y))
        points_at[start] = points
        start += len(record) // 2 + 1
    routes = []
    for weight, index in struct.iter_unpack("<2H", pairs):
        if index not in points_at:
            raise LevelError(t("err.routes"))
        routes.append(Route(weight, points_at[index].copy()))
    return routes


def _encode_routes(routes: Routes) -> bytes:
    pairs = bytearray()
    paths = []
    start = 2 * len(routes) + 1  # two words per pair, then FFFF
    for route in routes:
        pairs.extend(struct.pack("<2H", route.weight, start))
        paths.append(b"".join(struct.pack("<3H", 0, x, y) for x, y in route.points))
        start += 3 * len(route.points) + 1
    return END.join([pairs, *paths])  # the header already holds the final double terminator


def decode_text(data: bytes) -> str:
    try:
        return data.split(b"\0")[0].decode("ascii")
    except UnicodeDecodeError:
        raise LevelError("text in the game data is not plain ASCII") from None


# letters and signs with no plain look-alike that Unicode decomposition would find
_PLAIN = str.maketrans({"ł": "l", "Ł": "L", "ß": "ss", "–": "-", "—": "-", "„": '"', "”": '"', "“": '"',
                        "‘": "'", "’": "'", "…": "..."})


def encode_text(text: str, limit: int, what: str, newlines: bool = True) -> bytes:
    """`what` is the i18n key naming the text, for the error message.

    The game's font has plain ASCII only, so accented letters lose their marks (ą → a, Ł → L).
    """
    text = "".join(c for c in unicodedata.normalize("NFKD", text.translate(_PLAIN)) if not unicodedata.combining(c))
    for char in text:
        if not (" " <= char <= "~" or (newlines and char == "\n")):
            raise ScenarioError(t("err.text_char", what=t(what), char=char if char.isprintable() else repr(char)))
    if len(text) > limit:
        raise ScenarioError(t("err.text_long", what=t(what), length=len(text), limit=limit))
    return text.encode("ascii")


def _ai_words(info: bytes) -> bytes:
    return info[0x3A:0x46] + info[0xA2:0xC2]


def _apply_ai(head: bytearray, name: str) -> bytearray:
    barracks, church, tower, start, interval, cap = AI_PRESETS[name]
    struct.pack_into("<6H", head, 0x3A, barracks, barracks, church, church, tower, tower)
    for at, value in ((0xA2, start), (0xAC, interval), (0xB6, 0), (0xC0, cap)):
        struct.pack_into("<H", head, at, value)
    return head


def ai_preset(info: bytes, template: bytes) -> str | None:
    """Which preset applied to the slot template gives these AI parameters."""
    return next((name for name in AI_PRESETS
                 if _ai_words(info) == _ai_words(_apply_ai(bytearray(template[:0xC2]), name))), None)


def decode_level(slot: int, info: bytes, terrain: bytes, passable: bytes, briefing: bytes,
                 original: bytes | None = None) -> Scenario:
    layout, units, roads, walls = _parse(info)
    if len(terrain) != 2 * CELLS or len(passable) != 2 * CELLS:
        raise LevelError("terrain or passability map is not 64x64")
    camera = _halve(*struct.unpack_from("<2H", info, 0xCC))
    s = Scenario(
        slot=slot, tileset=tileset_of(info),
        tiles=list(struct.unpack(f"<{CELLS}H", terrain)), flags=list(struct.unpack(f"<{CELLS}H", passable)),
        units=units, roads=roads, walls=walls, routes=_decode_routes(info[layout.routes:layout.marker]),
        gold=list(struct.unpack_from("<5I", info, 0x70)), lumber=list(struct.unpack_from("<5I", info, 0x5C)),
        allowed=struct.unpack_from("<I", info)[0], camera=(camera[0], camera[1]),
        objectives=decode_text(info[layout.text:]), briefing=decode_text(briefing))
    if original is not None:
        for field, value in header_settings(info, original).items():
            setattr(s, field, value)
        if _ai_words(info) != _ai_words(original):
            s.ai = ai_preset(info, original)
        goal, heroes = victory_rule(info)
        old_goal, old_heroes = victory_rule(original)
        goal &= VICTORY_BITS
        if goal != (old_goal & VICTORY_BITS) or (goal & 4 and heroes != old_heroes):
            s.victory = goal
            if goal & 4:
                s.heroes = heroes
    try:
        s.validate()
    except ScenarioError as e:
        raise LevelError(str(e)) from None
    return s


def read_level(arc: Archive, slot: int, original: bytes | None = None) -> Scenario:
    """Read the installed level, retaining header overrides when given the original slot description."""
    try:
        info = arc.get(slot)
        r = refs(info)
        return decode_level(slot, info, arc.get(r.terrain), arc.get(r.passable), arc.get(briefing_entry(slot)),
                            original)
    except (ArchiveError, IndexError) as e:
        raise LevelError(f"cannot read level {slot}: {e}") from None


def _unit(u: Unit) -> bytes:
    mine = bytes([MINE_MARK, u.gold // GOLD_STEP]) if u.type == GOLD_MINE else b""
    return bytes([u.x * 2, u.y * 2, u.type, u.player]) + mine


def _segment(s: Segment) -> bytes:
    return bytes([s.x1 * 2, s.y1 * 2, s.x2 * 2, s.y2 * 2, s.kind])


def build_info(template: bytes, s: Scenario, size_limit: int = LEVEL_MAX) -> bytes:
    """The original slot description with the scenario's data and explicit overrides."""
    s.validate()
    layout = _parse(template)[0]
    head = bytearray(template[:layout.head_end])
    struct.pack_into("<I", head, 0, s.allowed)
    if s.victory is not None:  # the goal bits only: 0x40 (and the rest) belong to the slot's AI
        goal = victory_rule(template)[0] & ~VICTORY_BITS | s.victory
        struct.pack_into("<H", head, 0x8E, goal)
        if s.victory & 4:
            struct.pack_into("<H", head, 0x92, s.heroes)
    if s.ai is not None:
        _apply_ai(head, s.ai)
    if s.races is not None:
        struct.pack_into("<2H", head, 0x84, *s.races)
    if s.upgrades is not None:
        head[0x04:0x36] = b"".join(bytes(row) for row in s.upgrades)
    if s.next_slot is not None:
        struct.pack_into("<H", head, 0xCA, 0xFFFF if s.next_slot == 0 else s.next_slot + 2)
    if s.controllers is not None:
        head[0x89:0x8C] = bytes(s.controllers)
    if s.music is not None:
        struct.pack_into("<H", head, 0xC8, s.music)
    struct.pack_into("<5I", head, 0x5C, *s.lumber)
    struct.pack_into("<5I", head, 0x70, *s.gold)
    struct.pack_into("<2H", head, 0xCC, s.camera[0] * 2, s.camera[1] * 2)
    text = encode_text(s.objectives, OBJECTIVES_MAX, "text.objectives") + b"\0"
    lists = b"".join([*map(_unit, s.units), END, *map(_segment, s.roads), END, *map(_segment, s.walls), END])
    size = len(head) + len(text) + len(lists)
    routes = None if s.routes is None else [r for r in s.routes if r.points]
    if routes is not None:
        # Six bytes per route (pair and separator) and six per point. Check before packing u16 indices.
        size += 6 * sum(1 + len(r.points) for r in routes) - (layout.marker - layout.routes)
    if size > size_limit:
        raise ScenarioError(t("err.level_too_big", size=size, limit=size_limit))
    if routes is not None:
        head[layout.routes:layout.marker] = _encode_routes(routes)
    text_first = layout.text < layout.lists  # keep the order the original mission used
    text_at = len(head) + (0 if text_first else len(lists))
    lists_at = len(head) + (len(text) if text_first else 0)
    struct.pack_into("<H", head, 0x94, text_at)
    struct.pack_into("<H", head, len(head) - 6, lists_at)
    return bytes(head) + (text + lists if text_first else lists + text)


def build_terrain(s: Scenario) -> bytes:
    return struct.pack(f"<{CELLS}H", *s.tiles)


def build_passable(s: Scenario) -> bytes:
    return struct.pack(f"<{CELLS}H", *s.flags)


def build_briefing(s: Scenario) -> bytes:
    return encode_text(s.briefing, BRIEFING_MAX, "text.briefing", newlines=False) + b"\0"

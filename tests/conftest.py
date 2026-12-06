import os
import struct
from pathlib import Path

import pytest


def _pack_literal(data: bytes) -> bytes:
    return b"".join(b"\xff" + data[i:i + 8] for i in range(0, len(data), 8))


def build_archive(entries: list[bytes], packed=frozenset()) -> bytes:
    """Builds a DATA.WAR-style file without using war1edit.archive, so it can test it."""
    bodies = []
    for i, entry in enumerate(entries):
        if not entry:
            bodies.append(b"")
        elif i in packed:
            bodies.append(struct.pack("<I", len(entry) | (0x20 << 24)) + _pack_literal(entry))
        else:
            bodies.append(struct.pack("<I", len(entry)) + entry)
    pos = 8 + 4 * len(entries)
    offsets = []
    for body in bodies:
        offsets.append(pos)
        pos += len(body)
    return (struct.pack("<IHH", 0x18, len(entries), 0)
            + struct.pack(f"<{len(entries)}I", *offsets) + b"".join(bodies))


@pytest.fixture
def make_archive():
    return build_archive


@pytest.fixture(scope="session")
def game_dir() -> Path:
    """The user's own copy of the game; tests needing it are skipped when it is absent."""
    for candidate in (os.environ.get("WAR1EDIT_GAME"), Path(__file__).parent.parent / "game"):
        if candidate and Path(candidate).is_dir():
            return Path(candidate)
    pytest.skip("game files not available: set WAR1EDIT_GAME or put the game in ./game")


@pytest.fixture(scope="session")
def game_blob(game_dir) -> bytes:
    from war1edit.install import find_data_war
    return find_data_war(game_dir).read_bytes()


@pytest.fixture
def game_archive(game_blob):
    from war1edit.archive import Archive
    return Archive.from_bytes(game_blob)


@pytest.fixture(autouse=True)
def english_after_each_test():
    yield
    from war1edit.i18n import set_language
    set_language("en")


def build_level_info(*, text_first=True, objectives=b"destroy\nall", units=b"", roads=b"", walls=b"",
                     ai=b"", tileset=0, terrain=63, passable=64) -> bytes:
    """A level description laid out as the game stores it, built without war1edit.level."""
    head = bytearray(0xDC)
    struct.pack_into("<I", head, 0, 0x00200983)
    head[0x36:0x3A] = b"\xff" * 4
    head[0x3A:0x5A] = bytes(range(1, 33))  # stands in for the unknown per-mission tables
    head[0x5A:0x5C] = b"\xff\xff"
    struct.pack_into("<5I", head, 0x5C, 400, 1000, 0, 0, 0)
    struct.pack_into("<5I", head, 0x70, 1000, 1000, 0, 0, 0)
    head[0x84:0x90] = bytes([0, 0, 1, 0, 0, 1, 1, 1, 2, 0, 0x42, 0])
    head[0x96:0xC8] = bytes(range(100, 150))
    struct.pack_into("<4H", head, 0xC8, 3, 121, 70, 32)  # music?, next level, camera (35, 16)
    first = 189 + 3 * tileset
    struct.pack_into("<6H", head, 0xD0, terrain + 2, passable + 2, first + 2, first + 3, first + 4, 3)
    variable = bytes.fromhex("0a72770a797e00") + ai
    head_end = 0xDC + len(variable) + 10
    lists = units + b"\xff\xff" + roads + b"\xff\xff" + walls + b"\xff\xff"
    text = objectives + b"\0"
    text_at, lists_at = (head_end, head_end + len(text)) if text_first else (head_end + len(lists), head_end)
    struct.pack_into("<H", head, 0x94, text_at)
    marker = b"\xff" * 4 + struct.pack("<H", lists_at) + b"\xff" * 4
    return bytes(head) + variable + marker + (text + lists if text_first else lists + text)


@pytest.fixture
def fake_level():
    return build_level_info


def build_fake_game() -> bytes:
    """A stand-in DATA.WAR: 24 tiny levels laid out like the real ones, no real game data."""
    entries = [b""] * 456
    entries[189] = entries[192] = bytes(8 * 30)  # forest and swamp tilesets with 30 tiles each
    for k, slot in enumerate(range(117, 141)):
        terrain, passable = 45 + 2 * k, 46 + 2 * k
        entries[slot] = build_level_info(
            text_first=k % 2 == 0, tileset=0 if k < 4 else 1, terrain=terrain, passable=passable,
            units=bytes.fromhex("62283204fe0c" "522c2800" "46140101"), roads=bytes.fromhex("502a582a00"))
        entries[terrain] = struct.pack("<4096H", *([5] * 4095 + [k]))
        entries[passable] = struct.pack("<4096H", *([0x80] * 4094 + [0, 0]))
        entries[(443 if k % 2 == 0 else 431) + k // 2 + 1] = f"Briefing {slot}. ".encode() + b"\0"
    return build_archive(entries, packed=set(range(45, 456)))


@pytest.fixture
def fake_game(tmp_path):
    folder = tmp_path / "game" / "DATA"
    folder.mkdir(parents=True)
    path = folder / "DATA.WAR"
    path.write_bytes(build_fake_game())
    return path

_LEVEL = 0x5AA
_FREE = 0xFFFFFFFF




def unit(kind, owner, x, y, hp, **changes):
    """An entity record of an idle unit, as the game's constructor leaves it."""
    record = bytearray(92)
    struct.pack_into("<HH", record, 0, x * 16, y * 16)
    record[4:7] = b"\x01\x00\x01"
    struct.pack_into("<4H", record, 0x0A, x, y, 0x300, 0x480)
    struct.pack_into("<H", record, 0x16, hp)
    record[0x1B:0x22] = bytes((kind, kind, kind * 2 + (owner == 0), owner, 2, 31, 31))
    for at in (0x3A, 0x42, 0x52):
        struct.pack_into("<I", record, at, _FREE)
    struct.pack_into("<HH", record, 0x3E, x, y)
    struct.pack_into("<H", record, 0x46, kind)
    if 10 <= kind <= 14:
        record[0x1A], record[0x48] = 85, 40
    for at, value in changes.items():
        record[int(at[1:], 16)] = value
    return record


def farm(owner, x, y):
    record = bytearray(92)
    struct.pack_into("<HH", record, 0, x * 16, y * 16)
    struct.pack_into("<4H", record, 0x0A, x, y, 0, 0x80)
    struct.pack_into("<H", record, 0x16, 400)
    record[0x1B:0x22] = bytes((32, 32, 64 + (owner == 0), owner, 2, 31, 31))
    for at in (0x3A, 0x46, 0x58):
        struct.pack_into("<I", record, at, _FREE)
    struct.pack_into("<h", record, 0x4A, -8)
    return record


@pytest.fixture
def save_unit():
    return unit


def build_fake_save(level: int = 3000, slots: int = 200, version: bytes = b"\x43\x00") -> bytes:
    """A saved game laid out as the game writes one, with no real game data: by default as the stock game does,
    or with the bigger level description and pool of entities of a patched game. Human 1 of a human player: his
    footman (slot 0) and conjurer (1), an enemy archer (2) and farm (3), a footman of his on the march (4), an enemy
    grunt (5) and Medivh (6)."""
    state = _LEVEL + level
    tiles, flags, grid, fog, pool = state + 512, state + 8704, state + 16896, state + 33280, state + 41472
    effects = pool + 92 * slots
    data = bytearray(effects + 3800)
    data[:6] = b"test\0\x1a"
    data[0x28:0x2E] = b"War1" + version
    data[_LEVEL:_LEVEL + level] = build_level_info(objectives=b"destroy\nall").ljust(level, b"\0")
    struct.pack_into("<H", data, state + 6, 0x77)
    struct.pack_into("<4096H", data, tiles, *([0xF800 | 5] * 4096))
    struct.pack_into("<4096I", data, grid, *([_FREE] * 4096))
    struct.pack_into("<4096H", data, fog, *([0x0A0A] * 4096))
    for slot in range(slots):
        struct.pack_into("<H", data, pool + 92 * slot + 0x10, 1)
    for slot in range(100):
        data[effects + 38 * slot + 1] = 1
    struct.pack_into("<H", data, flags + 2 * (9 * 64 + 9), 0x80)  # a tree at (9,9)
    struct.pack_into("<H", data, flags + 2 * (9 * 64 + 10), 0x04)  # a road at (10,9)
    records = [unit(0, 0, 10, 10, 60), unit(10, 0, 12, 10, 40), unit(8, 1, 20, 20, 60), farm(1, 30, 30),
               unit(0, 0, 40, 40, 60, x1F=3), unit(1, 1, 22, 20, 60), unit(14, 0, 14, 10, 150)]
    for slot, record in enumerate(records):
        data[pool + 92 * slot:pool + 92 * slot + 92] = record
        kind, owner = record[0x1B], record[0x1E]
        x, y = struct.unpack_from("<HH", record, 0x0A)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)) if kind == 32 else ((0, 0),):
            cell = (y + dy) * 64 + x + dx
            struct.pack_into("<I", data, grid + 4 * cell, 92 * slot)
            mark = (0x200 | (0x1000 if owner == 0 else 0x800)) if kind == 32 else 0x100
            struct.pack_into("<H", data, flags + 2 * cell, mark)
    from war1edit.savegame import checksum
    struct.pack_into("<I", data, 0x20, checksum(data))
    return bytes(data)


@pytest.fixture
def fake_save():
    return build_fake_save()


@pytest.fixture
def fake_saves():
    """The builder itself, for the layouts of a patched game."""
    return build_fake_save

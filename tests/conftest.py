import struct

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


@pytest.fixture(autouse=True)
def english_after_each_test():
    yield
    from war1edit.i18n import set_language
    set_language("en")

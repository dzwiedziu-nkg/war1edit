import pytest

from war1edit.archive import Archive, ArchiveError, compress_literal, decompress


def test_decompress_backreference():
    assert decompress(bytes.fromhex("076162630000"), 6) == b"abcabc"


def test_decompress_overlapping_run():
    assert decompress(bytes.fromhex("01780020"), 6) == b"xxxxxx"


def test_literal_roundtrip():
    data = bytes(range(256)) * 3 + b"tail"
    assert decompress(compress_literal(data), len(data)) == data


def test_decompress_truncated():
    with pytest.raises(ArchiveError):
        decompress(b"\x07ab", 6)


def test_archive_roundtrip_and_put(make_archive):
    blob = make_archive([b"raw-entry", b"packed-entry", b""], packed={1})
    arc = Archive.from_bytes(blob)
    assert (len(arc), arc.get(0), arc.get(1), arc.get(2)) == (3, b"raw-entry", b"packed-entry", b"")
    assert arc.to_bytes() == blob
    untouched = arc.raw[0]
    arc.put(1, b"new")
    arc.put(0, b"NEW0")
    again = Archive.from_bytes(arc.to_bytes())
    assert again.get(1) == b"new" and again.raw[1][3] == 0x20  # storage flag kept
    assert again.get(0) == b"NEW0" and again.raw[0][3] == 0x00
    assert untouched != again.raw[0]


@pytest.mark.parametrize("blob", [
    b"",
    b"MZ\x90\x00" + bytes(100),
    b"\x18\0\0\0\xff\xff\0\0",  # more entries than the file can hold
    b"\x18\0\0\0\x02\0\0\0" + b"\x20\0\0\0\x10\0\0\0" + bytes(32),  # decreasing offsets
])
def test_rejects_garbage(blob):
    with pytest.raises(ArchiveError):
        Archive.from_bytes(blob)


def test_get_unknown_flag(make_archive):
    arc = Archive.from_bytes(make_archive([b"abc"]))
    arc.raw[0] = arc.raw[0][:3] + b"\x40" + arc.raw[0][4:]
    with pytest.raises(ArchiveError):
        arc.get(0)


def test_put_rejects_oversized(make_archive):
    arc = Archive.from_bytes(make_archive([b"abc"]))
    with pytest.raises(ArchiveError):
        arc.put(0, bytes(0x1000000))

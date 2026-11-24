"""DATA.WAR container: a table of offsets followed by entries.

Each entry starts with a 3-byte little-endian length of the decoded data and a
storage flag byte: 0x00 stored as-is, 0x20 LZ-compressed.
"""
import struct

MAGICS = (0x18, 0x19)
RAW, PACKED = 0x00, 0x20
MAX_SIZE = 0xFFFFFF


class ArchiveError(Exception):
    pass


def decompress(data: bytes, size: int) -> bytes:
    out = bytearray()
    ring = bytearray(4096)
    write = pos = 0

    def emit(byte):
        nonlocal write
        out.append(byte)
        ring[write] = byte
        write = (write + 1) & 0xFFF

    try:
        while len(out) < size:
            control = data[pos]
            pos += 1
            for _ in range(8):
                if control & 1:
                    emit(data[pos])
                    pos += 1
                else:
                    token = data[pos] | data[pos + 1] << 8
                    pos += 2
                    read = token & 0xFFF
                    for _ in range((token >> 12) + 3):
                        emit(ring[read])
                        read = (read + 1) & 0xFFF
                        if len(out) == size:
                            break
                if len(out) == size:
                    break
                control >>= 1
    except IndexError:
        raise ArchiveError("compressed data ends early") from None
    return bytes(out)


def compress_literal(data: bytes) -> bytes:
    # shortcut: literals only, 9/8 of the input size; write a real LZ matcher if file size ever matters
    return b"".join(b"\xff" + data[i:i + 8] for i in range(0, len(data), 8))


class Archive:
    def __init__(self, magic: int, kind: int, raw: list[bytes]):
        self.magic = magic
        self.kind = kind
        self.raw = raw  # entries exactly as stored: 4-byte header + payload, b"" when empty

    @classmethod
    def from_bytes(cls, blob: bytes) -> "Archive":
        if len(blob) < 8:
            raise ArchiveError("file is too short to be a DATA.WAR archive")
        magic, count, kind = struct.unpack_from("<IHH", blob)
        if magic not in MAGICS:
            raise ArchiveError(f"not a DATA.WAR archive (magic {magic:#x})")
        table_end = 8 + 4 * count
        if table_end > len(blob):
            raise ArchiveError("entry table is longer than the file")
        offsets = [*struct.unpack_from(f"<{count}I", blob, 8), len(blob)]
        raw = []
        for start, end in zip(offsets, offsets[1:]):
            if not table_end <= start <= end <= len(blob):
                raise ArchiveError(f"entry offset {start:#x} is out of order or outside the file")
            raw.append(blob[start:end])
        return cls(magic, kind, raw)

    def to_bytes(self) -> bytes:
        pos = 8 + 4 * len(self.raw)
        offsets = []
        for entry in self.raw:
            offsets.append(pos)
            pos += len(entry)
        return (struct.pack("<IHH", self.magic, len(self.raw), self.kind)
                + struct.pack(f"<{len(offsets)}I", *offsets) + b"".join(self.raw))

    def __len__(self) -> int:
        return len(self.raw)

    def _header(self, i: int) -> tuple[int, int]:
        entry = self.raw[i]
        if len(entry) < 4:
            raise ArchiveError(f"entry {i} is truncated")
        (head,) = struct.unpack_from("<I", entry)
        size, flag = head & MAX_SIZE, head >> 24
        if flag not in (RAW, PACKED):
            raise ArchiveError(f"entry {i} has unknown storage flag {flag:#x}")
        return size, flag

    def get(self, i: int) -> bytes:
        entry = self.raw[i]
        if not entry:
            return b""
        size, flag = self._header(i)
        if flag == PACKED:
            return decompress(entry[4:], size)
        if len(entry) - 4 < size:
            raise ArchiveError(f"entry {i} is shorter than its declared size")
        return entry[4:4 + size]

    def put(self, i: int, data: bytes) -> None:
        """Replaces an entry, keeping the storage flag the original entry had."""
        if len(data) > MAX_SIZE:
            raise ArchiveError(f"entry {i} would exceed {MAX_SIZE} bytes")
        flag = self._header(i)[1] if self.raw[i] else RAW
        body = compress_literal(data) if flag == PACKED else data
        self.raw[i] = struct.pack("<I", len(data) | flag << 24) + body

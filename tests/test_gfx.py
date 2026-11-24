import struct

import pytest
from PIL import Image

from war1edit.gfx import (FLAG_COLORS, PLAYER_COLORS, Assets, GfxError, decode_sprite, decode_tiles,
                          footprint, load_palette, render_flags, render_map, sprite_entry)
from war1edit.scenario import Scenario, Unit

WHITE_AT_1 = load_palette(bytes([0, 0, 0, 63, 63, 63]))


def test_palette_scaling():
    palette = load_palette(bytes([63, 0, 32]))
    assert palette[:3] == [255, 0, 130] and len(palette) == 768 and palette[3:] == [0] * 765
    assert load_palette(b"\x3f", base=bytes(3) + b"\x3f\x3f\x3f")[:6] == [255, 0, 0, 255, 255, 255]


def test_tile_flips():
    mini = bytearray(64)
    mini[1] = 1  # the only lit pixel: x=1, y=0
    mega = struct.pack("<4H", 0, 1, 2, 3)  # same block: plain, flipped vertically, horizontally, both
    (tile,) = decode_tiles(mega, bytes(mini), WHITE_AT_1)
    assert tile.size == (16, 16) and tile.mode == "RGB"
    lit = {(x, y) for x in range(16) for y in range(16) if tile.getpixel((x, y)) == (255, 255, 255)}
    assert lit == {(1, 0), (9, 7), (6, 8), (14, 15)}


def test_tile_block_outside_data():
    with pytest.raises(GfxError):
        decode_tiles(struct.pack("<4H", 0, 0, 0, 32), bytes(64), WHITE_AT_1)  # block 1 does not exist


def sprite_bytes(pixels=bytes([1, 0, 0, 1])):
    return struct.pack("<HBB", 1, 4, 4) + struct.pack("<4BI", 1, 1, 2, 2, 12) + pixels


def test_sprite():
    img = decode_sprite(sprite_bytes(), WHITE_AT_1)
    assert img.size == (4, 4) and img.mode == "RGBA"
    assert img.getpixel((1, 1)) == (255, 255, 255, 255) and img.getpixel((2, 2)) == (255, 255, 255, 255)
    assert img.getpixel((2, 1))[3] == 0 and img.getpixel((0, 0))[3] == 0


@pytest.mark.parametrize("data,frame", [(sprite_bytes(), 1), (sprite_bytes(b"\x01"), 0), (b"\x01", 0)])
def test_sprite_damaged(data, frame):
    with pytest.raises(GfxError):
        decode_sprite(data, WHITE_AT_1, frame)


def test_footprint_and_entries():
    size = lambda w, h: Image.new("RGBA", (w, h))
    assert footprint(40, size(64, 64)) == (3, 3) and footprint(32, size(48, 48)) == (2, 2)
    assert footprint(45, size(64, 48)) == (3, 2) and footprint(48, size(80, 80)) == (4, 4)
    assert footprint(0, size(48, 48)) == (1, 1)
    assert [sprite_entry(t) for t in (0, 15, 17, 18, 19, 21, 28, 32, 49, 50, 20)] \
        == [279, 294, 296, 296, 297, 298, 305, 307, 324, 325, None]


def fake_assets():
    red, green = Image.new("RGB", (16, 16), (255, 0, 0)), Image.new("RGB", (16, 16), (0, 255, 0))
    return Assets(tiles=[red, green], sprites={0: Image.new("RGBA", (32, 32), (255, 255, 255, 255))},
                  footprints={0: (1, 1)})


def test_render_map():
    s = Scenario.blank(117, 0, 1)
    s.tiles[0], s.tiles[1] = 0, 99  # 99: a tile the tileset does not have
    s.units.append(Unit(2, 2, 0, 1))
    img = render_map(s, fake_assets())
    assert img.size == (1024, 1024) and img.mode == "RGB"
    assert img.getpixel((5, 5)) == (255, 0, 0) and img.getpixel((40, 5)) == (0, 255, 0)
    assert img.getpixel((20, 5)) == (255, 0, 255)
    assert img.getpixel((2 * 16 - 7, 2 * 16 - 7)) == (255, 255, 255)  # 32px sprite centred on its cell
    assert img.getpixel((2 * 16 + 3, 2 * 16 + 3)) == PLAYER_COLORS[1]  # owner marker


def test_render_unknown_unit_is_still_visible():
    s = Scenario.blank(117, 0, 1)
    s.units.append(Unit(4, 4, 31, 2))  # no sprite for this type
    img = render_map(s, fake_assets())
    assert img.getpixel((4 * 16 + 3, 4 * 16 + 3)) == PLAYER_COLORS[2]


def test_render_flags():
    s = Scenario.blank(117, 0, 1)
    s.flags[0], s.flags[1] = 0x40, 0x1234
    img = render_flags(s)
    assert img.size == (1024, 1024) and img.mode == "RGBA"
    assert img.getpixel((8, 8))[:3] == FLAG_COLORS[0x40] and img.getpixel((8, 8))[3] > 0
    assert img.getpixel((24, 8))[3] > 0 and img.getpixel((40, 8))[3] == 0  # unknown value shown, free cell clear


def test_roads_and_walls_use_tileset_tiles():
    from war1edit.scenario import Segment
    tiles = [Image.new("RGB", (16, 16), (i, i, i)) for i in range(82)]  # tile number readable from its colour
    s = Scenario.blank(117, 0, 0)
    s.roads = [Segment(10, 10, 11, 10, 0), Segment(20, 20, 20, 20, 0)]  # a pair side by side, and a lone cell
    s.walls = [Segment(30, 30, 30, 31, 1)]                              # a pair one above the other

    def shown(tileset, x, y):
        image = render_map(s, Assets(tiles=tiles, sprites={}, footprints={}, tileset=tileset))
        return image.getpixel((x * 16 + 8, y * 16 + 8))[0]

    # forest: neighbour to the east -> 56, to the west -> 58, none -> 64; walls: south -> 21, north -> 11
    assert [shown(0, *c) for c in ((10, 10), (11, 10), (20, 20), (30, 30), (30, 31))] == [56, 58, 64, 21, 11]
    assert [shown(1, *c) for c in ((10, 10), (20, 20), (30, 30))] == [57, 65, 21]   # swamp
    assert [shown(2, *c) for c in ((10, 10), (20, 20), (30, 30))] == [81, 81, 66]   # dungeon

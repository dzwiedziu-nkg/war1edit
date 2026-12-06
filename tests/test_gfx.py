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


# --- a unit's frames as one picture to paint over, and back ---------------------------------------------------

RAINBOW = load_palette(bytes([0, 0, 0, 63, 0, 0, 0, 63, 0, 0, 0, 63, 63, 63, 63]))  # black, red, green, blue, white


def frames_of(data):
    from war1edit.gfx import sprite_size
    return [decode_sprite(data, RAINBOW, frame).tobytes() for frame in range(sprite_size(data)[0])]


def five_frames():
    from war1edit.gfx import encode_sprite
    blank = bytes(16)
    dot = lambda at, colour: blank[:at] + bytes([colour]) + blank[at + 1:]
    return encode_sprite([dot(5, 1), dot(10, 2), blank, bytes([3] * 16), dot(0, 4)], 4, 4)


def test_a_sprite_is_written_as_the_game_keeps_one_each_frame_cut_to_its_pixels():
    from war1edit.gfx import sprite_size
    data = five_frames()
    assert sprite_size(data) == (5, 4, 4)
    boxes = [struct.unpack_from("<4B", data, 4 + 8 * frame) for frame in range(5)]
    assert boxes == [(1, 1, 1, 1), (2, 2, 1, 1), (0, 0, 0, 0), (0, 0, 4, 4), (0, 0, 1, 1)]
    assert len(data) == 4 + 5 * 8 + 1 + 1 + 0 + 16 + 1
    assert decode_sprite(data, RAINBOW, 1).getpixel((2, 2)) == (0, 255, 0, 255)


def test_a_sheet_shows_every_frame_five_to_a_row_and_comes_back_as_the_same_sprite(tmp_path):
    from war1edit.gfx import sheet_sprite, sprite_sheet
    data = five_frames()
    sheet = sprite_sheet(data, RAINBOW)
    assert sheet.mode == "P" and sheet.size == (20, 4)
    assert sheet.getpixel((1, 1)) == 1 and sheet.getpixel((4 + 2, 2)) == 2 and sheet.getpixel((16, 0)) == 4
    sheet.save(tmp_path / "sheet.png")
    with Image.open(tmp_path / "sheet.png") as saved:
        assert sheet_sprite(saved, data, RAINBOW, {1, 2, 3, 4}) == data  # the very colours of the game: kept
        assert saved.convert("RGBA").getpixel((0, 0))[3] == 0  # and a painting program sees through colour 0


def test_a_sheet_painted_in_true_colour_takes_the_nearest_colours_a_unit_may_wear():
    from war1edit.gfx import sheet_sprite, sprite_sheet
    data = five_frames()
    painted = sprite_sheet(data, RAINBOW).convert("RGBA")
    painted.putpixel((0, 0), (250, 10, 5, 255))     # nearly red
    painted.putpixel((1, 0), (0, 0, 0, 255))        # black is a colour, not a hole: but 0 is not for a unit
    painted.putpixel((2, 0), (9, 9, 250, 40))       # barely there: a hole
    painted.putpixel((1, 1), (0, 250, 0, 255))      # green over the red dot; green may not be worn here
    back = sheet_sprite(painted, data, RAINBOW, {1, 3, 4})
    first = decode_sprite(back, RAINBOW, 0)
    assert first.getpixel((0, 0)) == (255, 0, 0, 255) and first.getpixel((2, 0))[3] == 0
    assert first.getpixel((1, 0))[3] == 255 and first.getpixel((1, 1)) != (0, 255, 0, 255)
    assert frames_of(back)[2:] == frames_of(data)[2:]  # the frames nobody painted on


@pytest.mark.parametrize("size", [(16, 4), (20, 8), (21, 4)])
def test_a_sheet_of_another_size_than_the_units_is_refused(size):
    from war1edit.gfx import sheet_sprite
    with pytest.raises(GfxError):
        sheet_sprite(Image.new("RGBA", size), five_frames(), RAINBOW, {1, 2, 3, 4})


def test_every_unit_a_custom_unit_can_be_made_from_goes_through_a_sheet_unchanged(game_archive):
    from war1edit import custom
    from war1edit.gfx import sheet_sprite, sprite_sheet, sprite_size, unit_colours
    from war1edit.scenario import SLOTS
    palette, steady = unit_colours(game_archive, game_archive.get(SLOTS[0]))
    # the team's colours yes; not the forest's green, a colour the game cycles, or one that differs by the player's race
    assert {176, 183, 200, 207} <= steady and not {0, 5, 0x72, 0x95, 0xE0} & steady and len(steady) == 128
    for donor in custom.DONORS:
        data = game_archive.get(sprite_entry(donor))
        sheet = sprite_sheet(data, palette)
        count, width, height = sprite_size(data)
        assert count % 5 == 0 and sheet.size == (5 * width, count // 5 * height)
        again = sheet_sprite(sheet, data, palette, steady)
        assert sprite_size(again) == sprite_size(data)
        assert all(decode_sprite(again, palette, frame).tobytes() == decode_sprite(data, palette, frame).tobytes()
                   for frame in range(count)), donor


def test_units_are_drawn_in_the_colours_the_game_shows_them_in(game_archive):
    # read off a picture of the running game: a footman's blue and a grunt's green there
    footman = Assets.load(game_archive, game_archive.get(117)).sprites
    colours = {kind: {colour for _, colour in footman[kind].convert("RGB").getcolors(65536)} for kind in (0, 1)}
    assert (8, 40, 154) in colours[0] and (4, 52, 158) not in colours[0]
    assert (73, 138, 20) in colours[1] and (77, 138, 28) not in colours[1]


def test_what_a_painting_program_made_see_through_in_a_sheet_is_a_hole(tmp_path):
    from war1edit.gfx import sheet_sprite, sprite_sheet
    data = five_frames()
    sheet = sprite_sheet(data, RAINBOW)
    sheet.info["transparency"] = bytes([0, 255, 0, 255, 255])  # colour 2 erased the way some programs do it
    sheet.save(tmp_path / "sheet.png")
    with Image.open(tmp_path / "sheet.png") as saved:
        assert saved.mode == "P" and saved.convert("RGBA").getpixel((4 + 2, 2))[3] == 0
        back = sheet_sprite(saved, data, RAINBOW, {1, 2, 3, 4})
    assert decode_sprite(back, RAINBOW, 1).getpixel((2, 2))[3] == 0  # the green dot of the second frame is gone
    assert decode_sprite(back, RAINBOW, 0).getpixel((1, 1)) == (255, 0, 0, 255)


def test_a_sheet_whose_colour_0_was_made_solid_keeps_those_pixels_as_a_colour(tmp_path):
    from war1edit.gfx import sheet_sprite, sprite_sheet
    data = five_frames()
    sheet = sprite_sheet(data, RAINBOW)
    sheet.info["transparency"] = bytes([255, 255, 255, 0, 255])  # black is paint here, and blue the hole
    sheet.save(tmp_path / "sheet.png")
    with Image.open(tmp_path / "sheet.png") as saved:
        back = sheet_sprite(saved, data, RAINBOW, {1, 2, 3, 4})
    assert decode_sprite(back, RAINBOW, 0).getpixel((0, 0))[3] == 255  # in the game colour 0 is always a hole
    assert decode_sprite(back, RAINBOW, 3).getpixel((0, 0))[3] == 0    # the frame that was all blue


def test_a_sheet_saved_without_its_see_through_mark_still_has_colour_0_for_the_hole(tmp_path):
    from war1edit.gfx import sheet_sprite, sprite_sheet
    data = five_frames()
    sheet = sprite_sheet(data, RAINBOW)
    del sheet.info["transparency"]  # some painting programs keep the palette and drop the mark
    sheet.save(tmp_path / "sheet.png")
    with Image.open(tmp_path / "sheet.png") as saved:
        assert saved.mode == "P" and "transparency" not in saved.info
        back = sheet_sprite(saved, data, RAINBOW, {1, 2, 3, 4})
    assert back == sheet_sprite(sprite_sheet(data, RAINBOW), data, RAINBOW, {1, 2, 3, 4})  # not a black box round it

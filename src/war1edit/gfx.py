"""Pictures decoded from the user's own game data: palettes, terrain tiles, unit sprites.

Nothing here is shipped with the editor; every image is built at run time from DATA.WAR.
"""
import contextlib
import struct
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageStat

from .archive import Archive, ArchiveError
from .level import LevelError, refs, tileset_of
from .scenario import GOLD_MINE, MAP, Scenario, expand

TILE = 16
SIZE = MAP * TILE
# A tileset defines the colours 0-127 only. The rest, the units' among them, the game takes from one of two
# entries by the race of the player: this one for a human, the next for an orc.
# shortcut: always the human player's; the orc player's differs in twenty colours (0x95, 0xD2, 0xE0-0xF1)
UNIT_PALETTE = 210
# The colours that look the same in forest, swamp and dungeon and for either race of the player, and that the game
# neither cycles nor repaints (Codex's measurements in the game, 2026-12-06), and the two bands it does repaint,
# shade for shade, for the other side: what a painted picture is matched to.
STEADY = frozenset((*range(0x55, 0x68), *range(0x7F, 0x95), *range(0x96, 0xB0), *range(0xB8, 0xC8), 0xD0, 0xD1,
                    *range(0xD3, 0xE0), *range(0xF2, 0x100)))
TEAM = frozenset((*range(0xB0, 0xB8), *range(0xC8, 0xD0)))
MISSING = (255, 0, 255)

PLAYER_COLORS = [(64, 160, 255), (255, 64, 64), (64, 220, 64), (255, 220, 0), (200, 200, 200)]
FLAG_COLORS = {0x80: (0, 200, 0), 0x40: (0, 120, 255), 0x10: (255, 140, 0), 0x20: (255, 0, 255), 0x0C: (255, 255, 0)}
UNKNOWN_FLAG_COLOR = (255, 255, 255)

UNIT_NAMES = {
    0: "Footman", 1: "Grunt", 2: "Peasant", 3: "Peon", 4: "Catapult (human)", 5: "Catapult (orc)",
    6: "Knight", 7: "Raider", 8: "Archer", 9: "Spearman", 10: "Conjurer", 11: "Warlock",
    12: "Cleric", 13: "Necrolyte", 14: "Medivh", 15: "Lothar", 16: "Wounded", 17: "Griselda",
    18: "Garona", 19: "Ogre", 21: "Spider", 22: "Slime", 23: "Fire Elemental", 24: "Scorpion",
    25: "Brigand", 27: "Skeleton", 28: "Daemon",
    32: "Farm (human)", 33: "Farm (orc)", 34: "Barracks (human)", 35: "Barracks (orc)",
    36: "Church", 37: "Temple", 38: "Tower (human)", 39: "Tower (orc)",
    40: "Town Hall (human)", 41: "Town Hall (orc)", 42: "Lumber Mill (human)", 43: "Lumber Mill (orc)",
    44: "Stable", 45: "Kennel", 46: "Blacksmith (human)", 47: "Blacksmith (orc)",
    48: "Stormwind Keep", 49: "Blackrock Spire", GOLD_MINE: "Gold Mine",
}
_UNIT_SPRITES = {16: 295, 17: 296, 18: 296, 19: 297, 21: 298, 22: 299, 23: 300, 24: 301, 25: 302, 26: 303, 27: 304,
                 28: 305, 31: 306}  # 26 and 31 are summoned only, never placed: here for a custom unit's look
_custom: set[int] = set()  # the unit types set_custom has named
_own: dict[int, bytes] = {}  # and the pictures of those that have one of their own, as the game keeps a sprite
FIRST_BUILDING = 32

# Tile drawn for a road or wall cell, per tileset (forest, swamp, dungeon), indexed by which
# neighbours hold the same thing: north 1, west 2, south 4, east 8. Tables from war1gus' war1tool.
ROAD_TILES = ([64, 59, 58, 62, 57, 61, 70, 65, 56, 60, 68, 64, 67, 63, 69, 66],
              [65, 60, 59, 63, 58, 62, 71, 66, 57, 61, 69, 65, 68, 64, 70, 67], [81] * 16)
WALL_TILES = ([16, 11, 18, 12, 21, 21, 20, 15, 18, 10, 18, 14, 17, 13, 19, 16],
              [16, 11, 18, 12, 21, 21, 20, 15, 18, 10, 18, 14, 17, 13, 19, 16], [66] * 16)


# Scenery worth finding quickly, per tileset: stones, bushes, craters, the signpost; chests, barrels, bones,
# furniture. Picked by eye from the tilesets -- nothing in the game data marks a tile as decoration.
DECORATIONS = (
    (95, 199, 200, 202, 219, 221, 222, 223, 242, 246, 247, 248, 249, 250, 251),
    (96, 118, 119, 120, 121, 132, 133, 134, 135, 136, 137, 145, 146, 156, 157, 169, 170, 171, 179),
    (73, 74, 90, 91, 92, 93, 100, 101, 112, 132, 133, 134, 135, 155, 156, 157, 158, 177, 178, 179, 199, 201, 202,
     203, 211, 212, 238, 239, 253, 262, 263, 286, 287, 264, 265, 269, 270, 274, 275, 276, 277, 278, 279, 280, 281,
     282, 283, 284, 285, 288, 289, 291, 292, 293, 294, 302, 303),
)


class GfxError(Exception):
    pass


def brightness(tile: Image.Image) -> float:
    return ImageStat.Stat(tile.convert("L")).mean[0]


def special_look(tile: Image.Image) -> str | None:
    """Grey stones are "paved", red cloth is "carpet": grounds known for what they are, not for how bright they are."""
    r, g, b = ImageStat.Stat(tile).mean
    return "paved" if max(r, g, b) - min(r, g, b) < 15 else "carpet" if r > 2.5 * max(g, b) else None


def load_palette(data: bytes, base: bytes = b"") -> list[int]:
    """768 RGB values 0-255 from 6-bit VGA data; colours `data` does not define come from `base`."""
    raw = bytearray(base[:768].ljust(768, b"\0"))
    raw[:len(data[:768])] = data[:768]
    return [((c & 63) << 2) | ((c & 63) >> 4) for c in raw]


def decode_tiles(mega: bytes, mini: bytes, palette: list[int]) -> list[Image.Image]:
    """16x16 tiles; each is four 8x8 blocks, a reference's low bits flip it (1 vertically, 2 horizontally)."""
    tiles = []
    for t in range(len(mega) // 8):
        pixels = bytearray(TILE * TILE)
        for quad, ref in enumerate(struct.unpack_from("<4H", mega, t * 8)):
            start = (ref & 0xFFFC) << 1
            block = mini[start:start + 64]
            if len(block) != 64:
                raise GfxError(f"tile {t} refers to pixels outside the tileset")
            for y in range(8):
                source = (7 - y if ref & 1 else y) * 8
                row = block[source:source + 8]
                at = ((quad // 2) * 8 + y) * TILE + (quad % 2) * 8
                pixels[at:at + 8] = row[::-1] if ref & 2 else row
        image = Image.frombytes("P", (TILE, TILE), bytes(pixels))
        image.putpalette(palette)
        tiles.append(image.convert("RGB"))
    return tiles


def sprite_size(data: bytes) -> tuple[int, int, int]:
    """How many frames a sprite has, and the width and height of the canvas they are drawn on."""
    try:
        return struct.unpack_from("<HBB", data)
    except struct.error:
        raise GfxError("sprite data is cut short") from None


def _canvas(data: bytes, frame: int) -> Image.Image:
    """One frame on the sprite's full canvas, as the numbers of its colours."""
    count, max_w, max_h = sprite_size(data)
    try:
        if not 0 <= frame < count:
            raise GfxError(f"sprite has no frame {frame}")
        x, y, w, h, start = struct.unpack_from("<4BI", data, 4 + 8 * frame)
    except struct.error:
        raise GfxError("sprite data is cut short") from None
    if start & 0x80000000:  # the format's way of saying "256 pixels wider"
        start &= 0x7FFFFFFF
        w += 256
    pixels = data[start:start + w * h]
    if len(pixels) != w * h:
        raise GfxError("sprite frame lies outside its data")
    canvas = Image.new("P", (max_w, max_h), 0)
    if w and h:
        canvas.paste(Image.frombytes("P", (w, h), pixels), (x, y))
    return canvas


def decode_sprite(data: bytes, palette: list[int], frame: int = 0) -> Image.Image:
    """One frame on the sprite's full canvas, colour 0 transparent."""
    canvas = _canvas(data, frame)
    canvas.putpalette(palette)
    image = canvas.convert("RGBA")
    image.putalpha(canvas.point([0] + [255] * 255, "L"))
    return image


def encode_sprite(frames: list[bytes], width: int, height: int) -> bytes:
    """A sprite as the game keeps one. Each of `frames` is a whole canvas of colour numbers, row after row; it
    is kept cut down to the box of its pixels that are not 0, the transparent colour."""
    table, pixels, start = [], [], 4 + 8 * len(frames)
    for frame in frames:
        image = Image.frombytes("L", (width, height), frame)
        left, top, right, bottom = image.getbbox() or (0, 0, 0, 0)
        table.append(struct.pack("<4BI", left, top, right - left, bottom - top, start))
        pixels.append(image.crop((left, top, right, bottom)).tobytes())
        start += len(pixels[-1])
    return struct.pack("<HBB", len(frames), width, height) + b"".join(table) + b"".join(pixels)


SHEET_COLUMNS = 5  # a unit's frames come five to a pose: one for each way it faces, the other three are mirrored


def _sheet_size(data: bytes) -> tuple[int, int]:
    count, width, height = sprite_size(data)
    return SHEET_COLUMNS * width, -(-count // SHEET_COLUMNS) * height


def sprite_sheet(data: bytes, palette: list[int]) -> Image.Image:
    """Every frame of a sprite in one picture to paint over, five to a row, in the game's own 256 colours, colour
    0 see-through: saved as it is, a painting program that keeps the palette keeps the very colours."""
    _, width, height = sprite_size(data)
    sheet = Image.new("P", _sheet_size(data), 0)
    sheet.putpalette(palette)
    sheet.info["transparency"] = 0
    for frame in range(sprite_size(data)[0]):
        sheet.paste(_canvas(data, frame), (frame % SHEET_COLUMNS * width, frame // SHEET_COLUMNS * height))
    return sheet


def sheet_sprite(sheet: Image.Image, like: bytes, palette: list[int], steady: set[int]) -> bytes:
    """The sprite painted on a sheet of the sprite `like`: as many frames on as big a canvas. A sheet that still
    has the game's palette gives its colour numbers as they are; any other picture gets, pixel by pixel, the
    nearest of the `steady` colours, and nothing where it is more than half transparent."""
    count, width, height = sprite_size(like)
    if sheet.size != _sheet_size(like):
        raise GfxError("the sheet is {}×{} pixels, not {}×{}".format(*sheet.size, *_sheet_size(like)))
    own = sheet.getpalette() if sheet.mode == "P" else None
    clear = sheet.info.get("transparency", 0)  # one colour number, or how solid each one is
    solid = bytes(clear).ljust(256, b"\xff") if isinstance(clear, bytes) else bytes(255 * (i != clear) for i in range(256))
    # the numbers go as they are only where colour 0 is the hole it always is in the game
    if own and own == palette[:len(own)] and solid[0] < 128:
        numbers = sheet.tobytes().translate(bytes(i if solid[i] >= 128 else 0 for i in range(256)))
    else:
        nearest: dict[tuple, int] = {}
        colours = [(i, palette[3 * i:3 * i + 3]) for i in sorted(steady)]
        raw = sheet.convert("RGBA").tobytes()
        for pixel in set(pixels := [raw[at:at + 4] for at in range(0, len(raw), 4)]):
            nearest[pixel] = 0 if pixel[3] < 128 else min(
                colours, key=lambda c: sum((a - b) ** 2 for a, b in zip(c[1], pixel)))[0]
        numbers = bytes(nearest[pixel] for pixel in pixels)
    whole = Image.frombytes("L", sheet.size, numbers)
    return encode_sprite([whole.crop((x, y, x + width, y + height)).tobytes()
                          for y in range(0, sheet.height, height) for x in range(0, sheet.width, width)][:count],
                         width, height)


def mission_palette(arc: Archive, info: bytes) -> list[int]:
    """The colours of the mission with this level description."""
    return load_palette(arc.get(refs(info).palette), bytes(384) + arc.get(UNIT_PALETTE))


def unit_colours(arc: Archive, info: bytes) -> tuple[list[int], frozenset[int]]:
    """The palette of a mission to show a unit's picture in, and the colours a painted picture is matched to."""
    try:
        return mission_palette(arc, info), STEADY | TEAM
    except (ArchiveError, LevelError, IndexError) as e:
        raise GfxError(f"cannot read graphics from the game data: {e}") from None


def set_custom(units: dict[int, tuple[str, int, bytes | None]]) -> None:
    """Makes the custom units of the game at hand known to the editor: for each type its name, the unit it is
    made from and the picture of its own, if it has one (else it is drawn as its donor). Types named before and
    not now are forgotten."""
    for kind in [kind for kind in _custom if kind not in units]:
        _custom.discard(kind)
        del UNIT_NAMES[kind], _UNIT_SPRITES[kind]
    _own.clear()
    for kind, (name, donor, sprite) in units.items():
        _custom.add(kind)
        UNIT_NAMES[kind], _UNIT_SPRITES[kind] = name, sprite_entry(donor)
        if sprite:
            _own[kind] = sprite


def sprite_entry(unit_type: int) -> int | None:
    """Archive entry holding the picture of a unit type, if the editor knows one."""
    if 0 <= unit_type <= 15:
        return 279 + unit_type
    if FIRST_BUILDING <= unit_type <= 49:
        return 307 + unit_type - FIRST_BUILDING
    if unit_type == GOLD_MINE:
        return 325
    return _UNIT_SPRITES.get(unit_type)


def footprint(unit_type: int, sprite: Image.Image) -> tuple[int, int]:
    """Cells a unit occupies. Building sprites carry an 8-pixel margin around the cells they stand on."""
    if FIRST_BUILDING <= unit_type <= GOLD_MINE:
        return (sprite.width - TILE) // TILE, (sprite.height - TILE) // TILE
    return 1, 1


@dataclass
class Assets:
    tiles: list[Image.Image]
    sprites: dict[int, Image.Image]            # unit type -> picture
    footprints: dict[int, tuple[int, int]]     # unit type -> cells occupied
    tileset: int = 0                           # 0 forest, 1 swamp, 2 dungeon

    @classmethod
    def load(cls, arc: Archive, info: bytes) -> "Assets":
        """Graphics for the tileset that the level description `info` uses."""
        try:
            r, tileset = refs(info), tileset_of(info)
            palette = mission_palette(arc, info)
            tiles = decode_tiles(arc.get(r.tileset), arc.get(r.tiles), palette)
            sprites = {kind: decode_sprite(arc.get(sprite_entry(kind)), palette) for kind in UNIT_NAMES}
            for kind, sprite in _own.items():
                with contextlib.suppress(GfxError):  # a picture that cannot be read: drawn as the donor
                    sprites[kind] = decode_sprite(sprite, palette)
        except (ArchiveError, LevelError, IndexError) as e:
            raise GfxError(f"cannot read graphics from the game data: {e}") from None
        footprints = {kind: footprint(kind, image) for kind, image in sprites.items()}
        return cls(tiles, sprites, footprints, tileset)


def render_map(s: Scenario, a: Assets) -> Image.Image:
    image = Image.new("RGB", (SIZE, SIZE), MISSING)
    for cell, tile in enumerate(s.tiles):
        if tile < len(a.tiles):
            image.paste(a.tiles[tile], (cell % MAP * TILE, cell // MAP * TILE))
    for segments, table in ((s.roads, ROAD_TILES[a.tileset]), (s.walls, WALL_TILES[a.tileset])):
        cells = expand(segments)
        for x, y in cells:
            joined = (((x, y - 1) in cells) | ((x - 1, y) in cells) << 1
                      | ((x, y + 1) in cells) << 2 | ((x + 1, y) in cells) << 3)
            if table[joined] < len(a.tiles):
                image.paste(a.tiles[table[joined]], (x * TILE, y * TILE))
    draw = ImageDraw.Draw(image)
    for u in s.units:
        x, y = u.x * TILE, u.y * TILE
        sprite = a.sprites.get(u.type)
        if sprite:
            w, h = a.footprints[u.type]
            image.paste(sprite, (x - (sprite.width - w * TILE) // 2, y - (sprite.height - h * TILE) // 2), sprite)
        else:
            draw.rectangle((x, y, x + TILE - 1, y + TILE - 1), outline=MISSING)
        draw.rectangle((x + 1, y + 1, x + 5, y + 5), fill=PLAYER_COLORS[u.player], outline=(0, 0, 0))
    return image


def render_flags(s: Scenario) -> Image.Image:
    """Translucent passability overlay: one colour per value, free cells clear."""
    small = Image.new("RGBA", (MAP, MAP), (0, 0, 0, 0))
    small.putdata([(*FLAG_COLORS.get(flag, UNKNOWN_FLAG_COLOR), 110) if flag else (0, 0, 0, 0) for flag in s.flags])
    return small.resize((SIZE, SIZE), Image.Resampling.NEAREST)

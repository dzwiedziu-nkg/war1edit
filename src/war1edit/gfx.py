"""Pictures decoded from the user's own game data: palettes, terrain tiles, unit sprites.

Nothing here is shipped with the editor; every image is built at run time from DATA.WAR.
"""
import struct
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageStat

from .archive import Archive, ArchiveError
from .level import LevelError, refs, tileset_of
from .scenario import GOLD_MINE, MAP, Scenario, expand

TILE = 16
SIZE = MAP * TILE
SHARED_PALETTE = 217  # tilesets define colours 0-127 only; the rest come from this full palette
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


def decode_sprite(data: bytes, palette: list[int], frame: int = 0) -> Image.Image:
    """One frame on the sprite's full canvas, colour 0 transparent."""
    try:
        count, max_w, max_h = struct.unpack_from("<HBB", data)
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
    canvas.putpalette(palette)
    image = canvas.convert("RGBA")
    image.putalpha(canvas.point([0] + [255] * 255, "L"))
    return image


def set_custom(units: dict[int, tuple[str, int]]) -> None:
    """Makes the custom units of the game at hand known to the editor: for each type its name and the unit it is
    made from, whose picture it is drawn with. Types named before and not now are forgotten."""
    for kind in [kind for kind in _custom if kind not in units]:
        _custom.discard(kind)
        del UNIT_NAMES[kind], _UNIT_SPRITES[kind]
    for kind, (name, donor) in units.items():
        _custom.add(kind)
        UNIT_NAMES[kind], _UNIT_SPRITES[kind] = name, sprite_entry(donor)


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
            palette = load_palette(arc.get(r.palette), arc.get(SHARED_PALETTE))
            tiles = decode_tiles(arc.get(r.tileset), arc.get(r.tiles), palette)
            sprites = {kind: decode_sprite(arc.get(sprite_entry(kind)), palette) for kind in UNIT_NAMES}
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

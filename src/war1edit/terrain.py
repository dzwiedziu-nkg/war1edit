"""Smart terrain painting: shores, grass shades, wood edges, paths and bridges chosen the way the original maps do it.

Nothing here is written down per tileset. Everything is learned from the levels of the
user's own game:

* Grounds (land, water, lighter and darker grass). Every tile has four corners, each of one
  ground, and neighbouring tiles agree about the corners they share. Which corner of which
  tile is what is worked out from that agreement. Painting a ground changes corners; tiles follow.
  Grounds form a tree: water and most grass shades border plain land, but a shade may also
  exist only inside another shade; the brush lays the grounds in between by itself.
* Woods. A tree tile depends on which of the eight neighbouring cells hold trees.
* Paths. A piece of path leaves its cell by two sides, a junction by three; which piece depends on
  where the path goes on.
* Bridges. Three cells wide, with two fixed lines at each end and a middle that stretches.
* Caves. Where the maps hold solid rock instead of woods, a rock tile depends on which of the eight
  neighbouring cells are open, and so does the floor at the foot of a rock wall.

The one thing written down is where the burnt ground of ruins sits in a tileset: no original map uses it.
"""
import random
from collections import Counter, deque
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field, replace

from PIL import Image

from .dungeon import DungeonMirror
from .scenario import MAP, Scenario

LAND, WATER = 0, 1    # grounds; further ones (grass shades) are numbered from 2
WATER_FLAG, FOREST_FLAG, BRIDGE_FLAG = 0x40, 0x80, 0x10
ALL_LAND, ALL_WATER = (LAND,) * 4, (WATER,) * 4
ORTHOGONAL = ((0, -1), (-1, 0), (1, 0), (0, 1))
# a vertex is shared by four cells; each sees it as a different corner (0 TL, 1 TR, 2 BL, 3 BR)
AROUND_VERTEX = ((-1, -1, 3), (0, -1, 2), (-1, 0, 1), (0, 0, 0))
N, W, S, E, NW, NE, SW, SE = 1, 2, 4, 8, 16, 32, 64, 128
SIDES = ((0, -1, N), (-1, 0, W), (0, 1, S), (1, 0, E))
MIN_MEETINGS = 3      # corners seen together this often are the same thing; fewer is a mapper's slip
FOREST_TRUST = 0.9    # share of the original tree cells the neighbour rule must explain to be offered
BRIDGE_END = 2        # lines that make up each end of a bridge
BRIDGE_WIDTH = 3
GROUND_COMMON = 40    # a ground's everyday tile occurs at least this often ...
GROUND_OWN_SIDES = 0.3  # ... and has its own kind beside it, on every side, at least this often
GROUND_MUTUAL = 0.15  # two tiles are textures of one ground if each lies beside the other this often
BORDER_SHAPES = 7     # of the 8 edge and outer-corner tiles a ground needs towards the ground around it
PATH_COMMON = 6       # a path piece occurs at least this often ...
PATH_LINK = 0.3       # ... and on the sides it leaves by, plain land lies beside it more rarely than this
PATH_JOINED = 3       # ... and it leaves by a side if, at least one time in this many, a path leads in from there
PATH_PIECES = (W | E, N | S, N | W, N | E, S | W, S | E)
OPPOSITE = {N: S, S: N, W: E, E: W}
AROUND = ((0, -1), (-1, 0), (0, 1), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1))  # in the order of the masks' bits
ROCK_SOLID = 0.95     # share of a rock tile's cells that lie in rock at least two cells thick (thin walls are stone)
FOOT_OF_ROCK = 0.9    # share of a floor tile's cells that lie beside rock, for it to belong to the rock wall
FOOT_COMMON = 3
FOOT_SHARE = 0.1      # share of the open cells touching rock that such tiles must cover for the rock to be a cave
USUAL_SEEN, USUAL_SHARE = 3, 0.15  # a wall tile is seen this often, and this large a part of the time, in some surroundings
# First of the nine tiles of burnt ground per tileset (forest, swamp, dungeon), in reading order:
# NW corner, N edge, NE corner, W edge, middle, E edge, SW corner, S edge, SE corner.
RUIN_TILES = (41, 42, None)
RUIN_SIZES = ((2, 2), (2, 3), (3, 2), (3, 3), (4, 4))


def _inside(x: int, y: int) -> bool:
    return 0 <= x < MAP and 0 <= y < MAP


def _top(counter: Counter) -> int:
    return counter.most_common(1)[0][0]


def _stretch(middle: list, count: int) -> list | None:
    """`count` middle lines of a bridge: the original middle repeated at its start or cut in its centre."""
    if count == 0:
        return []
    if not middle:
        return None
    if count >= len(middle):
        return [middle[0]] * (count - len(middle)) + middle
    return middle[:count - count // 2] + middle[len(middle) - count // 2:]


@dataclass
class Terrain:
    land: int                                             # the everyday land tile
    water: int | None = None                              # the everyday water tile
    corners: dict[int, tuple] = field(default_factory=dict)       # tile -> ground at TL, TR, BL, BR
    grounds: dict[int, int] = field(default_factory=dict)         # ground -> its everyday tile
    inside: dict[int, int] = field(default_factory=dict)          # ground -> the ground it lies in (water: land)
    land_tiles: set[int] = field(default_factory=set)             # textures of plain land
    textures: dict[int, list[int]] = field(default_factory=dict)  # ground -> the tiles that draw it, everyday one first
    joins: Counter = field(default_factory=Counter)               # (texture, tile beside it, side) -> times seen
    plain: dict[tuple, Counter] = field(default_factory=dict)     # corners -> tiles the originals use
    context: dict[tuple, Counter] = field(default_factory=dict)   # (corners, 4 neighbours' corners) -> tiles
    forest: dict[int, int] = field(default_factory=dict)          # neighbour mask -> tree tile
    forest_rough: dict[int, int] = field(default_factory=dict)    # the same by the 4 orthogonal neighbours only
    paths: dict[int, int] = field(default_factory=dict)           # sides the path goes on by -> piece
    path_links: dict[int, int] = field(default_factory=dict)      # path piece -> sides it leaves by
    bridges: dict[bool, list[tuple]] = field(default_factory=dict)  # horizontal? -> lines along the bridge
    rock: dict[int, int] = field(default_factory=dict)            # open neighbours -> rock tile (0: solid rock)
    rock_rough: dict[int, int] = field(default_factory=dict)      # the same by the 4 orthogonal neighbours only
    rock_tiles: set[int] = field(default_factory=set)             # tiles of cave rock, as opposed to built walls
    foot: dict[tuple, int] = field(default_factory=dict)          # (rock neighbours[, tile to the north]) -> floor tile
    foot_tiles: set[int] = field(default_factory=set)             # floor tiles that are part of a rock wall
    ruins: int | None = None                                      # first of the nine tiles of burnt ground
    usual_flag: dict[int, int] = field(default_factory=dict)      # tile -> the passability it usually has
    dungeon_maps: list[list[int]] = field(default_factory=list, repr=False)
    dungeon_mirror: DungeonMirror | None = field(default=None, repr=False, compare=False)

    @property
    def kinds(self) -> tuple[str, ...]:
        offered = ["land"]
        if self.water is not None:
            offered.append("water")
        offered += [f"ground:{self.grounds[ground]}" for ground in sorted(self.inside) if ground != WATER]
        if self.forest:
            offered.append("forest")
        if self.paths:
            offered.append("path")
        if self.bridges:
            offered.append("bridge")
        if self.rock:
            offered.append("rock")
        if self.ruins is not None:
            offered += [f"ruin:{w}x{h}" for w, h in RUIN_SIZES]
        return tuple(offered)

    # ---- learning ----------------------------------------------------------------------------

    @classmethod
    def learn(cls, levels: list[Scenario]) -> "Terrain":
        """Works the rules out from original levels that all use one tileset."""
        flags: dict[int, Counter] = {}
        for s in levels:
            for tile, flag in zip(s.tiles, s.flags):
                flags.setdefault(tile, Counter())[flag] += 1
        usual = {tile: _top(seen) for tile, seen in flags.items()}

        def commonest(flag):
            found = Counter(tile for s in levels for tile, f in zip(s.tiles, s.flags) if f == flag)
            return _top(found) if found else None

        t = cls(land=commonest(0) if commonest(0) is not None else _top(Counter(levels[0].tiles)), usual_flag=usual)
        t.land_tiles = {t.land}
        t.ruins = RUIN_TILES[levels[0].tileset] if levels[0].tileset < len(RUIN_TILES) else None
        t._learn_water(levels, commonest(WATER_FLAG))
        t._learn_shades(levels)
        t._learn_cave(levels)
        if not t.rock:
            t._learn_forest(levels)
        t._learn_shapes(levels)
        if t.forest and t.corners:
            # Trees are a layer of their own, standing on land: in the original maps no corner of a
            # tree cell is ever water. Saying so outright keeps the brush from mistaking woods for decoration.
            t.corners.update({tile: ALL_LAND for tile, flag in usual.items() if flag == FOREST_FLAG})
        t._learn_paths(levels)
        t._learn_bridges(levels)
        if levels[0].tileset == 2:
            t.dungeon_maps = [s.tiles.copy() for s in levels]
        if t.ruins is not None and t.corners:
            # Burnt ground lies on plain land. Saying so lets a ground painted beside it nibble at the ruin
            # with a proper border, instead of stopping dead at its edge.
            t.corners.update({t.ruins + part: ALL_LAND for part in range(9)})
        return t

    def _learn_water(self, levels: list[Scenario], water: int | None) -> None:
        if water is None:
            if not any(WATER_FLAG in s.flags for s in levels):  # a dry world: every open tile is ground of some sort
                self.corners = {tile: ALL_LAND for tile, flag in self.usual_flag.items() if flag == 0}
                self.grounds = {LAND: self.land}
            return
        meetings: Counter = Counter()
        for s in levels:
            for vy in range(1, MAP):
                for vx in range(1, MAP):
                    seen = [(s.tiles[(vy + dy) * MAP + vx + dx], corner) for dx, dy, corner in AROUND_VERTEX
                            if s.flags[(vy + dy) * MAP + vx + dx] in (0, WATER_FLAG)]
                    for i, a in enumerate(seen):
                        for b in seen[i + 1:]:
                            if a != b:
                                meetings[min(a, b), max(a, b)] += 1
        group: dict = {}

        def find(node):
            group.setdefault(node, node)
            while group[node] != node:
                group[node] = group[group[node]]
                node = group[node]
            return node

        for (a, b), count in meetings.items():
            if count >= MIN_MEETINGS:
                group[find(a)] = find(b)
        kind = {find((self.land, 0)): LAND, find((water, 0)): WATER}
        if len(kind) < 2:
            return  # land and water corners cannot be told apart here: no smart water for this tileset
        for tile, flag in self.usual_flag.items():
            if flag in (0, WATER_FLAG):
                # whatever is not water is dry ground of some sort; which sort is worked out afterwards
                self.corners[tile] = tuple(WATER if kind.get(find((tile, corner))) == WATER else LAND
                                           for corner in range(4))
        if self.corners.get(self.land) != ALL_LAND or self.corners.get(water) != ALL_WATER:
            self.corners.clear()
            return
        self.water = water
        self.grounds = {LAND: self.land, WATER: water}
        self.inside = {WATER: LAND}

    def _on_land(self, s: Scenario, x: int, y: int) -> bool:
        """An open cell whose tile has land at all four corners (as far as land and water go)."""
        return _inside(x, y) and s.flags[y * MAP + x] == 0 and self.corners.get(s.tiles[y * MAP + x]) == ALL_LAND

    def _learn_shades(self, levels: list[Scenario]) -> None:
        """Splits land into its grounds: plain land and the lighter or darker patches lying in it."""
        if not self.corners:
            return
        use: Counter = Counter()
        slots: Counter = Counter()    # (tile, side) -> neighbours seen there
        beside: Counter = Counter()   # (tile, other tile, side)
        meet: dict = {}               # corner -> corners it shares a vertex with
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    if self._on_land(s, x, y):
                        tile = s.tiles[y * MAP + x]
                        use[tile] += 1
                        for side, (dx, dy) in enumerate(ORTHOGONAL):
                            if self._on_land(s, x + dx, y + dy):
                                slots[tile, side] += 1
                                beside[tile, s.tiles[(y + dy) * MAP + x + dx], side] += 1
            for vy in range(1, MAP):
                for vx in range(1, MAP):
                    seen = [(s.tiles[(vy + dy) * MAP + vx + dx], corner) for dx, dy, corner in AROUND_VERTEX
                            if self._on_land(s, vx + dx, vy + dy)]
                    for a in seen:
                        for b in seen:
                            if a != b:
                                meet.setdefault(a, Counter())[b] += 1

        def together(a, b):
            return sum(beside[a, b, side] for side in range(4)) >= GROUND_MUTUAL * sum(slots[a, side] for side in range(4))

        common = [tile for tile in use if use[tile] >= GROUND_COMMON]
        group = {tile: tile for tile in common}

        def find(tile):
            while group[tile] != tile:
                group[tile] = group[group[tile]]
                tile = group[tile]
            return tile

        for a in common:
            for b in common:
                if a < b and together(a, b) and together(b, a):
                    group[find(a)] = find(b)
        textures: dict[int, list[int]] = {}
        for tile in common:
            textures.setdefault(find(tile), []).append(tile)
        found = []
        for tiles in textures.values():
            # a ground has its own kind on every side; a border piece has it on one side only
            own = min(sum(beside[a, b, side] for a in tiles for b in tiles) / max(1, sum(slots[a, side] for a in tiles))
                      for side in range(4))
            if own >= GROUND_OWN_SIDES:
                found.append(sorted(tiles, key=lambda tile: (-use[tile], tile)))
        self.land_tiles = set(next((tiles for tiles in found if self.land in tiles), [self.land]))
        shades = sorted((tiles for tiles in found if self.land not in tiles), key=lambda tiles: tiles[0])
        ground = {(tile, corner): LAND for tile in self.land_tiles for corner in range(4)}
        for number, tiles in enumerate(shades, start=2):
            ground.update({(tile, corner): number for tile in tiles for corner in range(4)})
        for _ in range(4):  # every other corner is what it mostly meets; let that spread from the plain tiles
            new = {}
            for node, others in meet.items():
                if node not in ground:
                    votes = Counter()
                    for other, count in others.items():
                        if other in ground:
                            votes[ground[other]] += count
                    if votes and max(votes.values()) >= 2:
                        new[node] = min(votes, key=lambda g: (-votes[g], g))
            if not new:
                break
            ground.update(new)
        refined = {tile: tuple(ground.get((tile, corner), LAND) for corner in range(4)) for tile in use}
        shapes = set(refined.values())

        def border(inner, outer):  # how many of the 8 edge and outer-corner tiles exist between two grounds
            o, i = outer, inner
            return sum(shape in shapes for shape in ((o, o, o, i), (o, o, i, o), (o, i, o, o), (i, o, o, o),
                                                     (o, o, i, i), (i, i, o, o), (o, i, o, i), (i, o, i, o)))

        lies_in = {}
        for number in range(2, 2 + len(shades)):
            best = max((LAND, *range(2, 2 + len(shades))), key=lambda outer: (outer != number) * border(number, outer))
            if best != number and border(number, best) >= BORDER_SHAPES:
                lies_in[number] = best
        kept = {number for number in lies_in if self._reaches_land(number, lies_in)}
        for tile, shape in refined.items():
            if set(shape) <= kept | {LAND}:
                self.corners[tile] = shape
            elif set(shape) & kept:
                del self.corners[tile]  # mixes a ground the brush offers with one it cannot handle: hands off
            # otherwise it stays what it was: land, as far as the brush is concerned
        for number in kept:
            self.grounds[number] = shades[number - 2][0]
            self.inside[number] = lies_in[number]
        self.textures = {LAND: sorted(self.land_tiles, key=lambda tile: (tile != self.land, -use[tile], tile))}
        self.textures.update({number: list(shades[number - 2]) for number in kept})
        self._learn_textures(levels)

    def _learn_textures(self, levels: list[Scenario]) -> None:
        """Completes the textures of each ground and counts what lies beside each of them in the originals."""
        beside: Counter = Counter()  # (tile, tile beside it, side); None stands for any tile, any side
        for s in levels:
            for i, tile in enumerate(s.tiles):
                beside[tile, None, None] += 1
                for side, (dx, dy) in enumerate(ORTHOGONAL):
                    if _inside(i % MAP + dx, i // MAP + dy):
                        beside[tile, s.tiles[i + dy * MAP + dx], side] += 1
                        beside[tile, None, side] += 1

        def often(a, b):  # how much of what lies beside one tile is the other
            return sum(beside[a, b, side] for side in range(4)) / max(1, sum(beside[a, None, side] for side in range(4)))

        for ground, tiles in self.textures.items():
            # Of four textures no two lie together as often as GROUND_MUTUAL asks of a pair. Half as often
            # still tells a fourth texture from stones and bones strewn about, which are rare beside any one tile.
            tiles += sorted(tile for tile, shape in self.corners.items()
                            if shape == (ground,) * 4 and tile not in tiles and beside[tile, None, None] >= GROUND_COMMON
                            and any(min(often(tile, other), often(other, tile)) >= GROUND_MUTUAL / 2 for other in tiles))
        woven = {tile for tiles in self.textures.values() if len(tiles) > 1 for tile in tiles}
        self.joins = Counter({key: count for key, count in beside.items() if key[0] in woven})

    @staticmethod
    def _reaches_land(ground: int, lies_in: dict[int, int]) -> bool:
        seen = set()
        while ground != LAND:
            if ground in seen or ground not in lies_in:
                return False
            seen.add(ground)
            ground = lies_in[ground]
        return True

    def _learn_shapes(self, levels: list[Scenario]) -> None:
        if not self.corners:
            return
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    here = self._shape(s, x, y)
                    if here is not None and s.flags[y * MAP + x] != FOREST_FLAG:
                        tile = s.tiles[y * MAP + x]
                        self.plain.setdefault(here, Counter())[tile] += 1
                        self.context.setdefault((here, self._neighbours(s, x, y)), Counter())[tile] += 1

    def _learn_paths(self, levels: list[Scenario]) -> None:
        """Path pieces: land tiles that, on some of their sides, hardly ever have plain land beside them."""
        if not self.corners:
            return
        use: Counter = Counter()
        beside: dict = {}
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    if self._on_land(s, x, y):
                        tile = s.tiles[y * MAP + x]
                        use[tile] += 1
                        for dx, dy, side in SIDES:
                            if _inside(x + dx, y + dy) and s.flags[(y + dy) * MAP + x + dx] == 0:
                                beside.setdefault((tile, side), Counter())[s.tiles[(y + dy) * MAP + x + dx]] += 1
        candidates = [tile for tile in use if use[tile] >= PATH_COMMON and self.corners[tile] == ALL_LAND]

        def links(tile, plain):
            mask = 0
            for side in (N, W, S, E):
                seen = beside.get((tile, side), Counter())
                if sum(seen.values()) >= PATH_COMMON and sum(n for other, n in seen.items() if other in plain) < PATH_LINK * sum(seen.values()):
                    mask |= side
            return mask

        plain = set(self.land_tiles)
        for _ in range(3):  # decoration (rocks, flowers) has plain land all around, so it counts as plain land too
            plain = {tile for tile in candidates if not links(tile, plain)} | self.land_tiles
        pieces = {tile: links(tile, plain) for tile in candidates if links(tile, plain)}
        # That was a first guess from what is common. Now the pieces vouch for each other: a tile is a piece
        # if paths lead into it. This finds the rare junctions and drops the signpost that only stands by a path.
        for _ in range(4):
            led_into: dict[int, Counter] = {}
            for s in levels:
                for y in range(MAP):
                    for x in range(MAP):
                        tile = s.tiles[y * MAP + x]
                        if self._on_land(s, x, y) and tile not in self.land_tiles:
                            for dx, dy, side in SIDES:
                                if self._on_land(s, x + dx, y + dy) and pieces.get(s.tiles[(y + dy) * MAP + x + dx], 0) & OPPOSITE[side]:
                                    led_into.setdefault(tile, Counter())[side] += 1
            vouched = {}
            for tile, seen in led_into.items():
                sides = [side for side, n in seen.items() if PATH_JOINED * n >= use[tile]]
                if len(sides) < 3:  # a junction seen even once is believed; anything less must show up twice
                    sides = [side for side in sides if seen[side] >= 2]
                if len(sides) >= 2:
                    vouched[tile] = sum(sides)
            if vouched == pieces:
                break
            pieces = vouched
        by_links: dict[int, Counter] = {}
        for tile, mask in pieces.items():
            by_links.setdefault(mask, Counter())[tile] += use[tile]
        if not all(mask in by_links for mask in PATH_PIECES):
            return  # no complete set of straight pieces and bends: no path brush for this tileset
        self.path_links = pieces
        self.paths = {mask: min(seen, key=lambda tile: (-seen[tile], tile)) for mask, seen in by_links.items()}

    def _learn_forest(self, levels: list[Scenario]) -> None:
        exact: dict[int, Counter] = {}
        rough: dict[int, Counter] = {}
        cells = []
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    if s.flags[y * MAP + x] == FOREST_FLAG:
                        mask, tile = self._forest_mask(s, x, y), s.tiles[y * MAP + x]
                        exact.setdefault(mask, Counter())[tile] += 1
                        rough.setdefault(mask & 15, Counter())[tile] += 1
                        cells.append((mask, tile))
        explained = sum(_top(exact[mask]) == tile for mask, tile in cells)
        if cells and explained >= FOREST_TRUST * len(cells):
            self.forest = {mask: _top(seen) for mask, seen in exact.items()}
            self.forest_rough = {mask: _top(seen) for mask, seen in rough.items()}

    def _learn_cave(self, levels: list[Scenario]) -> None:
        """Rock and the floor at its foot. What tells a cave from a wood: trees have no special ground beside them."""
        use: Counter = Counter()
        solid: Counter = Counter()
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    if s.flags[y * MAP + x] == FOREST_FLAG:
                        use[s.tiles[y * MAP + x]] += 1
                        solid[s.tiles[y * MAP + x]] += self._in_clump(s, x, y)
        self.rock_tiles = {tile for tile in use if solid[tile] >= ROCK_SOLID * use[tile]}

        def cave(s, x, y):
            return not _inside(x, y) or (s.flags[y * MAP + x] == FOREST_FLAG and s.tiles[y * MAP + x] in self.rock_tiles)

        rock: dict[int, Counter] = {}
        rough: dict[int, Counter] = {}
        foot: dict[tuple, Counter] = {}
        seen: Counter = Counter()
        beside: Counter = Counter()
        at_wall: Counter = Counter()  # tiles of the open cells that touch rock with a side
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    tile = s.tiles[y * MAP + x]
                    if cave(s, x, y):
                        mask = self._around(s, x, y, False)
                        rock.setdefault(mask, Counter())[tile] += 1
                        rough.setdefault(mask & 15, Counter())[tile] += 1
                    elif s.flags[y * MAP + x] == 0:
                        seen[tile] += 1
                        beside[tile] += any(cave(s, x + dx, y + dy) for dx, dy in AROUND)
                        at_wall[tile] += any(cave(s, x + dx, y + dy) for dx, dy in ORTHOGONAL)
                        for key in self._foot_keys(s, x, y):
                            foot.setdefault(key, Counter())[tile] += 1
        def usual(tables, among):
            """Tiles that are an everyday choice somewhere. A chest in a niche of the wall or a cobweb at its foot
            sits as close to the rock as rock itself, but only ever as the odd one out among many."""
            return {tile for key, tiles in tables.items() if len(key) == 1 for tile, n in tiles.items()
                    if tile in among and n >= USUAL_SEEN and n >= USUAL_SHARE * sum(tiles.values())}

        self.foot_tiles = usual(foot, {tile for tile, n in seen.items() if n >= FOOT_COMMON and beside[tile] >= FOOT_OF_ROCK * n})
        self.rock_tiles = usual({(mask,): tiles for mask, tiles in rock.items()}, self.rock_tiles)
        if 0 not in rock or sum(at_wall[tile] for tile in self.foot_tiles) < FOOT_SHARE * sum(at_wall.values()):
            self.rock_tiles, self.foot_tiles = set(), set()
            return  # nothing here looks like a cave

        def tops(tables):
            kept = {key: Counter({tile: n for tile, n in tiles.items() if tile in self.rock_tiles}) for key, tiles in tables.items()}
            return {key: _top(tiles) for key, tiles in kept.items() if tiles}

        self.rock, self.rock_rough = tops(rock), tops(rough)
        self.foot = {key: _top(tiles) for key, tiles in foot.items()}
        for tile in self.foot_tiles:
            self.corners.pop(tile, None)  # the foot of a wall is the wall's business, not the floor brush's

    @staticmethod
    def _in_clump(s: Scenario, x: int, y: int) -> bool:
        """Is the cell part of a 2x2 block of cells that block the way (trees or rock)? Beyond the map all is blocked."""
        def blocked(cx, cy):
            return not _inside(cx, cy) or s.flags[cy * MAP + cx] == FOREST_FLAG
        return any(all(blocked(ox + dx, oy + dy) for dx in (0, 1) for dy in (0, 1))
                   for ox, oy in ((x - 1, y - 1), (x, y - 1), (x - 1, y), (x, y)))

    @staticmethod
    def _around(s: Scenario, x: int, y: int, rock: bool) -> int:
        """Which of the eight neighbours are rock (or, with `rock` false, open)."""
        return sum(1 << i for i, (dx, dy) in enumerate(AROUND)
                   if (not _inside(x + dx, y + dy) or s.flags[(y + dy) * MAP + x + dx] == FOREST_FLAG) == rock)

    def _foot_keys(self, s: Scenario, x: int, y: int) -> list[tuple]:
        """What decides the tile of an open cell beside rock, from the most exact description to the roughest."""
        mask = self._around(s, x, y, True)
        if not mask:
            return []
        north = s.tiles[(y - 1) * MAP + x] if mask & N and y else None  # the wall above shows which foot fits it
        return [(mask, north), (mask,), (mask & 15, "rough")]

    def _learn_bridges(self, levels: list[Scenario]) -> None:
        found: dict[bool, Counter] = {}
        for s in levels:
            left = {(i % MAP, i // MAP) for i, flag in enumerate(s.flags) if flag == BRIDGE_FLAG}
            while left:
                part, edge = set(), [next(iter(left))]
                while edge:
                    cell = edge.pop()
                    if cell in left:
                        left.discard(cell)
                        part.add(cell)
                        edge += [(cell[0] + dx, cell[1] + dy) for dx, dy in ORTHOGONAL]
                xs, ys = sorted({x for x, _ in part}), sorted({y for _, y in part})
                w, h = len(xs), len(ys)
                if len(part) != w * h or (w == BRIDGE_WIDTH) == (h == BRIDGE_WIDTH):
                    continue  # not a plain rectangle three cells wide
                horizontal = h == BRIDGE_WIDTH
                if max(w, h) < 2 * BRIDGE_END:
                    continue
                if horizontal:
                    lines = tuple(tuple(s.tiles[y * MAP + x] for y in ys) for x in xs)
                else:
                    lines = tuple(tuple(s.tiles[y * MAP + x] for x in xs) for y in ys)
                found.setdefault(horizontal, Counter())[lines] += 1
        for horizontal, seen in found.items():
            best = max(seen.values())
            self.bridges[horizontal] = list(max((lines for lines, n in seen.items() if n == best), key=len))

    # ---- reading a map ------------------------------------------------------------------------

    def _shape(self, s: Scenario, x: int, y: int) -> tuple | None:
        """Corners of the tile in a cell, if it is one the brush understands."""
        if not _inside(x, y) or s.flags[y * MAP + x] == BRIDGE_FLAG:
            return None
        return self.corners.get(s.tiles[y * MAP + x])

    def _neighbours(self, s: Scenario, x: int, y: int) -> tuple:
        return tuple(self._shape(s, x + dx, y + dy) for dx, dy in ORTHOGONAL)

    def _vertex(self, s: Scenario, vx: int, vy: int) -> int | None:
        votes: Counter = Counter()
        for dx, dy, corner in AROUND_VERTEX:
            shape = self._shape(s, vx + dx, vy + dy)
            if shape is not None:
                votes[shape[corner]] += 1
        return min(votes, key=lambda ground: (-votes[ground], ground)) if votes else None  # a tie goes to land

    @staticmethod
    def _forest_mask(s: Scenario, x: int, y: int) -> int:
        def trees(dx, dy):  # beyond the map edge the wood goes on
            return not _inside(x + dx, y + dy) or s.flags[(y + dy) * MAP + x + dx] == FOREST_FLAG
        n, w, south, e = trees(0, -1), trees(-1, 0), trees(0, 1), trees(1, 0)
        mask = n * N | w * W | south * S | e * E
        # a diagonal neighbour only shows where both cells beside it are wood too
        mask |= (n and w and trees(-1, -1)) * NW | (n and e and trees(1, -1)) * NE
        return mask | (south and w and trees(-1, 1)) * SW | (south and e and trees(1, 1)) * SE

    def _mirror_grounds(self, reflected: dict, horizontal: bool, fixed: set[int]) -> dict[int, int]:
        """Match variants by how often each neighbour shape lies on each side in the originals."""
        profiles: dict[int, Counter] = {}
        for (shape, around), seen in self.context.items():
            if shape == ALL_LAND or shape not in self.plain:
                continue  # open land also contains paths and scenery
            for tile, count in seen.items():
                if tile not in fixed and self.corners.get(tile) == shape:
                    profile = profiles.setdefault(tile, Counter())
                    for side, neighbour in enumerate(around):
                        profile[side, neighbour] += count
        for tile, counts in profiles.items():
            total = counts.total()
            profiles[tile] = Counter({key: count / total for key, count in counts.items()})

        sides = (0, 2, 1, 3) if horizontal else (3, 1, 2, 0)  # ORTHOGONAL: N, W, E, S
        # Some grass tiles get the same learned corners for an inner and an outer bend, leaving the opposite
        # shape missing. For those borders match variants between the same two grounds by their neighbours.
        incomplete = {frozenset((a, b, c, d)) for a, b, c, d in self.plain if WATER not in (a, b, c, d)
                      and ((b, a, d, c) not in self.plain or (c, d, a, b) not in self.plain)}
        scores = []
        for tile, profile in profiles.items():
            shape = reflected[self.corners[tile]]
            grounds = frozenset(shape)
            flipped = Counter({(sides[side], reflected.get(n)): count for (side, n), count in profile.items()})
            for other, counts in profiles.items():
                other_shape = self.corners[other]
                if shape == other_shape or (grounds in incomplete and grounds == frozenset(other_shape)):
                    overlap = (flipped & counts).total()
                    if overlap:
                        scores.append((overlap, tile == other, tile, other))
        twins = {}
        for _, _, tile, other in sorted(scores, reverse=True):
            if tile not in twins and other not in twins:
                twins[tile], twins[other] = other, tile  # a second mirror restores the original variant
        return twins

    def _mirror_bridges(self, s: Scenario, horizontal: bool) -> set[tuple[int, int]]:
        """Put the pieces of every bridge back in their own order: a mirrored bridge is drawn like any other.
        Returns the cells to keep out of ground fitting."""
        # Bridge pictures only, whatever their passability: a crossing the mapper merely marked has none to keep.
        decks = {(i % MAP, i // MAP) for i, tile in enumerate(s.tiles) if self.usual_flag.get(tile) == BRIDGE_FLAG}
        dx, dy = (1, 0) if horizontal else (0, 1)
        for x, y in decks:
            if (x - dx, y - dy) in decks:
                continue  # inside a run that starts further back
            run = [y * MAP + x]
            while (x + dx, y + dy) in decks:
                x, y = x + dx, y + dy
                run.append(y * MAP + x)
            for cell, tile in zip(run, [s.tiles[cell] for cell in reversed(run)]):
                s.tiles[cell] = tile
        # Ground the mapper marked as a bridge keeps its picture too -- except a bank marked along with the
        # bridge beside it, which gets the picture of the side it now faces.
        marked = {(i % MAP, i // MAP) for i, flag in enumerate(s.flags) if flag == BRIDGE_FLAG} - decks
        return decks | {(x, y) for x, y in marked if WATER not in self.corners.get(s.tiles[y * MAP + x], ())
                        or not any((x + dx, y + dy) in decks for dx, dy in ORTHOGONAL)}

    def fit_mirror(self, s: Scenario, horizontal: bool, decorations: Collection[int],
                   pictures: list[Image.Image] | None = None,
                   footprints: dict[int, tuple[int, int]] | None = None) -> None:
        """Orient the tiles of a spatially reflected map, preserving hand-set passability."""
        if s.tileset == 2 and self.dungeon_maps and pictures and max(self.usual_flag) < len(pictures):
            if (self.dungeon_mirror is None or self.dungeon_mirror.source is not pictures
                    or self.dungeon_mirror.decorations != frozenset(decorations)):
                self.dungeon_mirror = DungeonMirror(self.dungeon_maps, pictures, decorations, self)
            self.dungeon_mirror.apply(s, horizontal, footprints)
            return
        # Fit pictures by tile identity, independently of passability edits. Like bridges, a decoration
        # can span several tiles and has no ground corners even if the originals suggest a shape for it.
        fixed = set(decorations)
        bridges = self._mirror_bridges(s, horizontal)
        visual = replace(s, flags=[BRIDGE_FLAG if tile in fixed or (i % MAP, i // MAP) in bridges
                                   else self.usual_flag.get(tile, 0) for i, tile in enumerate(s.tiles)])
        order = (1, 0, 3, 2) if horizontal else (2, 3, 0, 1)
        reflected = {shape: tuple(shape[i] for i in order) for shape in set(self.corners.values())}
        twins = self._mirror_grounds(reflected, horizontal, fixed) if self.water is not None else {}
        # The corner fitter needs the reflected neighbourhood even before its pictures have been picked.
        shapes = {(x, y): reflected.get(self._shape(visual, x, y)) for y in range(MAP) for x in range(MAP)}
        missing = []
        for (x, y), shape in shapes.items():
            i = y * MAP + x
            if shape is not None and s.tiles[i] in twins:
                s.tiles[i] = twins[s.tiles[i]]
                continue
            if shape is None or shape == self.corners[s.tiles[i]]:
                continue  # flat tiles include hand-placed decorations and alternative ground textures
            if shape in self.plain:
                around = tuple(shapes.get((x + dx, y + dy)) for dx, dy in ORTHOGONAL)
                s.tiles[i] = self._pick(shape, around)
            else:
                missing.append((x, y, min(shape, key=lambda g: len(self._chain(g)))))

        for x, y, ground in missing:
            self._set_corners(visual, x, y, ground)
        if self.forest:
            self._draw_woods(visual, shapes)
        if self.paths:
            self._refit_paths(visual, {(x, y) for x, y in shapes if s.tiles[y * MAP + x] in self.path_links})
        if self.rock:
            floors = self.foot_tiles | self.land_tiles | set(self.grounds.values())
            self._draw_cave(visual, shapes, ((x, y) for x, y in shapes if s.tiles[y * MAP + x] in floors))

    # ---- painting -----------------------------------------------------------------------------

    def paint(self, s: Scenario, x: int, y: int, kind: str) -> None:
        if kind not in self.kinds or kind == "bridge":
            raise ValueError(f"this tileset has no smart brush for {kind!r}")
        if not _inside(x, y):
            return
        if kind in ("forest", "rock"):
            # The tilesets have no picture for a wood or a rock one cell wide, so the brush plants a 2x2 clump.
            clump = self._clump(x, y)
            changed = set(clump)
            for cx, cy in clump:
                changed |= self._set_corners(s, cx, cy, LAND)
            for cx, cy in clump:
                s.flags[cy * MAP + cx] = FOREST_FLAG
                if kind == "rock":
                    s.tiles[cy * MAP + cx] = self.rock[0]
        elif kind.startswith("ruin:"):
            w, h = map(int, kind[5:].split("x"))
            x, y = min(x, MAP - w), min(y, MAP - h)
            cells = [(x + i, y + j) for j in range(h) for i in range(w)]
            changed = set(cells)
            for cx, cy in cells:
                changed |= self._set_corners(s, cx, cy, LAND)  # burnt ground lies on plain land
            for cx, cy in cells:
                part = 3 * ((cy > y) + (cy == y + h - 1)) + (cx > x) + (cx == x + w - 1)
                s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = self.ruins + part, 0
        elif kind == "path":
            changed = self._set_corners(s, x, y, LAND)  # a path lies on plain land
            s.tiles[y * MAP + x] = self.paths[W | E]
            s.flags[y * MAP + x] = self.usual_flag.get(self.paths[W | E], 0)
        else:
            ground = {"land": LAND, "water": WATER}.get(kind)
            if ground is None:
                ground = self.corners[int(kind.partition(":")[2])][0]
            # Floor painted on cave rock digs a cave, and that is never narrower than two cells. What is open
            # already, or built by hand (a stone wall, a chest), is not dug up along with it.
            cells = [(x, y)]
            if self._is_cave_rock(s, x, y):
                cells += [cell for cell in self._clump(x, y) if cell != (x, y) and self._is_cave_rock(s, *cell)]
                for cx, cy in cells:  # dig first: the ground is then laid on open floor and gets its borders there
                    s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = self.land, self.usual_flag.get(self.land, 0)
                self._refit_cave(s, set(cells))
            changed = set(cells)
            # a ground that only lies inside another (the carpet on paving) needs the cells around it for that other one
            for cx, cy in cells if self.inside.get(ground, LAND) == LAND else cells[:1]:
                changed |= self._set_corners(s, cx, cy, ground)
        self._refit_woods(s, changed)
        self._refit_paths(s, changed)
        self._refit_cave(s, changed)
        self.weave(s, changed)

    def weave(self, s: Scenario, cells: Iterable[tuple[int, int]]) -> None:
        """Gives plain ground at `cells` the mix of textures the originals have, each going with those beside it.

        Swamp earth is drawn by four tiles whose cracks run on from one into the next. One of them repeated
        shows as a grid. A cell takes part if it holds the everyday tile of its ground.
        """
        everyday = {tiles[0]: tiles for tiles in self.textures.values() if len(tiles) > 1}
        todo = sorted((y, x) for x, y in set(cells)
                      if _inside(x, y) and s.tiles[y * MAP + x] in everyday and s.flags[y * MAP + x] != FOREST_FLAG)
        pending = set(todo)
        for y, x in todo:
            tiles = everyday[s.tiles[y * MAP + x]]
            common = [self.joins[tile, None, None] for tile in tiles]  # how common each texture is ...
            weights = common
            for side, (dx, dy) in enumerate(ORTHOGONAL):                # ... and how well it suits each side
                if _inside(x + dx, y + dy) and (y + dy, x + dx) not in pending:  # a cell yet to come has no say
                    other = s.tiles[(y + dy) * MAP + x + dx]
                    suits = [self.joins[tile, other, side] / max(1, self.joins[tile, None, side]) for tile in tiles]
                    if any(suits):  # beside something no original map has there, any texture is as good
                        weights = [weight * suit for weight, suit in zip(weights, suits)]
            if not any(weights):
                weights = common
            # the same cell among the same neighbours gets the same texture, however often it is painted
            s.tiles[y * MAP + x] = random.Random(y * MAP + x).choices(tiles, weights)[0]
            pending.discard((y, x))

    @staticmethod
    def _clump(x: int, y: int) -> list[tuple[int, int]]:
        x, y = min(x, MAP - 2), min(y, MAP - 2)
        return [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]

    def _refit_cave(self, s: Scenario, changed: set[tuple[int, int]]) -> None:
        """After rock was dug out or filled in at `changed`: open what is too thin to draw, redraw the walls."""
        if not self.rock:
            return
        changed = set(changed)
        queue = list(changed)
        while queue:
            fx, fy = queue.pop()
            for cx, cy in ((fx + dx, fy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if self._is_cave_rock(s, cx, cy) and not self._in_clump(s, cx, cy):
                    self._blend(s, cx, cy)
                    changed.add((cx, cy))
                    queue.append((cx, cy))
        near = {(fx + dx, fy + dy) for fx, fy in changed for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        self._draw_cave(s, near, {(nx + dx, ny + dy) for nx, ny in near for dx in (-1, 0, 1) for dy in (-1, 0, 1)})

    def _draw_cave(self, s: Scenario, walls: Iterable[tuple[int, int]], floors: Iterable[tuple[int, int]]) -> None:
        for cx, cy in walls:
            if self._is_cave_rock(s, cx, cy):
                mask = self._around(s, cx, cy, False)
                s.tiles[cy * MAP + cx] = self.rock.get(mask, self.rock_rough.get(mask & 15, self.rock[0]))
        # the foot of a wall depends on the wall tile above it, hence one step further out and only now
        for cx, cy in floors:
            if _inside(cx, cy) and s.flags[cy * MAP + cx] == 0:
                keys = self._foot_keys(s, cx, cy)
                if keys and keys[0][1] is not None and keys[0][1] not in self.rock_tiles:
                    keys = keys[:1]  # under a built wall or a chest: only what the originals put under that very thing
                wanted = next((self.foot[key] for key in keys if key in self.foot), None)
                if wanted in self.foot_tiles:
                    s.tiles[cy * MAP + cx] = wanted
                elif s.tiles[cy * MAP + cx] in self.foot_tiles:
                    self._blend(s, cx, cy)  # no wall above it any more

    def _blend(self, s: Scenario, x: int, y: int) -> None:
        """Turns a cell that stops being rock or the foot of a wall into the floor its neighbours call for.

        While it belonged to the wall, paving laid beside it had nothing to border on; now it does. Where the
        neighbours ask for something no tile draws, the cell becomes plain floor and they are the ones to adapt.
        """
        shape = tuple(self._vertex(s, vx, vy) or LAND for vx, vy in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)))
        s.flags[y * MAP + x] = self.usual_flag.get(self.land, 0)
        if shape in self.plain:
            s.tiles[y * MAP + x] = self._pick(shape, self._neighbours(s, x, y))
        else:
            self._set_corners(s, x, y, LAND)

    def _is_cave_rock(self, s: Scenario, x: int, y: int) -> bool:
        return _inside(x, y) and s.flags[y * MAP + x] == FOREST_FLAG and s.tiles[y * MAP + x] in self.rock_tiles

    def _refit_paths(self, s: Scenario, changed: set[tuple[int, int]]) -> None:
        """Path pieces at and beside `changed` turn to where the path now goes on."""
        def on_path(cx, cy):
            return _inside(cx, cy) and s.flags[cy * MAP + cx] == 0 and s.tiles[cy * MAP + cx] in self.path_links

        for cx, cy in changed | {(fx + dx, fy + dy) for fx, fy in changed for dx, dy in ORTHOGONAL}:
            if on_path(cx, cy):
                goes_on = sum(side for dx, dy, side in SIDES if on_path(cx + dx, cy + dy))
                if self.path_links[s.tiles[cy * MAP + cx]] != goes_on:
                    s.tiles[cy * MAP + cx] = self._path_piece(goes_on)

    def _path_piece(self, goes_on: int) -> int:
        # An end, a lone piece or a crossing the tileset has no picture for gets the piece that is
        # wrong on the fewest sides; a straight one if there is a choice.
        return self.paths[min(self.paths, key=lambda mask: (bin(mask ^ goes_on).count("1"), mask not in (N | S, W | E), -mask))]

    def _refit_woods(self, s: Scenario, changed: set[tuple[int, int]]) -> None:
        """After trees were planted or lost at `changed`: clear what is too thin to draw, redraw the rest."""
        if not self.forest:
            return  # no wood rules for this tileset: cells marked as wood are somebody's own business

        queue = list(changed)
        while queue:
            fx, fy = queue.pop()
            for cx, cy in ((fx + dx, fy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if _inside(cx, cy) and s.flags[cy * MAP + cx] == FOREST_FLAG and not self._in_clump(s, cx, cy):
                    s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = self.land, self.usual_flag.get(self.land, 0)
                    changed.add((cx, cy))
                    queue.append((cx, cy))
        self._draw_woods(s, {(fx + dx, fy + dy) for fx, fy in changed for dx in (-1, 0, 1) for dy in (-1, 0, 1)})

    def _draw_woods(self, s: Scenario, cells: Iterable[tuple[int, int]]) -> None:
        for cx, cy in cells:
            if _inside(cx, cy) and s.flags[cy * MAP + cx] == FOREST_FLAG:
                mask = self._forest_mask(s, cx, cy)
                for tile in (self.forest.get(mask), self.forest_rough.get(mask & 15), self.forest.get(255)):
                    if tile is not None:
                        s.tiles[cy * MAP + cx] = tile
                        break

    def _chain(self, ground: int) -> list[int]:
        """The ground, the ground it lies in, and so on out to plain land."""
        chain = [ground]
        while chain[-1] != LAND:
            chain.append(self.inside[chain[-1]])
        return chain

    def _toward(self, start: int, goal: int) -> int:
        """The ground met first when going from one ground to another: outwards, or into the next patch."""
        to_goal = self._chain(goal)
        return to_goal[to_goal.index(start) - 1] if start in to_goal else self.inside[start]

    def _distance(self, a: int, b: int) -> int:
        chain_a, chain_b = self._chain(a), self._chain(b)
        return min(i + chain_b.index(ground) for i, ground in enumerate(chain_a) if ground in chain_b)

    def _set_corners(self, s: Scenario, x: int, y: int, kind: int) -> set[tuple[int, int]]:
        """Makes the cell all one ground and refits the tiles around. Returns the cells whose tile changed."""
        if not self.corners:  # no corner model for this tileset: a cell is simply replaced
            s.tiles[y * MAP + x], s.flags[y * MAP + x] = self.land, self.usual_flag.get(self.land, 0)
            return {(x, y)}
        forced: dict[tuple[int, int], int] = {}
        derived: dict[tuple[int, int], int | None] = {}
        queue: deque = deque()

        def vertex(v):
            if v in forced:
                return forced[v]
            if v not in derived:
                derived[v] = self._vertex(s, *v)
            return derived[v]

        def corners_of(cx, cy):
            return (cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)

        def shape(cx, cy):
            return tuple(vertex(v) for v in corners_of(cx, cy))

        def force(v, ground):
            if forced.get(v) != ground:
                forced[v] = ground
                queue.append(v)

        for v in corners_of(x, y):
            force(v, kind)
        # A winding border can take more than MAP rounds to reach its last undrawable corner; the bound only
        # guards against a loop that would never end.
        for _ in range(MAP * MAP):
            if not queue:
                break
            # 1. Two grounds that have no border tiles between them get the grounds in between:
            #    water beside dark grass gets a strip of plain land, a glade gets its ring of dark grass.
            while queue:
                ux, uy = queue.popleft()
                mine = forced[ux, uy]
                for cx, cy in ((ux - 1, uy - 1), (ux, uy - 1), (ux - 1, uy), (ux, uy)):
                    for v in corners_of(cx, cy):
                        other = None if v in forced else vertex(v)
                        if other is not None and other != mine and self.inside.get(other) != mine and self.inside.get(mine) != other:
                            force(v, self._toward(mine, other))
            # 2. A cell left with a shape no tile draws (two opposite corners only, or an inner corner
            #    this tileset lacks) becomes one ground entirely: the one nearest to what is being painted.
            for cx, cy in {(vx + dx, vy + dy) for vx, vy in forced for dx in (-1, 0) for dy in (-1, 0)}:
                wanted = shape(cx, cy)
                if _inside(cx, cy) and None not in wanted and wanted not in self.plain:
                    nearest = min(set(wanted), key=lambda ground: (self._distance(ground, kind), ground))
                    for v in corners_of(cx, cy):
                        force(v, nearest)

        new: dict[tuple[int, int], tuple] = {}
        for cx, cy in {(vx + dx, vy + dy) for vx, vy in forced for dx in (-1, 0) for dy in (-1, 0)}:
            if not _inside(cx, cy):
                continue
            wanted, now = shape(cx, cy), self._shape(s, cx, cy)
            if (cx, cy) == (x, y) or (now is not None and None not in wanted and wanted in self.plain and wanted != now):
                new[cx, cy] = wanted

        def final(cx, cy):
            return new.get((cx, cy), self._shape(s, cx, cy))

        chosen = {}
        for (cx, cy), wanted in new.items():
            around = tuple(final(cx + dx, cy + dy) for dx, dy in ORTHOGONAL)
            chosen[cx, cy] = self._pick(wanted, around)
        for (cx, cy), tile in chosen.items():
            s.tiles[cy * MAP + cx] = tile
            if (cx, cy) == (x, y) or s.flags[cy * MAP + cx] in (0, WATER_FLAG, FOREST_FLAG):
                s.flags[cy * MAP + cx] = self.usual_flag.get(tile, 0)  # a mark of another kind on a neighbour stays
        # Open water beside the change may now be nearer to, or farther from, a shore: let it pick its shade
        # again -- but only where the originals show what belongs there; a guess would paint dark squares.
        for cx, cy in {(nx + dx, ny + dy) for nx, ny in new for dx, dy in ORTHOGONAL} - set(new):
            seen = self.context.get((ALL_WATER, self._neighbours(s, cx, cy)))
            if seen and self._shape(s, cx, cy) == ALL_WATER and s.flags[cy * MAP + cx] == WATER_FLAG:
                s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = _top(seen), self.usual_flag.get(_top(seen), 0)
        return set(new)

    def _pick(self, shape: tuple, around: tuple) -> int:
        if len(set(shape)) == 1 and shape[0] != WATER:
            return self.grounds[shape[0]]  # never guess decoration (rocks, paths) from the surroundings
        seen = self.context.get((shape, around)) or self.plain[shape]
        return _top(seen)

    def bridge(self, s: Scenario, x1: int, y1: int, x2: int, y2: int) -> bool:
        """Lays a bridge along the dragged line, three cells wide around its start. False if it cannot be built."""
        horizontal = abs(x2 - x1) >= abs(y2 - y1)
        lines = self.bridges.get(horizontal)
        if not lines:
            return False
        along, across = (min(x1, x2), y1 - 1) if horizontal else (min(y1, y2), x1 - 1)
        length = (abs(x2 - x1) if horizontal else abs(y2 - y1)) + 1
        middle = _stretch(lines[BRIDGE_END:-BRIDGE_END], length - 2 * BRIDGE_END) if length >= 2 * BRIDGE_END else None
        if middle is None or along < 0 or along + length > MAP or across < 0 or across + BRIDGE_WIDTH > MAP:
            return False
        for i, line in enumerate(lines[:BRIDGE_END] + middle + lines[-BRIDGE_END:]):
            for j, tile in enumerate(line):
                cell = (across + j) * MAP + along + i if horizontal else (along + i) * MAP + across + j
                s.tiles[cell], s.flags[cell] = tile, self.usual_flag.get(tile, BRIDGE_FLAG)
        return True

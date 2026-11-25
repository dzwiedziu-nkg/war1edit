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
"""
from collections import Counter, deque
from dataclasses import dataclass, field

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
    plain: dict[tuple, Counter] = field(default_factory=dict)     # corners -> tiles the originals use
    context: dict[tuple, Counter] = field(default_factory=dict)   # (corners, 4 neighbours' corners) -> tiles
    forest: dict[int, int] = field(default_factory=dict)          # neighbour mask -> tree tile
    forest_rough: dict[int, int] = field(default_factory=dict)    # the same by the 4 orthogonal neighbours only
    paths: dict[int, int] = field(default_factory=dict)           # sides the path goes on by -> piece
    path_links: dict[int, int] = field(default_factory=dict)      # path piece -> sides it leaves by
    bridges: dict[bool, list[tuple]] = field(default_factory=dict)  # horizontal? -> lines along the bridge
    usual_flag: dict[int, int] = field(default_factory=dict)      # tile -> the passability it usually has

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
        t._learn_water(levels, commonest(WATER_FLAG))
        t._learn_shades(levels)
        t._learn_shapes(levels)
        t._learn_forest(levels)
        if t.forest and t.corners:
            # Trees are a layer of their own, standing on land: in the original maps no corner of a
            # tree cell is ever water. Saying so outright keeps the brush from mistaking woods for decoration.
            t.corners.update({tile: ALL_LAND for tile, flag in usual.items() if flag == FOREST_FLAG})
        t._learn_paths(levels)
        t._learn_bridges(levels)
        return t

    def _learn_water(self, levels: list[Scenario], water: int | None) -> None:
        if water is None:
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

    # ---- painting -----------------------------------------------------------------------------

    def paint(self, s: Scenario, x: int, y: int, kind: str) -> None:
        if kind not in self.kinds or kind == "bridge":
            raise ValueError(f"this tileset has no smart brush for {kind!r}")
        if not _inside(x, y):
            return
        if kind == "forest":
            # The tilesets have no picture for a wood one cell wide, so the brush plants a 2x2 clump.
            x, y = min(x, MAP - 2), min(y, MAP - 2)
            clump = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
            changed = set(clump)
            for cx, cy in clump:
                changed |= self._set_corners(s, cx, cy, LAND)
            for cx, cy in clump:
                s.flags[cy * MAP + cx] = FOREST_FLAG
        elif kind == "path":
            changed = self._set_corners(s, x, y, LAND)  # a path lies on plain land
            s.tiles[y * MAP + x] = self.paths[W | E]
            s.flags[y * MAP + x] = self.usual_flag.get(self.paths[W | E], 0)
        else:
            ground = {"land": LAND, "water": WATER}.get(kind)
            if ground is None:
                ground = self.corners[int(kind.partition(":")[2])][0]
            changed = self._set_corners(s, x, y, ground)
        self._refit_woods(s, changed)
        self._refit_paths(s, changed)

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

        def trees(cx, cy):  # beyond the map edge the wood goes on
            return not _inside(cx, cy) or s.flags[cy * MAP + cx] == FOREST_FLAG

        def in_clump(cx, cy):
            return any(all(trees(ox + dx, oy + dy) for dx in (0, 1) for dy in (0, 1))
                       for ox, oy in ((cx - 1, cy - 1), (cx, cy - 1), (cx - 1, cy), (cx, cy)))

        queue = list(changed)
        while queue:
            fx, fy = queue.pop()
            for cx, cy in ((fx + dx, fy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if _inside(cx, cy) and s.flags[cy * MAP + cx] == FOREST_FLAG and not in_clump(cx, cy):
                    s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = self.land, self.usual_flag.get(self.land, 0)
                    changed.add((cx, cy))
                    queue.append((cx, cy))
        for cx, cy in {(fx + dx, fy + dy) for fx, fy in changed for dx in (-1, 0, 1) for dy in (-1, 0, 1)}:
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
        for _ in range(MAP):  # far more rounds than a stroke ever needs; each one moves corners towards `kind`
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
            if not queue:
                break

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
            s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = tile, self.usual_flag.get(tile, 0)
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

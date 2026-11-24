"""Smart terrain painting: shores, wood edges and bridges chosen the way the original maps do it.

Nothing here is written down per tileset. Everything is learned from the levels of the
user's own game:

* Water. Every tile has four corners, each either land or water, and neighbouring tiles
  agree about the corners they share. Which corner of which tile is water is worked out
  from that agreement alone. Painting water or land changes corners; tiles follow.
* Woods. A tree tile depends on which of the eight neighbouring cells hold trees.
* Bridges. Three cells wide, with two fixed lines at each end and a middle that stretches.
"""
from collections import Counter
from dataclasses import dataclass, field

from .scenario import MAP, Scenario

LAND, WATER = 0, 1
WATER_FLAG, FOREST_FLAG, BRIDGE_FLAG = 0x40, 0x80, 0x10
ALL_LAND, ALL_WATER = (LAND,) * 4, (WATER,) * 4
ORTHOGONAL = ((0, -1), (-1, 0), (1, 0), (0, 1))
# a vertex is shared by four cells; each sees it as a different corner (0 TL, 1 TR, 2 BL, 3 BR)
AROUND_VERTEX = ((-1, -1, 3), (0, -1, 2), (-1, 0, 1), (0, 0, 0))
N, W, S, E, NW, NE, SW, SE = 1, 2, 4, 8, 16, 32, 64, 128
MIN_MEETINGS = 3      # corners seen together this often are the same thing; fewer is a mapper's slip
FOREST_TRUST = 0.9    # share of the original tree cells the neighbour rule must explain to be offered
BRIDGE_END = 2        # lines that make up each end of a bridge
BRIDGE_WIDTH = 3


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
    corners: dict[int, tuple] = field(default_factory=dict)       # tile -> land/water at TL, TR, BL, BR
    plain: dict[tuple, Counter] = field(default_factory=dict)     # corners -> tiles the originals use
    context: dict[tuple, Counter] = field(default_factory=dict)   # (corners, 4 neighbours' corners) -> tiles
    forest: dict[int, int] = field(default_factory=dict)          # neighbour mask -> tree tile
    forest_rough: dict[int, int] = field(default_factory=dict)    # the same by the 4 orthogonal neighbours only
    bridges: dict[bool, list[tuple]] = field(default_factory=dict)  # horizontal? -> lines along the bridge
    usual_flag: dict[int, int] = field(default_factory=dict)      # tile -> the passability it usually has

    @property
    def kinds(self) -> tuple[str, ...]:
        offered = ["land"]
        if self.water is not None:
            offered.append("water")
        if self.forest:
            offered.append("forest")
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
        t._learn_corners(levels, commonest(WATER_FLAG))
        t._learn_forest(levels)
        if t.forest and t.corners:
            # Trees are a layer of their own, standing on land: in the original maps no corner of a
            # tree cell is ever water. Saying so outright keeps the brush from mistaking woods for decoration.
            t.corners.update({tile: ALL_LAND for tile, flag in usual.items() if flag == FOREST_FLAG})
        t._learn_bridges(levels)
        return t

    def _learn_corners(self, levels: list[Scenario], water: int | None) -> None:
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
        for tile in self.usual_flag:
            found = tuple(kind.get(find((tile, corner))) for corner in range(4))
            if None not in found:
                self.corners[tile] = found
        if self.corners.get(self.land) != ALL_LAND or self.corners.get(water) != ALL_WATER:
            self.corners.clear()
            return
        self.water = water
        for s in levels:
            for y in range(MAP):
                for x in range(MAP):
                    here = self._shape(s, x, y)
                    if here is not None and s.flags[y * MAP + x] != FOREST_FLAG:
                        tile = s.tiles[y * MAP + x]
                        self.plain.setdefault(here, Counter())[tile] += 1
                        self.context.setdefault((here, self._neighbours(s, x, y)), Counter())[tile] += 1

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
        votes = [0, 0]
        for dx, dy, corner in AROUND_VERTEX:
            shape = self._shape(s, vx + dx, vy + dy)
            if shape is not None:
                votes[shape[corner]] += 1
        if votes[WATER] > votes[LAND]:
            return WATER
        return LAND if votes[LAND] else None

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
        else:
            changed = self._set_corners(s, x, y, WATER if kind == "water" else LAND)
        self._refit_woods(s, changed)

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

    def _set_corners(self, s: Scenario, x: int, y: int, kind: int) -> set[tuple[int, int]]:
        """Makes the cell all land or all water and refits the tiles around. Returns cells that lost their trees."""
        was_forest = {(x, y)} if s.flags[y * MAP + x] == FOREST_FLAG else set()
        if self.water is None:  # no corner model: a cell is simply replaced
            s.tiles[y * MAP + x], s.flags[y * MAP + x] = self.land, self.usual_flag.get(self.land, 0)
            return was_forest
        forced: dict[tuple[int, int], int] = {}
        derived: dict[tuple[int, int], int | None] = {}

        def vertex(vx, vy):
            if (vx, vy) in forced:
                return forced[vx, vy]
            if (vx, vy) not in derived:
                derived[vx, vy] = self._vertex(s, vx, vy)
            return derived[vx, vy]

        def shape(cx, cy):
            return (vertex(cx, cy), vertex(cx + 1, cy), vertex(cx, cy + 1), vertex(cx + 1, cy + 1))

        filled, queue = set(), [(x, y)]
        while queue:
            cx, cy = queue.pop()
            if (cx, cy) in filled or not _inside(cx, cy):
                continue
            filled.add((cx, cy))
            forced.update({(cx, cy): kind, (cx + 1, cy): kind, (cx, cy + 1): kind, (cx + 1, cy + 1): kind})
            # a neighbour left with a shape no tile draws (water at two opposite corners only) is filled as well
            for near in ((cx + dx, cy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                wanted = shape(*near)
                if None not in wanted and wanted not in self.plain:
                    queue.append(near)

        new: dict[tuple[int, int], tuple] = {}
        for cx, cy in {(fx + dx, fy + dy) for fx, fy in filled for dx in (-1, 0, 1) for dy in (-1, 0, 1)}:
            if not _inside(cx, cy):
                continue
            wanted, now = shape(cx, cy), self._shape(s, cx, cy)
            if (cx, cy) in filled or (now is not None and None not in wanted and wanted != now):
                new[cx, cy] = wanted

        def final(cx, cy):
            return new.get((cx, cy), self._shape(s, cx, cy))

        chosen = {}
        for (cx, cy), wanted in new.items():
            around = tuple(final(cx + dx, cy + dy) for dx, dy in ORTHOGONAL)
            chosen[cx, cy] = self._pick(wanted, around)
        for (cx, cy), tile in chosen.items():
            if s.flags[cy * MAP + cx] == FOREST_FLAG:
                was_forest.add((cx, cy))
            s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = tile, self.usual_flag.get(tile, 0)
        # Open water beside the change may now be nearer to, or farther from, a shore: let it pick its shade
        # again -- but only where the originals show what belongs there; a guess would paint dark squares.
        for cx, cy in {(nx + dx, ny + dy) for nx, ny in new for dx, dy in ORTHOGONAL} - set(new):
            seen = self.context.get((ALL_WATER, self._neighbours(s, cx, cy)))
            if seen and self._shape(s, cx, cy) == ALL_WATER and s.flags[cy * MAP + cx] == WATER_FLAG:
                s.tiles[cy * MAP + cx], s.flags[cy * MAP + cx] = _top(seen), self.usual_flag.get(_top(seen), 0)
        return was_forest

    def _pick(self, shape: tuple, around: tuple) -> int:
        if shape == ALL_LAND:
            return self.land  # never guess decoration (rocks, paths) from the surroundings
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

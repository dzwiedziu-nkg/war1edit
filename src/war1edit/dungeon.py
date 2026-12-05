"""Orient dungeon tile pictures using the art and the adjacencies in the original levels."""
from collections import Counter, defaultdict
from dataclasses import replace
from itertools import groupby
from math import dist

from PIL import Image, ImageChops

from .gfx import special_look
from .scenario import MAP, expand

SIDES = ((0, -1), (-1, 0), (1, 0), (0, 1))
REACH = 3  # how far aside of its place a piece of furniture may go to stand against the wall across the room
SHUT = 0xCC  # wall, water and door: the game lets nobody through a door either


def _adjacent(maps):
    neighbours = defaultdict(lambda: [Counter() for _ in range(4)])  # north, west, east, south
    for tiles in maps:
        for i, tile in enumerate(tiles):
            if i % MAP:
                left = tiles[i - 1]
                neighbours[tile][1][left] += 1
                neighbours[left][2][tile] += 1
            if i >= MAP:
                above = tiles[i - MAP]
                neighbours[tile][0][above] += 1
                neighbours[above][3][tile] += 1
    return neighbours


class DungeonMirror:
    def __init__(self, maps, pictures, decorations, terrain):
        self.source = pictures
        self.pictures = [im if im.mode == "RGB" else im.convert("RGB") for im in pictures]
        self.decorations = frozenset(decorations)
        self.neighbours = _adjacent(maps)
        self.flags = terrain.usual_flag
        self.axes = {}
        self.fixed = set(terrain.grounds.values())
        self.fixed.update(i for i in self.decorations & self.neighbours.keys()
                          if not any(sum(n for k, n in seen.items() if k in self.decorations) >= .35 * seen.total()
                                     for seen in self.neighbours[i] if seen))
        self.known = self.neighbours.keys()
        self._learn_cliffs(maps, terrain)

    def _exact(self, horizontal):
        """Tiles whose picture is the mirror image of another's, pixel for pixel."""
        flip = Image.Transpose.FLIP_LEFT_RIGHT if horizontal else Image.Transpose.FLIP_TOP_BOTTOM
        pixels = {im.tobytes(): i for i, im in enumerate(self.pictures)}
        exact = {}
        for i, im in enumerate(self.pictures):
            j = pixels.get(im.transpose(flip).tobytes())
            if j is not None and pixels[im.tobytes()] == i:
                exact[i] = j
        return exact

    def _axis(self, horizontal):
        flip = Image.Transpose.FLIP_LEFT_RIGHT if horizontal else Image.Transpose.FLIP_TOP_BOTTOM
        sides = (0, 2, 1, 3) if horizontal else (3, 1, 2, 0)
        exact = self._exact(horizontal)

        # Match the overall shape and the pixels of the drawing. Refine the pairing with its
        # neighbours: the far half of a wall end stands beside the opposite face after a mirror.
        tiles = sorted(self.known - exact.keys() - (self.fixed - self.rock - self.feet) - self.floor)
        small = {i: self.pictures[i].resize((4, 4), Image.Resampling.BOX) for i in tiles}
        profiles = {i: im.tobytes() for i, im in small.items()}
        reflected = {i: im.transpose(flip).tobytes() for i, im in small.items()}
        grey = {i: self.pictures[i].convert("L") for i in tiles}
        frequency = {i: [{j: count / seen.total() for j, count in seen.items()} for seen in n]
                     for i, n in self.neighbours.items()}
        means = {k: self.pictures[k].resize((1, 1), Image.Resampling.BOX).getpixel((0, 0)) for k in self.known}
        adjacent = {i: [tuple(sum(p * means[k][c] for k, p in side.items() if k in means) for c in range(3))
                        for side in frequency[i]] for i in tiles}
        scores = {}
        for ix, i in enumerate(tiles):
            flipped = grey[i].transpose(flip)
            for j in tiles[ix:]:
                if (self.flags[i] != self.flags[j] or (i in self.rock) != (j in self.rock)
                        or (i in self.feet) != (j in self.feet)):
                    continue
                same = ImageChops.difference(flipped, grey[j]).histogram()[0] / (flipped.width * flipped.height)
                if i != j and (i in self.decorations or j in self.decorations) and same < .35:
                    continue  # retain individual props; their attached halves are handled below
                context = sum(dist(adjacent[i][a], adjacent[j][b]) for a, b in enumerate(sides))
                scores[i, j] = dist(reflected[i], profiles[j]) + context - 95 * same
        twins = exact
        for refine in (False, True):
            costs = scores.copy()
            if refine:
                for (i, j), cost in scores.items():
                    if cost < 240 or i == j:
                        costs[i, j] -= 40 * sum(min(p, frequency[j][b].get(twins.get(k, k), 0))
                                               for a, b in enumerate(sides) for k, p in frequency[i][a].items())
            ranked = sorted((min(costs[i, i], costs[j, j]) - v, i, j) for (i, j), v in costs.items() if i != j)
            twins = exact.copy()
            for gain, i, j in reversed(ranked):
                if gain > 0 and i not in twins and j not in twins:
                    twins[i], twins[j] = j, i
        links = self._joins(horizontal)
        # A map mirrored the other way before holds mirror images that no original map uses.
        other = self._exact(not horizontal)
        links |= {(other.get(i, i), other.get(j, j)) for i, j in links}
        if not horizontal:
            upright = {tile for pair in links for tile in pair} | self.decorations | self.rock
            twins = {i: j for i, j in twins.items() if i not in upright and j not in upright}
        return twins, links

    def _joins(self, horizontal):
        forward, back = (2, 1) if horizontal else (3, 0)
        n = self.neighbours
        # A bookcase and its cap, or the two ends of a table, are drawn in a fixed order.
        # Allow a second right half (the same cupboard with different things on it).
        solid = {i for i in n if self.flags[i] and i not in self.rock}
        furniture = self.decorations | solid
        links = set()
        for i, sides in n.items():
            for j in sides[forward]:
                if i == j or sides[back][j] or i in self.rock or j in self.rock:
                    continue
                if i in furniture and j in furniture:
                    if (all(n[k][back].keys() == {i} for k in sides[forward])
                            or all(n[k][forward].keys() == {j} for k in n[j][back])):
                        links.add((j, i))
                elif (sides[forward].keys() == {j} and n[j][back].keys() == {i}
                      and (sides[1].keys() | sides[2].keys()) & solid):
                    links.add((j, i))
        if not horizontal:
            # There are many interchangeable masonry caps, and a wall face can carry a chest,
            # shelf or barrel. Keep the actual pair at this cell together.
            for j, (above, _, _, below) in n.items():
                supported = sum(v for i, v in above.items() if i in solid)
                if j not in self.rock and above and supported >= .93 * above.total():
                    links.update((j, i) for i in above if i in solid and i != j and i not in below)
        return links

    def apply(self, s, horizontal, footprints=None):
        if horizontal not in self.axes:
            self.axes[horizontal] = self._axis(horizontal)
        twins, links = self.axes[horizontal]
        tiles = s.tiles
        moved = tiles.copy()
        origin = list(range(len(tiles)))  # the cell whose passability each cell takes
        stamped = self._stamped(moved, s.flags, horizontal)
        tiles[:] = [twins.get(tile, tile) for tile in moved]
        step = 1 if horizontal else MAP
        for line in range(MAP):
            start = line * MAP if horizontal else line
            end = start + step * MAP
            while start < end:
                stop = start + step
                while (stop < end and (moved[stop - step], moved[stop]) in links
                       and stop not in stamped and stop - step not in stamped):
                    stop += step
                if stop > start + step:
                    tiles[start:stop:step] = moved[start:stop:step][::-1]
                    # Furniture is passable or not as a whole, and a mark made by hand stays where
                    # it was reflected to. A wall and the floor at its foot differ.
                    if len({self.flags.get(tile) for tile in moved[start:stop:step]}) > 1:
                        origin[start:stop:step] = range(start, stop, step)[::-1]
                start = stop
        for i, src in stamped.items():
            tiles[i] = moved[src]
        if not horizontal:
            self._wall_ends(tiles, origin, stamped)
            self._draw_cliffs(tiles, moved, stamped)
        # A wall with its face to the south is drawn a row higher than a reflection leaves it.
        # Its passability goes with the picture. Whoever stood there steps back, away from where
        # that ground went, and so stays on the same side of the wall.
        flags = s.flags.copy()
        s.flags[:] = [flags[i] for i in origin]
        to = {i: cell for cell, i in enumerate(origin)}

        def stepped(x, y):
            i = y * MAP + x
            if i < len(flags) and s.flags[i] != flags[i]:
                j = i - step if to[i] > i else i + step
                if 0 <= j < len(flags) and abs(j % MAP - x) <= 1 and s.flags[j] == flags[i]:
                    return j % MAP, j // MAP
            return x, y
        # shortcut: a building is moved by its top-left cell only; the check before installing reports the rest.
        taken = {(u.x, u.y) for u in s.units}
        for k, u in enumerate(s.units):
            spot = stepped(u.x, u.y)
            if spot not in taken:
                taken.add(spot)
                s.units[k] = replace(u, x=spot[0], y=spot[1])
        for route in s.routes or ():
            route.points = [stepped(x, y) for x, y in route.points]
        if not horizontal:
            self._refurnish(s, footprints or {})

    def _refurnish(self, s, footprints):
        """A wall shows its south face. So a chest or a bookcase that stood against the far wall of a room is, after
        the mirror, at the back of that wall, outside the room. It goes to the wall the room now has at its far
        side: straight across, or to the nearest place there that holds the whole piece."""
        tiles, flags = s.tiles, s.flags
        # shortcut: a building of unknown size is taken for four cells square, the most one covers
        built = {(u.x + dx, u.y + dy) for u in s.units if u.type >= 32
                 for w, h in [footprints.get(u.type, (4, 4))] for dx in range(w) for dy in range(h)}
        walled = {y * MAP + x for x, y in expand(s.walls)}  # a placed wall stands in the way like a building
        built |= expand(s.walls).keys()
        busy = built | {(u.x, u.y) for u in s.units}
        busy |= {tuple(point) for route in s.routes or () for point in route.points}

        def faced(i):
            return i >= MAP and tiles[i] in self.face and tiles[i - MAP] in self.masonry

        def open_(i):
            return tiles[i] not in self.masonry and tiles[i] not in self.rock and i not in walled

        def far(i):
            """From a cell of the room, the cell of the wall face straight north of it, if a wall ends the room."""
            while i >= MAP and open_(i) and not faced(i):
                i -= MAP
            return i if faced(i) else None

        def cuts(shut):
            """Whether the ground around these cells, once they are shut, falls apart: looked at four cells around."""
            xs, ys = [c % MAP for c in shut], [c // MAP for c in shut]
            window = {y * MAP + x for y in range(max(0, min(ys) - 4), min(MAP, max(ys) + 5))
                      for x in range(max(0, min(xs) - 4), min(MAP, max(xs) + 5))
                      if not flags[y * MAP + x] & SHUT and (x, y) not in built} - shut
            ring = {c for c in window
                    if any(abs(c % MAP - k % MAP) <= 1 and abs(c // MAP - k // MAP) <= 1 for k in shut)}
            reached, todo = set(), [next(iter(ring))] if ring else []
            while todo:
                c = todo.pop()
                if c not in reached:
                    reached.add(c)
                    todo += [k for dy in (-MAP, 0, MAP) for dx in (-1, 0, 1)
                             if (k := c + dy + dx) in window and abs(k % MAP - c % MAP) <= 1]
            return not ring <= reached

        i = 2 * MAP
        while i < len(tiles):
            j = i
            while j // MAP == i // MAP and tiles[j] in self.fittings:
                j += 1
            piece, i = range(i, j), max(j, i + 1)
            # whole or not at all; the room is the open ground along the other side of the wall
            if not piece or not all(faced(b) and open_(b - 2 * MAP) for b in piece):
                continue
            left, right = piece[0] - 2 * MAP, piece[-1] - 2 * MAP
            while left % MAP and open_(left - 1):
                left -= 1
            while (right + 1) % MAP and open_(right + 1):
                right += 1
            reach = {c: far(c) for c in range(left, right + 1)}
            for shift in sorted(range(-REACH, REACH + 1), key=abs):
                pairs = [(reach.get(b - 2 * MAP + shift), b) for b in piece]
                # the wall straight across has to be bare for the whole piece, in one row
                if not all(a is not None and a // MAP == pairs[0][0] // MAP and tiles[a] in self.bare
                           and tiles[a - MAP] not in self.tops
                           # a top stands in for an everyday cap, not for a rare one such as a corner at the rock
                           and (tiles[b - MAP] not in self.tops or tiles[a - MAP] in self.caps)
                           for a, b in pairs):
                    continue
                # and the way there may not lead through an opening just as wide, with more room on either side of
                # it: that is a doorway to another room
                west, east = pairs[0][0] % MAP - 1, pairs[-1][0] % MAP + 1
                way = "".join(" " if west >= 0 and open_(y * MAP + west) or east < MAP and open_(y * MAP + east)
                              else "=" for y in range(piece[0] // MAP - 2, pairs[0][0] // MAP, -1))
                if " = " in "".join(kind for kind, _ in groupby(way)):
                    continue
                # a bookcase goes with its top
                swaps = [(a - up, b - up) for a, b in pairs
                         for up in ((0, MAP) if tiles[b - MAP] in self.tops else (0,))]
                changed = [(a, b) for a, b in swaps if flags[a] != flags[b]]
                shut = {c for pair in changed for c, other in (pair, pair[::-1])  # at either end of the exchange
                        if flags[other] & SHUT and not flags[c] & SHUT}
                if (any((c % MAP, c // MAP) in busy for pair in changed for c in pair)  # nobody's ground changes
                        # an exit or a door marked on either cell stays where it is
                        or any(flags[c] not in (0, 0x80) for pair in swaps for c in pair)
                        or shut and cuts(shut)):
                    continue
                for a, b in swaps:
                    tiles[a], tiles[b] = tiles[b], tiles[a]
                    flags[a], flags[b] = flags[b], flags[a]
                break

    def _stamped(self, moved, flags, horizontal):
        """The cells of whole entrances and cabinets, and for each the cell its picture comes from."""
        stamped = {}
        for i, tile in enumerate(moved):
            if tile in self.stamps:
                parts = self.stamps[tile]
                sx, sy = (-1, 1) if horizontal else (1, -1)
                cells = [(i % MAP + sx * x, i // MAP + sy * y, v) for x, y, v in parts]
                if all(0 <= x < MAP and 0 <= y < MAP and moved[y * MAP + x] == v for x, y, v in cells):
                    xs, ys, _ = zip(*cells)
                    x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
                    allowed = {v for _, _, v in cells} | self.rock | self.floor | self.masonry
                    # Only where it changes no passability: an entrance set upright at the far edge would
                    # wall in whoever arrives through it. A door under an overhang fits a row higher.
                    for top in (y1,) if horizontal or not y1 else (y1, y1 - 1):
                        box = {y * MAP + x: y * MAP + x2 + x1 - x if horizontal else (y2 + top - y) * MAP + x
                               for y in range(top, y2 + 1 + top - y1) for x in range(x1, x2 + 1)}
                        if (all(moved[k] in allowed and flags[k] == flags[src] for k, src in box.items())
                                and stamped.keys().isdisjoint(box)
                                # the row left below is redrawn as rock
                                and (top == y1 or all(moved[y2 * MAP + x] in self.rock for x in range(x1, x2 + 1)))):
                            stamped.update(box)
                            break
        return stamped

    def _stamps(self):
        # The arch, light and staircase can have different widths. Mutually fixed neighbours
        # give the footprint of the whole entrance, including the rock between its corners.
        n = self.neighbours
        stamps = {}
        todo = {i for i in n if self.flags[i] in (0x0c, 0x20) or i in self.decorations}
        while todo:
            start = todo.pop()
            parts = {start: (0, 0)}
            stack = [start]
            while stack:
                tile = stack.pop()
                x, y = parts[tile]
                for side, seen in enumerate(n[tile]):
                    if len(seen) == 1:
                        other = next(iter(seen))
                        if other not in parts and n[other][3 - side].keys() == {tile}:
                            dx, dy = SIDES[side]
                            parts[other] = (x + dx, y + dy)
                            stack.append(other)
            todo.difference_update(parts)
            xs, ys = zip(*parts.values())
            entrance = parts.keys() & self.rock and any(self.flags[v] in (0x0c, 0x20) for v in parts)
            cabinet = len(set(xs)) > 1 and len(set(ys)) > 1 and not parts.keys() & (self.rock | self.feet)
            if entrance or cabinet:
                stamps[start] = [(x, y, tile) for tile, (x, y) in parts.items()]
        return stamps

    def _wall_ends(self, tiles, origin, stamped):
        # A masonry shaft joining two cross-walls carries its visible face at the south end.
        # Move that face through the shaft so the intervening sections and doors stay connected.
        for i in range(MAP, len(tiles) - MAP):
            if tiles[i] not in self.wall_feet or tiles[i + MAP] not in self.masonry:
                continue
            j = i + MAP
            while j < len(tiles) and tiles[j] in self.masonry:
                j += MAP
            if not stamped.keys().isdisjoint(range(i, j, MAP)):
                continue
            for cells in (tiles, origin):
                cells[i:j - MAP:MAP], cells[j - MAP] = cells[i + MAP:j:MAP], cells[i]

    def _learn_cliffs(self, maps, terrain):
        self.land = terrain.land
        self.paving = next((i for i in terrain.grounds.values() if i in self.known
                            and special_look(self.pictures[i]) == "paved"), self.land)
        colours = {i: Counter(self.pictures[i].get_flattened_data()) for i in self.known}
        stone = colours.get(self.paving, Counter()).keys() - colours.get(self.land, Counter()).keys()
        self.paved = {i for i, seen in colours.items() if sum(seen[c] for c in stone) > seen.total() / 4}
        self.floor = {i for i, seen in colours.items() if self.flags[i] == 0 and
                      any(seen.keys() <= colours[base].keys() for base in (self.land, self.paving) if base in colours)}
        self.rock = set(terrain.rock_tiles)
        solid = terrain.rock.get(0)
        dark = colours.get(solid, Counter()).most_common(1)
        if dark:
            self.rock.update(i for i, seen in colours.items() if self.flags[i] == self.flags[solid]
                             and seen[dark[0][0]] >= 5)
        # Some cliff faces contain no solid colour at all. They always sit directly under another cliff tile.
        for _ in range(2):
            self.rock.update(i for i, (above, _, _, _) in self.neighbours.items()
                             if self.flags[i] == self.flags.get(solid) and above and above.keys() <= self.rock)
        self.feet = {i for i, (above, _, _, _) in self.neighbours.items() if self.flags[i] == 0 and above
                     and above.keys() <= self.rock}
        # Webs use grey pixels too, but have earth below them. The floor a cliff face stands on
        # identifies the right foot more reliably than the colours of the face itself.
        earth = self.floor - self.paved
        paving = self.floor & self.paved
        self.web = {i for i in self.feet if stone & colours[i].keys() and self.neighbours[i][3].keys() & earth
                    and not self.neighbours[i][3].keys() & paving}
        for _ in range(2):
            self.web.update(i for i in self.rock if self.neighbours[i][3] and self.neighbours[i][3].keys() <= self.web)
        self.paved.difference_update(self.web)
        # A rare paved bend can be missing from the examples for a particular rock mask.
        # Its darkest outline is identical, pixel for pixel, to that of the earthen version.
        outlines = {}
        for i in (self.rock & colours.keys()) - self.web:
            shade = min(colours[i], key=sum)
            outlines[i] = shade, bytes(c == shade for c in self.pictures[i].get_flattened_data())
        paved_rims = {}
        for i in sorted(outlines, key=lambda k: len(colours[k].keys() - stone), reverse=True):
            if colours[i].keys() & stone and not any(side.keys() & earth for side in self.neighbours[i]):
                paved_rims[outlines[i]] = i
        self.paved_rim = {i: paved_rims[outline] for i, outline in outlines.items() if outline in paved_rims
                          and not colours[i].keys() & stone}
        self.paved.update(paved_rims.values())
        self.earth_rim = self.paved_rim.keys() | self.web
        self.masonry = {i for i in self.neighbours if self.flags[i] in (0x80, 0x0c)
                        and i not in self.rock and i not in self.decorations}
        self.wall_feet = {i for i, (above, _, _, _) in self.neighbours.items() if not self.flags[i] and len(above) > 1
                          and above.keys() <= self.masonry and i not in self.decorations}
        # What a wall's face shows under its cap: bare, or with a chest, a shelf, a bookcase standing against it.
        # A bookcase has a top of its own in the cap's row.
        built = {i for i in self.neighbours if self.flags[i] and i not in self.rock}
        self.face = {i for i, (above, _, _, _) in self.neighbours.items()
                     if above and i not in self.rock and i not in self.masonry and self.flags[i] != 0x20
                     and sum(n for k, n in above.items() if k in built) >= .93 * above.total()}
        self.fittings = self.face & self.decorations
        self.bare = {i for i in self.face - self.fittings if not self.flags[i]}
        self.tops = {i for i in self.masonry
                     if self.neighbours[i][3] and self.neighbours[i][3].keys() <= self.fittings}
        over = Counter()
        for i in self.face:
            over.update({k: n for k, n in self.neighbours[i][0].items() if k in self.masonry - self.tops})
        self.caps = {i for i, n in over.items() if n >= .03 * over.total()}  # what walls usually have above a face
        self.stamps = self._stamps()
        fixtures = {v for parts in self.stamps.values() for _, _, v in parts}
        self.solid = solid
        faces = defaultdict(Counter)
        feet = defaultdict(Counter)
        for tiles in maps:
            for i, tile in enumerate(tiles):
                if tile in self.rock and tile != solid and tile not in fixtures:
                    faces[self._surroundings(tiles, i, MAP)][tile] += 1
                elif tile in self.feet and i >= MAP:
                    feet[tiles[i - MAP], tile in self.paved][tile] += 1
        self.faces = faces
        self.choices = {}
        self.aprons = {key: counts.most_common(1)[0][0] for key, counts in feet.items()}

    def _surroundings(self, tiles, i, below):
        x, y = i % MAP, i // MAP
        mask = void = 0
        paved = tiles[i] in self.paved
        for bit, (dx, dy) in enumerate(((0, -1), (-1, 0), (0, 1), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1))):
            if 0 <= x + dx < MAP and 0 <= y + dy < MAP:
                other = tiles[i + dy * MAP + dx]
                if other == self.solid:
                    void |= 1 << bit
                if other not in self.rock:
                    mask |= 1 << bit
                    paved |= other in self.paved
            else:
                void |= 1 << bit
        tile = tiles[i]
        if tile in self.earth_rim or tile in self.paved:
            paved = tile in self.paved
        elif 0 <= i + below < len(tiles) and tiles[i + below] in self.feet:
            paved = tiles[i + below] in self.paved
        return mask, void, paved, tile in self.web

    def _draw_cliffs(self, tiles, moved, stamped):
        if not self.faces:
            return
        fits = {}
        for i, tile in enumerate(moved):
            if tile not in self.rock or tile == self.solid or i in stamped:
                continue
            key = self._surroundings(moved, i, -MAP)
            if key not in self.choices:
                # Side neighbours constrain the silhouette more strongly than corner neighbours.
                mask, void, paved, web = key
                best = {}
                for (other, back, grey, webbed), seen in self.faces.items():
                    delta = mask ^ other
                    cost = (delta.bit_count() + 2 * (delta & 15).bit_count() + (void ^ back).bit_count()
                            + 6 * (grey != paved))
                    for candidate, n in seen.items():
                        score = cost - min(n, 30) / 100 + 6 * (webbed and not web)
                        best[candidate] = min(best.get(candidate, 100), score)
                limit = min(best.values()) + 3
                choices = sorted((score, k) for k, score in best.items() if score <= limit)
                self.choices[key] = [(score, self.paved_rim.get(k, k)) for score, k in choices] if paved else choices
            fits[i] = self.choices[key]
            tiles[i] = fits[i][0][1]
        # Settle neighbouring bends against each other, including neighbours later in reading order.
        for cells in (fits, reversed(fits)):
            for i in cells:
                x, y = i % MAP, i // MAP
                near = [(side, tiles[i + dy * MAP + dx]) for side, (dx, dy) in enumerate(SIDES)
                        if 0 <= x + dx < MAP and 0 <= y + dy < MAP]
                tiles[i] = min(fits[i], key=lambda v: v[0] + 2 * sum(tile not in self.neighbours[v[1]][side]
                                                                     for side, tile in near))[1]
        usage = Counter(moved)
        ground = {p: max((k for k in self.floor if (k in self.paved) == p), key=lambda k: usage[k],
                         default=self.paving if p else self.land) for p in (False, True)}
        for i, tile in enumerate(moved):
            if (tile in self.feet or tile in self.floor) and i not in stamped:
                paved = tile in self.paved
                foot = self.aprons.get((tiles[i - MAP], paved)) if i >= MAP else None
                if foot is not None:
                    tiles[i] = foot
                elif tile in self.feet:
                    tiles[i] = ground[paved]

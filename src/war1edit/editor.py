"""Editing operations on a scenario, with undo and redo. No tkinter here."""
import copy
from dataclasses import replace

from .scenario import MAP, Route, Routes, Scenario, Unit, compress, expand
from .terrain import Terrain

UNDO_LIMIT = 100


def _clip(value: int) -> int:
    return max(0, min(MAP - 1, value))


def _inside(x: int, y: int) -> bool:
    return 0 <= x < MAP and 0 <= y < MAP


class Editor:
    def __init__(self, scenario: Scenario, tile_flags: dict[int, int] | None = None,
                 terrain: Terrain | None = None, slot_routes: dict[int, Routes] | None = None):
        self.scenario = scenario
        self.slot_routes = slot_routes or {}
        self.terrain = terrain  # the tileset's learned rules; without them there are no smart brushes
        # tile -> its usual passability; None: painting leaves passability alone
        self.tile_flags = terrain.usual_flag if terrain and tile_flags is None else tile_flags
        self.dirty = False
        self._undo: list[Scenario] = []
        self._redo: list[Scenario] = []
        self._grouping = False  # between begin() and end(): changes share one undo step
        self._grouped = False   # that step has already been recorded

    def begin(self) -> None:
        """Start of one user gesture (e.g. a mouse drag): its changes undo together."""
        self._grouping, self._grouped = True, False

    def end(self) -> None:
        self._grouping = False

    def _step(self) -> None:
        if self._grouping and self._grouped:
            return
        self._undo.append(copy.deepcopy(self.scenario))
        del self._undo[:-UNDO_LIMIT]
        self._redo.clear()
        self.dirty = True
        self._grouped = True

    def _swap(self, source: list[Scenario], target: list[Scenario]) -> bool:
        if not source:
            return False
        target.append(self.scenario)
        self.scenario = source.pop()
        self._grouping = False
        self.dirty = True
        return True

    def undo(self) -> bool:
        return self._swap(self._undo, self._redo)

    def redo(self) -> bool:
        return self._swap(self._redo, self._undo)

    def mark_saved(self) -> None:
        self.dirty = False

    def paint(self, x: int, y: int, tile: int) -> None:
        if not _inside(x, y) or self.scenario.tiles[y * MAP + x] == tile:
            return
        self._step()
        self._put(y * MAP + x, tile)

    def _put(self, cell: int, tile: int) -> None:
        self.scenario.tiles[cell] = tile
        if self.tile_flags is not None:
            self.scenario.flags[cell] = self.tile_flags.get(tile, 0)

    def set_flag(self, x: int, y: int, flag: int) -> None:
        if not _inside(x, y) or self.scenario.flags[y * MAP + x] == flag:
            return
        self._step()
        self.scenario.flags[y * MAP + x] = flag

    def smart(self, x: int, y: int, kind: str) -> None:
        """Paints land, water or forest and lets shores and wood edges follow."""
        if self.terrain is None or not _inside(x, y):
            return
        self._step()
        self.terrain.paint(self.scenario, x, y, kind)

    def bridge(self, x1: int, y1: int, x2: int, y2: int) -> bool:
        if self.terrain is None or not self.terrain.bridge(copy.deepcopy(self.scenario), x1, y1, x2, y2):
            return False  # tried on a copy first, so a bridge that does not fit costs no undo step
        self._step()
        return self.terrain.bridge(self.scenario, x1, y1, x2, y2)

    def fill(self, x1: int, y1: int, x2: int, y2: int, tile: int) -> None:
        self._step()
        for y in range(_clip(min(y1, y2)), _clip(max(y1, y2)) + 1):
            for x in range(_clip(min(x1, x2)), _clip(max(x1, x2)) + 1):
                self._put(y * MAP + x, tile)

    def add_unit(self, x: int, y: int, type: int, player: int, gold: int | None = None) -> int:
        self._step()
        self.scenario.units.append(Unit(_clip(x), _clip(y), type, player, gold))
        return len(self.scenario.units) - 1

    def move_unit(self, i: int, x: int, y: int) -> None:
        self.set_unit(i, x=_clip(x), y=_clip(y))

    def set_unit(self, i: int, **fields) -> None:
        changed = replace(self.scenario.units[i], **fields)  # TypeError on an unknown field, before any change
        self._step()
        self.scenario.units[i] = changed

    def remove_unit(self, i: int) -> None:
        self._step()
        del self.scenario.units[i]

    @property
    def routes(self) -> Routes:
        if self.scenario.routes is None:
            return self.slot_routes.get(self.scenario.slot, [])
        return self.scenario.routes

    def _edit_routes(self) -> Routes:
        self._step()
        if self.scenario.routes is None:
            self.scenario.routes = copy.deepcopy(self.routes)
        return self.scenario.routes

    def add_route(self) -> int:
        routes = self._edit_routes()
        routes.append(Route(100, []))
        return len(routes) - 1

    def remove_route(self, route: int) -> None:
        del self._edit_routes()[route]

    def set_route_weight(self, route: int, weight: int) -> None:
        current = self.routes[route]
        replace(current, weight=weight).validate()
        if weight != current.weight:
            self._edit_routes()[route].weight = weight

    def add_route_point(self, route: int, x: int, y: int) -> None:
        if _inside(x, y):
            self._edit_routes()[route].points.append((x, y))

    def move_route_point(self, route: int, point: int, x: int, y: int) -> None:
        if _inside(x, y) and self.routes[route].points[point] != (x, y):
            self._edit_routes()[route].points[point] = (x, y)

    def remove_route_point(self, route: int, point: int) -> None:
        del self._edit_routes()[route].points[point]

    def set_road(self, x: int, y: int, on: bool, kind: int = 0) -> None:
        self._set_cell("roads", x, y, on, kind)

    def set_wall(self, x: int, y: int, on: bool, kind: int = 0) -> None:
        self._set_cell("walls", x, y, on, kind)

    def _set_cell(self, name: str, x: int, y: int, on: bool, kind: int) -> None:
        cells = expand(getattr(self.scenario, name))
        if not _inside(x, y) or cells.get((x, y)) == (kind if on else None):
            return
        self._step()
        if on:
            cells[x, y] = kind
        else:
            del cells[x, y]
        setattr(self.scenario, name, compress(cells))

    def update(self, **fields) -> None:
        """Changes scenario-level settings (gold, lumber, allowed, camera, texts, slot)."""
        changed = replace(self.scenario, **fields)
        self._step()
        self.scenario = changed

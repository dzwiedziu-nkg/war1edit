"""A scenario: only what its author made. Saved as JSON; never contains game data."""
import json
from dataclasses import asdict, dataclass

from .i18n import t

MAP = 64
PLAYERS = 5
GOLD_MINE = 50
GOLD_STEP, GOLD_MAX = 250, 255 * 250  # the game stores a mine's gold as one byte of 250s
SLOTS = range(117, 141)  # archive entries of the 24 campaign levels
FORMAT, VERSION = "war1edit-scenario", 3  # older versions still open
# Fields older files lack: their default (the slot's own) and the first file version that may hold them. A file
# says the lowest version its fields need, so an older editor opens it when it can and refuses it when it would
# drop something on its next save.
OPTIONAL = {"routes": (None, 2), "victory": (None, 2), "heroes": (1, 2), "ai": (None, 3),
            "races": (None, 3), "upgrades": (None, 3), "next_slot": (None, 3),
            "controllers": (None, 3), "music": (None, 3)}
# How a mission is won (the game's own goal bits): build 6 farms and 2 more buildings, destroy players 1-3,
# bring the heroes out (Lothar, Garona onto exit cells), or both of the last two. None: as in the slot.
VICTORIES = (1, 2, 4, 6)
HEROES_MAX = 20
AI_LEVELS = ("easy", "normal", "hard")  # the computer opponent; None: as in the slot
UPGRADE_MAX = (2, 2, 2, 1, 1, 1, 1, 1, 1, 2)  # equipment tiers and learned spells, in header order


class ScenarioError(ValueError):
    pass


@dataclass
class Route:
    weight: int
    points: list[tuple[int, int]]

    def validate(self) -> None:
        if type(self.weight) is not int or not 0 <= self.weight <= 100:
            raise ScenarioError(t("err.route_weight"))
        if not isinstance(self.points, list):
            raise ScenarioError(t("err.routes"))
        for point in self.points:
            if (not isinstance(point, (tuple, list)) or len(point) != 2 or
                    any(type(v) is not int or not 0 <= v < MAP for v in point)):
                raise ScenarioError(t("err.routes"))


Routes = list[Route]


@dataclass
class Unit:
    x: int
    y: int
    type: int
    player: int
    gold: int | None = None  # gold mines only, and they must have it


@dataclass(frozen=True)
class Segment:
    """A rectangle of road or wall cells, corners inclusive."""
    x1: int
    y1: int
    x2: int
    y2: int
    kind: int


def _int(value, lo: int, hi: int, what: str) -> None:
    if type(value) is not int or not lo <= value <= hi:  # `type is`: True/False are not numbers here
        raise ScenarioError(f"{what}: expected a whole number {lo}..{hi}, got {value!r}")


def _ints(values, count: int, hi: int, what: str, lo: int = 0) -> None:
    if not isinstance(values, list) or len(values) != count:
        raise ScenarioError(f"{what}: expected a list of {count} numbers")
    for value in values:
        _int(value, lo, hi, what)


@dataclass
class Scenario:
    slot: int
    tileset: int  # 0 forest, 1 swamp, 2 dungeon
    tiles: list[int]
    flags: list[int]  # passability of every cell; a tile only suggests a default
    units: list[Unit]
    roads: list[Segment]
    walls: list[Segment]
    gold: list[int]
    lumber: list[int]
    allowed: int
    camera: tuple[int, int]
    objectives: str
    briefing: str
    routes: Routes | None = None  # inherit the mission slot's lists until edited
    victory: int | None = None    # one of VICTORIES, or the slot's own goal
    heroes: int = 1               # how many heroes must reach the exit, when that is part of the victory
    ai: str | None = None         # one of AI_LEVELS, or the slot's own computer opponent
    races: list[int] | None = None  # player 0, then the opponents
    upgrades: list[list[int]] | None = None  # rows of finished starting levels for owners 0–4
    next_slot: int | None = None  # 0 ends the campaign
    controllers: list[int] | None = None  # owners 1–3 only
    music: int | None = None

    @classmethod
    def blank(cls, slot: int, tileset: int, tile: int, flag: int = 0) -> "Scenario":
        return cls(slot, tileset, [tile] * (MAP * MAP), [flag] * (MAP * MAP), [], [], [],
                   [0] * PLAYERS, [0] * PLAYERS, 0, (0, 0), "", "")

    def validate(self) -> None:
        _int(self.slot, SLOTS[0], SLOTS[-1], "slot")
        _int(self.tileset, 0, 2, "tileset")
        _ints(self.tiles, MAP * MAP, 0xFFFF, "tiles")
        _ints(self.flags, MAP * MAP, 0xFFFF, "flags")
        for i, u in enumerate(self.units):
            _int(u.x, 0, MAP - 1, f"unit {i} x")
            _int(u.y, 0, MAP - 1, f"unit {i} y")
            _int(u.type, 0, 255, f"unit {i} type")
            _int(u.player, 0, PLAYERS - 1, f"unit {i} player")
            if u.type == GOLD_MINE:
                _int(u.gold, 0, GOLD_MAX, f"unit {i} (gold mine) gold")
                if u.gold % GOLD_STEP:
                    raise ScenarioError(f"unit {i} (gold mine) gold: must be a multiple of {GOLD_STEP}")
            elif u.gold is not None:
                raise ScenarioError(f"unit {i}: only gold mines hold gold")
        for name, segments in (("road", self.roads), ("wall", self.walls)):
            for i, s in enumerate(segments):
                for value in (s.x1, s.y1, s.x2, s.y2):
                    _int(value, 0, MAP - 1, f"{name} {i}")
                _int(s.kind, 0, 255, f"{name} {i} kind")
        _ints(self.gold, PLAYERS, 2**32 - 1, "gold")
        _ints(self.lumber, PLAYERS, 2**32 - 1, "lumber")
        _int(self.allowed, 0, 2**32 - 1, "allowed")
        _ints(list(self.camera), 2, MAP - 1, "camera")
        if self.routes is not None:
            if not isinstance(self.routes, list) or not all(isinstance(route, Route) for route in self.routes):
                raise ScenarioError(t("err.routes"))
            for route in self.routes:
                route.validate()
        if self.victory is not None and (type(self.victory) is not int or self.victory not in VICTORIES):
            raise ScenarioError(f"victory: expected one of {VICTORIES}")
        _int(self.heroes, 1, HEROES_MAX, "heroes")
        if self.ai is not None and self.ai not in AI_LEVELS:
            raise ScenarioError(f"ai: expected one of {AI_LEVELS}")
        if self.races is not None:
            _ints(self.races, 2, 1, "races")
        if self.upgrades is not None:
            if not isinstance(self.upgrades, list) or len(self.upgrades) != len(UPGRADE_MAX):
                raise ScenarioError(t("err.upgrade_rows"))
            for row, hi in enumerate(UPGRADE_MAX):
                _ints(self.upgrades[row], PLAYERS, hi, f"upgrades[{row}]")
        if self.next_slot is not None and (type(self.next_slot) is not int or self.next_slot not in (0, *SLOTS)):
            raise ScenarioError(t("err.next_slot"))
        if self.controllers is not None:
            _ints(self.controllers, 3, 2, "controllers", lo=1)
        if self.music is not None:
            _int(self.music, 2, 7, "music")
        for name in ("objectives", "briefing"):
            if not isinstance(getattr(self, name), str):
                raise ScenarioError(f"{name}: expected text")

    def to_dict(self) -> dict:
        fields = asdict(self)
        for name, (default, _) in OPTIONAL.items():
            if fields[name] == default:  # files without them stay as older versions wrote them
                del fields[name]
        version = max([1] + [OPTIONAL[name][1] for name in fields.keys() & OPTIONAL.keys()])
        return {"format": FORMAT, "version": version, **fields}

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_bytes(cls, data: bytes) -> "Scenario":
        """A scenario file as read from disk; tolerates the byte-order mark some editors add."""
        try:
            return cls.from_json(data.decode("utf-8-sig"))
        except UnicodeDecodeError:
            raise ScenarioError("not a scenario file: it is not UTF-8 text") from None

    @classmethod
    def from_json(cls, text: str) -> "Scenario":
        try:
            d = json.loads(text)
        except (ValueError, TypeError) as e:
            raise ScenarioError(f"damaged scenario file: {e!r}") from None
        return cls.from_dict(d)

    @classmethod
    def from_dict(cls, d: dict) -> "Scenario":
        try:
            if d.get("format") != FORMAT or d.get("version") not in range(1, VERSION + 1):
                raise ScenarioError(f"not a {FORMAT} file of version 1-{VERSION}: a newer war1edit may read it")
            routes = d.get("routes")
            if routes is not None and not isinstance(routes, list):
                raise ScenarioError(t("err.routes"))
            s = cls(slot=d["slot"], tileset=d["tileset"], tiles=d["tiles"], flags=d["flags"],
                    units=[Unit(**u) for u in d["units"]],
                    roads=[Segment(**r) for r in d["roads"]],
                    walls=[Segment(**w) for w in d["walls"]],
                    gold=d["gold"], lumber=d["lumber"], allowed=d["allowed"],
                    camera=tuple(d["camera"]), objectives=d["objectives"], briefing=d["briefing"],
                    routes=None if routes is None else [Route(**r) for r in routes],
                    **{name: d.get(name, default) for name, (default, _) in OPTIONAL.items() if name != "routes"})
        except ScenarioError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise ScenarioError(f"damaged scenario file: {e!r}") from None
        s.validate()
        for route in s.routes or []:
            route.points = [tuple(point) for point in route.points]
        return s


def expand(segments: list[Segment]) -> dict[tuple[int, int], int]:
    cells = {}
    for s in segments:
        for y in range(min(s.y1, s.y2), max(s.y1, s.y2) + 1):
            for x in range(min(s.x1, s.x2), max(s.x1, s.x2) + 1):
                cells[x, y] = s.kind
    return cells


def compress(cells: dict[tuple[int, int], int]) -> list[Segment]:
    """Horizontal runs of equal kind, ordered by row then column."""
    out: list[Segment] = []
    for (x, y), kind in sorted(cells.items(), key=lambda cell: (cell[0][1], cell[0][0])):
        last = out[-1] if out else None
        if last and (last.y1, last.x2, last.kind) == (y, x - 1, kind):
            out[-1] = Segment(last.x1, y, x, y, kind)
        else:
            out.append(Segment(x, y, x, y, kind))
    return out

"""The editor window. Everything that is not tkinter lives in the other modules."""
import contextlib
import hashlib
import locale
import os
import tkinter as tk
from colorsys import hsv_to_rgb
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from . import campaign, config, custom, rules
from .archive import Archive, ArchiveError
from .editor import Editor, MapArea
from .export import export_pud
from .gfx import (DECORATIONS, FIRST_BUILDING, FLAG_COLORS, TILE, UNIT_NAMES, Assets, GfxError, brightness, render_flags, render_map,
                  set_custom, special_look)
from .i18n import LANGUAGES, default_language, set_language, t
from .import_pud import import_pud, pud_tileset
from .install import (HEROES, InstallError, SlotInfo, _replace_file, backup_path, check, find_data_war, install,
                      undoable,
                      install_many, installed_scenarios, original_levels, restore_all, restore_slot, slot_infos)
from .level import (BRIEFING_MAX, LEVEL_MAX, OBJECTIVES_MAX, UNITS_MAX, LevelError, ai_preset, build_info,
                    encode_text, header_settings, races, read_level, slot_number, slot_race, tileset_of, victory_rule)
from .patch import (HIDDEN, LEVEL_PATCHED, MEDIVH, NEEDS, PATCHES, UNITS_PATCHED, find_exe, outdated, patch_state,
                    read_stats, restore, set_patches)
from .patch import backup_path as patch_backup  # install.backup_path is the one of DATA.WAR
from .play import PlayError, dosbox_command, play
from .pud import PudError
from .savegame import MAX_HP, Save
from .stats import CUSTOM as CUSTOM_TYPES
from .stats import UNITS as UNIT_STATS
from .rules import TABLES as STAT_TABLES
from .stats import views as stat_views
from .scenario import (AI_LEVELS, GOLD_MAX, GOLD_MINE, GOLD_STEP, HEROES_MAX, MAP, PLAYERS, UPGRADE_MAX,
                       VICTORIES, Scenario, ScenarioError, Unit)
from .terrain import Terrain

TOOLS = ("smart", "terrain", "decor", "units", "roads", "walls", "flags", "routes", "select", "area")
MINIMAP_SIZE = MAP * 2
PALETTES = ("terrain", "decor")  # tools that paint single tiles chosen from a palette: all of them, or the scenery
FLAGS = (0x00, 0x80, 0x40, 0x10, 0x0C, 0x20)
# What each bit of the "allowed" mask unlocks, (humans, orcs), by the names the game uses.
FEATURES = [("Footman", "Grunt"), ("Peasant", "Peon"), ("Catapult", "Catapult"), ("Knight", "Raider"),
            ("Archer", "Spearman"), ("Conjurer", "Warlock"), ("Cleric", "Necrolyte"), ("Farm", "Farm"),
            ("Barracks", "Barracks"), ("Church", "Temple"), ("Tower", "Tower"), ("Town Hall", "Town Hall"),
            ("Lumber Mill", "Lumber Mill"), ("Stable", "Kennel"), ("Blacksmith", "Blacksmith"),
            ("Healing", "Raise Dead"), ("Far Seeing", "Dark Vision"), ("Invisibility", "Unholy Armor"),
            ("Scorpions", "Spiders"), ("Rain of Fire", "Poison Cloud"), ("Water Elemental", "Daemon"),
            ("Road", "Road"), ("Wall", "Wall")]
PALETTE_COLUMNS, PALETTE_CELL = 8, 2 * TILE
MINE_GOLD_DEFAULT = 10000
NEUTRAL = PLAYERS - 1
EXTENSION = ".w1s"
CAMPAIGN_EXTENSION = ".w1c"
OTHER = object()  # from the list of slots: the extra button was chosen, not a slot
SAVE_BEFORE = ".war1edit-before"  # beside a saved game the editor changed: the file as it was before that
SAVE_PREVIEW = 512  # pixels of the map in the saved-game dialog: eight per cell
ERRORS = (InstallError, ScenarioError, LevelError, GfxError, ArchiveError, PlayError, PudError, OSError)
TEXT_WIDGETS = ("Entry", "TEntry", "Spinbox", "TSpinbox", "Text", "TCombobox")


def _route_color(index: int, count: int) -> str:
    rgb = hsv_to_rgb((0.1 + index / count) % 1, 0.6, 1)
    return "#%02x%02x%02x" % tuple(round(channel * 255) for channel in rgb)


def _system_language() -> str:
    try:
        return default_language(locale.getlocale()[0])
    except ValueError:
        return "en"


def _save(path: Path, data: bytes) -> None:
    """Writes beside the target and swaps, so a failed save never truncates the user's file."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError as e:
        e.filename = str(path)  # the file the user asked for, not the helper beside it
        raise
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)


class App(tk.Tk):
    def __init__(self, config_path: Path | None = None):
        super().__init__()
        self._config_path = config_path
        self.cfg = config.load(config_path)
        set_language(self.cfg["language"] if self.cfg["language"] in LANGUAGES else _system_language())
        # leave room for a taskbar and the title bar: the first Windows test screen was 1024x768
        width, height = min(1280, self.winfo_screenwidth() - 40), min(820, self.winfo_screenheight() - 160)
        self.geometry(f"{width}x{height}+20+20")
        self.data_war: Path | None = None
        self.original: Archive | None = None   # the untouched game: templates and graphics come from here
        self.slots: list[SlotInfo] = []
        self.editor: Editor | None = None
        self.assets: Assets | None = None
        self._custom: dict | None = None  # the custom units the lists and pictures were last made for
        self.path: Path | None = None
        self.selected: int | None = None       # index of the unit picked with the Select tool
        self.tile, self.unit_type, self.flag = 0, 0, 0x80
        self.kind = "water"                    # what the smart terrain brush paints
        self._offered: list[str] = []          # the kinds listed in the side panel, in its order
        self.tool = tk.StringVar(self, "terrain")
        self.player = tk.IntVar(self, 0)
        self.zoom = tk.IntVar(self, 2)
        self._tilesets: dict[int, tuple[Assets, Terrain]] = {}
        self._base: Image.Image | None = None
        self._photo = self._unit_photo = None
        self._palette: dict[str, tuple] = {}   # tool -> (tiles shown, their picture, the mark around the chosen one)
        self._redraw = self._reshow = None
        self._fill_from: tuple[int, int] | None = None
        self._play_note = ""                   # what "Play now" is doing, shown in the status bar
        # per DATA.WAR: its digest after this window's last install and the slots this window filled since; while the
        # file is unchanged, Play may replace those unasked (another editor window changes the digest)
        self._installed: dict[Path, tuple[bytes, set[int]]] = {}
        self._area: tuple[int, int, int, int] | None = None
        self._clipboard: MapArea | None = None
        self._route_drag: tuple[int, int] | None = None
        self._button = 0
        self._hover = self._last = (0, 0)
        self._build_menu()
        self._build_toolbar()
        self._build_body()
        self.protocol("WM_DELETE_WINDOW", self._cmd_quit)
        # Enter presses the button that has the keyboard, before a dialog takes it for its OK
        self.bind_class("TButton", "<Return>", lambda event: [event.widget.invoke(), "break"][1])
        for keys, action in (("<Control-z>", self.undo), ("<Control-y>", self.redo),
                             ("<Control-s>", self._guard(self._cmd_save)), ("<Delete>", self._delete_selected),
                             ("<Control-c>", self._copy_area), ("<Control-v>", self._paste_area)):
            self.bind(keys, lambda event, action=action: action())
        for number in range(1, len(TOOLS) + 1):  # 1-9, then 0 for the tenth
            self.bind(f"<KeyPress-{number % 10}>", lambda event, number=number: self._tool_shortcut(number))
        if self.cfg["game_dir"]:
            with contextlib.suppress(*ERRORS):  # a remembered folder that is gone is not worth a dialog
                self.open_game(Path(self.cfg["game_dir"]))
        self.set_tool("smart")

    @property
    def decorations(self) -> list[int]:
        """Tiles offered by the Decorations tool."""
        return self._palette["decor"][0] if self._palette else []

    @property
    def kinds(self) -> tuple[str, ...]:
        """Smart brushes the open scenario's tileset has."""
        return self.editor.terrain.kinds if self.editor else ()

    # ---- widgets ---------------------------------------------------------------------------

    def _build_menu(self) -> None:
        bar = tk.Menu(self)
        g = self._guard
        menus = (
            ("menu.file", (("menu.file.new", g(self._cmd_new)), ("menu.file.open", g(self._cmd_open)),
                           ("menu.file.save", g(self._cmd_save)), ("menu.file.save_as", g(self._cmd_save_as)),
                           None, ("menu.file.export_campaign", g(self._cmd_export_campaign)),
                           ("menu.file.import", g(self._cmd_import)),
                           ("menu.file.export64", g(lambda: self._cmd_export(1))),
                           ("menu.file.export128", g(lambda: self._cmd_export(2))),
                           ("menu.file.export128c", g(lambda: self._cmd_export(2, True))),
                           None, ("menu.file.quit", self._cmd_quit))),
            ("menu.scenario", (("menu.scenario.undo", self.undo), ("menu.scenario.redo", self.redo), None,
                               ("menu.scenario.settings", g(self._cmd_settings)),
                               ("menu.scenario.slot", g(self._cmd_change_slot)), None,
                               ("menu.scenario.mirror_lr", g(lambda: self._mirror_map(True))),
                               ("menu.scenario.mirror_tb", g(lambda: self._mirror_map(False))))),
            ("menu.game", (("menu.game.choose", g(self._cmd_choose_game)), None,
                           ("menu.game.install", g(self._cmd_install)),
                           ("menu.game.install_campaign", g(self._cmd_install_campaign)),
                           ("menu.game.play", g(self._cmd_play)),
                           ("menu.game.restore_slot", g(self._cmd_restore_slot)),
                           ("menu.game.restore_all", g(self._cmd_restore_all)), None,
                           ("menu.game.patches", g(self._cmd_patches)),
                           ("menu.game.stats", g(self._cmd_stats)),
                           ("menu.game.custom", g(self._cmd_custom)),
                           ("menu.game.edit_save", g(self._cmd_edit_save)))),
        )
        for title, items in menus:
            menu = tk.Menu(bar, tearoff=False)
            for item in items:
                if item is None:
                    menu.add_separator()
                else:
                    menu.add_command(label=t(item[0]), command=item[1])
            bar.add_cascade(label=t(title), menu=menu)
        view = tk.Menu(bar, tearoff=False)
        zoom = tk.Menu(view, tearoff=False)
        for factor in (1, 2, 3, 4):
            zoom.add_radiobutton(label=f"{factor}×", variable=self.zoom, value=factor,
                                 command=lambda factor=factor: self.set_zoom(factor))
        view.add_cascade(label=t("menu.view.zoom"), menu=zoom)
        language = tk.Menu(view, tearoff=False)
        self._language = tk.StringVar(self, self.cfg["language"] or _system_language())
        for code in LANGUAGES:
            language.add_radiobutton(label=t(f"lang.{code}"), variable=self._language, value=code,
                                     command=self._cmd_language)
        view.add_cascade(label=t("menu.view.language"), menu=language)
        bar.add_cascade(label=t("menu.view"), menu=view)
        self.configure(menu=bar)

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self, padding=(4, 3))
        bar.pack(side="top", fill="x")
        for name in TOOLS:
            ttk.Radiobutton(bar, text=t(f"tool.{name}"), style="Toolbutton", variable=self.tool, value=name,
                            command=lambda name=name: self.set_tool(name)).pack(side="left", padx=1)
        ttk.Label(bar, text=t("label.player")).pack(side="left", padx=(16, 4))
        owner = ttk.Combobox(bar, state="readonly", width=16, values=[self._player_name(p) for p in range(PLAYERS)])
        owner.current(0)
        owner.bind("<<ComboboxSelected>>", lambda event: self.player.set(owner.current()))
        self.player.trace_add("write", lambda *_: owner.current(self.player.get()))
        owner.pack(side="left")
        ttk.Label(bar, text=t("label.zoom")).pack(side="left", padx=(16, 4))
        zoom = ttk.Combobox(bar, state="readonly", width=4, values=["1×", "2×", "3×", "4×"])
        zoom.current(self.zoom.get() - 1)
        zoom.bind("<<ComboboxSelected>>", lambda event: self.set_zoom(zoom.current() + 1))
        self.zoom.trace_add("write", lambda *_: zoom.current(self.zoom.get() - 1))
        zoom.pack(side="left")
        ttk.Button(bar, text=t("menu.game.play"), command=self._guard(self._cmd_play)).pack(side="left", padx=(16, 0))

    def _build_body(self) -> None:
        self.status = ttk.Label(self, anchor="w", padding=(6, 3), relief="sunken")
        self.status.pack(side="bottom", fill="x")
        left = ttk.Frame(self, width=PALETTE_COLUMNS * PALETTE_CELL + 24)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.hint = ttk.Label(left, wraplength=PALETTE_COLUMNS * PALETTE_CELL + 8, padding=6, justify="left")
        self.hint.pack(side="top", fill="x")
        self._build_minimap(left)
        self._panels: dict[str, ttk.Frame] = {}

        panel = self._panels["smart"] = ttk.Frame(left)
        self.kind_list = tk.Listbox(panel, exportselection=False, activestyle="none", height=4)
        self.kind_list.bind("<<ListboxSelect>>", self._kind_chosen)
        self.kind_list.pack(fill="x", padx=6)

        self._palette_canvas: dict[str, tk.Canvas] = {}
        for name in PALETTES:
            panel = self._panels[name] = ttk.Frame(left)
            canvas = self._palette_canvas[name] = tk.Canvas(panel, width=PALETTE_COLUMNS * PALETTE_CELL,
                                                            highlightthickness=0, background="#202020")
            bar = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=bar.set)
            bar.pack(side="right", fill="y")
            canvas.pack(side="left", fill="y")
            canvas.bind("<Button-1>", lambda event, name=name: self._palette_click(event, name))
            self._bind_wheel(canvas)

        panel = self._panels["units"] = ttk.Frame(left)
        self.unit_preview = ttk.Label(panel, anchor="center")
        self.unit_preview.pack(side="bottom", fill="x", pady=6)
        self.unit_list = tk.Listbox(panel, exportselection=False, activestyle="none")
        self._fill_units()
        self.unit_list.bind("<<ListboxSelect>>", self._unit_chosen)
        bar = ttk.Scrollbar(panel, orient="vertical", command=self.unit_list.yview)
        self.unit_list.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.unit_list.pack(side="left", fill="both", expand=True)

        panel = self._panels["flags"] = ttk.Frame(left)
        self.flag_list = tk.Listbox(panel, exportselection=False, activestyle="none", height=len(FLAGS))
        for row, value in enumerate(FLAGS):
            self.flag_list.insert("end", "  " + t(f"flag.{value}"))
            if value in FLAG_COLORS:
                self.flag_list.itemconfigure(row, background="#%02x%02x%02x" % FLAG_COLORS[value], foreground="#000000")
        self.flag_list.selection_set(FLAGS.index(self.flag))
        self.flag_list.bind("<<ListboxSelect>>", self._flag_chosen)
        self.flag_list.pack(fill="x", padx=6)

        panel = self._panels["routes"] = ttk.Frame(left, padding=6)
        route_box = ttk.Frame(panel)
        route_box.pack(fill="x")
        self.route_list = tk.Listbox(route_box, exportselection=False, activestyle="none", height=6)
        bar = ttk.Scrollbar(route_box, orient="vertical", command=self.route_list.yview)
        self.route_list.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.route_list.pack(side="left", fill="x", expand=True)
        self.route_list.bind("<<ListboxSelect>>", self._route_chosen)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=4)
        self.route_add = ttk.Button(buttons, text=t("routes.add"), command=self._add_route)
        self.route_add.pack(side="left")
        self.route_remove = ttk.Button(buttons, text=t("routes.remove"), command=self._remove_route)
        self.route_remove.pack(side="left", padx=4)
        ttk.Label(panel, text=t("routes.weight")).pack(side="left", anchor="n")
        self.route_weight = ttk.Combobox(panel, state="disabled", width=5, values=list(range(101)))
        self.route_weight.pack(side="left", anchor="n", padx=4)
        self.route_weight.bind("<<ComboboxSelected>>", self._route_weight_chosen)

        panel = self._panels["select"] = ttk.Frame(left, padding=8)
        self.props_title = ttk.Label(panel, wraplength=PALETTE_COLUMNS * PALETTE_CELL, justify="left")
        self.props_title.pack(anchor="w", pady=(0, 8))
        ttk.Label(panel, text=t("props.owner")).pack(anchor="w")
        self.props_owner = ttk.Combobox(panel, state="disabled", values=[self._player_name(p) for p in range(PLAYERS)])
        self.props_owner.bind("<<ComboboxSelected>>", lambda event: self._edit_selected(player=self.props_owner.current()))
        self.props_owner.pack(fill="x", pady=(0, 8))
        ttk.Label(panel, text=t("props.gold")).pack(anchor="w")
        self._gold = tk.StringVar(self)
        self.props_gold = ttk.Spinbox(panel, from_=0, to=GOLD_MAX, increment=GOLD_STEP, textvariable=self._gold,
                                      state="disabled", command=self._gold_edited)
        self.props_gold.bind("<Return>", lambda event: self._gold_edited())
        self.props_gold.bind("<FocusOut>", lambda event: self._gold_edited())
        self.props_gold.pack(fill="x", pady=(0, 8))
        self.props_delete = ttk.Button(panel, text=t("props.delete"), state="disabled", command=self._delete_selected)
        self.props_delete.pack(anchor="w")
        self._panels["roads"] = self._panels["walls"] = self._panels["area"] = ttk.Frame(left)

        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True)
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(right, background="#101010", highlightthickness=0)
        hbar = ttk.Scrollbar(right, orient="horizontal", command=self.canvas.xview)
        vbar = ttk.Scrollbar(right, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=lambda a, b: (hbar.set(a, b), self._show_soon()),
                              yscrollcommand=lambda a, b: (vbar.set(a, b), self._show_soon()))
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        self._image_item = self.canvas.create_image(0, 0, anchor="nw")
        self._fill_item = self.canvas.create_rectangle(0, 0, 0, 0, outline="#ffffff", dash=(4, 3), state="hidden")
        self._selection_item = self.canvas.create_rectangle(0, 0, 0, 0, outline="#ffff00", width=2, state="hidden")
        for button in (1, 3):
            self.canvas.bind(f"<ButtonPress-{button}>", lambda e, b=button: self._press(*self._cell(e.x, e.y), b, bool(e.state & 1)))
            self.canvas.bind(f"<B{button}-Motion>", lambda e: self._drag(*self._cell(e.x, e.y)))
            self.canvas.bind(f"<ButtonRelease-{button}>", lambda e: self._release(*self._cell(e.x, e.y)))
        self.canvas.bind("<Motion>", self._moved)
        self.canvas.bind("<Configure>", lambda event: self._show_soon())
        self._bind_wheel(self.canvas)

    def _bind_wheel(self, widget: tk.Canvas) -> None:
        def scroll(event, direction=0):
            step = direction or (-1 if event.delta > 0 else 1)
            (widget.xview_scroll if event.state & 1 else widget.yview_scroll)(step * 2, "units")
        widget.bind("<MouseWheel>", scroll)  # Windows, macOS, and X11 with Tk 9
        widget.bind("<Button-4>", lambda event: scroll(event, -1))  # X11 with older Tk
        widget.bind("<Button-5>", lambda event: scroll(event, 1))

    # ---- small helpers ---------------------------------------------------------------------

    def _player_name(self, player: int) -> str:
        if player == 0:
            return t("player.0")
        return t("player.4") if player == NEUTRAL else t("player.computer", n=player)

    def _slot_name(self, info: SlotInfo) -> str:
        return t("slot.name", race=t(f"race.{info.race}"), n=info.number, tileset=t(f"tileset.{info.tileset}"))

    def _slot_label(self, info: SlotInfo) -> str:
        label = t("slot.label", name=self._slot_name(info), goal=info.objectives.replace("\n", " "))
        return label + (t("slot.modified") if info.modified else "")

    def _slot_info(self, slot: int) -> SlotInfo:
        return next(info for info in self.slots if info.slot == slot)

    def _guard(self, action):
        """Menu actions report trouble in a dialog instead of a traceback."""
        def run():
            try:
                action()
            except OSError as e:
                self._error(t("err.file", path=e.filename or "", reason=e.strerror or e))
            except ERRORS as e:
                self._error(e)
        return run

    def _error(self, message) -> None:
        messagebox.showerror(t("app.title"), str(message), parent=self)

    def _info(self, message: str) -> None:
        messagebox.showinfo(t("app.title"), message, parent=self)

    def _ask(self, message: str) -> bool:
        return messagebox.askokcancel(t("app.title"), message, icon="warning", parent=self)

    def _choose(self, message: str) -> bool | None:
        """Yes, no, or None for leaving the whole thing be."""
        return messagebox.askyesnocancel(t("app.title"), message, parent=self)

    def _need_game(self) -> Path:
        if self.data_war is None:
            raise InstallError("err.need_game")
        return self.data_war

    def _need_scenario(self) -> Editor:
        if self.editor is None:
            raise InstallError("err.need_scenario")
        return self.editor

    def _may_discard(self) -> bool:
        return not (self.editor and self.editor.dirty) or self._ask(t("ask.discard"))

    def _kind_labels(self, tileset: int, terrain: Terrain) -> dict[str, str]:
        """What the Terrain tool offers, in the order shown, with names. Grass shades are named by how they look."""
        def bright(tile):
            return brightness(self.assets.tiles[tile])

        def look(tile):
            return special_look(self.assets.tiles[tile])

        shades = sorted((kind for kind in terrain.kinds if kind.startswith("ground:")),
                        key=lambda kind: ((None, "paved", "carpet").index(look(int(kind[7:]))), bright(int(kind[7:]))))
        labels = {kind: t(f"kind.{kind}") for kind in ("water", "forest") if kind in terrain.kinds}
        labels["land"] = t("kind.floor" if terrain.rock else "kind.land")
        if terrain.rock:
            labels["rock"] = t("kind.rock")
        seen = {"darker": 0, "lighter": 0}
        for kind in shades:
            tile = int(kind[7:])
            if look(tile):
                labels[kind] = t(f"kind.{look(tile)}")
                continue
            sort = "darker" if bright(tile) < bright(terrain.land) else "lighter"
            seen[sort] += 1
            labels[kind] = t(f"kind.{sort}.{tileset}") + (f" {seen[sort]}" if seen[sort] > 1 else "")
        labels.update({kind: t(f"kind.{kind}") for kind in ("path", "bridge") if kind in terrain.kinds})
        labels.update({kind: t("kind.ruin", size=kind[5:].replace("x", "×")) for kind in terrain.kinds
                       if kind.startswith("ruin:")})
        return labels

    def _tileset(self, tileset: int) -> tuple[Assets, Terrain]:
        """Graphics and terrain rules of a tileset, read once from the original game."""
        if tileset not in self._tilesets:
            slot = next(info.slot for info in self.slots if info.tileset == tileset)
            self._tilesets[tileset] = (Assets.load(self.original, self.original.get(slot)),
                                       Terrain.learn(original_levels(self.original, tileset)))
        return self._tilesets[tileset]

    # ---- game and scenario files -----------------------------------------------------------

    def open_game(self, game_dir: Path) -> None:
        data_war = find_data_war(Path(game_dir))
        slots = slot_infos(data_war)
        backup = backup_path(data_war)
        original = Archive.from_bytes((backup if backup.exists() else data_war).read_bytes())
        self.data_war, self.slots, self.original = data_war, slots, original
        if self.editor:
            self.editor.slot_routes = {info.slot: info.routes for info in slots}
        self._tilesets.clear()
        self.cfg["game_dir"] = str(game_dir)
        self._load_custom()
        if self.editor:  # the open map is drawn with this game's pictures from now on
            self.assets = self._tileset(self.editor.scenario.tileset)[0]
            self._base = None
        with contextlib.suppress(OSError):  # an unwritable settings folder must not stop the editor
            config.save(self.cfg, self._config_path)
        self._changed()

    def new_scenario(self, slot: int, from_original: bool) -> None:
        self._need_game()
        level = read_level(self.original, slot)
        if not from_original:
            terrain = self._tileset(level.tileset)[1]
            # the ground the smart brush gives back when it erases; underground, solid rock to dig in
            ground = terrain.rock[0] if terrain.rock else terrain.land
            flag = terrain.usual_flag.get(ground, 0)
            level = replace(level, tiles=[ground] * (MAP * MAP), flags=[flag] * (MAP * MAP),
                            units=[], roads=[], walls=[], camera=(0, 0), objectives="", briefing="")
            terrain.weave(level, [(x, y) for y in range(MAP) for x in range(MAP)])
        self._set_scenario(replace(level, routes=None), None)

    def load_scenario(self, path: Path) -> None:
        self._need_game()
        self._set_scenario(Scenario.from_bytes(Path(path).read_bytes()), Path(path))

    def import_war2(self, path: Path, slot: int | None = None) -> dict[str, int] | None:
        """Open a PUD as an unsaved scenario, offering matching slots when none was given."""
        self._need_game()
        data = Path(path).read_bytes()
        if slot is None:
            tileset = pud_tileset(data)
            fitting = [info for info in self.slots if info.tileset == tileset]
            info, _ = self._choose_slot(t("menu.file.import"), t("dialog.new.hint"), fitting)
            if not info:
                return None
            slot = info.slot
        level = read_level(self.original, slot)
        assets, terrain = self._tileset(level.tileset)
        s, notes = import_pud(data, level, terrain, assets.footprints, assets.tiles, self._units_limit())
        self._set_scenario(s, None)
        self.editor.dirty = True
        self._changed()
        return notes

    def save_scenario(self, path: Path) -> None:
        editor = self._need_scenario()
        editor.scenario.validate()
        _save(Path(path), editor.scenario.to_json().encode("utf-8"))
        editor.mark_saved()
        self.path = Path(path)
        self._changed()

    def export_war2(self, path: Path, scale: int, compact_bases: bool = False) -> dict[str, int]:
        """Writes the scenario as a WarCraft II map; returns the counts of what could not be carried over."""
        editor = self._need_scenario()
        data, notes = export_pud(editor.scenario, editor.terrain, self.assets.tiles, self.assets.footprints, scale,
                                 compact_bases)
        _save(Path(path), data)
        return notes

    def _set_scenario(self, s: Scenario, path: Path | None) -> None:
        self.assets, terrain = self._tileset(s.tileset)
        self.editor = Editor(s, terrain=terrain, slot_routes={info.slot: info.routes for info in self.slots})
        self.path, self.selected = path, None
        self._area = None
        self.tile = s.tiles[0]
        self._build_palettes()
        labels = self._kind_labels(s.tileset, terrain)
        offered = list(labels)
        self.kind_list.delete(0, "end")
        self.kind_list.configure(height=max(4, len(offered)))
        if len(terrain.kinds) > 1:
            self.kind_list.insert("end", *labels.values())
            self.kind = self.kind if self.kind in offered else offered[0]
            self.kind_list.selection_set(offered.index(self.kind))
        self._offered = offered
        self.set_tool(self.tool.get())
        self._unit_chosen()
        self.update_idletasks()
        self._set_scrollregion()
        self.canvas.xview_moveto(max(0, s.camera[0] - 4) / MAP)
        self.canvas.yview_moveto(max(0, s.camera[1] - 4) / MAP)
        self._changed()

    # ---- tools -----------------------------------------------------------------------------

    def set_tool(self, name: str) -> None:
        self.tool.set(name)
        self._route_drag = None
        for panel in set(self._panels.values()):
            panel.pack_forget()
        self._panels[name].pack(side="top", fill="both", expand=True)
        if name == "smart" and self.editor and len(self.kinds) < 2:
            hint = t("smart.unavailable")
        else:
            hint = "" if name == "select" else t("hint.cells" if name in ("roads", "walls") else f"hint.{name}")
        self.hint.configure(text=(hint + " " + t("hint.tool_key", number=(TOOLS.index(name) + 1) % 10)).strip())
        if name == "decor" and self.decorations and self.tile not in self.decorations:
            self.tile = self.decorations[0]  # or the first click would paint whatever the Tiles tool held
            self._mark_tile()
        if name != "select":
            self.selected = None
        if name != "area":
            self._area = None
        self._changed()

    def set_zoom(self, factor: int) -> None:
        self.zoom.set(factor)
        self._set_scrollregion()
        self._show_soon()
        self._draw_routes()  # drawn in screen pixels: they must follow the new size at once

    def _set_scrollregion(self) -> None:
        # Only here and when a scenario is opened: setting it fires the scroll callbacks, which redraw.
        side = MAP * TILE * self.zoom.get()
        self.canvas.configure(scrollregion=(0, 0, side, side))

    def undo(self) -> None:
        if self.editor and self.editor.undo():
            self.selected = None
            self._route_drag = None
            self._changed()

    def redo(self) -> None:
        if self.editor and self.editor.redo():
            self.selected = None
            self._route_drag = None
            self._changed()

    def click_map(self, x: int, y: int, button: int = 1) -> None:
        """One click on a map cell, exactly as the mouse would do it."""
        self._press(x, y, button, False)
        self._release(x, y)

    def _cell(self, x: int, y: int) -> tuple[int, int]:
        size = TILE * self.zoom.get()
        return int(self.canvas.canvasx(x) // size), int(self.canvas.canvasy(y) // size)

    def _unit_at(self, x: int, y: int) -> int | None:
        units = self.editor.scenario.units
        for i in range(len(units) - 1, -1, -1):  # the one drawn last is on top
            w, h = self.assets.footprints.get(units[i].type, (1, 1))
            if units[i].x <= x < units[i].x + w and units[i].y <= y < units[i].y + h:
                return i
        return None

    def _press(self, x: int, y: int, button: int, shift: bool) -> None:
        editor = self.editor
        if editor is None:
            return
        self._gold_edited()      # gold typed for the selected mine belongs to that mine, not the next one
        self.canvas.focus_set()  # and Delete now means "delete the unit", not "delete a character"
        editor.begin()
        self._button = button
        inside = 0 <= x < MAP and 0 <= y < MAP
        tool = self.tool.get()
        if tool == "area" and shift and inside and button == 1 and self._area is not None:
            self._extend_area(x, y)  # the other corner can be a whole minimap scroll away
            return
        self._last = (x, y)
        if tool == "area":
            self._area = (x, y, x, y) if inside and button == 1 else None
            self._show_selection()
            return
        if tool == "smart" and button == 1 and self.kind == "bridge":
            self._fill_from = (x, y)
        elif tool in PALETTES and button == 3:
            if inside:
                self.tile = editor.scenario.tiles[y * MAP + x]
                self._mark_tile()
        elif tool in PALETTES and shift:
            self._fill_from = (x, y)
        elif tool == "units" and button == 3:
            hit = self._unit_at(x, y)
            if hit is not None:
                editor.remove_unit(hit)
        elif tool == "units" and inside:
            mine = self.unit_type == GOLD_MINE
            editor.add_unit(x, y, self.unit_type, NEUTRAL if mine else self.player.get(),
                            MINE_GOLD_DEFAULT if mine else None)
        elif tool == "flags" and button == 3:
            if inside and editor.scenario.flags[y * MAP + x] in FLAGS:
                self.flag = editor.scenario.flags[y * MAP + x]
                self.flag_list.selection_clear(0, "end")
                self.flag_list.selection_set(FLAGS.index(self.flag))
        elif tool == "select":
            self.selected = self._unit_at(x, y)
        elif tool == "routes" and inside and self.route_list.curselection():
            route = self.route_list.curselection()[0]
            points = editor.routes[route].points
            self._route_drag = None
            point = next((i for i in reversed(range(len(points))) if points[i] == (x, y)), None)
            if point is not None:
                if button == 3:
                    editor.remove_route_point(route, point)
                else:
                    self._route_drag = (route, point)
            elif button == 1:
                self._route_drag = (route, len(points))
                editor.add_route_point(route, x, y)
        else:
            self._apply(x, y)
        self._changed()

    def _apply(self, x: int, y: int, dragging: bool = False) -> None:
        """The part of a tool that repeats while the mouse is dragged."""
        editor, tool, on = self.editor, self.tool.get(), self._button == 1
        if tool == "smart":
            kind = self.kind if on else "land"  # the right button always gives land back
            stamped = dragging and kind.startswith("ruin:")  # a ruin is one click; dragging on would pile them up
            if kind in self.kinds and kind != "bridge" and len(self.kinds) > 1 and not stamped:
                editor.smart(x, y, kind)
        elif tool in PALETTES and on and self._fill_from is None:
            editor.paint(x, y, self.tile)
        elif tool == "roads":
            editor.set_road(x, y, on, self.player.get())
        elif tool == "walls":
            editor.set_wall(x, y, on, self.player.get())
        elif tool == "flags" and on:
            editor.set_flag(x, y, self.flag)
        elif tool == "select" and on and self.selected is not None:
            editor.move_unit(self.selected, x, y)

    def _drag(self, x: int, y: int) -> None:
        if self.editor is None:
            return
        self._hover = (x, y)
        if self.tool.get() == "area":
            self._extend_area(x, y)
            self._update_status()
            return
        if self.tool.get() == "routes":
            if self._route_drag is not None:
                self.editor.move_route_point(*self._route_drag, x, y)
                self._changed()
            return
        if self._fill_from is not None:
            size = TILE * self.zoom.get()
            (x0, x1), (y0, y1) = sorted((self._fill_from[0], x)), sorted((self._fill_from[1], y))
            if self.tool.get() == "smart":  # a bridge: three cells wide around the line being dragged
                fx, fy = self._fill_from
                if x1 - x0 >= y1 - y0:
                    y0, y1 = fy - 1, fy + 1
                else:
                    x0, x1 = fx - 1, fx + 1
            self.canvas.coords(self._fill_item, x0 * size, y0 * size, (x1 + 1) * size, (y1 + 1) * size)
            self.canvas.itemconfigure(self._fill_item, state="normal")
        (x0, y0), self._last = self._last, (x, y)
        steps = max(abs(x - x0), abs(y - y0))
        path = self.tool.get() == "smart" and self.kind == "path" and self._button == 1
        px, py = x0, y0
        for i in range(1, steps + 1):  # the mouse reports only some positions: fill in the cells between
            cx, cy = x0 + round((x - x0) * i / steps), y0 + round((y - y0) * i / steps)
            if path and cx != px and cy != py:
                self._apply(px, cy, True)  # a path goes from cell to cell by their sides, never corner to corner
            self._apply(cx, cy, True)
            px, py = cx, cy
        self._changed()

    def _release(self, x: int, y: int) -> None:
        if self.editor is None:
            return
        self._button = 0
        if self.tool.get() == "area":
            self._extend_area(x, y)
            self.editor.end()
            return
        if self._route_drag is not None:
            self.editor.move_route_point(*self._route_drag, x, y)
            self._route_drag = None
        if self._fill_from is not None:
            if self.tool.get() == "smart":
                self.editor.bridge(*self._fill_from, x, y)
            else:
                self.editor.fill(*self._fill_from, x, y, self.tile)
            self._fill_from = None
            self.canvas.itemconfigure(self._fill_item, state="hidden")
        self.editor.end()
        self._changed()

    def _moved(self, event) -> None:
        self._hover = self._cell(event.x, event.y)
        self._update_status()

    # ---- map shortcuts and rectangles -------------------------------------------------------

    def _map_shortcuts_active(self) -> bool:
        focus = self.focus_get()
        return not self._button and (focus is None or focus.winfo_class() not in TEXT_WIDGETS)

    def _tool_shortcut(self, key: int) -> None:
        if self._map_shortcuts_active():
            self.set_tool(TOOLS[key - 1])

    def _extend_area(self, x: int, y: int) -> None:
        if self._area is None:
            return
        x1, x2 = sorted((self._last[0], min(MAP - 1, max(0, x))))
        y1, y2 = sorted((self._last[1], min(MAP - 1, max(0, y))))
        self._area = (x1, y1, x2, y2)
        self._show_selection()

    def _copy_area(self) -> None:
        if self._area is not None and self._map_shortcuts_active():
            self._clipboard = self.editor.copy_area(*self._area)

    def _paste_area(self) -> None:
        if not self.editor or self._clipboard is None or not self._map_shortcuts_active():
            return
        px, py = self.canvas.winfo_pointerxy()
        x, y = px - self.canvas.winfo_rootx(), py - self.canvas.winfo_rooty()
        if 0 <= x < self.canvas.winfo_width() and 0 <= y < self.canvas.winfo_height():
            self.editor.paste_area(self._clipboard, *self._cell(x, y))
            self.selected = None
            self._changed()

    def _mirror_map(self, horizontal: bool) -> None:
        editor = self._need_scenario()
        self._gold_edited()
        editor.mirror_map(horizontal, self.assets.footprints, self.decorations, self.assets.tiles)
        self._area = self.selected = None
        self._changed()

    # ---- palettes and properties -----------------------------------------------------------

    def _build_palettes(self) -> None:
        tiles = self.assets.tiles
        shown = {"terrain": list(range(len(tiles))),
                 "decor": [tile for tile in DECORATIONS[self.assets.tileset] if tile < len(tiles)]}
        for name, canvas in self._palette_canvas.items():
            rows = max(1, -(-len(shown[name]) // PALETTE_COLUMNS))
            sheet = Image.new("RGB", (PALETTE_COLUMNS * TILE, rows * TILE), (32, 32, 32))
            for i, tile in enumerate(shown[name]):
                sheet.paste(tiles[tile], (i % PALETTE_COLUMNS * TILE, i // PALETTE_COLUMNS * TILE))
            sheet = sheet.resize((sheet.width * PALETTE_CELL // TILE, sheet.height * PALETTE_CELL // TILE),
                                 Image.Resampling.NEAREST)
            photo = ImageTk.PhotoImage(sheet, master=self)
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=photo)
            canvas.configure(scrollregion=(0, 0, sheet.width, sheet.height))
            self._palette[name] = (shown[name], photo, canvas.create_rectangle(0, 0, 0, 0, outline="#ffff00", width=2))
        self._mark_tile()

    def _mark_tile(self) -> None:
        for name, (shown, _, mark) in self._palette.items():
            canvas = self._palette_canvas[name]
            if self.tile in shown:
                at = shown.index(self.tile)
                x, y = at % PALETTE_COLUMNS * PALETTE_CELL, at // PALETTE_COLUMNS * PALETTE_CELL
                canvas.coords(mark, x + 1, y + 1, x + PALETTE_CELL - 1, y + PALETTE_CELL - 1)
            canvas.itemconfigure(mark, state="normal" if self.tile in shown else "hidden")

    def _palette_click(self, event, name: str) -> None:
        if name not in self._palette:
            return
        canvas, shown = self._palette_canvas[name], self._palette[name][0]
        column = int(canvas.canvasx(event.x)) // PALETTE_CELL
        at = int(canvas.canvasy(event.y)) // PALETTE_CELL * PALETTE_COLUMNS + column
        if column < PALETTE_COLUMNS and at < len(shown):
            self.tile = shown[at]
            self._mark_tile()

    def _fill_units(self) -> None:
        """The list of units to place: the game's, and the custom ones of the game at hand."""
        self.unit_types = sorted(UNIT_NAMES)
        if self.unit_type not in self.unit_types:
            self.unit_type = self.unit_types[0]
        self.unit_list.delete(0, "end")
        self.unit_list.insert("end", *(UNIT_NAMES[kind] for kind in self.unit_types))
        self.unit_list.selection_set(self.unit_types.index(self.unit_type))

    def _load_custom(self) -> None:
        """Learns the custom units of the game at hand: they join the list, drawn as the units they are made from."""
        units = {}
        with contextlib.suppress(InstallError):  # no WAR.EXE the editor knows: no custom units
            exe = find_exe(Path(self.cfg["game_dir"]))
            units = custom.read(exe, self.data_war)
            try:
                custom.sync(exe, self.data_war)  # after a restored archive or a change that stopped half-way
            except InstallError as e:
                self._info(t("custom.out_of_step", reason=e))
        units = {kind: (unit.name, unit.donor, unit.sprite) for kind, unit in units.items()}
        if units == self._custom:
            return
        self._custom = units
        set_custom(units)
        self._tilesets.clear()  # their pictures are read with the rest
        if self.editor:
            self.assets = self._tileset(self.editor.scenario.tileset)[0]
            self._base = None
        self._fill_units()
        self._unit_chosen()

    def _unit_chosen(self, event=None) -> None:
        if event is not None and self.unit_list.curselection():
            self.unit_type = self.unit_types[self.unit_list.curselection()[0]]
        sprite = self.assets.sprites.get(self.unit_type) if self.assets else None
        if sprite:
            big = sprite.resize((sprite.width * 2, sprite.height * 2), Image.Resampling.NEAREST)
            self._unit_photo = ImageTk.PhotoImage(big, master=self)
            self.unit_preview.configure(image=self._unit_photo)

    def _kind_chosen(self, event=None) -> None:
        if self.kind_list.curselection():
            self.kind = self._offered[self.kind_list.curselection()[0]]

    def _flag_chosen(self, event=None) -> None:
        if self.flag_list.curselection():
            self.flag = FLAGS[self.flag_list.curselection()[0]]

    def _selected_unit(self):
        units = self.editor.scenario.units if self.editor else []
        if self.selected is None or self.selected >= len(units):
            self.selected = None
            return None
        return units[self.selected]

    def _show_properties(self) -> None:
        unit = self._selected_unit()
        if unit is None:
            self.props_title.configure(text=t("props.none"))
            for widget in (self.props_owner, self.props_gold, self.props_delete):
                widget.configure(state="disabled")
            return
        self.props_title.configure(text=f"{UNIT_NAMES.get(unit.type, f'#{unit.type}')}  ({unit.x}, {unit.y})")
        self.props_owner.configure(state="readonly")
        self.props_owner.current(unit.player)
        self.props_delete.configure(state="normal")
        self.props_gold.configure(state="normal" if unit.type == GOLD_MINE else "disabled")
        if unit.type == GOLD_MINE and self.focus_get() is not self.props_gold:
            self._gold.set(str(unit.gold))

    def _edit_selected(self, **fields) -> None:
        if self._selected_unit() is not None:
            self.editor.set_unit(self.selected, **fields)
            self._changed()

    def _gold_edited(self) -> None:
        unit = self._selected_unit()
        if unit is None or unit.type != GOLD_MINE or self._gold.get() == str(unit.gold):
            return
        text = self._gold.get()
        if not text.isdigit() or int(text) > GOLD_MAX or int(text) % GOLD_STEP:
            self._gold.set(str(unit.gold))
            self._error(t("err.mine_gold", step=GOLD_STEP, limit=GOLD_MAX))
            return
        self._edit_selected(gold=int(text))

    def _delete_selected(self) -> None:
        if not self._map_shortcuts_active():
            return  # Delete belongs to the text being typed
        if self._area is not None:
            self.editor.clear_area(*self._area)
            self._changed()
        elif self._selected_unit() is not None:
            self.editor.remove_unit(self.selected)
            self.selected = None
            self._changed()

    def _add_route(self) -> None:
        self._route_panel(self.editor.add_route())
        self._changed()

    def _remove_route(self) -> None:
        self.editor.remove_route(self.route_list.curselection()[0])
        self._changed()

    def _route_weight_chosen(self, event=None) -> None:
        self.editor.set_route_weight(self.route_list.curselection()[0], int(self.route_weight.get()))
        self._changed()

    def _route_chosen(self, event=None) -> None:
        selected = self.route_list.curselection()
        self.route_remove.configure(state="normal" if selected else "disabled")
        self.route_weight.configure(state="readonly" if selected else "disabled")
        self.route_weight.set(self.editor.routes[selected[0]].weight if selected else "")
        if event is not None:
            self._draw_routes()

    def _route_panel(self, select: int | None = None) -> None:
        routes = self.editor.routes if self.editor else []
        labels = tuple(t("routes.name", n=i, weight=r.weight) for i, r in enumerate(routes, 1))
        if labels != self.route_list.get(0, "end"):
            selected = self.route_list.curselection()
            if select is None:
                select = min(selected[0] if selected else 0, len(routes) - 1)
            self.route_list.delete(0, "end")
            for i, label in enumerate(labels):
                self.route_list.insert("end", label)
                self.route_list.itemconfigure(i, background=_route_color(i, len(routes)), foreground="black")
            if routes:
                self.route_list.selection_set(select)
                self.route_list.see(select)
        self.route_add.configure(state="normal" if self.editor else "disabled")
        self._route_chosen()
        shortcut = t("hint.tool_key", number=(TOOLS.index("routes") + 1) % 10)
        self.hint.configure(text=t("hint.routes" if routes else "routes.none") + " " + shortcut)

    # ---- drawing ---------------------------------------------------------------------------

    def _build_minimap(self, parent) -> None:
        frame = ttk.LabelFrame(parent, text=t("minimap.title"), padding=2)
        frame.pack(side="bottom", pady=4)
        self.minimap = tk.Canvas(frame, width=MINIMAP_SIZE, height=MINIMAP_SIZE, highlightthickness=0,
                                 background="#101010", cursor="crosshair")
        self.minimap.pack()
        self._mini_photo = None
        self._mini_image = self.minimap.create_image(0, 0, anchor="nw")
        self._mini_view = self.minimap.create_rectangle(0, 0, 0, 0, outline="white", state="hidden")
        for sequence in ("<Button-1>", "<B1-Motion>"):
            self.minimap.bind(sequence, lambda e: self._scroll_minimap(e.x, e.y))

    def _scroll_minimap(self, x: int, y: int) -> None:
        if self.editor:
            left, right = self.canvas.xview()
            top, bottom = self.canvas.yview()
            self.canvas.xview_moveto(x / MINIMAP_SIZE - (right - left) / 2)
            self.canvas.yview_moveto(y / MINIMAP_SIZE - (bottom - top) / 2)
    def _draw_routes(self) -> None:
        self.canvas.delete("routes")
        if self.tool.get() != "routes" or self.editor is None:
            return
        size = TILE * self.zoom.get()
        selected = self.route_list.curselection()
        routes = self.editor.routes
        for i in sorted(range(len(routes)), key=lambda n: n in selected):  # shared points: selected route on top
            color = _route_color(i, len(routes))
            points = [(x * size + size // 2, y * size + size // 2) for x, y in routes[i].points]
            if len(points) > 1:
                self.canvas.create_line(points, fill=color, width=3, tags="routes")
            radius = min(size // 2, 12)
            for n, (x, y) in enumerate(points, 1):
                self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                        fill=color, outline="white" if i in selected else "black", tags="routes")
                self.canvas.create_text(x, y, text=str(n), fill="black", tags="routes")

    def _changed(self) -> None:
        """Something the window shows may have changed: update the cheap parts now, redraw when idle."""
        name = self.path.name if self.path else t("title.untitled")
        mark = "*" if self.editor and self.editor.dirty else ""
        self.title(f"{t('app.title')} — {name}{mark}" if self.editor else t("app.title"))
        self._update_status()
        self._show_properties()
        if self.tool.get() == "routes":
            self._route_panel()
        if self._redraw is None:
            self._redraw = self.after_idle(self._refresh)

    def _update_status(self) -> None:
        if self.editor is None:
            text = t("status.game", path=self.data_war) if self.data_war else t("status.none")
        else:
            s, (x, y) = self.editor.scenario, self._hover
            info = self._slot_info(s.slot)
            tile = s.tiles[y * MAP + x] if 0 <= x < MAP and 0 <= y < MAP else "-"
            text = t("status.map", slot=self._slot_name(info), goal=self._goal(s), x=x, y=y, tile=tile)
        self.status.configure(text=f"{self._play_note}   ·   {text}" if self._play_note else text)

    def _refresh(self) -> None:
        if self._redraw is not None:
            self.after_cancel(self._redraw)
            self._redraw = None
        if self.editor is None:
            self._base = None
        else:
            self._base = render_map(self.editor.scenario, self.assets)
            if self.tool.get() == "flags":
                self._base = Image.alpha_composite(self._base.convert("RGBA"),
                                                   render_flags(self.editor.scenario)).convert("RGB")
            small = self._base.resize((MINIMAP_SIZE, MINIMAP_SIZE), Image.Resampling.BOX)
            self._mini_photo = ImageTk.PhotoImage(small, master=self)
            self.minimap.itemconfigure(self._mini_image, image=self._mini_photo)
        self._draw_routes()
        self._show()

    def _show_soon(self) -> None:
        if self._reshow is None:
            self._reshow = self.after_idle(self._show)

    def _show(self) -> None:
        """Puts the visible part of the map on screen; only that part is scaled."""
        if self._reshow is not None:
            self.after_cancel(self._reshow)
            self._reshow = None
        zoom = self.zoom.get()
        if self._base is None:
            self.canvas.itemconfigure(self._image_item, image="")
            self.canvas.itemconfigure(self._selection_item, state="hidden")
            self.minimap.itemconfigure(self._mini_view, state="hidden")
            return
        side = MAP * TILE
        x0 = max(0, int(self.canvas.canvasx(0)) // zoom)
        y0 = max(0, int(self.canvas.canvasy(0)) // zoom)
        x1 = min(side, int(self.canvas.canvasx(self.canvas.winfo_width())) // zoom + 1)
        y1 = min(side, int(self.canvas.canvasy(self.canvas.winfo_height())) // zoom + 1)
        if x1 > x0 and y1 > y0:
            view = self._base.crop((x0, y0, x1, y1)).resize(((x1 - x0) * zoom, (y1 - y0) * zoom),
                                                            Image.Resampling.NEAREST)
            self._photo = ImageTk.PhotoImage(view, master=self)
            self.canvas.itemconfigure(self._image_item, image=self._photo)
            self.canvas.coords(self._image_item, x0 * zoom, y0 * zoom)
        left, right = self.canvas.xview()
        top, bottom = self.canvas.yview()
        self.minimap.coords(self._mini_view, left * MINIMAP_SIZE, top * MINIMAP_SIZE,
                            min(MINIMAP_SIZE - 1, right * MINIMAP_SIZE), min(MINIMAP_SIZE - 1, bottom * MINIMAP_SIZE))
        self.minimap.itemconfigure(self._mini_view, state="normal")
        self._show_selection()

    def _show_selection(self) -> None:
        bounds = self._area
        unit = self._selected_unit()
        if unit is not None:
            w, h = self.assets.footprints.get(unit.type, (1, 1))
            bounds = (unit.x, unit.y, unit.x + w - 1, unit.y + h - 1)
        if bounds is None:
            self.canvas.itemconfigure(self._selection_item, state="hidden")
        else:
            x1, y1, x2, y2 = bounds
            size = TILE * self.zoom.get()
            self.canvas.coords(self._selection_item, x1 * size, y1 * size, (x2 + 1) * size, (y2 + 1) * size)
            self.canvas.itemconfigure(self._selection_item, state="normal")

    # ---- menu commands ---------------------------------------------------------------------

    def _cmd_quit(self) -> None:
        if self._may_discard():
            self.destroy()

    def _cmd_language(self) -> None:
        self.cfg["language"] = self._language.get()
        config.save(self.cfg, self._config_path)
        self._info(t("language.restart"))

    def _cmd_choose_game(self) -> None:
        folder = filedialog.askdirectory(parent=self, title=t("menu.game.choose"), mustexist=True)
        if folder:
            self.open_game(Path(folder))

    def start(self) -> None:
        """What a freshly started editor asks for: the game folder, unless it remembers one, then a scenario."""
        while self.data_war is None:
            if not messagebox.askokcancel(t("app.title"), t("start.game"), parent=self):
                return
            self._guard(self._cmd_choose_game)()
        while self.editor is None:
            info, from_original = self._choose_slot(t("dialog.new.title"), t("dialog.new.hint"), self.slots,
                                                    t("dialog.new.from_original"), other=t("dialog.new.open"))
            if info is None:
                return
            self._guard(self._cmd_open if info is OTHER else lambda: self.new_scenario(info.slot, from_original))()

    def _cmd_new(self) -> None:
        self._need_game()
        if not self._may_discard():
            return
        info, from_original = self._choose_slot(t("dialog.new.title"), t("dialog.new.hint"), self.slots,
                                                t("dialog.new.from_original"))
        if info:
            self.new_scenario(info.slot, from_original)

    def _file_types(self):
        return [(t("file.type"), "*" + EXTENSION)]

    def _cmd_open(self) -> None:
        self._need_game()
        if not self._may_discard():
            return
        path = filedialog.askopenfilename(parent=self, filetypes=self._file_types())
        if path:
            self.load_scenario(Path(path))

    def _cmd_save(self) -> None:
        self._need_scenario()
        if self.path:
            self.save_scenario(self.path)
        else:
            self._cmd_save_as()

    def _cmd_save_as(self) -> None:
        self._need_scenario()
        path = filedialog.asksaveasfilename(parent=self, defaultextension=EXTENSION, filetypes=self._file_types())
        if path:
            self.save_scenario(Path(path))

    def _cmd_export(self, scale: int, compact_bases: bool = False) -> None:
        self._need_scenario()
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".pud",
                                            filetypes=[(t("file.type.pud"), "*.pud")])
        if path:
            self._info(t("export.done", path=path, **self.export_war2(Path(path), scale, compact_bases)))

    def _cmd_import(self) -> None:
        self._need_game()
        if self._may_discard():
            path = filedialog.askopenfilename(parent=self, filetypes=[(t("file.type.pud"), ("*.pud", "*.PUD"))])
            if path:
                notes = self.import_war2(Path(path))
                if notes is not None:
                    self._info(t("import.done", limit=self._units_limit(), **notes) + self._level_size_note())

    def _cmd_change_slot(self) -> None:
        editor = self._need_scenario()
        s = editor.scenario
        fitting = [info for info in self.slots if info.tileset == s.tileset and info.race == slot_race(s.slot)]
        info, _ = self._choose_slot(t("dialog.slot.title"), t("dialog.slot.hint"), fitting)
        if info and info.slot != s.slot:
            editor.update(slot=info.slot, routes=None)
            self._changed()
            self._info(t("slot.changed", slot=self._slot_label(info)))

    def _rules_text(self, key: str, found: dict) -> str:
        count, units = rules.summary(found)
        return t(key, numbers=count, custom=", ".join(
            f"{name} ({UNIT_STATS.get(donor, donor)})" for name, donor in units) or t("campaign.rules.none"))

    def _cmd_export_campaign(self) -> None:
        data_war = self._need_game()
        scenarios = installed_scenarios(data_war)
        if not scenarios:
            self._info(t("campaign.nothing"))
            return
        exe = self._game_exe()  # no WAR.EXE the editor knows: no rules to send along
        found = rules.pack(exe, data_war) if exe else None
        if found:
            answer = self._choose(self._rules_text("campaign.with_rules", found))
            if answer is None:
                return
            found = found if answer else None
        path = filedialog.asksaveasfilename(parent=self, defaultextension=CAMPAIGN_EXTENSION,
                                            filetypes=[(t("file.type.campaign"), "*" + CAMPAIGN_EXTENSION)])
        if path:
            _save(Path(path), campaign.pack(scenarios, found))

    def _cmd_install_campaign(self) -> None:
        data_war = self._need_game()
        path = filedialog.askopenfilename(parent=self, filetypes=[(t("file.type.campaign"), "*" + CAMPAIGN_EXTENSION)])
        if not path:
            return
        data = Path(path).read_bytes()
        scenarios, found = campaign.unpack(data), campaign.unpack_rules(data)
        exe, brought, parts = None, None, [t("campaign.confirm")]
        if found:  # rules need a WAR.EXE the editor knows: said before anything is asked
            exe = find_exe(Path(self.cfg["game_dir"]))
            patch_state(exe)
            parts.append(self._rules_text("campaign.rules", found))
            brought = {int(kind) for kind in found.get("custom", {})}
        self._load_custom()  # before the picture taken next: it may put the game's animations right
        with contextlib.suppress(InstallError):  # the limits below are the program file's: it is watched too
            exe = exe or find_exe(Path(self.cfg["game_dir"]))
        files = [data_war, exe] if exe else [data_war]  # what the confirmation below describes
        seen = [hashlib.sha256(path.read_bytes()).digest() for path in files]
        ours = self._our_slots(data_war)
        self.slots = slot_infos(data_war)
        patches = self._game_patches()
        limit = self._units_limit(patches)
        if not backup_path(data_war).exists():
            parts.append(t("install.first_backup", path=backup_path(data_war)))
        for s in scenarios:
            info = self._slot_info(s.slot)
            if info.tileset != s.tileset or info.race != slot_race(s.slot):
                raise InstallError("err.slot_mismatch")
            label = self._slot_name(info) + (t("slot.modified") if info.modified else "")
            # custom units come with the patches that show them
            warnings = self._install_warnings(s, patches | ({"pictures", "custom"} if brought else set()), limit, brought)
            parts.append(label + ("\n" + warnings if warnings else ""))
        if self._confirm_campaign("\n\n".join(parts)):
            # shortcut: no lock against another window writing right after this check; rare
            if [hashlib.sha256(path.read_bytes()).digest() for path in files] != seen:
                raise InstallError("err.changed_meanwhile")
            if found:
                try:  # the rules and the missions together or not at all
                    rules.apply(exe, data_war, found, lambda: install_many(
                        data_war, scenarios, limit, self._level_limit(self._game_patches())))
                finally:
                    self._load_custom()
            else:
                install_many(data_war, scenarios, limit, self._level_limit(patches))
            self._game_patches(renew=True)
            self._remember_install(data_war, ours | {s.slot for s in scenarios})
            self._info(t("campaign.installed"))

    def _confirm_campaign(self, message: str) -> bool:
        """A campaign can have up to 24 slots, each with its own warnings."""
        window = self._modal(t("menu.game.install_campaign"))
        confirmed = False

        def accept(event=None):
            nonlocal confirmed
            confirmed = True
            window.destroy()

        self._buttons(window, accept)
        box = ScrolledText(window, width=76, height=min(22, message.count("\n") + 4), wrap="word",
                           font="TkDefaultFont", padx=8, pady=8)
        box.insert("1.0", message)
        box.configure(state="disabled")
        box.pack(fill="both", expand=True)
        window.bind("<Return>", accept)
        self._run_modal(window, box)
        return confirmed

    def _install_warnings(self, s: Scenario, patches: set[str], limit: int, brought: set[int] | None = None) -> str:
        """`brought` are the custom unit types that come with the scenario, in place of the game's: those and no
        others are known then."""
        self._load_custom()  # another window may have changed the game's custom units since
        template = self.original.get(s.slot)
        unseen = None if "pictures" in patches else tuple(s.races or races(template))
        warnings = [(key, details) for key, details in check(
            s, self._tileset(s.tileset)[0].footprints, victory_rule(template), unseen, limit)
            if key != "warn.unknown_unit" or details["type"] not in (brought or ())]
        if brought is not None:
            warnings += [("warn.unknown_unit", {"type": u.type, "x": u.x, "y": u.y}) for u in s.units
                         if u.type in CUSTOM_TYPES and u.type in UNIT_NAMES and u.type not in brought]
        if "medivh" not in patches and any(u.type == MEDIVH and u.player in (0, 4) for u in s.units):
            warnings.insert(0, ("warn.no_orders", {}))  # first: the dialog shows twelve warnings only
        if "heroes" not in patches:
            for kind in sorted({u.type for u in s.units if u.type in HEROES and u.player in (1, 2, 3)}):
                warnings.insert(0, ("warn.hero_death", {"name": UNIT_NAMES[kind]}))
        if not warnings:
            return ""
        lines = ["• " + t(key, **details) for key, details in warnings[:12]]
        if len(warnings) > 12:
            lines.append(t("install.more", n=len(warnings) - 12))
        return t("install.warnings") + "\n" + "\n".join(lines)

    def _our_slots(self, data_war: Path) -> set[int]:
        digest, ours = self._installed.get(data_war, (b"", set()))
        return ours if digest == hashlib.sha256(data_war.read_bytes()).digest() else set()

    def _remember_install(self, data_war: Path, slots: set[int]) -> None:
        self._installed[data_war] = (hashlib.sha256(data_war.read_bytes()).digest(), slots)
        self.slots = slot_infos(data_war)

    def _install_scenario(self, always_ask: bool) -> str | None:
        """Installs the scenario in its slot after asking -- for Play only when there is something to warn about,
        or when the slot holds a mission this window did not put there (it may be the only copy of somebody's work).
        Returns the slot's name, or None when the player said no."""
        editor, data_war = self._need_scenario(), self._need_game()
        s = editor.scenario
        s.validate()
        label = self._slot_name(self._slot_info(s.slot))
        parts = [t("install.confirm", slot=label)]
        if not backup_path(data_war).exists():
            parts.append(t("install.first_backup", path=backup_path(data_war)))
        patches = self._game_patches()
        limit = self._units_limit(patches)
        warnings = self._install_warnings(s, patches, limit)
        if warnings:
            parts.append(warnings)
        ours = self._our_slots(data_war)
        if not ours:
            self.slots = slot_infos(data_war)
        if self._slot_info(s.slot).modified and s.slot not in ours:
            parts.append(t("install.replaces"))
        if (always_ask or len(parts) > 1) and not self._ask("\n\n".join(parts)):
            return None
        # shortcut: no lock against another window writing between this check and the install; rare, and asked above
        install(data_war, s, limit=limit, level_limit=self._level_limit(patches))
        self._game_patches(renew=True)
        self._remember_install(data_war, ours | {s.slot})
        return label

    def _play_dir(self) -> Path:
        return (self._config_path or config.config_path()).parent

    def _cmd_install(self) -> None:
        label = self._install_scenario(always_ask=True)
        if label:
            self._info(t("install.done", slot=label))

    def _cmd_play(self) -> None:
        """Installs the scenario and starts the game in its mission. No dialog may open while the editor types into
        the game: it would take the focus. So progress goes to the status bar, trouble to a dialog at the end."""
        self._need_scenario(), self._need_game()
        dosbox_command(Path(self.cfg["game_dir"]), self._play_dir())  # no DOSBox: say so before touching DATA.WAR
        if not self._note_once("hide_play_note", t("play.note")):
            return
        label = self._install_scenario(always_ask=False)
        if label is None:
            return
        slot = self.editor.scenario.slot
        manual = t("play.manual", race=t(f"race.{slot_race(slot)}"),
                   cheat=f"{('human', 'orc')[slot_race(slot)]}{slot_number(slot)}")

        def done(note):
            def show():
                self._play_note = t("play.done", slot=label) if note is None else ""
                self._update_status()
                if note is not None:
                    self._info(t(note) + ("" if note == "play.closed" else "\n\n" + manual))
            self.after(0, show)

        play(Path(self.cfg["game_dir"]), slot, self._play_dir(), done)
        self._play_note = t("play.started", slot=label)
        self._update_status()

    def _cmd_restore_slot(self) -> None:
        data_war = self._need_game()
        modified = [info for info in self.slots if info.modified]
        if not modified:
            self._info(t("dialog.restore.none"))
            return
        info, _ = self._choose_slot(t("dialog.restore.title"), t("dialog.restore.hint"), modified)
        if info:
            restore_slot(data_war, info.slot)
            self.slots = slot_infos(data_war)
            self._info(t("restore.slot.done", slot=self._slot_name(info)))

    def _cmd_restore_all(self) -> None:
        """DATA.WAR and WAR.EXE from their backups, each if it has one; says which one could not be restored."""
        data_war = self._need_game()
        exe = problem = None
        patched = False
        try:
            exe = find_exe(Path(self.cfg["game_dir"]))
            # patches and custom units come off without the copy beside the file too
            patched = patch_backup(exe).exists() or bool(patch_state(exe))
        except InstallError as e:
            problem = e  # no WAR.EXE here, or not one the editor knows: said once DATA.WAR is back
        if not patched and not backup_path(data_war).exists():
            raise InstallError("err.no_backup", path=backup_path(data_war))
        if not self._ask(t("restore.all.confirm")):
            return
        if not backup_path(data_war).exists():
            known = restore(exe)
            self._load_custom()
            self._info(t("restore.exe_only", path=backup_path(data_war)) + ("" if known else "\n" + t("restore.numbers")))
            return
        pictured = False  # whether WAR.EXE asks for pictures that are kept in the archive about to be replaced
        with contextlib.suppress(InstallError):
            pictured = exe is not None and any(unit.sprite for unit in custom.read(exe, data_war).values())
        known, failed = True, None
        try:
            with undoable(data_war):
                restore_all(data_war)
                try:
                    if patched:
                        known = restore(exe)
                    elif problem:
                        raise problem
                except InstallError as e:
                    if pictured:
                        raise  # the archive goes back too: without those pictures the game would not run
                    failed = e
        finally:
            self.slots = slot_infos(data_war)
            self._load_custom()  # the game's custom units went with its patches
        if failed:
            self._info(t("restore.data_only", reason=failed))
        else:
            self._info(t("restore.all.done") + ("" if known else "\n" + t("restore.numbers")))

    def _game_exe(self) -> Path | None:
        """The game's WAR.EXE, if it is there and one the editor knows. Other trouble with it is not passed over."""
        try:
            exe = find_exe(Path(self.cfg["game_dir"]))
            patch_state(exe)
        except InstallError as e:
            if e.key in ("err.no_war_exe", "err.unknown_exe"):
                return None
            raise
        return exe

    def _game_patches(self, renew: bool = False) -> set[str]:
        """The patches on in the game's WAR.EXE; none when it is missing or not a version the editor knows.
        `renew`, for when the editor has just written to the game anyway, first replaces a patch that an earlier
        editor put in by its present form."""
        with contextlib.suppress(InstallError):
            exe = find_exe(Path(self.cfg["game_dir"]))
            on = patch_state(exe)
            if renew and outdated(exe):
                # an unwritable WAR.EXE keeps the patch it has: the next install tries again, Game patches says why
                with contextlib.suppress(InstallError):
                    set_patches(exe)
            return on
        return set()

    def _level_size_note(self) -> str:
        """Why the open scenario will not fit its slot's level description, if it will not."""
        s = self._need_scenario().scenario
        try:
            build_info(self.original.get(s.slot), s, self._level_limit())
        except ScenarioError as e:
            return "\n" + str(e)
        return ""

    def _units_limit(self, patches: set[str] | None = None) -> int:
        return UNITS_PATCHED if "units" in (self._game_patches() if patches is None else patches) else UNITS_MAX

    def _level_limit(self, patches: set[str] | None = None) -> int:
        return LEVEL_PATCHED if "level" in (self._game_patches() if patches is None else patches) else LEVEL_MAX

    def _cmd_patches(self) -> None:
        data_war = self._need_game()
        exe = find_exe(Path(self.cfg["game_dir"]))
        on = patch_state(exe)
        wanted = self._choose_patches(on)
        if wanted is None or (wanted == on and not outdated(exe)):  # an earlier editor's patch is put in anew
            return
        wanted |= {NEEDS[name] for name in wanted if name in NEEDS}
        current = Archive.from_bytes(data_war.read_bytes())
        self.slots = slot_infos(data_war)  # another window may have installed something since
        installed = [info for info in self.slots if info.modified]
        if "units" in on - wanted:  # the stock game silently leaves out every unit past its 200th
            big = [self._slot_name(info) for info in installed if len(read_level(current, info.slot).units) > UNITS_MAX]
            if big and not self._ask(t("patches.units_off", slots=", ".join(big), limit=UNITS_MAX)):
                return
        if "level" in on - wanted:  # and refuses to start a level description it cannot hold
            big = [self._slot_name(info) for info in installed if len(current.get(info.slot)) > LEVEL_MAX]
            if big and not self._ask(t("patches.level_off", slots=", ".join(big), limit=LEVEL_MAX)):
                return
        set_patches(exe, wanted, on)  # not over what another window switched meanwhile
        self._info(t("patches.done"))

    def _cmd_stats(self) -> None:
        data_war = self._need_game()
        exe = find_exe(Path(self.cfg["game_dir"]))
        now = rules.read(exe, data_war)

        def write(numbers) -> bool:
            if numbers != now:
                rules.write(exe, data_war, numbers, now)  # not over what another window wrote meanwhile
            return numbers != now
        views = stat_views({kind: unit.name for kind, unit in custom.read(exe, data_war).items()})
        if self._edit_stats(now, rules.originals(exe, data_war), write, views):
            self._info(t("stats.done"))

    def _edit_stats(self, now: dict[str, list[int]], originals: dict[str, list[int]], write, views) -> bool:
        """Modal tables of the game's numbers. OK hands the numbers as changed to `write` and gives its answer;
        what `write` refuses is said and the dialog stays, so nothing typed is lost. The fields under a table
        hold the numbers of its chosen row, and go into it when another row is chosen, on Set and on OK."""
        window = self._modal(t("dialog.stats.title"))
        numbers = {key: list(column) for key, column in now.items()}
        accepted: list[bool] = []
        lists: list[ttk.Treeview] = []
        ttk.Label(window, text=t("stats.note"), wraplength=1040, justify="left", padding=8).pack(fill="x")
        book = ttk.Notebook(window)
        book.pack(fill="both", expand=True, padx=8)

        def own(view, row) -> bool:
            """Whether the row has numbers of the game's own to show and to go back to: a custom unit has not."""
            return view.name != "units" or row not in CUSTOM_TYPES

        def text(view, row, key, cells):
            value, was = numbers[key][cells[row]], originals[key][cells[row]]
            return str(value) if was == value or not own(view, row) else f"{value} ({was})"

        def load(tree, view):
            """The chosen row's numbers into the fields; a field is shut where the row has no such number."""
            tree.row = int(tree.selection()[0]) if tree.selection() else None
            for key, cells in view.columns.items():
                tree.values[key].set(str(numbers[key][cells[tree.row]]) if tree.row in cells else "")
                tree.fields[key].configure(state="normal" if tree.row in cells else "disabled")

        def store(tree, view) -> bool:
            """The fields into the row they were filled from; False, with the reason said, when a number is bad.
            A number left as it was is not judged: another tool may have put it there."""
            try:
                new = {}
                for key, cells in view.columns.items():
                    if tree.row in cells and tree.values[key].get().strip() != str(numbers[key][cells[tree.row]]):
                        table = STAT_TABLES[key]
                        new[key] = self._number(tree.values[key].get(), t(f"stats.{key}"), table.lo, table.hi)
                        table.check(new[key])
            except (InstallError, ScenarioError) as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
                return False
            for key, value in new.items():
                numbers[key][view.columns[key][tree.row]] = value
            return True

        def draw():
            for tree, view in zip(lists, views):
                for row, name in view.rows.items():
                    tree.item(str(row), values=(name, *(text(view, row, key, cells) if row in cells else ""
                                                        for key, cells in view.columns.items())))

        def taken(tree, view) -> bool:
            """Stores this tab's fields and shows the result; the other tabs' fields keep what is typed in them."""
            if store(tree, view):
                draw()
                load(tree, view)
                return True
            return False

        def picked(tree, view):
            if tree.selection() != (() if tree.row is None else (str(tree.row),)) and not taken(tree, view):
                tree.selection_set(str(tree.row))  # back to the row whose number is bad

        def fill():
            draw()
            for tree, view in zip(lists, views):
                load(tree, view)

        def back():
            for view in views:  # the numbers the tabs show, and nothing else that is kept with them
                for key, cells in view.columns.items():
                    for row, i in cells.items():
                        if own(view, row):
                            numbers[key][i] = originals[key][i]
            fill()

        def accept():
            if not all([taken(tree, view) for tree, view in zip(lists, views)]):
                return
            try:
                accepted.append(write(numbers))
            except InstallError as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
                return
            window.destroy()

        for view in views:
            tab = ttk.Frame(book, padding=4)
            book.add(tab, text=t(f"stats.tab.{view.name}"))
            tree = ttk.Treeview(tab, columns=("name", *view.columns), show="headings", height=14, selectmode="browse")
            tree.heading("name", text=t(f"stats.name.{view.name}"))
            tree.column("name", width=200)
            for key in view.columns:
                tree.heading(key, text=t(f"stats.{key}"))
                tree.column(key, width=82, anchor="e")
            for row in view.rows:
                tree.insert("", "end", iid=str(row))
            bar = ttk.Scrollbar(tab, command=tree.yview)
            tree.configure(yscrollcommand=bar.set)
            tree.grid(row=0, column=0, sticky="nsew")
            bar.grid(row=0, column=1, sticky="ns")
            tab.columnconfigure(0, weight=1)
            tab.rowconfigure(0, weight=1)
            line = ttk.Frame(tab)
            line.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
            # named, so that each has one place in Tk whatever the dialog looks like
            tree.values = {key: tk.StringVar(window, "", name=f"stats.{view.name}.{key}") for key in view.columns}
            tree.fields, tree.row = {}, None
            for k, key in enumerate(view.columns):  # six to a row
                ttk.Label(line, text=t(f"stats.{key}") + ":").grid(row=k // 6, column=2 * (k % 6), sticky="e", pady=2)
                tree.fields[key] = ttk.Entry(line, textvariable=tree.values[key], width=7)
                tree.fields[key].grid(row=k // 6, column=2 * (k % 6) + 1, padx=(2, 10))
            ttk.Button(line, text=t("stats.set"),
                       command=lambda tree=tree, view=view: taken(tree, view)).grid(row=0, column=12)
            ttk.Label(tab, text=t(f"stats.about.{view.name}"), wraplength=1040, justify="left").grid(
                row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
            tree.bind("<<TreeviewSelect>>", lambda event, tree=tree, view=view: picked(tree, view))
            lists.append(tree)
        fill()
        ttk.Button(self._buttons(window, accept), text=t("stats.originals"), command=back).pack(side="left")
        self._run_modal(window, lists[0])
        return bool(accepted and accepted[0])

    def _cmd_custom(self) -> None:
        data_war = self._need_game()
        exe = find_exe(Path(self.cfg["game_dir"]))
        now = custom.read(exe, data_war)

        def write(units) -> bool:
            if units != now:
                custom.write(exe, data_war, units, now)  # not over what another window defined meanwhile
            return units != now
        if self._edit_custom(now, write):
            self._load_custom()
            self._changed()
            self._info(t("custom.done"))

    def _edit_custom(self, now: dict[int, custom.Custom], write) -> bool:
        """Modal form of the game's custom units. OK hands them to `write` and gives its answer; what `write`
        refuses is said and the dialog stays."""
        window = self._modal(t("dialog.custom.title"))
        accepted: list[bool] = []
        ttk.Label(window, text=t("custom.note"), wraplength=700, justify="left", padding=8).pack(fill="x")
        form = ttk.Frame(window, padding=8)
        form.pack(fill="x")
        donors = {UNIT_STATS[kind]: kind for kind in custom.DONORS}
        fields, pictures = {}, {kind: unit.sprite for kind, unit in now.items()}

        def shown(kind) -> None:
            fields[kind][3].set(t("custom.picture.own" if pictures.get(kind) else "custom.picture.donor"))

        def sheet(kind, save: bool) -> None:
            """Writes the unit's frames to a file to paint over, or takes the painted file for its picture."""
            _, name, donor, _ = fields[kind]
            ask = filedialog.asksaveasfilename if save else filedialog.askopenfilename
            extra = {"defaultextension": ".png", "initialfile": (name.get().strip() or donor.get()) + ".png"} if save else {}
            path = ask(parent=window, filetypes=[(t("file.type.png"), "*.png")], **extra)
            if not path:
                return
            try:
                if save:
                    custom.save_sheet(Path(path), self.original,
                                      custom.Custom(name.get(), donors[donor.get()], pictures.get(kind)))
                else:
                    pictures[kind] = custom.load_sheet(Path(path), self.original, donors[donor.get()])
            except InstallError as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
            shown(kind)

        def drop(kind) -> None:
            pictures[kind] = None
            shown(kind)

        for n, kind in enumerate(custom.TYPES):
            unit = now.get(kind)
            # named, so that each has one place in Tk whatever the dialog looks like
            on = tk.BooleanVar(window, unit is not None, name=f"custom.{kind}.on")
            name = tk.StringVar(window, unit.name if unit else "", name=f"custom.{kind}.name")
            donor = tk.StringVar(window, UNIT_STATS[unit.donor if unit else custom.DONORS[0]], name=f"custom.{kind}.donor")
            fields[kind] = (on, name, donor, tk.StringVar(window, "", name=f"custom.{kind}.picture"))
            ttk.Checkbutton(form, text=t("custom.unit", n=n + 1, kind=kind), variable=on).grid(
                row=2 * n, column=0, sticky="w", pady=(8, 2))
            ttk.Label(form, text=t("custom.name")).grid(row=2 * n, column=1, sticky="e", padx=(12, 2))
            ttk.Entry(form, textvariable=name, width=14).grid(row=2 * n, column=2)
            ttk.Label(form, text=t("custom.donor")).grid(row=2 * n, column=3, sticky="e", padx=(12, 2))
            ttk.Combobox(form, textvariable=donor, values=list(donors), state="readonly", width=20).grid(
                row=2 * n, column=4)
            line = ttk.Frame(form)
            line.grid(row=2 * n + 1, column=1, columnspan=4, sticky="w", padx=(12, 0))
            ttk.Label(line, text=t("custom.picture")).pack(side="left")
            ttk.Label(line, textvariable=fields[kind][3], width=8).pack(side="left", padx=(4, 8))
            for label, command in (("custom.sheet.save", lambda kind=kind: sheet(kind, True)),
                                   ("custom.sheet.load", lambda kind=kind: sheet(kind, False)),
                                   ("custom.sheet.drop", lambda kind=kind: drop(kind))):
                ttk.Button(line, text=t(label), command=command).pack(side="left", padx=2)
            shown(kind)

        def accept():
            try:
                accepted.append(write({kind: custom.Custom(name.get().strip(), donors[donor.get()], pictures.get(kind))
                                       for kind, (on, name, donor, _) in fields.items() if on.get()}))
            except InstallError as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
                return
            window.destroy()

        self._run_modal(window, self._buttons(window, accept))
        return bool(accepted and accepted[0])

    def _cmd_edit_save(self) -> None:
        self._need_game()
        path = filedialog.askopenfilename(parent=self, initialdir=self.cfg["game_dir"],
                                          filetypes=[(t("file.type.save"), ("*.SAV", "*.sav"))])
        if not path:
            return
        path = Path(path)
        try:
            before = path.read_bytes()
        except OSError as e:
            raise InstallError("err.io", path=path, reason=e) from None
        max_hp, every_picture = MAX_HP, False
        with contextlib.suppress(InstallError):  # the hit points and the pictures of the game the save lies in
            max_hp = read_stats(find_exe(path.parent))["hp"]
            every_picture = "pictures" in patch_state(find_exe(path.parent))
        save = Save(before, max_hp, every_picture)
        if not self._edit_save(save) or save.to_bytes() == before:
            return
        backup = path.with_name(path.name + SAVE_BEFORE)
        staged = backup.with_name(backup.name + ".new")  # the earlier copy stays until the save is really changed
        _replace_file(staged, before)
        try:
            if path.read_bytes() != before:  # the game saved into this slot meanwhile: that is the newer game
                raise InstallError("err.save_changed", path=path.name)
            _replace_file(path, save.to_bytes())
        except (InstallError, OSError):
            with contextlib.suppress(OSError):
                staged.unlink()
            raise
        os.replace(staged, backup)
        self._info(t("save.done", backup=backup.name))

    # ---- dialogs ---------------------------------------------------------------------------

    def _modal(self, title: str) -> tk.Toplevel:
        window = tk.Toplevel(self)
        window.withdraw()  # shown by _run_modal, already in its place
        window.title(title)
        window.transient(self)
        window.bind("<Escape>", lambda event: window.destroy())
        return window

    def _run_modal(self, window: tk.Toplevel, first: tk.Widget) -> None:
        """Shows a dialog over the middle of the editor and waits for it, with the keyboard in `first` so Enter and
        Escape work at once."""
        self.tk.call("::tk::PlaceWindow", window, "widget", self)  # what Tk's own message boxes do
        window.wait_visibility()
        window.grab_set()
        first.focus_set()
        self.wait_window(window)

    def _buttons(self, window: tk.Toplevel, accept) -> ttk.Frame:
        row = ttk.Frame(window, padding=8)
        row.pack(side="bottom", fill="x")
        ttk.Button(row, text=t("button.cancel"), command=window.destroy).pack(side="right", padx=4)
        ttk.Button(row, text=t("button.ok"), command=accept).pack(side="right")
        return row

    def _note_once(self, flag: str, message: str) -> bool:
        """A note with a "do not show this again" box: whether to go on. Ticked and accepted, it goes on unasked."""
        if self.cfg[flag]:
            return True
        window = self._modal(t("app.title"))
        accepted: list[bool] = []
        hide = tk.BooleanVar(window, False)

        def accept(event=None):
            accepted.append(True)
            window.destroy()

        self._buttons(window, accept)
        ttk.Label(window, text=message, wraplength=460, padding=12, justify="left").pack(anchor="w")
        box = ttk.Checkbutton(window, text=t("note.hide"), variable=hide)
        box.pack(anchor="w", padx=12, pady=(0, 4))
        window.bind("<Return>", accept)
        self._run_modal(window, box)
        if accepted and hide.get():
            self.cfg[flag] = True
            with contextlib.suppress(OSError):  # an unwritable settings folder: the note comes back next time
                config.save(self.cfg, self._config_path)
        return bool(accepted)

    def _choose_slot(self, title: str, hint: str, slots: list[SlotInfo], option: str | None = None,
                     other: str | None = None):
        """Modal list of slots: (the chosen one or None, state of the optional checkbox). `other` puts one more
        button beside the list; pressing it gives OTHER in place of a slot."""
        window = self._modal(title)
        chosen: list = []
        ticked = tk.BooleanVar(window, True)

        def accept(event=None):
            if box.curselection():
                chosen.append(slots[box.curselection()[0]])
                window.destroy()

        row = self._buttons(window, accept)
        if other:
            ttk.Button(row, text=other, command=lambda: [chosen.append(OTHER), window.destroy()]).pack(side="left")
        ttk.Label(window, text=hint, wraplength=620, padding=8, justify="left").pack(anchor="w")
        if option:
            ttk.Checkbutton(window, text=option, variable=ticked).pack(side="bottom", anchor="w", padx=8, pady=4)
        box = tk.Listbox(window, width=86, height=min(24, max(4, len(slots))), exportselection=False, activestyle="none")
        box.insert("end", *(self._slot_label(info) for info in slots))
        if slots:
            box.selection_set(0)
            box.activate(0)  # filling the list left the keyboard's place at its end: Down would jump there
        box.bind("<Double-Button-1>", accept)
        window.bind("<Return>", accept)
        box.pack(padx=8, fill="both", expand=True)
        self._run_modal(window, box)
        return (chosen[0] if chosen else None), ticked.get()

    def _choose_patches(self, on: set[str]) -> set[str] | None:
        """Modal list of the WAR.EXE patches, ticked as they are now: the ones wanted, or None."""
        window = self._modal(t("dialog.patches.title"))
        hidden = on & HIDDEN  # switched elsewhere (custom units): kept as they are
        held = {NEEDS[name] for name in hidden if name in NEEDS}  # and what they need stays on with them
        ticks = {name: tk.BooleanVar(window, name in on) for name in PATCHES if name not in HIDDEN}
        chosen: list[set[str]] = []

        def accept(event=None):
            chosen.append({name for name, ticked in ticks.items() if ticked.get()} | hidden)
            window.destroy()

        self._buttons(window, accept)
        window.bind("<Return>", accept)
        ttk.Label(window, text=t("dialog.patches.hint"), wraplength=900, padding=8, justify="left").pack(anchor="w")
        for name, need in NEEDS.items():  # ticking a patch ticks what it needs; unticking that unticks it
            if name not in ticks:
                continue
            ticks[name].trace_add("write", lambda *_, name=name, need=need: ticks[name].get() and ticks[need].set(True))
            ticks[need].trace_add("write", lambda *_, name=name, need=need: ticks[need].get() or ticks[name].set(False))
        boxes = []
        for name, ticked in ticks.items():
            boxes.append(ttk.Checkbutton(window, text=t(f"patch.{name}"), variable=ticked,
                                         state="disabled" if name in held else "normal"))
            boxes[-1].pack(anchor="w", padx=8, pady=(8, 0))
            ttk.Label(window, text=t(f"patch.{name}.about"), wraplength=880, justify="left").pack(anchor="w", padx=28)
        self._run_modal(window, boxes[0])
        return chosen[0] if chosen else None

    def _edit_save(self, save: Save) -> bool:
        """Modal editor of a saved game; True when it was accepted. The buttons change the save in memory at once,
        the fields are read when the dialog is accepted."""
        assets = self._tileset(tileset_of(save.level))[0]
        mission = next((self._slot_name(info) for info in self.slots if info.slot == save.slot), f"#{save.slot}")
        window = self._modal(t("dialog.save.title", name=save.name, mission=mission))
        ground = Scenario.blank(save.slot, assets.tileset, 0)
        accepted: list[bool] = []
        # named, so that each has one place in Tk whatever the dialog looks like
        values = {name: tk.StringVar(window, str(value), name=f"save.{name}") for name, value in (
            ("gold", save.gold), ("lumber", save.lumber), ("hp", ""), ("mana", ""), ("x", ""), ("y", ""),
            ("tile", ""), ("heroes", save.victory[1] or 1))}
        reveal = tk.BooleanVar(window, False, name="save.reveal")
        passes = (0x00, 0x80, 0x40, 0x20)
        kinds = {UNIT_NAMES[kind]: kind for kind in sorted(UNIT_NAMES) if kind not in CUSTOM_TYPES}
        owners = {self._player_name(owner): owner for owner in range(5)}
        added = tk.StringVar(window, next(iter(kinds)), name="save.kind")
        owner = tk.StringVar(window, next(iter(owners)), name="save.owner")

        def number(name, what, lo, hi):
            return self._number(values[name].get(), what, lo, hi)

        def cell():
            return number("x", t("save.cell"), 0, MAP - 1), number("y", t("save.cell"), 0, MAP - 1)

        def chosen():
            if not units.selection():
                raise InstallError("err.save_pick")
            return int(units.selection()[0])

        def mark(*_):
            """The chosen cell on the picture, and what it holds now; called whenever x or y changes."""
            picture.delete("mark")
            try:
                x, y = cell()
            except ScenarioError:
                here.configure(text=t("save.cell.hint"))
                return
            step, flag = SAVE_PREVIEW // MAP, save.flags[y * MAP + x]
            picture.create_rectangle(x * step, y * step, (x + 1) * step, (y + 1) * step, outline="white", tags="mark")
            here.configure(text=t("save.cell_now", tile=save.tiles[y * MAP + x],  # a road or a wall has no name
                                  flag=t(f"flag.{flag}") if flag in FLAGS else hex(flag)))

        def refresh():
            listed, keep = save.units(), units.selection()
            units.delete(*units.get_children())
            for u in sorted(listed, key=lambda u: u.owner):  # the player's first
                units.insert("", "end", iid=str(u.slot), values=(
                    UNIT_NAMES.get(u.type, f"#{u.type}"), self._player_name(u.owner), f"{u.x},{u.y}", u.hp,
                    "" if u.mana is None else u.mana))
            units.selection_set([iid for iid in keep if units.exists(iid)])
            image = render_map(replace(ground, tiles=save.tiles,
                                       units=[Unit(u.x, u.y, u.type, u.owner) for u in listed]), assets)
            window.photo = ImageTk.PhotoImage(image.resize((SAVE_PREVIEW, SAVE_PREVIEW)), master=window)
            picture.delete("all")
            picture.create_image(0, 0, anchor="nw", image=window.photo)
            mark()

        def attempt(change) -> bool:
            """One change: what the save refuses, or a bad number, is said and the dialog goes on."""
            try:
                save.together(change)
            except (InstallError, ScenarioError) as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
                return False
            refresh()
            return True

        def unit_chosen(event=None):
            if units.selection():
                values["hp"].set(units.set(units.selection()[0], "hp"))
                values["mana"].set(units.set(units.selection()[0], "mana"))

        def clicked(event):
            x, y = (min(max(at, 0) * MAP // SAVE_PREVIEW, MAP - 1) for at in (event.x, event.y))
            values["x"].set(str(x))
            values["y"].set(str(y))
            for u in save.units():
                w, h = assets.footprints.get(u.type, (1, 1))
                if u.x <= x < u.x + w and u.y <= y < u.y + h:
                    units.selection_set(str(u.slot))
                    units.see(str(u.slot))

        def add():
            kind, who = kinds[added.get()], owners[owner.get()]
            if kind == GOLD_MINE:  # nobody's, as on the game's own maps
                save.add_building(kind, *cell(), gold=MINE_GOLD_DEFAULT)
            elif kind >= FIRST_BUILDING:
                save.add_building(kind, *cell(), who)
            else:
                save.add_unit(kind, *cell(), who)

        def set_vitals():
            slot = chosen()
            save.set_hp(slot, number("hp", t("save.col.hp"), 1, 0xFFFF))
            if values["mana"].get().strip():
                save.set_mana(slot, number("mana", t("save.col.mana"), 0, 255))

        def accept():
            def fields():
                save.set_resources(number("gold", t("settings.gold"), 0, 2**31 - 1),
                                   number("lumber", t("settings.lumber"), 0, 2**31 - 1))
                text = objectives.get("1.0", "end-1c").rstrip("\n")
                if text != save.objectives.rstrip("\n"):  # an untouched text is not written again
                    save.set_objectives(text)
                if victory.current() > 0:
                    rule = VICTORIES[victory.current() - 1]
                    save.set_victory(rule, number("heroes", t("settings.heroes"), 1, HEROES_MAX) if rule & 4 else 0)
                if reveal.get():
                    save.reveal()
            if attempt(fields):
                accepted.append(True)
                window.destroy()

        def row(parent, pady=(4, 0)):
            line = ttk.Frame(parent)
            line.pack(fill="x", pady=pady)
            return line

        def field(parent, label, name, width=6):
            ttk.Label(parent, text=label).pack(side="left")
            ttk.Entry(parent, textvariable=values[name], width=width).pack(side="left", padx=(4, 10))

        self._buttons(window, accept)
        picture = tk.Canvas(window, width=SAVE_PREVIEW, height=SAVE_PREVIEW, highlightthickness=0,
                            cursor="crosshair")
        picture.pack(side="left", padx=(8, 0), pady=8, anchor="n")
        picture.bind("<Button-1>", clicked)
        side = ttk.Frame(window, padding=8)
        side.pack(side="left", fill="both", expand=True)

        safe = ttk.LabelFrame(side, text=t("save.safe"), padding=6)
        safe.pack(fill="x")
        line = row(safe, 0)
        field(line, t("settings.gold"), "gold", 9)
        field(line, t("settings.lumber"), "lumber", 9)
        ttk.Checkbutton(line, text=t("save.reveal"), variable=reveal).pack(side="left")
        ttk.Label(safe, text=t("save.objectives", limit=len(save.objectives))).pack(anchor="w", pady=(6, 0))
        objectives = tk.Text(safe, width=44, height=3)
        objectives.insert("1.0", save.objectives)
        objectives.pack(fill="x")
        listing = row(safe, (6, 0))
        units = ttk.Treeview(listing, columns=("unit", "owner", "cell", "hp", "mana"), show="headings", height=5,
                             selectmode="browse")
        for column, width in (("unit", 150), ("owner", 110), ("cell", 60), ("hp", 60), ("mana", 60)):
            units.heading(column, text=t(f"save.col.{column}"))
            units.column(column, width=width, stretch=column == "unit")
        scroll = ttk.Scrollbar(listing, orient="vertical", command=units.yview)
        units.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        units.pack(side="left", fill="x", expand=True)
        units.bind("<<TreeviewSelect>>", unit_chosen)
        line = row(safe)
        field(line, t("save.col.hp") + ":", "hp")
        field(line, t("save.col.mana") + ":", "mana")
        ttk.Button(line, text=t("save.set"), command=lambda: attempt(set_vitals)).pack(side="left")

        careful = ttk.LabelFrame(side, text=t("save.careful"), padding=6)
        careful.pack(fill="x", pady=(8, 0))
        ttk.Label(careful, text=t("save.careful.note"), wraplength=520, justify="left").pack(anchor="w")
        line = row(careful)
        field(line, t("save.cell") + " x:", "x", 3)
        field(line, "y:", "y", 3)
        here = ttk.Label(line, text=t("save.cell.hint"))
        here.pack(side="left")
        line = row(careful)
        for key, change in (("save.move", lambda: save.move(chosen(), *cell())),
                            ("save.remove", lambda: save.remove(chosen())),
                            ("save.stop", lambda: save.make_idle(chosen()))):
            ttk.Button(line, text=t(key), command=lambda change=change: attempt(change)).pack(side="left", padx=(0, 6))
        line = row(careful)
        ttk.Label(line, text=t("save.col.owner") + ":").pack(side="left")
        ttk.Combobox(line, textvariable=owner, values=list(owners), state="readonly", width=16).pack(
            side="left", padx=(4, 6))
        ttk.Button(line, text=t("save.set_owner"),
                   command=lambda: attempt(lambda: save.set_owner(chosen(), owners[owner.get()]))).pack(side="left")
        line = row(careful)
        ttk.Combobox(line, textvariable=added, values=list(kinds), state="readonly", width=22).pack(
            side="left", padx=(0, 6))
        ttk.Button(line, text=t("save.add"), command=lambda: attempt(add)).pack(side="left")
        line = row(careful)
        field(line, t("save.tile"), "tile", 4)
        passable = ttk.Combobox(line, values=[t(f"flag.{flag}") for flag in passes], state="readonly", width=24)
        passable.current(0)
        passable.pack(side="left", padx=(0, 6))
        ttk.Button(line, text=t("save.set_cell"), command=lambda: attempt(lambda: save.set_cell(
            *cell(), number("tile", t("save.tile"), 0, len(assets.tiles) - 1), passes[passable.current()],
            len(assets.tiles)))).pack(side="left")
        line = row(careful)
        ttk.Label(line, text=t("save.victory")).pack(side="left")
        victory = ttk.Combobox(line, state="readonly", width=44,
                               values=[t("save.victory.same"), *(t(f"victory.{rule}") for rule in VICTORIES)])
        victory.current(0)
        victory.pack(side="left", padx=(4, 0))
        line = row(careful)
        field(line, t("settings.heroes"), "heroes", 3)

        values["x"].trace_add("write", mark)
        values["y"].trace_add("write", mark)
        refresh()
        self._run_modal(window, units)
        return bool(accepted)

    def _number(self, text: str, what: str, lo: int, hi: int) -> int:
        if not text.strip().isdecimal() or not lo <= int(text) <= hi:  # isdigit also takes "²", which int() refuses
            raise ScenarioError(t("err.number", what=what, lo=lo, hi=hi))
        return int(text)

    def _goal(self, s: Scenario) -> str:
        """How the scenario's mission is won, in words."""
        if s.victory is None:
            return self._slot_info(s.slot).objectives.replace("\n", " ")
        return t(f"victory.{s.victory}")

    def _header_tabs(self, book: ttk.Notebook, s: Scenario, template: bytes):
        defaults = header_settings(template)
        defaults["ai"] = ai_preset(template, template)

        def current(name):
            value = getattr(s, name)
            return defaults[name] if value is None else value

        def tab(key):
            page = ttk.Frame(book, padding=10)
            book.add(page, text=t(key))
            return page

        def choice(page, row, label, values, index):
            ttk.Label(page, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10))
            box = ttk.Combobox(page, values=values, state="readonly", width=28)
            box.current(index)
            box.grid(row=row, column=1, sticky="w", pady=2)
            return box

        def note(page, row, key, columns=2):
            ttk.Label(page, text=t(key), wraplength=680, justify="left").grid(
                row=row, column=0, columnspan=columns, sticky="w", pady=(4, 10))

        sides = tab("settings.sides")
        race_names = [t("race.0"), t("race.1")]
        player = choice(sides, 0, t("settings.player_race"), race_names, current("races")[0])
        opponents = choice(sides, 1, t("settings.enemy_race"), race_names, current("races")[1])
        modes = [t("settings.computer"), t("settings.no_ai")]
        controllers = [choice(sides, owner + 1, t("settings.owner", n=owner), modes, mode - 1)
                       for owner, mode in enumerate(current("controllers"), 1)]
        note(sides, 5, "settings.controller_note")
        presets = (None, *AI_LEVELS)
        ai = choice(sides, 6, t("settings.ai"), [t(f"ai.{name or 'none'}") for name in presets],
                    presets.index(current("ai")))
        note(sides, 7, "settings.ai_note")

        upgrades = tab("settings.upgrades")
        for owner in range(PLAYERS):
            ttk.Label(upgrades, text=t("settings.owner", n=owner)).grid(row=0, column=owner + 1)
        tiers = [t(f"settings.tier.{i}") for i in range(3)]
        upgrade_rows = []
        for row, levels in enumerate(current("upgrades")):
            ttk.Label(upgrades, text=t(f"upgrade.{row}")).grid(row=row + 1, column=0, sticky="w", padx=(0, 8))
            cells = []
            for owner, level in enumerate(levels):
                if UPGRADE_MAX[row] == 2:
                    cell = ttk.Combobox(upgrades, values=tiers, state="readonly", width=max(map(len, tiers)))
                    cell.current(level)
                    cells.append(cell.current)
                else:
                    learned = tk.IntVar(upgrades, level)
                    cell = ttk.Checkbutton(upgrades, variable=learned)
                    cells.append(learned.get)
                cell.grid(row=row + 1, column=owner + 1, padx=2, pady=2)
            upgrade_rows.append(cells)
        note(upgrades, len(upgrade_rows) + 1, "settings.spell_note", PLAYERS + 1)

        campaign_tab = tab("settings.campaign")
        destinations = [0, *(info.slot for info in self.slots)]
        after = choice(campaign_tab, 0, t("settings.after"), [t("settings.end"), *map(self._slot_name, self.slots)],
                       destinations.index(current("next_slot")))
        note(campaign_tab, 1, "settings.briefing_note")
        music = choice(campaign_tab, 2, t("settings.music"), [t(f"music.{i}") for i in range(2, 8)],
                       current("music") - 2)

        def overrides():
            values = {"races": [player.current(), opponents.current()],
                      "controllers": [box.current() + 1 for box in controllers],
                      "upgrades": [[get() for get in row] for row in upgrade_rows],
                      "next_slot": destinations[after.current()], "music": music.current() + 2,
                      "ai": presets[ai.current()]}
            return {name: None if value == defaults[name] else value for name, value in values.items()}

        return player, overrides

    def _cmd_settings(self) -> None:
        editor = self._need_scenario()
        s = editor.scenario
        template = self.original.get(s.slot)
        slot_victory, slot_heroes = victory_rule(template)
        window = self._modal(t("dialog.settings.title"))
        victories = (None, *VICTORIES)

        def accept():
            try:
                gold = [self._number(v.get(), t("settings.gold"), 0, 2**32 - 1) for v in gold_vars]
                lumber = [self._number(v.get(), t("settings.lumber"), 0, 2**32 - 1) for v in lumber_vars]
                camera = (self._number(camera_x.get(), t("settings.camera"), 0, MAP - 1),
                          self._number(camera_y.get(), t("settings.camera"), 0, MAP - 1))
                goal = objectives.get("1.0", "end-1c").rstrip("\n")
                story = " ".join(briefing.get("1.0", "end-1c").split("\n")).strip()
                encode_text(goal, OBJECTIVES_MAX, "text.objectives")
                encode_text(story, BRIEFING_MAX, "text.briefing", newlines=False)
                victory = victories[victory_box.current()]
                heroes = s.heroes
                if victory and victory & 4:
                    heroes = self._number(heroes_var.get(), t("settings.heroes"), 1, HEROES_MAX)
            except ScenarioError as e:
                messagebox.showerror(t("app.title"), str(e), parent=window)
                return
            known = (1 << len(FEATURES)) - 1  # bits beyond the known features stay as they were
            allowed = s.allowed & ~known | sum(var.get() << bit for bit, var in enumerate(feature_vars))
            editor.update(gold=gold, lumber=lumber, camera=camera, allowed=allowed, objectives=goal, briefing=story,
                          victory=victory, heroes=heroes, **header_overrides())
            window.destroy()
            self._changed()

        self._buttons(window, accept)
        book = ttk.Notebook(window)
        book.pack(fill="both", expand=True, padx=6, pady=(6, 0))
        body = ttk.Frame(book, padding=8)
        book.add(body, text=t("settings.general"))
        player_race, header_overrides = self._header_tabs(book, s, template)
        top = ttk.Frame(body)
        top.pack(fill="x")
        table = ttk.Frame(top)
        table.pack(side="left", anchor="n", padx=(0, 8))
        ttk.Label(table, text=t("settings.gold")).grid(row=0, column=1)
        ttk.Label(table, text=t("settings.lumber")).grid(row=0, column=2)
        gold_vars, lumber_vars = [], []
        for player in range(PLAYERS):
            ttk.Label(table, text=self._player_name(player)).grid(row=player + 1, column=0, sticky="w", padx=(0, 10))
            for column, amounts, variables in ((1, s.gold, gold_vars), (2, s.lumber, lumber_vars)):
                variables.append(tk.StringVar(window, str(amounts[player])))
                ttk.Entry(table, textvariable=variables[-1], width=10).grid(row=player + 1, column=column, padx=2, pady=1)
        camera_box = ttk.Frame(body)
        camera_box.pack(anchor="w", pady=4)
        ttk.Label(camera_box, text=t("settings.camera")).pack(side="left", padx=(0, 4))
        camera_x, camera_y = tk.StringVar(window, str(s.camera[0])), tk.StringVar(window, str(s.camera[1]))
        for variable in (camera_x, camera_y):
            ttk.Spinbox(camera_box, from_=0, to=MAP - 1, textvariable=variable, width=4).pack(side="left", padx=2)

        box = ttk.LabelFrame(top, text=t("settings.allowed"), padding=4)
        box.pack(side="left", fill="x", expand=True)
        feature_vars, feature_boxes = [], []
        for bit in range(len(FEATURES)):
            feature_vars.append(tk.BooleanVar(window, bool(s.allowed >> bit & 1)))
            feature = ttk.Checkbutton(box, variable=feature_vars[-1])
            feature.grid(row=bit % 6, column=bit // 6, sticky="w", padx=2)
            feature_boxes.append(feature)

        def race_chosen(event=None):
            for feature, names in zip(feature_boxes, FEATURES):
                feature.configure(text=names[player_race.current()])

        player_race.bind("<<ComboboxSelected>>", race_chosen)
        race_chosen()

        goal_box = ttk.Frame(body)
        goal_box.pack(fill="x", pady=(0, 8))
        ttk.Label(goal_box, text=t("settings.victory")).grid(row=0, column=0, sticky="w")
        slot_goal = self._slot_info(s.slot).objectives.replace("\n", " ")
        victory_box = ttk.Combobox(goal_box, state="readonly", width=60, values=[
            t("victory.none", goal=slot_goal) if v is None else t(f"victory.{v}") for v in victories])
        victory_box.current(victories.index(s.victory))
        victory_box.grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(goal_box, text=t("settings.heroes")).grid(row=1, column=0, sticky="w")
        heroes_var = tk.StringVar(window, str(s.heroes))
        heroes_spin = ttk.Spinbox(goal_box, from_=1, to=HEROES_MAX, textvariable=heroes_var, width=4)
        heroes_spin.grid(row=1, column=1, sticky="w", padx=4)

        def victory_chosen(event=None):
            choice = victories[victory_box.current()]
            if choice is None and slot_victory & 4:
                heroes_var.set(str(slot_heroes))
            heroes_spin.configure(state="normal" if choice and choice & 4 else "disabled")

        victory_box.bind("<<ComboboxSelected>>", victory_chosen)
        victory_chosen()
        ttk.Label(goal_box, text=t("settings.victory_note"), wraplength=700, justify="left").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        texts = ttk.Frame(body)
        texts.pack(fill="both", expand=True)
        texts.columnconfigure(1, weight=1)
        texts.rowconfigure(1, weight=1)
        ttk.Label(texts, text=t("settings.objectives", limit=OBJECTIVES_MAX), wraplength=250).grid(
            row=0, column=0, sticky="sw", padx=(0, 8))
        objectives = tk.Text(texts, width=28, height=5)
        objectives.insert("1.0", s.objectives)
        objectives.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(texts, text=t("settings.briefing", limit=BRIEFING_MAX), wraplength=440).grid(
            row=0, column=1, sticky="sw")
        briefing = ScrolledText(texts, width=48, height=5, wrap="word")
        briefing.insert("1.0", s.briefing)
        briefing.grid(row=1, column=1, sticky="nsew")
        self._run_modal(window, objectives)


def main() -> None:
    app = App()
    app.wait_visibility()  # the first dialogs open over the middle of a window that is on screen
    with contextlib.suppress(tk.TclError):  # the editor closed while one of them was open
        app.start()
    app.mainloop()

"""Smoke test of the window. Needs a display and the user's game; skipped without either."""
import tkinter as tk
from tkinter import ttk

import pytest

from war1edit import config
from war1edit.scenario import GOLD_MINE, Unit, expand


@pytest.fixture
def app(tmp_path):
    from war1edit.app import App
    try:
        window = App(config_path=tmp_path / "config.json")
    except tk.TclError:
        pytest.skip("no display")
    window.withdraw()
    window.cfg["hide_play_note"] = True  # the tests of Play are about what comes after its note
    yield window
    window.destroy()


def test_edit_save_load(app, game_dir, tmp_path):
    app.open_game(game_dir)
    assert len(app.slots) == 24
    app.new_scenario(117, True)
    s = app.editor.scenario
    assert s.slot == 117 and len(s.units) == 18 and not app.editor.dirty

    app.set_tool("terrain")
    app.tile = s.tiles[3 * 64 + 3] + 1
    app.click_map(3, 3)
    assert app.editor.scenario.tiles[3 * 64 + 3] == app.tile and app.editor.dirty
    app.click_map(0, 0, button=3)  # right click picks the tile under the cursor
    assert app.tile == app.editor.scenario.tiles[0]

    app.set_tool("units")
    app.unit_type = 2
    app.player.set(1)
    app.click_map(5, 5)
    assert app.editor.scenario.units[-1] == Unit(5, 5, 2, 1)
    app.unit_type = GOLD_MINE
    app.click_map(20, 20)
    mine = app.editor.scenario.units[-1]
    assert (mine.player, mine.gold) == (4, 10000)  # mines are neutral and never empty
    app.click_map(20, 20, button=3)  # right click removes
    assert app.editor.scenario.units[-1] == Unit(5, 5, 2, 1)

    app.set_tool("roads")
    app.click_map(7, 7)
    app.set_tool("walls")
    app.click_map(8, 7)
    app.set_tool("flags")
    app.flag = 0x40
    app.click_map(9, 9)
    assert (7, 7) in expand(app.editor.scenario.roads) and (8, 7) in expand(app.editor.scenario.walls)
    assert app.editor.scenario.walls[0].kind == 1 and app.editor.scenario.flags[9 * 64 + 9] == 0x40

    app.set_tool("select")
    hall = next(i for i, u in enumerate(app.editor.scenario.units) if u.type == 40)
    app.click_map(app.editor.scenario.units[hall].x + 2, app.editor.scenario.units[hall].y + 2)
    assert app.selected == hall  # a 3x3 building is hit anywhere on its cells

    app.undo()
    assert app.editor.scenario.flags[9 * 64 + 9] == 0 and app.selected is None
    app.redo()
    app.update()  # lets the pending redraw run

    path = tmp_path / "test.w1s"
    app.save_scenario(path)
    saved = app.editor.scenario
    assert not app.editor.dirty and app.path == path
    app.new_scenario(118, False)
    blank = app.editor.scenario
    assert blank.slot == 118 and blank.units == []
    assert (blank.objectives, blank.briefing) == ("", "")  # a blank scenario carries none of the game's own text
    # the ground the smart brush gives back when it erases, in the textures the swamp draws it with
    assert set(blank.tiles) == set(app.editor.terrain.textures[0]) and app.editor.terrain.land in blank.tiles
    app.new_scenario(120, False)  # a swamp slot whose own commonest ground is another tile
    assert set(app.editor.scenario.tiles) == set(app.editor.terrain.textures[0])
    app.load_scenario(path)
    assert app.editor.scenario == saved
    app.set_zoom(4)
    app.update()
    assert config.load(tmp_path / "config.json")["game_dir"] == str(game_dir)


def test_gold_typed_for_one_mine_is_not_given_to_the_next(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(117, True)
    app.set_tool("select")
    first, second = [u for u in app.editor.scenario.units if u.type == GOLD_MINE][:2]
    assert (first.gold, second.gold) == (3000, 10000)
    app.click_map(first.x, first.y)
    app._gold.set("20000")  # typed into the field, not yet confirmed with Enter
    app.click_map(second.x, second.y)
    gold = {(u.x, u.y): u.gold for u in app.editor.scenario.units if u.type == GOLD_MINE}
    assert gold[first.x, first.y] == 20000 and gold[second.x, second.y] == 10000
    assert app._gold.get() == "10000"


def test_fast_drag_leaves_no_gaps(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(117, False)
    app.set_tool("roads")
    app._press(10, 10, 1, False)
    app._drag(16, 13)  # the mouse jumped six cells between two events
    app._release(16, 13)
    cells = expand(app.editor.scenario.roads)
    assert {x for x, y in cells} == set(range(10, 17)) and (10, 10) in cells and (16, 13) in cells
    app.undo()
    assert app.editor.scenario.roads == []  # still one undo step


def test_routes_on_an_empty_map(app, game_dir, tmp_path, monkeypatch):
    app.open_game(game_dir)
    app.new_scenario(121, False)
    app.set_tool("routes")
    app.update()
    assert app.route_list.size() == 4 and app.editor.scenario.routes is None
    lines = [i for i in app.canvas.find_withtag("routes") if app.canvas.type(i) == "line"]
    assert len({app.canvas.itemcget(i, "fill") for i in lines}) == 4
    labels = [app.canvas.itemcget(i, "text") for i in app.canvas.find_withtag("routes")
              if app.canvas.type(i) == "text"]
    assert labels.count("1") == 4 and len(labels) == sum(len(r.points) for r in app.editor.routes)
    app.route_list.selection_clear(0, "end")
    app.route_list.selection_set(1)
    before = app.editor.routes[1].points.copy()
    app.click_map(2, 4)
    app._press(2, 4, 1, False)
    app._drag(7, 9)
    app._release(7, 9)
    assert app.editor.routes[1].points == before + [(7, 9)]
    app.undo()
    assert app.editor.routes[1].points == before + [(2, 4)]
    app.click_map(2, 4, button=3)
    assert app.editor.routes[1].points == before
    app.undo()
    path = tmp_path / "routes.w1s"
    app.save_scenario(path)
    app.new_scenario(117, True)
    assert app.route_list.size() == 0
    app.click_map(1, 1)
    assert not app.editor.dirty
    app.route_add.invoke()
    assert app.route_list.curselection() == (0,) and app.route_weight.get() == "100"
    app.click_map(3, 5)
    app.route_weight.current(24)
    app._route_weight_chosen()
    assert "24" in app.route_list.get(0) and app.editor.routes[0].weight == 24
    app.route_remove.invoke()
    assert app.editor.routes == [] and app.route_remove.instate(["disabled"])
    app.undo()
    assert app.route_weight.get() == "24" and app.editor.routes[0].points == [(3, 5)]
    app.load_scenario(path)
    assert app.editor.routes[1].points == before + [(2, 4)]
    monkeypatch.setattr(app, "_choose_slot", lambda *args: (app._slot_info(133), False))
    monkeypatch.setattr(app, "_info", lambda message: None)
    app._cmd_change_slot()
    assert app.editor.scenario.routes is None and app.route_list.size() == 1
    app.undo()
    assert app.route_list.size() == 4 and app.editor.routes[1].points == before + [(2, 4)]
    app.set_tool("terrain")
    app.update()
    assert not app.canvas.find_withtag("routes")


def test_unreadable_scenario_file_is_reported(app, game_dir, tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(app, "_error", seen.append)
    app.open_game(game_dir)
    bad = tmp_path / "bad.w1s"
    bad.write_bytes(b"\xff\xfe\x00not text")
    app._guard(lambda: app.load_scenario(bad))()
    assert len(seen) == 1 and app.editor is None


def test_starts_without_a_game(app):
    assert app.editor is None and app.slots == []
    app.set_tool("units")
    app.click_map(1, 1)  # nothing to edit yet: must not raise
    app.update()


def test_install_and_restore_from_the_menu(app, game_blob, tmp_path, monkeypatch):
    from war1edit.install import backup_path
    data_war = tmp_path / "copy" / "DATA" / "DATA.WAR"  # a copy: the real game is never written to
    data_war.parent.mkdir(parents=True)
    data_war.write_bytes(game_blob)
    said = []
    monkeypatch.setattr(app, "_ask", lambda message: said.append(message) or True)
    monkeypatch.setattr(app, "_info", said.append)
    monkeypatch.setattr(app, "_error", lambda message: pytest.fail(str(message)))
    app.open_game(tmp_path / "copy")
    app.new_scenario(121, True)
    app.set_tool("units")
    app.click_map(1, 1)
    app._cmd_install()
    assert str(backup_path(data_war)) in said[0]  # the first install announces the backup it is about to make
    assert backup_path(data_war).read_bytes() == game_blob
    assert [info.slot for info in app.slots if info.modified] == [121]
    app._cmd_install()
    assert str(backup_path(data_war)) not in said[2]
    app._cmd_restore_all()
    assert data_war.read_bytes() == game_blob and not any(info.modified for info in app.slots)


def test_menu_action_without_a_game_reports_instead_of_raising(app, monkeypatch):
    seen = []
    monkeypatch.setattr(app, "_error", seen.append)
    app._guard(app._cmd_install)()
    app._guard(app._cmd_settings)()
    assert len(seen) == 2 and all(str(message) for message in seen)


def test_smart_terrain_tool(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(117, False)
    s = lambda: app.editor.scenario
    assert app.kinds[:8] == ("land", "water", "ground:119", "ground:122", "ground:168", "forest", "path", "bridge")
    assert app.tool.get() == "smart"
    app.kind = "water"
    app.click_map(10, 10)
    assert s().tiles[10 * 64 + 10] == 164 and s().flags[10 * 64 + 10] == 0x40 and s().tiles[10 * 64 + 9] != 109
    app.kind = "forest"
    app.click_map(20, 20)
    assert s().flags[20 * 64 + 20] == 0x80
    app.click_map(20, 20, button=3)  # the right button always gives land back
    assert (s().tiles[20 * 64 + 20], s().flags[20 * 64 + 20]) == (109, 0)
    app.kind = "bridge"
    app._press(30, 30, 1, False)
    app._drag(36, 30)
    app._release(36, 30)
    assert [s().tiles[(29 + r) * 64 + 30] for r in range(3)] == [256, 275, 293] and s().flags[30 * 64 + 33] == 0x10
    app.undo()
    assert s().tiles[30 * 64 + 30] == 109
    app.update()
    app.new_scenario(123, True)  # a dungeon has no lakes, woods or bridges
    assert not {"water", "forest", "bridge", "path"} & set(app.kinds)
    app.set_tool("smart")
    app.kind = "water"
    before = list(s().tiles)
    app.click_map(5, 5)
    assert s().tiles == before


def test_dialogs_take_the_keyboard(app, game_dir):
    """Enter and Escape must work in a dialog without clicking into it first (they did not on Windows)."""
    app.deiconify()
    app.open_game(game_dir)
    seen = {}

    def press_enter():
        dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        target = dialog.focus_lastfor()  # the widget that has the keyboard whenever the dialog is active
        seen["inside"] = target is not dialog and str(target).startswith(str(dialog))
        target.focus_force()  # only so that the made-up key press below is delivered when the tests run in the background
        target.event_generate("<Return>")
        app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())  # never leave the test hanging

    app.after(400, press_enter)
    chosen, ticked = app._choose_slot("title", "hint", app.slots, "option")
    assert seen["inside"] and chosen is not None and chosen.slot == 117 and ticked


def test_window_fits_a_small_screen(app):
    app.deiconify()
    app.update()
    width, height = app.winfo_width(), app.winfo_height()
    assert width <= app.winfo_screenwidth() and height <= app.winfo_screenheight() - 160
    assert (width, height) == (1280, 820) or app.winfo_screenwidth() < 1360 or app.winfo_screenheight() < 980


def test_grass_shades_and_paths_in_the_terrain_tool(app, game_dir):
    from war1edit.i18n import set_language
    set_language("en")
    app.open_game(game_dir)
    app.new_scenario(117, False)
    s = lambda: app.editor.scenario
    labels = list(app.kind_list.get(0, "end"))
    assert labels == ["water", "forest", "land", "darker grass", "lighter grass", "lighter grass 2",
                      "path", "bridge (drag along it)", "ruins 2×2", "ruins 2×3", "ruins 3×2", "ruins 3×3", "ruins 4×4"]
    assert app._offered[3:6] == ["ground:168", "ground:119", "ground:122"]  # by brightness, darkest first
    app.kind = "ground:168"
    app.click_map(10, 10)
    assert s().tiles[10 * 64 + 10] == 168 and s().tiles[10 * 64 + 9] != 109 and set(s().flags) == {0}
    app.kind = "path"
    app._press(20, 40, 1, False)
    app._drag(24, 44)  # dragged diagonally: the path must still hang together side to side
    app._release(24, 44)
    pieces = app.editor.terrain.path_links
    cells = {(i % 64, i // 64) for i, tile in enumerate(s().tiles) if tile in pieces}
    assert (20, 40) in cells and (24, 44) in cells and len(cells) == 9
    beside = [sum((x + dx, y + dy) in cells for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))) for x, y in cells]
    assert sorted(beside) == [1, 1] + [2] * 7
    app.undo()
    assert not any(tile in pieces for tile in s().tiles)  # one gesture, one undo step


def test_export_to_warcraft_2(app, game_dir, tmp_path):
    import struct
    from war1edit import pud
    app.open_game(game_dir)
    app.new_scenario(117, True)
    for scale, size, compact in ((1, 64, False), (2, 128, False), (2, 128, True)):
        name = tmp_path / f"h1_{size}{'c' if compact else ''}.pud"
        notes = app.export_war2(name, scale, compact)
        sections = pud.parse_pud(name.read_bytes())
        assert struct.unpack("<HH", sections["DIM "]) == (size, size) and len(sections["MTXM"]) == 2 * size * size
        assert len(sections["UNIT"]) // 8 == len(app.editor.scenario.units) - notes["dropped"] + 2  # and two start places
        assert notes["roads"] == (4 if compact else 0) and notes["dropped"] == 0
    assert pud.parse_pud((tmp_path / "h1_128c.pud").read_bytes())["UNIT"] != pud.parse_pud((tmp_path / "h1_128.pud").read_bytes())["UNIT"]
    assert not app.editor.dirty  # exporting changes nothing in the scenario
    with pytest.raises(OSError) as failure:
        app.export_war2(tmp_path / "no such folder" / "map.pud", 1)
    assert failure.value.filename.endswith("map.pud")  # the dialog names the file asked for, not a temporary one


def test_import_from_warcraft_2(app, game_dir, tmp_path, monkeypatch):
    from war1edit import pud
    app.open_game(game_dir)
    app.new_scenario(117, True)
    source = tmp_path / "winter.pud"
    source.write_bytes(pud.build_pud(size=32, era=pud.ERA_WINTER, description="", tiles=[0x50] * 32 ** 2,
                                     units=[pud.PudUnit(3, 5, pud.FOOTMAN, 6)],
                                     players={6: pud.PudPlayer(pud.OWNR_PERSON, pud.SIDE_HUMAN)}))

    def choose(title, hint, slots):
        assert slots == [info for info in app.slots if info.tileset == 0]
        return slots[-1], False

    monkeypatch.setattr(app, "_choose_slot", choose)
    assert app.import_war2(source)["dropped"] == 0
    s = app.editor.scenario
    assert s.slot == [info.slot for info in app.slots if info.tileset == 0][-1]
    assert s.units == [Unit(19, 21, 0, 0)] and app.path is None and app.editor.dirty
    assert (s.objectives, s.briefing) == ("", "")
    app.save_scenario(tmp_path / "imported.w1s")
    assert not app.editor.dirty


def test_ruins_are_stamped_once_per_click(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(117, False)
    app.kind = "ruin:3x3"
    app._press(10, 10, 1, False)
    app._drag(14, 10)  # the mouse slips on while the button is down: still one ruin
    app._release(14, 10)
    tiles = app.editor.scenario.tiles
    assert [tiles[10 * 64 + x] for x in range(10, 16)] == [41, 42, 43, 109, 109, 109]
    assert [tiles[y * 64 + 10] for y in range(10, 14)] == [41, 44, 47, 109]
    app.undo()
    assert set(app.editor.scenario.tiles) == {109}


def test_dungeon_brushes_and_their_names(app, game_dir):
    from war1edit.i18n import set_language
    set_language("en")
    app.open_game(game_dir)
    app.new_scenario(123, False)
    s = lambda: app.editor.scenario
    assert list(app.kind_list.get(0, "end")) == ["earthen floor", "rock", "darker floor", "lighter floor",
                                                 "paving", "red carpet"]
    assert set(s().tiles) == {52} and set(s().flags) == {0x80}  # a new dungeon is solid rock to dig in
    app.kind = "land"
    app._press(10, 10, 1, False)
    app._drag(16, 10)
    app._release(16, 10)
    assert [s().flags[y * 64 + 12] for y in (9, 10, 11, 12)] == [0x80, 0, 0, 0x80]  # dug two cells wide
    assert s().tiles[9 * 64 + 12] in (54, 55) and s().tiles[10 * 64 + 12] in (69, 70)  # the wall and its foot
    app.kind = app._offered[4]
    app.click_map(13, 11)
    assert s().tiles[11 * 64 + 13] == 75 and s().tiles[10 * 64 + 13] in (69, 70)
    app.kind = "rock"
    app.click_map(13, 10)
    app.click_map(15, 10)
    assert s().flags[11 * 64 + 13] == 0x80 and s().flags[11 * 64 + 16] == 0x80
    app.undo()
    app.undo()
    assert s().flags[11 * 64 + 13] == 0


def test_decorations_have_a_palette_of_their_own(app, game_dir):
    from types import SimpleNamespace
    from war1edit.gfx import DECORATIONS
    app.open_game(game_dir)
    app.new_scenario(117, False)
    app.set_tool("decor")
    assert app.decorations == list(DECORATIONS[0]) and 248 in app.decorations  # the signpost
    assert app.tile == app.decorations[0]  # something from this palette is chosen at once, not the tile used before
    at = app.decorations.index(248)
    app._palette_click(SimpleNamespace(x=at % 8 * 32 + 5, y=at // 8 * 32 + 5), "decor")
    assert app.tile == 248
    app.click_map(5, 5)
    assert app.editor.scenario.tiles[5 * 64 + 5] == 248
    app.tile = 109
    app.click_map(5, 5, button=3)  # the right button picks the tile up again
    assert app.tile == 248
    app.new_scenario(123, False)
    assert app.decorations == list(DECORATIONS[2])


def test_play_now_installs_and_starts_the_game_in_the_mission(app, game_dir, tmp_path, monkeypatch):
    import shutil
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    started = []
    monkeypatch.setattr("war1edit.app.play", lambda folder, slot, conf, done: started.append((folder, slot, done)))
    monkeypatch.setattr("war1edit.app.dosbox_command", lambda *a, **k: ["dosbox"])  # whether or not one is installed
    monkeypatch.setattr(app, "_ask", lambda message: pytest.fail("no question when there is nothing to warn about"))
    app.open_game(copy)
    from war1edit.install import backup_path, find_data_war
    backup_path(find_data_war(copy)).write_bytes(find_data_war(copy).read_bytes())  # installed before: no first-time question
    app.new_scenario(123, True)
    app.editor.update(gold=[999, 0, 0, 0, 0], victory=2)  # the stock rescue goal warns about the captive
    app._cmd_play()
    assert [(folder, slot) for folder, slot, _ in started] == [(copy, 123)]
    assert next(info for info in app.slots if info.slot == 123).modified and app._play_note in app.status.cget("text")
    seen = []
    monkeypatch.setattr(app, "_info", seen.append)
    started[0][2]("play.focus")  # typing stopped half way: the player is told how to go on by hand
    app.update()
    assert seen and "corwin of amber" in seen[0] and "human4" in seen[0]


def test_number_shortcuts_follow_toolbar_and_respect_text_focus(app, monkeypatch):
    from war1edit.app import TOOLS
    for key, tool in enumerate(TOOLS, 1):
        app._tool_shortcut(key)
        assert app.tool.get() == tool and str(key % 10) in app.hint.cget("text")
    assert app.tool.get() == "area"
    monkeypatch.setattr(app, "focus_get", lambda: app.props_gold)
    app._tool_shortcut(1)
    assert app.tool.get() == "area"


def test_area_gesture_and_clipboard(app, game_dir, monkeypatch):
    app.open_game(game_dir)
    app.new_scenario(117, False)
    app.set_tool("roads")
    app.click_map(6, 8)
    app.set_tool("area")
    app._press(8, 10, 1, False)
    app._drag(7, 9)
    app._release(6, 8)
    app._copy_area()
    app._press(63, 63, 1, True)  # the second corner can be reached after scrolling
    app._release(63, 63)
    assert app._area == (8, 10, 63, 63)
    app._press(6, 8, 1, True)
    app._release(6, 8)
    app.deiconify()
    app.update()
    assert app.canvas.itemcget(app._selection_item, "state") == "normal"
    size = 16 * app.zoom.get()
    monkeypatch.setattr(app.canvas, "winfo_pointerxy", lambda: (app.canvas.winfo_rootx() + 2 * size + 1,
                                                                app.canvas.winfo_rooty() + 3 * size + 1))
    with monkeypatch.context() as m:
        m.setattr(app, "focus_get", lambda: app.props_gold)
        app._delete_selected()
        app._paste_area()
        assert expand(app.editor.scenario.roads) == {(6, 8): 0}
    app._delete_selected()
    assert not app.editor.scenario.roads
    app._paste_area()
    assert expand(app.editor.scenario.roads) == {(2, 3): 0}
    app.undo()
    assert not app.editor.scenario.roads
    app.undo()
    assert expand(app.editor.scenario.roads) == {(6, 8): 0}
    app._mirror_map(True)
    assert expand(app.editor.scenario.roads) == {(57, 8): 0}


def test_minimap_tracks_scroll_and_zoom_without_redrawing_map(app, game_dir):
    app.deiconify()
    app.open_game(game_dir)
    app.new_scenario(117, False)
    app.update()
    photo = app._mini_photo
    assert photo.width() == photo.height() in (128, 192)
    initial = app.minimap.coords(app._mini_view)
    app._scroll_minimap(photo.width(), photo.height())
    app.update()
    end = app.minimap.coords(app._mini_view)
    assert end[0] > initial[0] and end[1] > initial[1]
    assert app.canvas.xview()[1] == app.canvas.yview()[1] == 1
    assert app._mini_photo is photo
    app.set_zoom(4)
    app.update()
    zoomed = app.minimap.coords(app._mini_view)
    assert zoomed[2] - zoomed[0] < end[2] - end[0]
    app._scroll_minimap(0, 0)
    app.update()
    assert app.canvas.xview()[0] == app.canvas.yview()[0] == 0


def test_the_chosen_victory_shows_in_the_status_bar(app, game_dir):
    from war1edit.i18n import set_language, t
    set_language("en")
    app.open_game(game_dir)
    app.new_scenario(117, False)
    assert "build:" in app.status.cget("text")  # the slot's own goal
    app.editor.update(victory=2)
    app._changed()
    assert t("victory.2") in app.status.cget("text")


def test_play_now_without_dosbox_installs_nothing(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.play import PlayError
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    app.open_game(copy)
    app.new_scenario(117, True)
    app.editor.update(gold=[999, 0, 0, 0, 0])
    data = sorted((f.name, f.read_bytes()) for f in (copy / "DATA").iterdir())  # whatever state the game was in
    monkeypatch.setattr("war1edit.app.dosbox_command", lambda *a, **k: (_ for _ in ()).throw(PlayError("err.no_dosbox")))
    with pytest.raises(PlayError):
        app._cmd_play()
    assert sorted((f.name, f.read_bytes()) for f in (copy / "DATA").iterdir()) == data


def test_play_now_asks_before_replacing_a_mission_it_did_not_install(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.install import install
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    app.open_game(copy)
    app.new_scenario(117, True)
    from dataclasses import replace
    install(copy / "DATA" / "DATA.WAR", replace(app.editor.scenario, gold=[7, 0, 0, 0, 0]))
    app.open_game(copy)  # the slot now holds a mission somebody installed earlier
    app.new_scenario(117, True)
    monkeypatch.setattr("war1edit.app.dosbox_command", lambda *a, **k: ["dosbox"])
    monkeypatch.setattr("war1edit.app.play", lambda *a, **k: None)
    asked = []
    monkeypatch.setattr(app, "_ask", lambda message: asked.append(message) or False)
    app._cmd_play()
    assert asked  # and since the answer was no, nothing changed
    asked.clear()
    monkeypatch.setattr(app, "_ask", lambda message: asked.append(message) or True)
    app._cmd_play()
    assert len(asked) == 1
    app._cmd_play()  # what Play installed itself it may replace again without asking
    assert len(asked) == 1
    install(copy / "DATA" / "DATA.WAR", replace(app.editor.scenario, gold=[5, 0, 0, 0, 0]))  # another editor window
    app._cmd_play()
    assert len(asked) == 2  # the slot changed behind this window's back: ask again


def test_zooming_redraws_the_routes_at_the_new_size(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(126, True)
    app.set_tool("routes")
    app.update()
    first = app.canvas.coords(app.canvas.find_withtag("routes")[0])
    app.set_zoom(4)
    assert app.canvas.coords(app.canvas.find_withtag("routes")[0]) == [2 * c for c in first]


def test_play_now_without_a_game_says_what_is_missing(app):
    from war1edit.install import InstallError
    app.cfg["game_dir"] = None
    with pytest.raises(InstallError):
        app._cmd_play()


def test_game_patches_from_the_menu(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.patch import patch_state
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    stock = (copy / "WAR.EXE").read_bytes()
    app.open_game(copy)
    app.new_scenario(117, True)
    app.editor.scenario.units.append(Unit(1, 1, 19, 0))  # a player's ogre on a forest map
    said = []
    monkeypatch.setattr(app, "_ask", lambda message: said.append(message) or True)
    monkeypatch.setattr(app, "_info", said.append)
    from war1edit.i18n import t
    ogre = "• " + t("warn.invisible", name="Ogre", player=0, count=1, x=1, y=1)
    app._cmd_install()
    assert ogre in said[0]
    monkeypatch.setattr(app, "_choose_patches", lambda on: on | {"pictures"})
    app._cmd_patches()
    assert patch_state(copy / "WAR.EXE") == {"pictures"}
    said.clear()
    app._cmd_install()
    assert ogre not in said[0]  # the patched game draws it
    app._cmd_restore_all()  # the original game: the scenarios and the patches go
    assert (copy / "WAR.EXE").read_bytes() == stock and not any(info.modified for info in app.slots)


def test_patches_another_window_changed_meanwhile_are_not_undone(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.install import InstallError
    from war1edit.patch import patch_state, set_patches
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.open_game(copy)

    def choose(on):
        set_patches(copy / "WAR.EXE", {"units", "level"})  # somebody else, while this dialog is open
        return on | {"castle"}
    monkeypatch.setattr(app, "_choose_patches", choose)
    with pytest.raises(InstallError) as refused:
        app._cmd_patches()
    assert refused.value.key == "err.exe_changed" and patch_state(copy / "WAR.EXE") == {"units", "level"}


def test_the_patch_dialog_shows_what_is_on(app, game_dir, tmp_path):
    import shutil
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.deiconify()
    app.open_game(copy)

    def untick_and_accept():
        dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        boxes = [w for w in dialog.winfo_children() if isinstance(w, ttk.Checkbutton)]
        seen.append([box.instate(["selected"]) for box in boxes])
        boxes[0].invoke()
        dialog.focus_lastfor().event_generate("<Return>")
        app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())

    seen = []
    app.after(400, untick_and_accept)
    assert app._choose_patches({"pictures"}) == set() and seen == [[True, False, False, False, False, False]]


def test_restore_says_what_it_could_not_restore(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.install import backup_path as data_backup
    from war1edit.patch import set_patches
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    data_war, exe = copy / "DATA" / "DATA.WAR", copy / "WAR.EXE"
    app.open_game(copy)
    app.new_scenario(117, True)
    said = []
    monkeypatch.setattr(app, "_ask", lambda message: said.append(message) or True)
    monkeypatch.setattr(app, "_info", said.append)
    app._cmd_install()
    set_patches(exe, {"pictures"})
    changed = bytearray(exe.read_bytes())
    changed[100] ^= 1  # somebody else changed WAR.EXE since: it is left alone, DATA.WAR is restored all the same
    exe.write_bytes(changed)
    app._cmd_restore_all()
    assert exe.read_bytes() == changed and data_war.read_bytes() == game_dir.joinpath("DATA", "DATA.WAR").read_bytes()
    assert "WAR.EXE" in said[-1] and said[-1] != t_("restore.all.done")
    shutil.copy(game_dir / "WAR.EXE", exe)
    set_patches(exe, {"pictures"})
    app._cmd_install()
    data_backup(data_war).unlink()  # without its backup DATA.WAR cannot be restored, WAR.EXE still can
    app._cmd_restore_all()
    assert exe.read_bytes() == (game_dir / "WAR.EXE").read_bytes()
    assert "DATA.WAR" in said[-1] and said[-1] != t_("restore.all.done")


def t_(key):
    from war1edit.i18n import t
    return t(key)


def test_the_units_patch_lets_the_editor_install_more_units(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.install import InstallError
    from war1edit.level import read_level
    from war1edit.archive import Archive
    from war1edit.patch import patch_state, set_patches
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.open_game(copy)
    app.new_scenario(117, False)
    app.editor.scenario.units[:] = [Unit(x, y, 1, 1) for x in range(0, 60, 2) for y in range(0, 20, 2)]  # 300
    monkeypatch.setattr(app, "_ask", lambda message: True)
    monkeypatch.setattr(app, "_info", lambda message: None)
    with pytest.raises(InstallError):
        app._cmd_install()
    set_patches(copy / "WAR.EXE", {"units"})
    app._cmd_install()
    assert len(read_level(Archive.from_bytes((copy / "DATA" / "DATA.WAR").read_bytes()), 117).units) == 300
    asked = []
    monkeypatch.setattr(app, "_ask", lambda message: asked.append(message) or False)
    monkeypatch.setattr(app, "_choose_patches", lambda on: set())
    app._cmd_patches()  # the stock game would drop a hundred of them: asked first, and the answer was no
    assert len(asked) == 1 and app._slot_name(app._slot_info(117)) in asked[0]
    assert patch_state(copy / "WAR.EXE") == {"units"}
    monkeypatch.setattr(app, "_ask", lambda message: True)
    app._cmd_patches()
    assert patch_state(copy / "WAR.EXE") == set()


def test_an_imported_map_too_big_for_a_level_is_reported(app, game_dir):
    app.open_game(game_dir)
    app.new_scenario(117, False)
    assert app._level_size_note() == ""
    app.editor.scenario.units[:] = [Unit(x, y, 0, 0) for x in range(64) for y in range(0, 22, 2)]  # 704
    assert "3000" in app._level_size_note()


def test_the_level_patch_brings_the_units_patch_in_the_dialog(app, game_dir, tmp_path):
    import shutil
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.deiconify()
    app.open_game(copy)
    seen = []

    def tick_level_then_untick_units():
        dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        boxes = {box.cget("text"): box for box in dialog.winfo_children() if isinstance(box, ttk.Checkbutton)}
        from war1edit.i18n import t
        boxes[t("patch.level")].invoke()
        seen.append(boxes[t("patch.units")].instate(["selected"]))
        boxes[t("patch.units")].invoke()
        seen.append(boxes[t("patch.level")].instate(["selected"]))
        boxes[t("patch.level")].invoke()
        dialog.focus_lastfor().event_generate("<Return>")
        app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())

    app.after(400, tick_level_then_untick_units)
    assert app._choose_patches(set()) == {"units", "level"} and seen == [True, False]


def test_a_medivh_of_the_players_is_warned_about_until_the_game_lets_him_take_orders(fake_level):
    from unittest.mock import Mock
    from war1edit.app import App
    from war1edit.i18n import t
    from war1edit.scenario import Scenario

    app = App.__new__(App)
    app.original = {117: fake_level()}
    app._tileset, app._load_custom = Mock(return_value=(Mock(footprints={}), None)), Mock()  # no window, no game
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(1, 1, 0, 0), Unit(3, 1, 14, 1)]
    assert not app._install_warnings(s, {"pictures"}, 200)  # the computer's Medivh needs no orders
    for owner in (0, 4):  # the player's own, or a neutral one he can rescue
        s.units[1] = Unit(3, 1, 14, owner)
        assert t("warn.no_orders") in app._install_warnings(s, {"pictures"}, 200)
        assert not app._install_warnings(s, {"pictures", "medivh"}, 200)
    s.units += [Unit(1, 1, 0, 0)] * 13  # the dialog shows twelve warnings: this one is among them
    shown = app._install_warnings(s, {"pictures"}, 200).split("\n")
    assert t("warn.overlap", name="Footman", x=1, y=1) in shown[-2] and t("warn.no_orders") in shown[1]


def test_a_hero_of_the_computers_is_warned_about_until_the_game_lets_him_die(fake_level):
    from unittest.mock import Mock
    from war1edit.app import App
    from war1edit.i18n import t
    from war1edit.scenario import Scenario

    app = App.__new__(App)
    app.original = {117: fake_level()}
    app._tileset, app._load_custom = Mock(return_value=(Mock(footprints={}), None)), Mock()  # no window, no game
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(1, 1, 0, 0), Unit(3, 1, 15, 0), Unit(5, 1, 18, 4)]  # the player's Lothar, a captive Garona
    patches = {"pictures", "medivh"}
    assert not app._install_warnings(s, patches, 200)
    s.units.append(Unit(7, 1, 18, 2))
    assert t("warn.hero_death", name="Garona") in app._install_warnings(s, patches, 200)
    assert not app._install_warnings(s, patches | {"heroes"}, 200)


def test_picture_warnings_follow_the_scenario_races(fake_level):
    from unittest.mock import Mock
    from war1edit.app import App
    from war1edit.i18n import t
    from war1edit.scenario import Scenario

    app = App.__new__(App)
    app.original = {117: fake_level()}
    app._tileset, app._load_custom = Mock(return_value=(Mock(footprints={}), None)), Mock()  # no window, no game
    s = Scenario.blank(117, 0, 1)
    s.units = [Unit(1, 1, 1, 0), Unit(3, 1, 0, 2)]
    grunt = t("warn.invisible", name="Grunt", count=1, player=0, x=1, y=1)
    footman = t("warn.invisible", name="Footman", count=1, player=2, x=3, y=1)
    warnings = app._install_warnings(s, set(), 200)
    assert grunt in warnings and footman in warnings
    s.races = [1, 0]
    assert not app._install_warnings(s, set(), 200)
    s.races = [0, 0]
    warnings = app._install_warnings(s, set(), 200)
    assert grunt in warnings and footman not in warnings
    assert not app._install_warnings(s, {"pictures"}, 200)


def test_settings_edit_and_inherit_the_slot_header(app, game_dir, monkeypatch):
    from war1edit.i18n import set_language
    set_language("en")
    app.deiconify()
    app.open_game(game_dir)
    app.new_scenario(131, False)  # Humans 8 starts with maxed equipment, including owner 4
    allowed = app.editor.scenario.allowed

    def widgets(parent, kind):
        found = []
        for child in parent.winfo_children():
            if isinstance(child, kind):
                found.append(child)
            found.extend(widgets(child, kind))
        return found

    def edit(window, first):
        window.update_idletasks()
        assert window.winfo_reqwidth() <= 984 and window.winfo_reqheight() <= 608
        book, = widgets(window, ttk.Notebook)
        assert [book.tab(tab, "text") for tab in book.tabs()] == ["General", "Sides", "Upgrades", "Campaign"]
        general, sides, upgrades, campaign = map(book.nametowidget, book.tabs())
        feature = widgets(general, ttk.Checkbutton)[0]
        assert feature.cget("text") == ("Grunt" if restoring else "Footman")
        feature.invoke()
        victory, = widgets(general, ttk.Combobox)
        assert victory.current() == (1 if restoring else 0)
        victory.current(0 if restoring else 1)  # back to the slot's own goal

        book.select(sides)
        window.update_idletasks()
        player, enemy, owner1, owner2, owner3, ai = widgets(sides, ttk.Combobox)
        assert (player.current(), enemy.current()) == ((1, 0) if restoring else (0, 1))
        player.current(0 if restoring else 1)
        player.event_generate("<<ComboboxSelected>>")
        assert feature.cget("text") == ("Footman" if restoring else "Grunt")
        enemy.current(1 if restoring else 0)
        assert [box.current() for box in (owner1, owner2, owner3)] == ([0, 1, 0] if restoring else [0, 0, 0])
        owner2.current(0 if restoring else 1)
        assert ai.get() == ("Hard" if restoring else "Slot's own")
        ai.current(0 if restoring else 3)

        book.select(upgrades)
        equipment = widgets(upgrades, ttk.Combobox)
        spells = widgets(upgrades, ttk.Checkbutton)
        assert len(equipment) == 20 and len(spells) == 30
        assert equipment[4].get() == ("Base" if restoring else "II")
        equipment[4].current(2 if restoring else 0)
        assert spells[0].instate(["selected"]) == restoring
        spells[0].invoke()

        book.select(campaign)
        after, music = widgets(campaign, ttk.Combobox)
        assert len(after.cget("values")) == 25 and len(music.cget("values")) == 6
        assert after.get() == ("End of campaign" if restoring else app._slot_name(app._slot_info(133)))
        assert music.get() == ("Orc III" if restoring else "Human II")
        after.current(17 if restoring else 0)  # H9 is destination 17 after the finale option
        music.current(1 if restoring else 5)
        next(b for b in widgets(window, ttk.Button) if b.cget("text") == "OK").invoke()

    monkeypatch.setattr(app, "_run_modal", edit)
    restoring = False
    app._cmd_settings()
    s = app.editor.scenario
    assert s.allowed == allowed ^ 1 and s.victory == 1
    assert s.races == [1, 0] and s.controllers == [1, 2, 1]
    assert s.upgrades[0] == [2, 2, 2, 2, 0] and s.upgrades[3] == [1, 1, 1, 1, 0]
    assert (s.ai, s.next_slot, s.music) == ("hard", 0, 7)
    restoring = True
    app._cmd_settings()
    s = app.editor.scenario
    assert s.allowed == allowed and s.victory is None
    assert s.races is s.controllers is s.upgrades is s.ai is s.next_slot is s.music is None


def test_an_explicit_goal_equal_to_the_slots_stays_explicit(app, game_dir, monkeypatch):
    """It is the author's choice: moved to another slot, the scenario keeps it."""
    app.open_game(game_dir)
    app.new_scenario(125, True)  # Humans 5: destroy all enemies
    app.editor.update(victory=2)
    monkeypatch.setattr(app, "_run_modal", lambda window, first: next(
        b for b in window.winfo_children()[0].winfo_children() if isinstance(b, ttk.Button)
        and b.cget("text") in ("OK",)).invoke())
    app._cmd_settings()
    assert app.editor.scenario.victory == 2


def test_taking_a_patch_off_looks_at_the_game_as_it_is_now(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.install import install
    from war1edit.patch import set_patches
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    set_patches(copy / "WAR.EXE", {"units"})
    app.open_game(copy)  # nothing installed yet as far as this window knows
    app.new_scenario(117, False)
    big = app.editor.scenario
    big.units[:] = [Unit(x, y, 1, 1) for x in range(0, 60, 2) for y in range(0, 20, 2)]
    install(copy / "DATA" / "DATA.WAR", big, limit=712)  # another window
    asked = []
    monkeypatch.setattr(app, "_ask", lambda message: asked.append(message) or False)
    monkeypatch.setattr(app, "_choose_patches", lambda on: set())
    monkeypatch.setattr(app, "_info", lambda message: None)
    app._cmd_patches()
    assert asked


def _widgets(root):
    for child in root.winfo_children():
        yield child
        yield from _widgets(child)


def _button(root, text):
    return next(w for w in _widgets(root) if isinstance(w, ttk.Button) and w.cget("text") == text)


def test_dialogs_open_in_the_middle_of_the_editor_window(app, monkeypatch):
    app.deiconify()
    app.geometry("700x500+150+100")
    app.update()
    seen = []

    def look(window):
        window.update()
        seen.append((window.winfo_rootx() + window.winfo_width() // 2,
                     window.winfo_rooty() + window.winfo_height() // 2))
        window.destroy()

    monkeypatch.setattr(app, "wait_window", look)
    window = app._modal("a dialog")
    label = ttk.Label(window, text="some text\n" * 5)
    label.pack()
    app._run_modal(window, label)
    middle = app.winfo_rootx() + app.winfo_width() // 2, app.winfo_rooty() + app.winfo_height() // 2
    # a window manager's title bar shifts it a little; without placing, a bare display puts it in the top-left corner
    assert all(abs(a - b) < 60 for a, b in zip(seen[0], middle)), (seen, middle)


def test_a_fresh_start_asks_for_the_game_then_for_a_scenario(app, game_dir, tmp_path, monkeypatch):
    from tkinter import filedialog, messagebox
    from war1edit.app import OTHER
    from war1edit.i18n import t
    welcomes, errors = [], []
    folders = iter(["", str(tmp_path), str(game_dir)])  # the dialog cancelled, a folder without the game, the game
    monkeypatch.setattr(messagebox, "askokcancel", lambda title, message, **kw: welcomes.append(message) or True)
    monkeypatch.setattr(filedialog, "askdirectory", lambda **kw: next(folders))
    monkeypatch.setattr(app, "_error", errors.append)
    offered = []

    def choose(title, hint, slots, option=None, other=None):
        offered.append(other)
        return (OTHER, True) if len(offered) == 1 else (slots[2], False)

    monkeypatch.setattr(app, "_choose_slot", choose)
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kw: "")  # "Open from file", then no file after all
    app.start()
    assert len(welcomes) == 3 and len(errors) == 1 and "DATA.WAR" in str(errors[0])
    assert config.load(tmp_path / "config.json")["game_dir"] == str(game_dir)  # remembered for the next start
    assert offered == [t("dialog.new.open")] * 2  # the list came back after the cancelled file dialog
    assert app.editor.scenario.slot == app.slots[2].slot and not app.editor.scenario.units


def test_a_start_can_be_declined_and_opens_a_file_when_asked(app, game_dir, tmp_path, monkeypatch):
    from tkinter import filedialog, messagebox
    from war1edit.app import OTHER
    monkeypatch.setattr(messagebox, "askokcancel", lambda title, message, **kw: False)
    monkeypatch.setattr(app, "_choose_slot", lambda *a, **k: pytest.fail("no game, so no scenario to choose"))
    app.start()
    assert app.data_war is None and app.editor is None
    app.open_game(game_dir)  # as a later start does, from the remembered folder
    app.new_scenario(118, True)
    app.save_scenario(tmp_path / "saved.w1s")
    app.editor = None
    monkeypatch.setattr(messagebox, "askokcancel", lambda *a, **k: pytest.fail("the game is known"))
    monkeypatch.setattr(app, "_choose_slot", lambda *a, **k: (OTHER, True))
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kw: str(tmp_path / "saved.w1s"))
    app.start()
    assert app.editor.scenario.slot == 118 and app.path == tmp_path / "saved.w1s"
    monkeypatch.setattr(app, "_choose_slot", lambda *a, **k: pytest.fail("a scenario is open"))
    app.start()


def test_the_scenario_list_can_offer_another_way_out(app, game_dir, monkeypatch):
    from war1edit.app import OTHER
    app.open_game(game_dir)
    monkeypatch.setattr(app, "_run_modal", lambda window, first: _button(window, "Open from file…").invoke())
    assert app._choose_slot("title", "hint", app.slots, None, other="Open from file…")[0] is OTHER
    keyboard_at = []

    def accept(window, first):
        keyboard_at.append(first.index("active"))  # where the arrow keys start from
        _button(window, "OK").invoke()

    monkeypatch.setattr(app, "_run_modal", accept)
    assert app._choose_slot("title", "hint", app.slots)[0] == app.slots[0] and keyboard_at == [0]


def test_play_now_is_on_the_toolbar_and_explains_itself_until_told_not_to(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.i18n import t
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    started = []
    monkeypatch.setattr("war1edit.app.play", lambda folder, slot, conf, done: started.append(slot))
    monkeypatch.setattr("war1edit.app.dosbox_command", lambda *a, **k: ["dosbox"])
    monkeypatch.setattr(app, "_ask", lambda message: True)
    app.cfg["hide_play_note"] = False  # as on a first start
    app.open_game(copy)
    app.new_scenario(117, True)
    stock = (copy / "DATA" / "DATA.WAR").read_bytes()
    shown = []

    def answer(button, tick):
        def run(window, first):
            shown.append([w.cget("text") for w in _widgets(window) if isinstance(w, ttk.Label)])
            if tick:
                next(w for w in _widgets(window) if isinstance(w, ttk.Checkbutton)).invoke()
            _button(window, button).invoke()
        return run

    play = _button(app, t("menu.game.play"))
    monkeypatch.setattr(app, "_run_modal", answer(t("button.cancel"), tick=True))
    play.invoke()
    assert "DOSBox" in shown[0][0] and not started and (copy / "DATA" / "DATA.WAR").read_bytes() == stock
    assert not config.load(tmp_path / "config.json")["hide_play_note"]  # a cancelled note is not a wish
    monkeypatch.setattr(app, "_run_modal", answer("OK", tick=False))
    play.invoke()
    assert started == [117] and len(shown) == 2
    monkeypatch.setattr(app, "_run_modal", answer("OK", tick=True))
    play.invoke()
    assert len(shown) == 3 and config.load(tmp_path / "config.json")["hide_play_note"]
    monkeypatch.setattr(app, "_run_modal", lambda window, first: pytest.fail("told not to show it again"))
    play.invoke()
    assert started == [117] * 3


def test_enter_presses_the_button_that_has_the_keyboard(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.i18n import t
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    started = []
    monkeypatch.setattr("war1edit.app.play", lambda folder, slot, conf, done: started.append(slot))
    monkeypatch.setattr("war1edit.app.dosbox_command", lambda *a, **k: ["dosbox"])
    monkeypatch.setattr(app, "_ask", lambda message: True)
    app.cfg["hide_play_note"] = False
    app.open_game(copy)
    app.new_scenario(117, True)
    stock = (copy / "DATA" / "DATA.WAR").read_bytes()
    app.deiconify()
    app.update()

    def tab_to_cancel_and_press_enter(window):
        window.update()
        cancel = _button(window, t("button.cancel"))
        cancel.focus_force()
        window.update()
        cancel.event_generate("<Return>")
        app.update()
        if window.winfo_exists():
            window.destroy()

    monkeypatch.setattr(app, "wait_window", tab_to_cancel_and_press_enter)
    app._cmd_play()
    assert not started and (copy / "DATA" / "DATA.WAR").read_bytes() == stock


def test_an_earlier_editors_patch_is_renewed_when_the_game_is_next_written(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit.patch import outdated, patch_state
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    blob = bytearray((copy / "WAR.EXE").read_bytes())
    for at, new in ((0x1F63E, 0xEB), (0x47C15, 0xE0), (0x47C17, 0xE0)):  # the pictures patch of war1edit 0.3.0
        blob[at] = new
    (copy / "WAR.EXE").write_bytes(blob)
    monkeypatch.setattr(app, "_ask", lambda message: True)
    monkeypatch.setattr(app, "_info", lambda message: None)
    app.open_game(copy)
    assert outdated(copy / "WAR.EXE")  # looking at the game changes nothing
    monkeypatch.setattr(app, "_choose_patches", lambda on: on)  # the dialog accepted as it stands
    app._cmd_patches()
    assert patch_state(copy / "WAR.EXE") == {"pictures"} and not outdated(copy / "WAR.EXE")
    (copy / "WAR.EXE").write_bytes(blob)
    app.new_scenario(117, True)
    app._cmd_install()
    assert patch_state(copy / "WAR.EXE") == {"pictures"} and not outdated(copy / "WAR.EXE")


def _save_dialog(app):
    """The open dialog for a saved game, its buttons by their text, its list of units and its map."""
    dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
    found, queue = [], [dialog]
    while queue:
        widget = queue.pop()
        found.append(widget)
        queue += widget.winfo_children()
    buttons = {w.cget("text"): w for w in found if isinstance(w, ttk.Button)}
    return (dialog, buttons, next(w for w in found if isinstance(w, ttk.Treeview)),
            next(w for w in found if isinstance(w, tk.Canvas)))


def test_a_saved_game_is_edited_from_the_menu(app, game_dir, tmp_path, monkeypatch, fake_save):
    import struct
    from war1edit.i18n import t
    from war1edit.savegame import Save
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    app.deiconify()
    app.open_game(game_dir)
    monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))
    said = []
    monkeypatch.setattr(app, "_info", said.append)
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: pytest.fail(message))

    def edit():
        dialog, buttons, units, picture = _save_dialog(app)
        assert (app.getvar("save.gold"), app.getvar("save.lumber")) == ("1000", "400")
        assert units.item("1", "values")[0] == "Conjurer" and len(units.get_children()) == 7
        app.setvar("save.gold", "4567")
        app.setvar("save.lumber", "2345")
        app.setvar("save.reveal", True)
        units.selection_set("1")  # the conjurer
        dialog.update()
        assert (app.getvar("save.hp"), app.getvar("save.mana")) == ("40", "85")
        app.setvar("save.hp", "23")
        app.setvar("save.mana", "199")
        buttons[t("save.set")].invoke()
        picture.event_generate("<Button-1>", x=10 * 8 + 4, y=10 * 8 + 4)  # a click on the footman selects him
        assert units.selection() == ("0",)
        picture.event_generate("<Button-1>", x=11 * 8 + 4, y=12 * 8 + 4)  # and one on free ground names the cell
        assert (app.getvar("save.x"), app.getvar("save.y")) == ("11", "12") and units.selection() == ("0",)
        buttons[t("save.move")].invoke()
        assert units.item("0", "values")[2] == "11,12"
        buttons[t("button.ok")].invoke()
        app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())

    app.after(400, edit)
    app._cmd_edit_save()
    after = Save(path.read_bytes())
    footman, conjurer = after.units()[:2]
    assert (after.gold, after.lumber, footman.x, footman.y, conjurer.hp, conjurer.mana) == (4567, 2345, 11, 12, 23, 199)
    assert set(struct.unpack_from("<4096H", after.to_bytes(), 0x9362)) == {0x0A00}  # explored
    assert (tmp_path / "SAVE1.SAV.war1edit-before").read_bytes() == fake_save
    assert said == [t("save.done", backup="SAVE1.SAV.war1edit-before")]


def test_a_refused_change_to_a_save_is_reported_and_cancel_leaves_the_file_alone(app, game_dir, tmp_path, monkeypatch,
                                                                                 fake_save):
    from war1edit.i18n import t
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    app.deiconify()
    app.open_game(game_dir)
    monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))
    seen = []
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: seen.append(message))

    def edit():
        dialog, buttons, units, picture = _save_dialog(app)
        buttons[t("save.remove")].invoke()  # nothing chosen yet
        units.selection_set("4")  # the footman on the march
        dialog.update()
        picture.event_generate("<Button-1>", x=50 * 8, y=50 * 8)
        buttons[t("save.move")].invoke()
        app.setvar("save.gold", "plenty")
        buttons[t("button.ok")].invoke()  # the dialog stays
        buttons[t("button.cancel")].invoke()
        app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())

    app.after(400, edit)
    app._cmd_edit_save()
    assert seen == [t("err.save_pick"), t("err.save_busy"), t("err.number", what=t("settings.gold"), lo=0, hi=2**31 - 1)]
    assert path.read_bytes() == fake_save and not (tmp_path / "SAVE1.SAV.war1edit-before").exists()


def test_a_save_of_a_patched_game_is_edited_too(app, game_dir, tmp_path, monkeypatch, fake_saves):
    from war1edit.i18n import t
    from war1edit.savegame import Save
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_saves(8192, 712, b"\x44\x01"))  # 712 units and bigger levels
    app.open_game(game_dir)

    def steps(dialog, buttons, units, picture):
        app.setvar("save.gold", "4567")
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._cmd_edit_save()
    assert Save(path.read_bytes()).gold == 4567 and len(path.read_bytes()) == 120418 and not app.problems


def _edit_save_with(app, monkeypatch, path, steps):
    """Runs the saved-game dialog on `path`; `steps(dialog, buttons, units, picture)` drives it. A message at the
    end is noted in `app.said` instead of waiting for somebody to close it."""
    app.deiconify()
    app.said, app.problems = [], []
    monkeypatch.setattr(app, "_info", app.said.append)
    # an exception in a step or in a button's command must fail the test, not close the dialog quietly
    monkeypatch.setattr(app, "report_callback_exception", lambda kind, value, trace: app.problems.append(value))
    monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))

    def edit():
        dialog, buttons, units, picture = _save_dialog(app)
        try:
            steps(dialog, buttons, units, picture)
        finally:
            app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())

    app.after(400, edit)


def test_ok_without_a_change_to_a_save_writes_nothing_and_keeps_the_earlier_copy(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit.i18n import t
    path, backup = tmp_path / "SAVE1.SAV", tmp_path / "SAVE1.SAV.war1edit-before"
    path.write_bytes(fake_save)
    backup.write_bytes(b"the game before the last change")
    app.open_game(game_dir)
    _edit_save_with(app, monkeypatch, path, lambda dialog, buttons, units, picture: buttons[t("button.ok")].invoke())
    app._cmd_edit_save()
    assert path.read_bytes() == fake_save and backup.read_bytes() == b"the game before the last change"
    assert not app.said and not app.problems


def test_a_bad_mana_in_a_save_takes_the_hit_points_typed_with_it_back(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit.i18n import t
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    app.open_game(game_dir)
    seen = []
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: seen.append(message))

    def steps(dialog, buttons, units, picture):
        units.selection_set("1")
        dialog.update()
        app.setvar("save.hp", "23")
        app.setvar("save.mana", "256")
        buttons[t("save.set")].invoke()
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._cmd_edit_save()
    assert len(seen) == 1 and path.read_bytes() == fake_save and not app.problems


def test_a_save_the_game_wrote_meanwhile_is_not_overwritten(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit.i18n import t
    from war1edit.savegame import Save
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    later = Save(fake_save)
    later.set_resources(1, 1)
    app.open_game(game_dir)
    seen = []
    monkeypatch.setattr(app, "_error", lambda message: seen.append(str(message)))

    def steps(dialog, buttons, units, picture):
        app.setvar("save.gold", "4567")
        path.write_bytes(later.to_bytes())  # the game saves into the same slot
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._guard(app._cmd_edit_save)()
    assert seen == [t("err.save_changed", path="SAVE1.SAV")] and path.read_bytes() == later.to_bytes()
    assert [p.name for p in tmp_path.glob("SAVE1.SAV*")] == ["SAVE1.SAV"] and not app.problems


def test_a_save_that_cannot_be_written_keeps_the_earlier_copy_beside_it(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit import app as app_module
    from war1edit.i18n import t
    from war1edit.install import InstallError
    path, backup = tmp_path / "SAVE1.SAV", tmp_path / "SAVE1.SAV.war1edit-before"
    path.write_bytes(fake_save)
    backup.write_bytes(b"the game before the last change")
    app.open_game(game_dir)
    write = app_module._replace_file

    def failing(target, blob):
        if target == path:
            raise InstallError("err.io", path=target, reason="disk full")
        write(target, blob)

    monkeypatch.setattr(app_module, "_replace_file", failing)
    monkeypatch.setattr(app, "_error", lambda message: None)

    def steps(dialog, buttons, units, picture):
        app.setvar("save.gold", "4567")
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._guard(app._cmd_edit_save)()
    assert path.read_bytes() == fake_save and backup.read_bytes() == b"the game before the last change"
    assert sorted(p.name for p in tmp_path.glob("SAVE1.SAV*")) == ["SAVE1.SAV", backup.name] and not app.problems


def test_a_save_the_game_writes_while_the_editor_does_is_not_overwritten(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit import app as app_module
    from war1edit.i18n import t
    from war1edit.savegame import Save
    path, backup = tmp_path / "SAVE1.SAV", tmp_path / "SAVE1.SAV.war1edit-before"
    path.write_bytes(fake_save)
    backup.write_bytes(b"the game before the last change")
    later = Save(fake_save)
    later.set_resources(7777, 1)
    app.open_game(game_dir)
    write = app_module._replace_file

    def with_the_game_saving(target, blob):
        write(target, blob)
        if target != path:
            path.write_bytes(later.to_bytes())  # the game saves right after the editor has put its copy aside

    monkeypatch.setattr(app_module, "_replace_file", with_the_game_saving)
    seen = []
    monkeypatch.setattr(app, "_error", lambda message: seen.append(str(message)))

    def steps(dialog, buttons, units, picture):
        app.setvar("save.gold", "4567")
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._guard(app._cmd_edit_save)()
    assert seen == [t("err.save_changed", path="SAVE1.SAV")] and path.read_bytes() == later.to_bytes()
    assert backup.read_bytes() == b"the game before the last change"
    assert sorted(p.name for p in tmp_path.glob("SAVE1.SAV*")) == ["SAVE1.SAV", backup.name] and not app.problems


def test_typed_cells_of_a_save_are_shown_and_odd_digits_are_refused(app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit.i18n import t
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    app.open_game(game_dir)
    seen, labels = [], []
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: seen.append(message))

    def steps(dialog, buttons, units, picture):
        def shown():
            found, queue = [], [dialog]
            while queue:
                widget = queue.pop()
                found += [widget.cget("text")] if isinstance(widget, ttk.Label) else []
                queue += widget.winfo_children()
            return found

        app.setvar("save.x", "9")
        app.setvar("save.y", "9")  # the tree
        labels.append(t("save.cell_now", tile=5, flag=t("flag.128")) in shown())
        app.setvar("save.x", "10")  # the road: a state the editor has no name for
        labels.append(t("save.cell_now", tile=5, flag="0x4") in shown())
        units.selection_set("0")
        app.setvar("save.x", "\u00b2")  # a digit to Python's isdigit, no number to int
        buttons[t("save.remove")].invoke()  # needs no cell: the unit goes, and the odd digit breaks nothing
        labels.append(len(units.get_children()) == 6)
        units.selection_set("1")
        buttons[t("save.move")].invoke()  # needs one
        buttons[t("button.cancel")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._cmd_edit_save()
    assert labels == [True, True, True] and seen == [t("err.number", what=t("save.cell"), lo=0, hi=63)]
    assert not app.problems


def _data_war(exe):
    from war1edit.install import find_data_war
    return find_data_war(exe.parent)


def _stats_dialog(app):
    """The open dialog of unit statistics: its buttons by their text and the lists of its tabs."""
    dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
    found, queue = [], [dialog]
    while queue:
        widget = queue.pop(0)
        found.append(widget)
        queue += widget.winfo_children()
    return (dialog, [w for w in found if isinstance(w, ttk.Button)], [w for w in found if isinstance(w, ttk.Treeview)])


def _stats_game(app, game_dir, tmp_path, monkeypatch):
    """A copy of the game opened in the editor, and `run(steps)`: the statistics dialog driven by
    `steps(dialog, press, lists)`. What the editor says is in app.said, what goes wrong in app.problems."""
    import shutil
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.deiconify()
    app.open_game(copy)
    app.said, app.problems = [], []
    monkeypatch.setattr(app, "_info", app.said.append)
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: app.problems.append(message))
    # an exception in a step or in a button's command must fail the test, not leave the dialog waiting
    monkeypatch.setattr(app, "report_callback_exception", lambda kind, value, trace: app.problems.append(value))

    def run(steps):
        def step():
            dialog, buttons, lists = _stats_dialog(app)
            try:
                steps(dialog, lambda text: [b for b in buttons if b.cget("text") == text][0].invoke(), lists)
            finally:
                app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())
        app.after(400, step)
        app._cmd_stats()
    return copy / "WAR.EXE", run


def test_unit_statistics_are_changed_from_the_menu(app, game_dir, tmp_path, monkeypatch):
    from war1edit.i18n import t
    from war1edit.patch import read_stats
    exe, run = _stats_game(app, game_dir, tmp_path, monkeypatch)
    stock = exe.read_bytes()

    def change(dialog, press, lists):
        units, buildings = lists[:2]
        assert units.set("0", "name") == "Footman" and units.set("0", "hp") == "60"
        assert buildings.set("40", "name") == "Town Hall (human)" and not units.exists("40")
        assert units.set("0", "range") == "" and units.set("8", "range") == "5"  # a footman has no range to change
        units.selection_set("0")
        dialog.update()
        assert (app.getvar("stats.units.hp"), app.getvar("stats.units.gold")) == ("60", "400")
        app.setvar("stats.units.hp", "75")
        app.setvar("stats.units.gold", "455")  # the game keeps gold in tens
        press(t("stats.set"))
        assert app.problems and units.set("0", "hp") == "60"  # refused whole
        app.problems.clear()
        app.setvar("stats.units.gold", "450")
        press(t("stats.set"))
        assert units.set("0", "hp") == "75 (60)" and units.set("0", "gold") == "450 (400)"
        press(t("button.ok"))

    run(change)
    assert not app.problems and app.said == [t("stats.done")]
    assert read_stats(exe)["hp"][0] == 75 and read_stats(exe)["gold"][0] == 450

    def back(dialog, press, lists):
        assert lists[0].set("0", "hp") == "75 (60)"
        press(t("stats.originals"))
        assert lists[0].set("0", "hp") == "60"
        press(t("button.ok"))

    run(back)
    assert not app.problems and exe.read_bytes() == stock
    app.said.clear()
    run(lambda dialog, press, lists: press(t("button.cancel")))
    assert not app.said and not app.problems and exe.read_bytes() == stock  # nothing changed, nothing written


def test_pace_sight_and_mana_are_changed_in_the_statistics_too(app, game_dir, tmp_path, monkeypatch):
    from war1edit import rules
    from war1edit.i18n import t
    from war1edit.install import find_data_war
    exe, run = _stats_game(app, game_dir, tmp_path, monkeypatch)
    data_war = find_data_war(exe.parent)

    def change(dialog, press, lists):
        units, buildings, spells = lists[:3]
        assert (units.set("0", "walk"), units.set("0", "sight"), units.set("16", "walk")) == ("48", "5", "")
        assert buildings.set("40", "sight") == "8" and spells.set("26", "mana") == "50" and not spells.exists("25")
        units.selection_set("6")  # the knight
        dialog.update()
        app.setvar("stats.units.walk", "20")
        app.setvar("stats.units.sight", "10")
        press(t("stats.set"))
        assert app.problems == [t("err.stat_choice", value=10, values="5, 6, 7, 8, 9, 11")]
        app.problems.clear()
        app.setvar("stats.units.sight", "9")
        spells.selection_set("26")
        dialog.update()
        app.setvar("stats.spells.mana", "20")
        press(t("button.ok"))
        # the knight's walk cannot be that fast: said by the game's files, and the dialog stays
        assert app.problems == [t("err.walk_value", value=20, lo=26, hi=255)] and dialog.winfo_exists()
        app.problems.clear()
        app.setvar("stats.units.walk", "30")
        press(t("button.ok"))

    run(change)
    assert not app.problems and app.said == [t("stats.done")]
    now = rules.read(exe, data_war)
    assert (now["walk"][6], now["sight"][6], now["mana"][26]) == (30, 9, 20)

    def back(dialog, press, lists):
        assert lists[0].set("6", "walk") == "30 (41)" and lists[2].set("26", "mana") == "20 (50)"
        press(t("stats.originals"))
        press(t("button.ok"))

    run(back)
    assert not app.problems and rules.read(exe, data_war) == rules.originals(exe, data_war)


def test_a_typed_statistic_is_kept_without_set_and_stays_in_its_own_row(app, game_dir, tmp_path, monkeypatch):
    from war1edit.i18n import t
    from war1edit.patch import read_stats
    exe, run = _stats_game(app, game_dir, tmp_path, monkeypatch)
    stock = read_stats(exe)

    def change(dialog, press, lists):
        units, buildings = lists[:2]
        units.selection_set("0")
        dialog.update()
        buildings.selection_set("32")  # a farm in the other tab: its numbers are not the footman's
        dialog.update()
        assert app.getvar("stats.units.hp") == "60" and app.getvar("stats.buildings.hp") == "400"
        app.setvar("stats.units.damage", "11")
        units.selection_set("1")  # on to the grunt: what was typed for the footman is his
        dialog.update()
        assert units.set("0", "damage") == "11 (9)" and app.getvar("stats.units.damage") == "9"
        app.setvar("stats.units.armor", "x")
        units.selection_set("6")  # a bad number keeps its row chosen until it is put right
        dialog.update()
        assert app.problems and units.selection() == ("1",)
        app.problems.clear()
        app.setvar("stats.units.armor", "3")
        app.setvar("stats.buildings.gold", "550")
        lists[2].selection_set("18")  # a look at a spell with no number to change, in a third tab
        dialog.update()
        assert app.getvar("stats.units.armor") == "3" and app.getvar("stats.buildings.gold") == "550"
        press(t("button.ok"))  # and what is typed and not yet set counts too

    run(change)
    now = read_stats(exe)
    assert not app.problems and app.said == [t("stats.done")]
    assert (now["damage"][0], now["armor"][1], now["gold"][32]) == (11, 3, 550)
    assert (now["hp"][0], now["gold"][0], now["time"][0]) == (60, 400, 60)  # the footman got nothing of the farm's
    changed = [(key, i) for key in now for i in range(len(now[key])) if now[key][i] != stock[key][i]]
    assert sorted(changed) == [("armor", 1), ("damage", 0), ("gold", 32)]


def test_statistics_another_window_changed_meanwhile_are_not_overwritten(app, game_dir, tmp_path, monkeypatch):
    from war1edit.i18n import t
    from war1edit.patch import read_stats, set_stats
    exe, run = _stats_game(app, game_dir, tmp_path, monkeypatch)

    def change(dialog, press, lists):
        other = read_stats(exe)
        other["hp"][0] = 75
        set_stats(exe, other)  # somebody else, while this dialog is open
        lists[0].selection_set("1")
        dialog.update()
        app.setvar("stats.units.gold", "500")
        press(t("button.ok"))
        # refused, and the dialog stays with what was typed, to be read off before it is opened anew
        assert app.problems == [t("err.exe_changed")] and dialog.winfo_exists()
        assert lists[0].set("1", "gold") == "500 (400)"

    run(change)
    assert app.problems == [t("err.exe_changed")] and not app.said
    assert read_stats(exe)["hp"][0] == 75 and read_stats(exe)["gold"][1] == 400


def test_a_custom_unit_is_made_from_the_menu_and_joins_the_list_of_units(app, game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit import custom, gfx
    from war1edit.custom import Custom
    from war1edit.i18n import t
    from war1edit.patch import read_stats
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    app.deiconify()
    app.open_game(copy)
    said, problems = [], []
    monkeypatch.setattr(app, "_info", said.append)
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: problems.append(message))
    monkeypatch.setattr(app, "report_callback_exception", lambda kind, value, trace: problems.append(value))

    def run(steps):
        def step():
            dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
            found, queue = [], [dialog]
            while queue:
                found.append(queue.pop(0))
                queue += found[-1].winfo_children()
            try:
                steps(dialog, lambda text: [b for b in found if isinstance(b, ttk.Button) and b.cget("text") == text][0].invoke())
            finally:
                app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())
        app.after(400, step)
        app._cmd_custom()

    def make(dialog, press):
        assert not app.getvar("custom.20.on") and not app.getvar("custom.30.on")
        app.setvar("custom.20.on", True)
        app.setvar("custom.20.name", "Zażółć")  # the game's letters only
        app.setvar("custom.20.donor", "Knight")
        press(t("button.ok"))
        assert problems and dialog.winfo_exists()  # said, and nothing typed is lost
        problems.clear()
        app.setvar("custom.20.name", "Lancer")
        press(t("button.ok"))

    try:
        run(make)
        exe = copy / "WAR.EXE"
        assert not problems and said == [t("custom.done")]
        assert custom.read(exe, _data_war(exe)) == {20: Custom("Lancer", 6)} and read_stats(exe)["hp"][20] == read_stats(exe)["hp"][6]
        names = app.unit_list.get(0, "end")
        assert "Lancer" in names and app.unit_types[names.index("Lancer")] == 20
        app.new_scenario(117, True)
        app.editor.scenario.units.append(Unit(1, 1, 20, 0))
        warnings = app._install_warnings(app.editor.scenario, app._game_patches(), 200)
        assert t("warn.unknown_unit", type=20, x=1, y=1) not in warnings  # a unit the game knows and shows

        def look(dialog, press):
            assert app.getvar("custom.20.on")
            assert (app.getvar("custom.20.name"), app.getvar("custom.20.donor")) == ("Lancer", "Knight")
            app.setvar("custom.20.on", False)
            press(t("button.ok"))
        said.clear()
        run(look)
        assert not problems and custom.read(exe, _data_war(exe)) == {} and "Lancer" not in app.unit_list.get(0, "end")
    finally:
        gfx.set_custom({})


def test_a_custom_unit_gets_a_picture_painted_on_a_sheet_of_its_donor(app, game_dir, tmp_path, monkeypatch):
    from PIL import Image
    from war1edit import custom, gfx
    from war1edit.i18n import t
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)
        problems, sheet = [], tmp_path / "lancer.png"
        monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: problems.append(message))
        monkeypatch.setattr(app, "report_callback_exception", lambda kind, value, trace: problems.append(value))
        monkeypatch.setattr("war1edit.app.filedialog.asksaveasfilename", lambda **kw: str(sheet))
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(sheet))

        def run(steps):
            def step():
                dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
                found, queue = [], [dialog]
                while queue:
                    found.append(queue.pop(0))
                    queue += found[-1].winfo_children()
                try:
                    steps(dialog, lambda text: [b for b in found if isinstance(b, ttk.Button)
                                                and b.cget("text") == text][0].invoke())
                finally:
                    app.after(300, lambda: dialog.winfo_exists() and dialog.destroy())
            app.after(400, step)
            app._cmd_custom()

        def paint(dialog, press):
            assert app.getvar("custom.20.picture") == t("custom.picture.donor")
            press(t("custom.sheet.save"))  # the knight's frames, to paint over
            with Image.open(sheet) as image:
                assert image.size == (5 * 32, 15 * 32)
                image.load()
            image.putpixel((0, 0), 250)
            image.save(sheet)
            Image.new("RGBA", (10, 10)).save(tmp_path / "small.png")
            monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(tmp_path / "small.png"))
            press(t("custom.sheet.load"))
            assert problems == [t("err.custom_sheet", width=160, height=480, count=75, frame_width=32, frame_height=32)]
            problems.clear()
            monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(sheet))
            press(t("custom.sheet.load"))
            assert app.getvar("custom.20.picture") == t("custom.picture.own")
            press(t("button.ok"))

        run(paint)
        assert not problems and app.said == [t("custom.done")]
        unit = custom.read(exe, data_war)[20]
        assert unit.sprite and (unit.name, unit.donor) == ("Lancer", 6)
        assert app._tileset(0)[0].sprites[20].getpixel((0, 0))[3] == 255  # the editor draws it repainted
        assert app._tileset(0)[0].sprites[6].getpixel((0, 0))[3] == 0

        def drop(dialog, press):
            assert app.getvar("custom.20.picture") == t("custom.picture.own")
            sheet.unlink()
            press(t("custom.sheet.save"))  # the unit's own picture now
            with Image.open(sheet) as image:
                assert image.getpixel((0, 0)) == 250
            press(t("custom.sheet.drop"))
            assert app.getvar("custom.20.picture") == t("custom.picture.donor")
            press(t("button.ok"))

        run(drop)
        assert not problems and custom.read(exe, data_war) == {20: custom.Custom("Lancer", 6)}
    finally:
        gfx.set_custom({})


@pytest.mark.parametrize("held", ["war1edit.app.restore", "war1edit.patch._read", None])
def test_a_restore_that_cannot_change_the_program_file_keeps_the_pictures_it_asks_for(
        app, game_dir, tmp_path, monkeypatch, held):
    from war1edit import custom, gfx
    from war1edit.custom import Custom
    from war1edit.install import InstallError
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)
        sheet = tmp_path / "sheet.png"
        custom.save_sheet(sheet, app.original, Custom("Lancer", 6))
        custom.write(exe, data_war, {20: Custom("Lancer", 6, custom.load_sheet(sheet, app.original, 6))})
        before = exe.read_bytes(), data_war.read_bytes()

        def refuse(path):
            raise InstallError("err.io", path=path, reason="in use")
        left = exe.with_name(exe.name + ".war1edit-undo")
        with monkeypatch.context() as meanwhile:
            if held:  # the file cannot be written, or not even read
                meanwhile.setattr(held, refuse)
            else:  # or a change that could not be taken back left its way back beside it
                left.write_bytes(before[0])
            with pytest.raises(InstallError):
                app._cmd_restore_all()
        left.unlink(missing_ok=True)
        # the archive is not left without the picture the program file still asks for
        assert (exe.read_bytes(), data_war.read_bytes()) == before and custom.read(exe, data_war)[20].sprite
    finally:
        gfx.set_custom({})


def test_a_restore_that_cannot_read_the_program_file_still_restores_an_archive_without_pictures(
        app, game_dir, tmp_path, monkeypatch):
    from war1edit import gfx
    from war1edit.i18n import t
    from war1edit.install import InstallError, find_data_war
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)  # a unit in its donor's picture
        program = exe.read_bytes()
        assert data_war.read_bytes() != find_data_war(game_dir).read_bytes()

        def refuse(path):
            raise InstallError("err.io", path=path, reason="in use")
        with monkeypatch.context() as meanwhile:
            meanwhile.setattr("war1edit.patch._read", refuse)
            app._cmd_restore_all()
        assert data_war.read_bytes() == find_data_war(game_dir).read_bytes() and exe.read_bytes() == program
        assert app.said[-1].startswith(t("restore.data_only", reason="")[:20])
    finally:
        gfx.set_custom({})


def test_a_building_and_a_hero_are_added_given_away_and_a_marching_unit_is_stopped_in_a_save(
        app, game_dir, tmp_path, monkeypatch, fake_save):
    from war1edit.i18n import t
    from war1edit.savegame import Save
    path = tmp_path / "SAVE1.SAV"
    path.write_bytes(fake_save)
    app.open_game(game_dir)
    monkeypatch.setattr("war1edit.app.messagebox.showerror", lambda title, message, **kw: app.problems.append(message))

    def steps(dialog, buttons, units, picture):
        assert app.getvar("save.kind") == "Footman" and app.getvar("save.owner") == app._player_name(0)
        app.setvar("save.x", "50")
        app.setvar("save.y", "50")
        app.setvar("save.kind", "Barracks (human)")
        buttons[t("save.add")].invoke()  # a building of the player's, on its four corners of ground
        app.setvar("save.x", "45")
        app.setvar("save.kind", "Farm (orc)")
        app.setvar("save.owner", app._player_name(1))
        buttons[t("save.add")].invoke()  # and a farm for the opponent
        app.setvar("save.x", "12")
        app.setvar("save.y", "12")
        app.setvar("save.kind", "Ogre")
        buttons[t("save.add")].invoke()  # a creature for him too
        assert not app.problems
        units.selection_set("3")  # the opponent's first farm goes to the player
        app.setvar("save.owner", app._player_name(0))
        buttons[t("save.set_owner")].invoke()
        units.selection_set("4")  # the footman on the march cannot be moved as he is
        app.setvar("save.x", "42")
        app.setvar("save.y", "42")
        buttons[t("save.move")].invoke()
        assert app.problems
        app.problems.clear()
        buttons[t("save.stop")].invoke()  # stopped, he can
        buttons[t("save.move")].invoke()
        assert not app.problems
        buttons[t("button.ok")].invoke()

    _edit_save_with(app, monkeypatch, path, steps)
    app._cmd_edit_save()
    assert not app.problems
    after = {(u.type, u.owner, u.x, u.y) for u in Save(path.read_bytes()).units()}
    assert {(34, 0, 50, 50), (33, 1, 45, 50), (19, 1, 12, 12), (32, 0, 30, 30), (0, 0, 42, 42)} <= after


def _custom_game(app, game_dir, tmp_path, monkeypatch):
    """A copy of the game with a Knight-made custom unit, opened in the editor; what the editor says is in
    app.said."""
    import shutil
    from war1edit import custom
    from war1edit.custom import Custom
    from war1edit.install import find_data_war
    copy = tmp_path / "game"
    shutil.copytree(game_dir / "DATA", copy / "DATA")
    shutil.copy(game_dir / "WAR.EXE", copy / "WAR.EXE")
    exe, data_war = copy / "WAR.EXE", find_data_war(copy)
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    app.said = []
    monkeypatch.setattr(app, "_info", app.said.append)
    monkeypatch.setattr(app, "_ask", lambda message: True)
    app.open_game(copy)
    return exe, data_war


def test_restoring_the_game_takes_a_custom_unit_away_even_without_the_copy_of_war_exe(app, game_dir, tmp_path, monkeypatch):
    import struct
    from war1edit import custom, gfx
    from war1edit.archive import Archive
    from war1edit.i18n import t
    from war1edit.patch import backup_path as exe_backup, patch_state
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)
        assert "Lancer" in app.unit_list.get(0, "end")
        exe_backup(exe).unlink()
        app._cmd_restore_all()
        programs = Archive.from_bytes(data_war.read_bytes()).get(212)
        assert custom.read(exe, _data_war(exe)) == {} and patch_state(exe) == set() and "Lancer" not in app.unit_list.get(0, "end")
        assert struct.unpack_from("<H", programs, 40) == struct.unpack_from("<H", programs, 58)  # an unused type's
        assert app.said == [t("restore.all.done")]
    finally:
        gfx.set_custom({})


def test_a_custom_unit_another_window_took_away_is_unknown_again_before_installing(app, game_dir, tmp_path, monkeypatch):
    from war1edit import custom, gfx
    from war1edit.i18n import t
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)
        app.new_scenario(117, True)
        app.editor.scenario.units.append(Unit(1, 1, 20, 0))
        unknown = t("warn.unknown_unit", type=20, x=1, y=1)
        assert unknown not in app._install_warnings(app.editor.scenario, app._game_patches(), 200)
        custom.write(exe, data_war, {})  # somebody else
        assert unknown in app._install_warnings(app.editor.scenario, app._game_patches(), 200)
    finally:
        gfx.set_custom({})


def test_animations_that_cannot_be_put_right_are_said_when_the_game_is_opened(app, game_dir, tmp_path, monkeypatch):
    from war1edit import gfx
    from war1edit.install import InstallError, restore_all
    from war1edit.i18n import t
    try:
        exe, data_war = _custom_game(app, game_dir, tmp_path, monkeypatch)
        restore_all(data_war)  # the archive as sold under a WAR.EXE with the unit

        def fail(*args, **kwargs):
            raise InstallError("err.io", path=data_war, reason="disk full")
        monkeypatch.setattr("war1edit.custom.write_archive", fail)
        app.said.clear()
        app.open_game(exe.parent)
        assert len(app.said) == 1 and "disk full" in app.said[0] and app.said[0] == t("custom.out_of_step", reason=str(
            InstallError("err.io", path=data_war, reason="disk full")))
    finally:
        gfx.set_custom({})

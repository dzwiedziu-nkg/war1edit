"""Smoke test of the window. Needs a display and the user's game; skipped without either."""
import tkinter as tk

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
    assert blank.slot == 118 and blank.units == [] and len(set(blank.tiles)) == 1 and blank.objectives
    app.load_scenario(path)
    assert app.editor.scenario == saved
    app.set_zoom(4)
    app.update()
    assert config.load(tmp_path / "config.json")["game_dir"] == str(game_dir)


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

import json
from dataclasses import replace
from unittest.mock import Mock

import pytest

from war1edit import install
from war1edit.archive import Archive
from war1edit.campaign import pack, unpack
from war1edit.i18n import t
from war1edit.level import read_level
from war1edit.scenario import Route, Scenario, ScenarioError, Unit


def test_pack_round_trip():
    first = Scenario.blank(117, 0, 3)
    second = replace(first, slot=126, tileset=2, routes=[Route(50, [(2, 4)])], victory=4, heroes=2,
                     briefing="Łąka", units=[Unit(2, 4, 15, 0)])
    data = pack([first, second])
    assert json.loads(data) == {"format": "war1edit-campaign", "version": 1,
                                "scenarios": [json.loads(s.to_json()) for s in (first, second)]}
    assert unpack(data) == [first, second]
    with pytest.raises(ScenarioError):
        pack([first, first])


def test_invalid_packs_are_refused():
    s = json.loads(Scenario.blank(117, 0, 1).to_json())
    valid = {"format": "war1edit-campaign", "version": 1, "scenarios": [s]}
    for data in (b"\xff", b"{", b"[]", b'{"version":1}'):
        with pytest.raises(ScenarioError):
            unpack(data)
    for fields in ({"format": "other"}, {"version": 2}, {"version": True}, {"scenarios": {}},
                   {"scenarios": []}, {"scenarios": [s, s]}, {"scenarios": [s, dict(s, slot=118, tiles=[])]}):
        with pytest.raises(ScenarioError):
            unpack(json.dumps(valid | fields).encode())


@pytest.mark.parametrize("changes", [dict(tileset=1), dict(tiles=[30] * 4096), dict(slot=117),
                                     dict(units=[Unit(1, 2, 0, 0)] * 201), dict(briefing="Ж")])
def test_install_many_refuses_whole_pack(fake_game, changes):
    before = fake_game.read_bytes()
    first = Scenario.blank(117, 0, 1)
    second = replace(Scenario.blank(118, 0, 2), **changes)
    with pytest.raises((install.InstallError, ScenarioError)):
        install.install_many(fake_game, [first, second])
    assert fake_game.read_bytes() == before
    assert not install.backup_path(fake_game).exists()


def test_install_many_writes_once(fake_game, monkeypatch):
    write = Mock(wraps=install.write_archive)
    monkeypatch.setattr(install, "write_archive", write)
    scenarios = [Scenario.blank(117, 0, 1), Scenario.blank(121, 1, 2)]
    install.install_many(fake_game, scenarios)
    write.assert_called_once()
    current = Archive.from_bytes(fake_game.read_bytes())
    assert [read_level(current, s.slot) for s in scenarios] == [replace(s, routes=[]) for s in scenarios]
    assert [info.slot for info in install.slot_infos(fake_game) if info.modified] == [117, 121]


def test_campaign_menu_round_trip(game_blob, tmp_path, monkeypatch):
    from war1edit.app import App
    data_war = tmp_path / "copy" / "DATA.WAR"
    data_war.parent.mkdir()
    data_war.write_bytes(game_blob)
    # Exercise the menu commands without a display. Only dialogs and the window redraw need Tk.
    app = App.__new__(App)
    app.cfg, app._config_path = {}, tmp_path / "config.json"
    app.editor, app._tilesets, app._installed = None, {}, {}
    app._changed, app._info, app._load_custom = Mock(), Mock(), Mock()  # the last fills a list widget
    app.open_game(data_war.parent)

    path = tmp_path / "custom.w1c"
    save = Mock(return_value=str(path))
    monkeypatch.setattr("war1edit.app.filedialog.asksaveasfilename", save)
    monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))
    app._cmd_export_campaign()
    save.assert_not_called()
    app._info.assert_called_once()

    first = Scenario.blank(117, app._slot_info(117).tileset, 1)
    first.briefing, first.victory, first.heroes = "Łąka", 4, 2
    first.units = [Unit(i % 64, i // 64, 1, 0) for i in range(201)]
    second = Scenario.blank(126, app._slot_info(126).tileset, 2)
    second.units = [Unit(3, 5, 1, 0)] * 15
    install.install(data_war, first, limit=712)
    install.install(data_war, second)
    installed = data_war.read_bytes()

    def choose_path(**kwargs):
        install.restore_slot(data_war, first.slot)  # another window changes the game while the file dialog is open
        return str(path)

    save.side_effect = choose_path
    app._cmd_export_campaign()
    assert save.call_args.kwargs["defaultextension"] == ".w1c"
    expected = [replace(first, briefing="Laka"), second]  # routes nobody edited stay the slot's, not copied
    assert unpack(path.read_bytes()) == expected

    install.install(data_war, replace(second, gold=[123] * 5))
    before = data_war.read_bytes()
    monkeypatch.setattr(app, "_game_patches", lambda renew=False: {"units"})
    confirm = Mock(return_value=False)
    monkeypatch.setattr(app, "_confirm_campaign", confirm)
    app._cmd_install_campaign()
    confirm.assert_called_once()
    message = confirm.call_args.args[0]
    label = app._slot_name(app._slot_info(first.slot))
    assert label in message and label + t("slot.modified") not in message
    assert app._slot_name(app._slot_info(second.slot)) + t("slot.modified") in message
    picture = t("warn.invisible", name="Grunt", count=201, player=0, x=0, y=0)
    assert picture in message and t("warn.no_heroes", n=2) in message
    assert t("install.more", n=2) in message
    assert data_war.read_bytes() == before

    confirm.reset_mock()
    confirm.return_value = True
    monkeypatch.setattr(app, "_game_patches", lambda renew=False: {"units", "pictures"})
    app._cmd_install_campaign()
    confirm.assert_called_once()
    assert picture not in confirm.call_args.args[0]
    assert data_war.read_bytes() == installed
    assert [info.slot for info in app.slots if info.modified] == [117, 126]

    invalid = json.loads(path.read_bytes())
    invalid["scenarios"][1]["tileset"] = (second.tileset + 1) % 3
    path.write_text(json.dumps(invalid), encoding="utf-8")
    confirm.reset_mock()
    with pytest.raises(install.InstallError):
        app._cmd_install_campaign()
    confirm.assert_not_called()
    assert data_war.read_bytes() == installed

    def meanwhile(message):
        install.install(data_war, replace(second, gold=[77] * 5))  # another window installs while the dialog is open
        return True

    confirm.side_effect = meanwhile
    path.write_bytes(pack(expected))
    with pytest.raises(install.InstallError) as caught:
        app._cmd_install_campaign()
    assert caught.value.key == "err.changed_meanwhile"
    assert read_level(Archive.from_bytes(data_war.read_bytes()), second.slot).gold == [77] * 5


def test_exported_routes_are_only_the_edited_ones(game_blob, tmp_path):
    data_war = tmp_path / "DATA.WAR"
    data_war.write_bytes(game_blob)
    arc = Archive.from_bytes(game_blob)
    plain = replace(read_level(arc, 121), routes=None, gold=[1] * 5)
    cleared = replace(read_level(arc, 125), routes=[], gold=[1] * 5)  # the author removed every route
    assert read_level(arc, 125).routes
    install.install_many(data_war, [plain, cleared])
    assert {s.slot: s.routes for s in install.installed_scenarios(data_war)} == {121: None, 125: []}


def test_campaign_reinstalls_header_settings(fake_game):
    upgrades = [[2 if row in (0, 1, 2, 9) else 1] * 5 for row in range(10)]
    s = replace(Scenario.blank(117, 0, 1), races=[1, 0], controllers=[1, 2, 1], upgrades=upgrades,
                next_slot=0, music=7, ai="hard")
    install.install(fake_game, s)
    installed = fake_game.read_bytes()
    exported = unpack(pack(install.installed_scenarios(fake_game)))
    assert exported == [s]
    install.restore_slot(fake_game, s.slot)
    install.install_many(fake_game, exported)
    assert fake_game.read_bytes() == installed

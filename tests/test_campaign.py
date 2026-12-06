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
    for fields in ({"format": "other"}, {"version": 3}, {"version": True}, {"scenarios": {}},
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


def test_a_campaign_file_carries_the_rules_of_the_game_when_it_is_given_them():
    from war1edit.campaign import unpack_rules
    first = Scenario.blank(117, 0, 3)
    rules = {"numbers": {"hp": {"0": 75}}, "custom": {}}
    plain, ruled = pack([first]), pack([first], rules)
    assert json.loads(plain)["version"] == 1 and "rules" not in json.loads(plain)  # as every editor so far reads it
    assert json.loads(ruled)["version"] == 2 and unpack(ruled) == [first] == unpack(plain)
    assert unpack_rules(ruled) == rules and unpack_rules(plain) is None
    for odd in ({"rules": [1]}, {"rules": {}}, {"rules": None}, {"version": 1}):
        with pytest.raises(ScenarioError):
            unpack_rules(json.dumps(json.loads(ruled) | odd).encode())
    stripped = json.loads(ruled)
    del stripped["rules"]  # said to carry rules and carrying none: not to be installed as missions alone
    with pytest.raises(ScenarioError):
        unpack(json.dumps(stripped).encode())


def test_a_campaign_is_exported_and_installed_with_the_rules_of_the_game(game_dir, tmp_path, monkeypatch):
    import shutil
    from war1edit import custom, rules
    from war1edit.app import App
    from war1edit.campaign import unpack_rules
    from war1edit.custom import Custom
    from war1edit.gfx import set_custom
    for name in ("author", "player"):
        shutil.copytree(game_dir / "DATA", tmp_path / name / "DATA")
        shutil.copy(game_dir / "WAR.EXE", tmp_path / name / "WAR.EXE")
    exe, data_war = tmp_path / "author" / "WAR.EXE", install.find_data_war(tmp_path / "author")
    custom.write(exe, data_war, {20: Custom("Lancer", 6)})
    numbers = rules.read(exe, data_war)
    numbers["hp"][0], numbers["walk"][0] = 75, 30
    rules.write(exe, data_war, numbers)
    app = App.__new__(App)
    app.cfg, app._config_path = {}, tmp_path / "config.json"
    app.editor, app._tilesets, app._installed, app._custom = None, {}, {}, None
    app._changed, app._info, app._fill_units, app._unit_chosen = Mock(), Mock(), Mock(), Mock()
    try:
        app.open_game(tmp_path / "author")
        s = Scenario.blank(117, app._slot_info(117).tileset, 1)
        s.units = [Unit(3, 3, 0, 0), Unit(5, 5, 20, 0)]  # a footman and the custom unit
        install.install(data_war, s)
        path = tmp_path / "ruled.w1c"
        monkeypatch.setattr("war1edit.app.filedialog.asksaveasfilename", lambda **kw: str(path))
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))
        choose = Mock(return_value=None)
        monkeypatch.setattr(app, "_choose", choose)
        app._cmd_export_campaign()  # asked whether the rules go along, and the answer was to leave it
        assert not path.exists() and t("campaign.with_rules", numbers=2, custom="Lancer (Knight)") in choose.call_args.args
        choose.return_value = False
        app._cmd_export_campaign()
        assert unpack_rules(path.read_bytes()) is None and unpack(path.read_bytes()) == [s]
        choose.return_value = True
        app._cmd_export_campaign()
        assert unpack_rules(path.read_bytes()) == rules.pack(exe, data_war)
        # rules that cannot be read are said, not left out without a word
        from war1edit.patch import backup_path as exe_backup
        kept = exe_backup(exe).read_bytes()
        exe_backup(exe).write_bytes(kept[:1000])
        path.unlink()
        with pytest.raises(install.InstallError):
            app._cmd_export_campaign()
        assert not path.exists()
        exe_backup(exe).write_bytes(kept)
        app._cmd_export_campaign()

        app.open_game(tmp_path / "player")
        theirs, their_war = tmp_path / "player" / "WAR.EXE", install.find_data_war(tmp_path / "player")
        before = theirs.read_bytes(), their_war.read_bytes()
        confirm = Mock(return_value=False)
        monkeypatch.setattr(app, "_confirm_campaign", confirm)
        app._cmd_install_campaign()
        message = confirm.call_args.args[0]
        assert t("campaign.rules", numbers=2, custom="Lancer (Knight)") in message
        assert t("warn.unknown_unit", type=20, x=5, y=5) not in message  # the campaign brings the unit along
        # a unit the player's game has and the campaign's rules have not will be gone when the mission starts
        custom.write(theirs, their_war, {30: Custom("Bones", 27)})
        odd = json.loads(path.read_bytes())
        odd["scenarios"][0]["units"].append({"x": 7, "y": 5, "type": 30, "player": 0})
        path.with_suffix(".odd").write_text(json.dumps(odd), encoding="utf-8")
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path.with_suffix(".odd")))
        app._cmd_install_campaign()
        assert t("warn.unknown_unit", type=30, x=7, y=5) in confirm.call_args.args[0]
        custom.write(theirs, their_war, {})
        for name in ("WAR.EXE", "DATA/DATA.WAR"):
            (tmp_path / "player" / name).write_bytes(before[name != "WAR.EXE"])
            (tmp_path / "player" / (name + ".war1edit-orig")).unlink(missing_ok=True)
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))
        assert (theirs.read_bytes(), their_war.read_bytes()) == before
        # a mission that cannot be installed takes the campaign's rules back out with it
        bad = json.loads(path.read_bytes())
        bad["scenarios"][0]["tiles"] = [60000] * 4096
        path.with_suffix(".bad").write_text(json.dumps(bad), encoding="utf-8")
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path.with_suffix(".bad")))
        confirm.return_value = True
        with pytest.raises(install.InstallError):
            app._cmd_install_campaign()
        assert (theirs.read_bytes(), their_war.read_bytes()) == before
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))

        def unpatched(message):  # another window takes a patch off while the question is on the screen
            from war1edit.patch import set_patches
            set_patches(theirs, {"heroes"})
            return True
        plain = tmp_path / "plain.w1c"
        plain.write_bytes(pack([s.__class__.blank(118, app._slot_info(118).tileset, 1)]))  # missions alone
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(plain))
        confirm.side_effect = unpatched
        with pytest.raises(install.InstallError) as caught:
            app._cmd_install_campaign()
        assert caught.value.key == "err.changed_meanwhile" and not install.installed_scenarios(their_war)
        from war1edit.patch import set_patches
        set_patches(theirs, set())
        theirs.with_name("WAR.EXE.war1edit-orig").unlink()
        assert theirs.read_bytes() == before[0]
        monkeypatch.setattr("war1edit.app.filedialog.askopenfilename", lambda **kw: str(path))

        def meanwhile(message):  # another window changes a number while the question is on the screen
            numbers = rules.read(theirs, their_war)
            numbers["hp"][1] = 82
            rules.write(theirs, their_war, numbers)
            return True
        confirm.side_effect = meanwhile
        with pytest.raises(install.InstallError) as caught:
            app._cmd_install_campaign()
        assert caught.value.key == "err.changed_meanwhile" and rules.read(theirs, their_war)["hp"][1] == 82
        rules.write(theirs, their_war, None)
        confirm.side_effect = None
        app._cmd_install_campaign()
        assert rules.read(theirs, their_war) == rules.read(exe, data_war)
        assert custom.read(theirs, their_war) == {20: Custom("Lancer", 6)}
        assert install.installed_scenarios(their_war) == [s]
    finally:
        set_custom({})

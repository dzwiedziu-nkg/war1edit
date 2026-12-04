"""Starting the game straight into a scenario's mission: the DOSBox command and the keys typed into the game."""
from pathlib import Path

import pytest

from war1edit.play import PlayError, dosbox_command, key_script


def typed(script):
    return [keys for _, keys in script]


def test_the_first_mission_of_a_race_needs_no_cheat():
    assert typed(key_script(117)) == [["x"], ["x"], ["Return"], ["Return"], ["h"], ["Return"], ["Return"]]
    assert typed(key_script(118))[4] == ["o"]
    assert all(wait > 0 for wait, _ in key_script(117))


def test_the_blizzard_logo_cannot_swallow_a_menu_key():
    """Any key skips the logo, and a slower machine still shows it when the menu keys start: the first keys are
    ones the main menu ignores, and the menu is reached well before the game, left idle, plays its introduction."""
    script = key_script(117)
    assert [keys for _, keys in script[:2]] == [["x"], ["x"]] and "x" not in "start a new game"
    assert sum(wait for wait, _ in script[:3]) <= 12


def test_later_missions_are_reached_with_the_level_skip_cheat():
    keys = typed(key_script(123))  # Humans 4
    assert keys[:5] == [["x"], ["x"], ["Return"], ["Return"], ["h"]]
    assert "corwin of amber" in keys and "human4" in keys
    # Return ends the message line, then one Return per part of the briefing: the scene and the map
    assert keys[keys.index("human4") + 1:] == [["Return"]] * 3
    assert "orc12" in typed(key_script(140)) and typed(key_script(140))[4] == ["o"]


def gog_game(root: Path, with_cd: bool = True) -> Path:
    (root / "DOSBOX").mkdir(parents=True)
    (root / "DOSBOX" / "DOSBox.exe").write_bytes(b"")
    (root / "__support" / "app").mkdir(parents=True)
    (root / "__support" / "app" / "dosbox_warcraft.conf").write_text("[cpu]\ncycles=fixed 30000\n")
    (root / "WAR.EXE").write_bytes(b"")
    if with_cd:
        (root / "WAR1.CUE").write_text("FILE WAR1.BIN BINARY\n")
    return root


def test_windows_uses_the_dosbox_that_comes_with_the_game(tmp_path):
    game = gog_game(tmp_path / "Warcraft")
    command = dosbox_command(game, tmp_path / "conf", windows=True)
    assert command[0] == str(game / "DOSBOX" / "DOSBox.exe")
    confs = [Path(command[i + 1]) for i, arg in enumerate(command) if arg == "-conf"]
    assert confs[0] == game / "__support" / "app" / "dosbox_warcraft.conf"  # the player's own graphics settings
    ours = confs[-1].read_text()
    assert f'mount c "{game}"' in ours and f'imgmount d "{game / "WAR1.CUE"}" -t iso' in ours
    assert ours.rstrip().endswith("war.exe\nexit") and "-noconsole" in command


def test_elsewhere_the_system_dosbox_runs_without_the_cd_if_there_is_none(tmp_path, monkeypatch):
    game = gog_game(tmp_path / "game", with_cd=False)
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/dosbox" if name == "dosbox" else None)
    command = dosbox_command(game, tmp_path / "conf", windows=False)
    assert command[0] == "/usr/bin/dosbox" and command.count("-conf") == 1  # the Windows settings do not fit here
    assert "imgmount" not in Path(command[command.index("-conf") + 1]).read_text()


def test_no_dosbox_is_reported(tmp_path, monkeypatch):
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(PlayError):
        dosbox_command(game, tmp_path / "conf", windows=False)
    with pytest.raises(PlayError):
        dosbox_command(game, tmp_path / "conf", windows=True)


def test_gog_saves_stay_where_the_gog_launcher_keeps_them(tmp_path):
    game = gog_game(tmp_path / "Warcraft")
    (game / "cloud_saves").mkdir()
    command = dosbox_command(game, tmp_path / "conf", windows=True)
    ours = Path(command[command.index("-conf", command.index("-conf") + 1) + 1]).read_text()
    assert f'mount c "{game / "cloud_saves"}" -t overlay' in ours


def test_typing_stops_and_reports_when_the_typing_tool_fails(monkeypatch):
    import subprocess
    import war1edit.play as play_module
    sender = play_module._Xdotool(pid=42, known=set())
    monkeypatch.setattr(play_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired("xdotool", 30)))
    assert not sender.ready()
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "no window"))
    assert not sender.ready()


def fake_xdotool(monkeypatch, by_pid: str, dosbox: str):
    """xdotool answering: the window of process 42, all DOSBox windows, and keeping track of the active one."""
    import war1edit.play as play_module
    active = []

    def run(*args, timeout=5):
        if args[:1] == ("getwindowpid",):
            return "42" if args[1] == by_pid else "7"
        if args[:1] == ("search",):
            return dosbox
        if args[:1] == ("windowactivate",):
            active.append(args[-1])
            return ""
        if args == ("getactivewindow",):
            return active[-1] if active else "1"
        return ""
    monkeypatch.setattr(play_module._Xdotool, "_run", staticmethod(run))
    monkeypatch.setattr(play_module.time, "sleep", lambda seconds: None)
    return play_module._Xdotool(pid=42, known={"100"})


def test_keys_go_to_the_window_of_the_dosbox_just_started(monkeypatch):
    sender = fake_xdotool(monkeypatch, by_pid="300", dosbox="100\n200\n300")  # 200: another DOSBox started meanwhile
    assert sender.ready() and sender.window == "300"


def test_with_two_new_dosbox_windows_and_no_owner_nothing_is_typed(monkeypatch):
    assert not fake_xdotool(monkeypatch, by_pid="", dosbox="100\n200\n300").ready()


def test_a_dosbox_that_does_not_say_its_process_is_found_when_it_is_the_only_new_one(monkeypatch):
    sender = fake_xdotool(monkeypatch, by_pid="", dosbox="100\n200")
    assert sender.ready() and sender.window == "200"

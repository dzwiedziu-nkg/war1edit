import sys

from war1edit.config import config_path, load, save


def test_config_roundtrip_and_damage(tmp_path):
    p = tmp_path / "sub" / "config.json"
    assert load(p) == {"game_dir": None, "language": None}
    save({"game_dir": "/g", "language": "pl"}, p)
    assert load(p) == {"game_dir": "/g", "language": "pl"}
    p.write_text("{broken")
    assert load(p) == {"game_dir": None, "language": None}
    p.write_text('{"game_dir": 5, "language": ["pl"], "extra": 1}')
    assert load(p) == {"game_dir": None, "language": None}
    p.write_text("[1, 2]")
    assert load(p) == {"game_dir": None, "language": None}


def test_config_path_per_platform(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config_path() == tmp_path / "war1edit" / "config.json"
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert config_path() == tmp_path / "Roaming" / "war1edit" / "config.json"

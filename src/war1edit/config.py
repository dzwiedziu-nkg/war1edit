"""Per-user settings: where the game is, which language to use, and which notes not to show again."""
import json
import os
import sys
from pathlib import Path

KEYS = ("game_dir", "language")
FLAGS = ("hide_play_note",)  # ticked "do not show this again" boxes


def config_path() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "war1edit" / "config.json"


def load(path: Path | None = None) -> dict:
    try:
        data = json.loads((path or config_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return ({key: data[key] if isinstance(data.get(key), str) else None for key in KEYS}
            | {key: data.get(key) is True for key in FLAGS})


def save(cfg: dict, path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=1), encoding="utf-8")

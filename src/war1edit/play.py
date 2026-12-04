"""Starting the game in DOSBox straight into the mission a scenario was installed in.

The game has no command-line switch for that. It does have a level-skip cheat, so after DOSBox starts the editor
types into it what a player would: start the campaign of the slot's race and, for any mission but the first, the
cheat and the mission. Keys go only to the game's own window; if that window loses the focus, typing stops.
"""
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .i18n import t
from .level import slot_number, slot_race

CHEAT, START_WAIT = "corwin of amber", 5  # seconds from DOSBox starting to the Blizzard logo, or the menu already
SCANCODES = {"Return": 0x1C, " ": 0x39, **{c: code for codes, first in (("1234567890", 0x02), ("qwertyuiop", 0x10),
                                                                       ("asdfghjkl", 0x1E), ("zxcvbnm", 0x2C))
                                           for code, c in enumerate(codes, first)}}


class PlayError(Exception):
    def __init__(self, key: str, **details):
        super().__init__(t(key, **details))


class _FocusLost(Exception):
    """The game's window stopped being the one that gets the keys: typing must stop at once."""


def key_script(slot: int) -> list[tuple[float, list[str] | str]]:
    """What to type, and how long to wait before each step: a list of key names, or a text typed letter by letter."""
    race = ("h", "o")[slot_race(slot)]
    # "x" skips the logo if it is still on and does nothing in the main menu, so the menu keys never hit the logo;
    # the first Return must still come within ~12 s of the menu, or the game plays its introduction.
    steps = [(START_WAIT, ["x"]), (3, ["x"]), (2, ["Return"]), (3, ["Return"]), (3, [race]), (5, ["Return"]),
             (5, ["Return"])]
    if slot_number(slot) > 1:  # in the first mission now: skip to the slot's one
        steps += [(8, ["Return"]), (1, CHEAT), (0.5, ["Return"]), (2, ["Return"]),
                  (1, f"{('human', 'orc')[slot_race(slot)]}{slot_number(slot)}"), (0.5, ["Return"]),
                  (8, ["Return"]), (5, ["Return"])]  # the briefing's scene, then its map
    return steps


def dosbox_command(game_dir: Path, conf_dir: Path, windows: bool = sys.platform == "win32") -> list[str]:
    """The command that runs the game. On Windows the DOSBox that comes with the game (GOG) and its settings."""
    game_dir = Path(game_dir).resolve()
    confs = []
    if windows:
        dosbox = next((p for p in (game_dir / "DOSBOX" / "DOSBox.exe", game_dir / "DOSBOX" / "dosbox.exe") if p.exists()), None)
        confs = [p for p in (game_dir / "dosbox_warcraft.conf", game_dir / "__support" / "app" / "dosbox_warcraft.conf")
                 if p.exists()][:1]
    else:
        dosbox = shutil.which("dosbox")
    if dosbox is None:
        raise PlayError("err.no_dosbox")
    cue = next((p for p in game_dir.iterdir() if p.name.lower() == "war1.cue"), None)
    conf_dir.mkdir(parents=True, exist_ok=True)
    ours = conf_dir / "war1edit-play.conf"
    saves = game_dir / "cloud_saves"  # GOG keeps saved games in an overlay over the game folder
    ours.write_text("\n".join(["[autoexec]", f'mount c "{game_dir}"',
                               *([f'mount c "{saves}" -t overlay'] if windows and saves.is_dir() else []),
                               *([f'imgmount d "{cue}" -t iso'] if cue else []), "c:", "war.exe", "exit"]) + "\n")
    return [str(dosbox), *(arg for conf in confs for arg in ("-conf", str(conf))), "-conf", str(ours), "-noconsole"]


def play(game_dir: Path, slot: int, conf_dir: Path, done) -> subprocess.Popen:
    """Starts the game and, in the background, types the way to the slot's mission. `done(note)` is called from
    that background thread at the end: None when everything was typed, else the i18n key of what went wrong."""
    command = dosbox_command(game_dir, conf_dir)
    known = _Xdotool.windows() if sys.platform != "win32" and shutil.which("xdotool") else set()
    process = subprocess.Popen(command, cwd=Path(command[0]).parent if Path(command[0]).is_absolute() else None)
    sender = _Windows(process.pid) if sys.platform == "win32" else _Xdotool(process.pid, known)

    def run():
        note = "play.no_typing"
        try:
            for wait, keys in key_script(slot):
                time.sleep(wait)
                if process.poll() is not None:
                    note = "play.closed"
                    return
                if not sender.ready():
                    note = "play.focus"
                    return
                sender.send(keys)
            note = None
        except _FocusLost:
            note = "play.focus"
        except (OSError, subprocess.SubprocessError):
            note = "play.no_typing"
        finally:
            done(note)  # exactly once, whatever happened

    if sender.available():
        threading.Thread(target=run, daemon=True).start()
    else:
        done("play.no_typing")
    return process


class _Xdotool:
    """Typing on X11 with xdotool, into the window of the DOSBox just started (not one already open), and only
    while it has the focus: the focus is checked before every key."""
    def __init__(self, pid: int, known: set[str]):
        self.pid, self.known, self.window = pid, known, None

    def available(self) -> bool:
        return shutil.which("xdotool") is not None

    @staticmethod
    def _run(*args, timeout: float = 5) -> str | None:
        """xdotool's answer, or None when it failed or took too long."""
        try:
            done = subprocess.run(["xdotool", *args], capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 else None

    @classmethod
    def windows(cls) -> set[str]:
        return set((cls._run("search", "--name", "^DOSBox") or "").split())

    def _find(self) -> str | None:
        """The new DOSBox window of the process just started, or the only new one if none says whose it is."""
        new = self.windows() - self.known
        own = [w for w in new if self._run("getwindowpid", w) == str(self.pid)]
        return own[0] if own else next(iter(new)) if len(new) == 1 else None

    def ready(self) -> bool:
        for _ in range(20):  # the window appears a moment after the process
            if self.window is not None:
                break
            self.window = self._find()
            if self.window:
                self._run("windowactivate", "--sync", self.window)
            else:
                time.sleep(0.5)
        return self.window is not None and self._run("getactivewindow") == self.window

    def send(self, keys) -> None:
        for key in (keys if isinstance(keys, list) else list(keys)):
            if self._run("getactivewindow") != self.window:
                raise _FocusLost
            if self._run("key", "space" if key == " " else key) is None:
                raise OSError("xdotool could not send a key")
            time.sleep(0.12)


class _Windows:
    """Typing on Windows with SendInput, as scancodes (DOSBox reads those), into the game's window only."""
    def __init__(self, pid: int):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes, self.pid, self.window = ctypes, wintypes, pid, None
        self.user32 = ctypes.windll.user32

    def available(self) -> bool:
        return True

    def _find(self):
        found = []
        callback = self.ctypes.WINFUNCTYPE(self.wintypes.BOOL, self.wintypes.HWND, self.wintypes.LPARAM)

        def check(hwnd, _):
            pid = self.wintypes.DWORD()
            self.user32.GetWindowThreadProcessId(hwnd, self.ctypes.byref(pid))
            if pid.value == self.pid and self.user32.IsWindowVisible(hwnd):
                found.append(hwnd)
            return True

        self.user32.EnumWindows(callback(check), 0)
        return found[0] if found else None

    def ready(self) -> bool:
        if self.window is None:
            for _ in range(20):  # the window appears a moment after the process
                self.window = self._find()
                if self.window:
                    self.user32.SetForegroundWindow(self.window)
                    time.sleep(0.5)
                    break
                time.sleep(0.5)
        return self.window is not None and self.user32.GetForegroundWindow() == self.window

    def send(self, keys) -> None:
        ctypes, wintypes = self.ctypes, self.wintypes

        class KeyboardInput(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class Input(ctypes.Structure):  # INPUT with its union padded to the size of the largest member
            _fields_ = [("type", wintypes.DWORD), ("ki", KeyboardInput), ("pad", ctypes.c_ubyte * 8)]

        for key in (keys if isinstance(keys, list) else list(keys)):
            if self.user32.GetForegroundWindow() != self.window:
                raise _FocusLost
            for flags in (0x0008, 0x0008 | 0x0002):  # KEYEVENTF_SCANCODE, then with KEYEVENTF_KEYUP
                event = Input(type=1, ki=KeyboardInput(wScan=SCANCODES[key], dwFlags=flags))
                self.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input))
                time.sleep(0.06)
            time.sleep(0.08)

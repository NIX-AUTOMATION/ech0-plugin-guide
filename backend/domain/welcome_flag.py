"""ECH0's welcome screen (`nix.guide` v1 welcome.get and welcome.set, `ech0.system`'s until 0.35.0): one screen shown
once on this computer, after the first sign-in, that hands over to the journey.

Copied from ECH0's core (kernel/welcome.py, 0.35.0) when the welcome left it for Guía. Only whether it was shown is
kept, in `<home>/.core/welcome.json` (the same file). The first read decides it with the «in use» rule (`in_use`): a
computer that already used ECH0 (an AI client connected, a Soul written, tools made, memories kept) never sees it, and
its reason says so ("in_use"), so the journey offers its card instead. The decision is written once, under a lock. A
file that cannot be read counts as shown: a broken file never puts a screen in front of anyone. A rule that cannot
tell (`NotKnown`: a plugin it asks did not answer) decides nothing: the welcome is not shown in this run and nothing is
written, so the next start asks again; a person who used ECH0 never gets it because a read failed. While ECH0's
plugins are still starting (`starting`, bounded), that same moment is «not decided yet» instead: `NotKnown` reaches the
caller and nothing is kept, so a read a moment later, once they are up, decides it.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from ech0_plugin.platform import portable

FOLDER = ".core"
FILE = "welcome.json"
LOCK = "welcome.lock"
IN_USE = "in_use"

_lock = threading.Lock()
_undecided: set[str] = set()  # homes whose rule could not tell in this run: asked again at the next start


class NotKnown(Exception):
    """The «in use» rule cannot tell now (a plugin it asks did not answer): nothing is decided."""


def forget_undecided() -> None:
    """Forget which homes could not be decided in this run (tests; the next start)."""
    with _lock:
        _undecided.clear()


def in_use(client_connected: Callable[[], bool], soul_written: Callable[[], bool], tools_saved: Callable[[], bool],
           memories: Callable[[], int]) -> bool:
    """Whether this computer used ECH0 before the welcome: an AI client that connected, a Soul written, tools made, or
    memories the person kept (not the factory ones). Without memory it is not known, so it does not count."""
    if client_connected() or soul_written():
        return True
    if tools_saved():
        return True
    try:
        return memories() > 0
    except Exception:  # boundary: plugin — Memoria's count; without memory it is not known
        return False


def _path(home: Path) -> Path:
    return Path(home) / FOLDER / FILE


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {"shown": True, "reason": None}
    if not isinstance(data, dict):
        return {"shown": True, "reason": None}
    return {"shown": data.get("shown") is not False, "reason": IN_USE if data.get("reason") == IN_USE else None}


def _write(path: Path, shown: bool, reason: str | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps({"shown": shown, "reason": reason,
                            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}))
    os.replace(tmp, path)


def _locked(home: Path):
    folder = Path(home) / FOLDER
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return portable.locked(folder / LOCK)


def state(home: Path, decide: Callable[[], bool], starting: Callable[[], bool] = lambda: False) -> dict:
    """{shown, reason}. The first read on this computer decides with `decide()` (the «in use» rule) and writes it.
    Raises NotKnown («not decided yet») when the rule cannot tell while `starting()` (ECH0's plugins still starting)."""
    path = _path(home)
    found = _read(path)
    if found is not None:
        return found
    with _lock, _locked(home):
        found = _read(path)
        if found is None:
            if str(path) in _undecided:
                return {"shown": True, "reason": None}
            try:
                used = bool(decide())
            except NotKnown:
                if starting():
                    raise
                _undecided.add(str(path))
                return {"shown": True, "reason": None}
            _write(path, used, IN_USE if used else None)
            found = {"shown": used, "reason": IN_USE if used else None}
    return found


def mark_shown(home: Path) -> dict:
    """The welcome was shown (Empezar or Saltar todo): it never shows again on this computer."""
    path = _path(home)
    with _lock, _locked(home):
        reason = (_read(path) or {}).get("reason")
        _write(path, True, reason)
    return {"shown": True, "reason": reason}

"""Guide's own tests: its backend (plugins/guide/backend) on a stand-in for the SDK's ctx (FakeCtx), or under the SDK's
harness (ech0_plugin.testing) with fake peers; no ECH0 core. From the worktree root:

    uv run --project . pytest -q -p no:cacheprovider -n 4 --rootdir plugins/guide -c plugins/guide/pytest.ini plugins/guide/tests

The tests import ech0_plugin from the repo's sdk/python and `backend` from this plugin's folder, fresh for this run
(every plugin's package is called backend).
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1]
SDK = FOLDER.parents[1] / "sdk" / "python"
for path in (str(SDK), str(FOLDER)):
    if path in sys.path:
        sys.path.remove(path)
    sys.path.insert(0, path)
for name in [m for m in sys.modules if m == "backend" or m.startswith("backend.")]:
    del sys.modules[name]


class FakeCtx:
    """What Guide uses of sdk/python/ech0_plugin's Context, kept in lists for the tests to read."""

    def __init__(self, data_dir: Path, answers: dict | None = None) -> None:
        self.data_dir = data_dir
        self.home = data_dir.parent.parent
        self.publisher: str | None = "nix-mcp"  # who sent the event or call being handled now
        self.ready: dict = {("nix.mcp", 2): ["nix-mcp"]}
        self.named: dict = {("nix.mcp", 2): "nix-mcp"}  # the directory's principals
        self.plugins: list[dict] = []  # the directory's rows (name, state, dir)
        self.version = json.loads((FOLDER / "ech0.json").read_text())["version"]
        self.log = logging.getLogger("guide-test")
        self.answers = answers if answers is not None else {}
        self.calls: list[tuple] = []
        self.provided: dict = {}
        self.cards: list = []
        self.tools: dict = {}
        self.lines: list[str] = []
        self.events: dict = {}
        self.stops: list = []

    def provide(self, contract, version, table):
        self.provided[(contract, version)] = table
        return lambda: self.provided.pop((contract, version), None)

    def call(self, contract, version, operation, arguments=None, **_):
        self.calls.append((contract, version, operation, arguments))
        found = self.answers.get((contract, operation))
        if found is None:
            raise RuntimeError(f"nobody provides {contract} {version}")  # the SDK's Unavailable, as Guide sees it
        return found(arguments or {}) if callable(found) else found

    def providers(self, contract, version):
        return list(self.ready.get((contract, version), []))

    def directory(self):
        return {"plugins": list(self.plugins), "principals": {}}

    def caller(self):
        return self.publisher

    def principal(self, contract, version):
        """The runtime's rule (ech0_plugin Snapshot.believed, SEAMS 16:37): the principal the directory names, while
        it is ready; nobody when the directory names none."""
        named = self.named.get((contract, version))
        return named if named in self.ready.get((contract, version), []) else None

    def requester(self):
        return None

    def set_card(self, card):
        self.cards.append(card)
        return lambda: None

    def add_tool(self, name, description, input_schema, handler, *, read_only=False, annotations=None):
        self.tools[name] = {"handler": handler, "read_only": read_only, "annotations": annotations}
        return lambda: self.tools.pop(name, None)

    def add_instructions(self, text):
        self.lines.append(text)
        return lambda: self.lines.remove(text) if text in self.lines else None

    def on_event(self, event, fn):
        self.events.setdefault(event, []).append(fn)
        return lambda: None

    def on_stop(self, fn):
        self.stops.append(fn)
        return lambda: None

    def stop(self):
        for fn in reversed(self.stops):
            fn()


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "plugin-data" / "guide"
    folder.mkdir(parents=True)
    return tmp_path


@pytest.fixture
def make_ctx(home):
    made: list[FakeCtx] = []

    def make(answers=None):
        ctx = FakeCtx(home / "plugin-data" / "guide", answers)
        made.append(ctx)
        return ctx

    yield make
    for ctx in made:
        ctx.stop()


# ── SEAMS 16:41: nothing of a test ever shows on the person's screen ─────────────────────────────────────────────
import os as _os  # noqa: E402
import subprocess as _subprocess  # noqa: E402
import webbrowser as _webbrowser  # noqa: E402

DESKTOP_PROGRAMS = frozenset({"open", "osascript", "xdg-open", "screencapture", "explorer", "explorer.exe", "start",
                              "System Settings"})


def _program(args) -> str:
    first = args if isinstance(args, (str, bytes, _os.PathLike)) else (args[0] if args else "")
    text = _os.fsdecode(first) if first else ""
    return _os.path.basename(text.split()[0]) if text.split() else ""


@pytest.fixture(autouse=True)
def no_desktop(monkeypatch):
    """The fence: ECH0_NO_DESKTOP=1 for whatever a test starts, and no program that opens or captures anything."""
    monkeypatch.setenv("ECH0_NO_DESKTOP", "1")
    real = _subprocess.Popen.__init__

    def guarded(self, args, *more, **named):
        if _program(args) in DESKTOP_PROGRAMS:
            raise PermissionError(f"a test never shows anything on the desktop: {_program(args)}")
        return real(self, args, *more, **named)

    monkeypatch.setattr(_subprocess.Popen, "__init__", guarded)
    monkeypatch.setattr(_webbrowser, "open", lambda *a, **k: (_ for _ in ()).throw(
        PermissionError("a test never opens a browser")))
    yield

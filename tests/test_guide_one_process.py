"""Guide 2.0.0: one process does what the panel's and the MCP server's halves did (plugins/guide/backend)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

import backend
from backend.domain import rules, welcome_flag

FOLDER = Path(__file__).resolve().parents[1]
# A fresh computer as the welcome's «in use» rule asks it: no AI client ever, no Soul, no tools, only factory memories.
SHOWN = {("nix.mcp", "clients.last"): lambda _a: None,
         ("nix.agent", "in_use"): {"soul_written": False, "tools_saved": False},
         ("nix.memory", "memories.list"): [{"id": "s1", "tags": ["ech0"]}]}


@pytest.fixture(autouse=True)
def fresh_run():
    welcome_flag.forget_undecided()
    yield
    welcome_flag.forget_undecided()


def _wait(predicate, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def test_the_ficha_is_api_4_and_keeps_its_interface():
    ficha = json.loads((FOLDER / "ech0.json").read_text(encoding="utf-8"))
    assert (ficha["api"], ficha["name"], ficha["version"]) == (4, "guide", "2.1.2")
    assert ficha["start"] == {"runtime": "python", "args": ["-m", "ech0_plugin"]}
    assert ficha["provides"] == [["nix.guide", 1], ["nix.tools", 1], ["nix.cards", 1]]
    # No ech0.* and no nix.os (SEAMS.md 14:00, A17); every need optional (A07).
    assert ficha["consumes"] == [["nix.mcp", 2, "optional"], ["nix.agent", 1, "optional"],
                                 ["nix.memory", 1, "optional"], ["nix.account", 1, "optional"],
                                 ["nix.marketplace", 1, "optional"], ["nix.maker", 1, "optional"],
                                 ["nix.live", 1, "optional"]]
    assert ficha["events"] == ["ToolCalled"]
    assert ficha["privileges"] == {"tools": ["welcome", "welcome_step", "guides"], "screens": ["guias"]}
    assert ficha["full_access"]["panel"] == "ui/screen.js" and (FOLDER / "ui" / "screen.js").is_file()
    connector = json.loads((FOLDER / "connector.json").read_text(encoding="utf-8"))
    assert [(c["name"], c["version"]) for c in connector["contracts"]] == [("nix.guide", 1)]
    declared = {o["name"] for o in connector["contracts"][0]["operations"]}
    assert declared == {"journey.get", "journey.start", "journey.mark", "journey.skip_all", "journey.restart",
                        "journey.hide", "guides.list", "guides.get", "welcome.get", "welcome.set", "packages.guide",
                        "guides.all"}
    # SEAMS 16:40: a screen reaches an operation whose `callers` is absent or names "screens"; the screen asks all twelve.
    assert all("screens" in o.get("callers", ["screens"]) for o in connector["contracts"][0]["operations"])


def test_one_setup_serves_the_contract_the_tools_the_card_and_hears_tool_called(make_ctx, home):
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    assert set(ctx.provided) == {("nix.guide", 1)}
    assert set(ctx.tools) == {"welcome", "welcome_step", "guides"}
    assert ctx.tools["welcome"]["annotations"]["readOnlyHint"] is True
    assert list(ctx.events) == ["ToolCalled"]
    # Not decided yet: the background settle asks the welcome flag and keeps a new journey, and the card shows.
    assert _wait(lambda: (home / "plugin-data" / "guide" / "journey.json").is_file())
    assert _wait(lambda: len(ctx.cards) == 1) and ctx.cards[0] is None  # a new journey has no card on Inicio
    table = ctx.provided[("nix.guide", 1)]
    assert table["journey.get"]()["status"] == rules.NEW
    assert table["journey.start"]()["status"] == rules.ON
    assert ctx.cards[-1]["title"] and ctx.cards[-1]["close"]["op"] == "journey.hide"
    assert _wait(lambda: len(ctx.lines) == 1), "the AI's line follows the journey on"


def test_the_ai_and_the_screen_share_one_journey(make_ctx):
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    table["journey.start"]()
    answer = ctx.tools["welcome"]["handler"]({})
    assert answer["status"] == rules.ON and answer["step"]["id"] == "about"
    moved = ctx.tools["welcome_step"]["handler"]({"step": "about", "action": "complete"})
    assert moved["step"]["id"] == "plugins"
    assert table["journey.get"]()["step"] == "plugins"


def test_tool_called_is_heard_as_a_dict_and_kept_only_for_a_plugin_s_tool(make_ctx, home, caplog):
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    table["journey.start"]()
    for step in ("about", "plugins", "ai"):
        table["journey.mark"](step=step, state="done")
    heard = ctx.events["ToolCalled"][0]
    caplog.set_level("INFO", logger="guide-test")
    heard({"name": "memory_read", "ok": True, "at": time.time(), "arguments": {"secret": "x"}})
    heard({"name": "hola__saluda", "ok": False, "at": time.time()})
    heard({"name": "hola__saluda", "ok": True, "at": time.time(), "arguments": {"secret": "x"}})
    kept = json.loads((home / "plugin-data" / "guide" / "journey.json").read_text())
    text = json.dumps(kept)
    assert "hola" in text and "memory_read" not in text and "secret" not in text
    assert "ToolCalled heard: hola__saluda ok=True" in caplog.text


def test_while_the_plugins_it_asks_still_start_nothing_is_decided_or_written(make_ctx, home):
    ctx = make_ctx({})
    ctx.plugins = [{"name": "memory", "state": "starting", "dir": str(home)}]
    backend.setup(ctx)
    assert ctx.provided[("nix.guide", 1)]["journey.get"]()["status"] == rules.NEW
    assert not (home / "plugin-data" / "guide" / "journey.json").exists()
    assert not (home / ".core" / "welcome.json").exists()


def test_the_welcome_flag_and_the_journey_agree(make_ctx, home):
    """welcome.get decided «not shown» on a fresh computer: the journey starts new; the flag is Guide's own file."""
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    assert table["welcome.get"]() == {"shown": False, "reason": None, "guide": True}
    assert json.loads((home / ".core" / "welcome.json").read_text())["shown"] is False
    assert table["journey.get"]()["status"] == rules.NEW


def test_a_computer_in_use_is_offered_the_journey(make_ctx, home):
    ctx = make_ctx({**SHOWN, ("nix.mcp", "clients.last"): {"at": "2026-12-01T00:00:00Z", "name": "Claude"}})
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    assert table["welcome.get"]()["reason"] == "in_use"
    assert table["journey.get"]()["status"] == rules.OFFERED


def test_tool_called_from_anyone_but_the_principal_ai_door_is_dropped(make_ctx, home):
    """SEAMS.md 14:33: an event of nix.mcp@2 is believed only from its principal provider."""
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    table["journey.start"]()
    for step in ("about", "plugins", "ai"):
        table["journey.mark"](step=step, state="done")
    heard = ctx.events["ToolCalled"][0]
    ctx.publisher = "some-plugin"
    heard({"name": "hola__saluda", "ok": True, "at": time.time()})
    assert "hola" not in (home / "plugin-data" / "guide" / "journey.json").read_text()
    ctx.publisher = "nix-mcp"
    heard({"name": "hola__saluda", "ok": True, "at": time.time()})
    assert "hola" in (home / "plugin-data" / "guide" / "journey.json").read_text()


def test_the_make_step_reads_the_marketplace_and_the_maker(make_ctx, home):
    """«Hechos con tu IA» comes from nix.maker sources.list; the installed plugins from nix.marketplace plugins.list."""
    ctx = make_ctx({**SHOWN, ("nix.maker", "sources.list"): {"sources": [
        {"name": "my-greeting", "version": "0.1.0", "title": "Hola", "installed": False, "waiting": True}]}})
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    table["journey.start"]()
    make = table["journey.get"]()["make"]
    assert make["written"] is True and make["install"] == "my-greeting" and make["installed"] is False


def test_the_fallback_words_are_the_ai_side_s_own():
    """domain/welcome_tools.py keeps 0.35.0's fallback words (app/welcome_fallback.py) for a door that lists the two
    tools while Guide does not run: they stay equal to what Guide itself serves."""
    from backend.domain import welcome_tools
    from backend.features.ai_side.handler import TOOLS

    for tool in welcome_tools.TOOLS:
        mine = TOOLS[tool["name"]]
        assert (tool["description"], tool["input_schema"], tool["annotations"]) == (
            mine["description"], mine["input_schema"], mine["annotations"])


def test_it_has_its_line_in_the_menu_and_its_row_in_ajustes():
    """Hector, 27-dec-2026: «Guías» is in the side menu and on the Home. So it is not placed `in` Ajustes (its header
    shows the menu, not a way back there), and its row in Ajustes › Ayuda stays. 27-dec-2026: renamed «Areyto»."""
    root = Path(__file__).resolve().parents[1]
    placed = json.loads((root / "ech0.json").read_text(encoding="utf-8"))["placement"]["screens"]["guias"]
    assert "in" not in placed and placed["section"] == "help"
    screen = (root / "ui" / "screen.js").read_text(encoding="utf-8")
    line = 'shell.nav({ value: "guias", label: { es: "Areyto", en: "Areyto" }, after: "tienda" });'
    assert line in screen and screen.index('shell.screen("guias"') < screen.index(line)

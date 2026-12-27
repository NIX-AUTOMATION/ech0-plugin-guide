"""nix.guide v1 welcome.get, welcome.set, packages.guide and guides.all under the harness: Guía's real code, a fake base
whose directory lists plugin folders made here, and fake peers for the «in use» rule (nix-mcp, Agente, Memoria) and
nix-marketplace's origins.

What app/system_contract.py and app/http.py `_welcome_in_use` did in ECH0's core (tests/test_kernel_welcome.py's last
three tests), now asked of the plugins that own each part.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from ech0_plugin import Refused, Unavailable
from ech0_plugin.testing import Harness, peer_name

import backend
from backend.domain import welcome_flag, welcome_tools
from backend.features.welcome import handler as welcome_handler

GUIDE = ("nix.guide", 1)
PLUGIN = Path(__file__).resolve().parents[1]
FRESH = {"nix.mcp@2": {"clients.last": None},
         "nix.agent@1": {"in_use": {"soul_written": False, "tools_saved": False}},
         "nix.memory@1": {"memories.list": [{"id": "s1", "tags": ["ech0"]}]}}
STEP = {"title": {"es": "Qué hace", "en": "What it does"}, "text": {"es": "Guarda notas.", "en": "Keeps notes."}}


@pytest.fixture(autouse=True)
def fresh_run():
    welcome_flag.forget_undecided()
    yield
    welcome_flag.forget_undecided()


@pytest.fixture
def home(tmp_path):
    found = tmp_path / "home"
    found.mkdir()
    return found


@pytest.fixture
def run(tmp_path, home):
    started: list[Harness] = []

    def start(peers=None, before=None, **more) -> Harness:
        h = Harness(PLUGIN, peers=FRESH if peers is None else peers, home=home, setup=backend.setup, **more)
        if before is not None:
            before(h)  # the directory as the plugin first sees it
        started.append(h.start())
        return h

    yield start
    for h in reversed(started):
        h.stop()


def plugin_folder(root: Path, name: str, *, author: str = "ana", guide: dict | None = None, screens=(), **ficha):
    folder = root / name
    folder.mkdir(parents=True)
    manifest = {"api": 4, "name": name, "version": "1.2.3", "author": author,
                "start": {"runtime": "python", "args": ["-m", "ech0_plugin"]},
                "title": {"es": name.title(), "en": name.title()}, **ficha}
    (folder / "ech0.json").write_text(json.dumps(manifest))
    if guide is not None:
        (folder / "guide.json").write_text(json.dumps(guide, ensure_ascii=False))
    if screens:
        (folder / "connector.json").write_text(json.dumps({"format": 1, "screens": [{"name": s} for s in screens]}))
    return folder


def list_folders(h: Harness, *folders: Path, state: str = "ready") -> None:
    """Add each folder to the fake base's directory as a plugin the base found, in `state` (no endpoint needed: it
    need not run). Called again, it changes the states; a folder's entry keeps its fake peer's tables."""
    states = getattr(h, "folder_states", None)
    if states is None:
        states = h.folder_states = {}
        original = h.directory

        def directory(reader=None):
            found = original(reader)
            for entry in found["plugins"]:
                if entry["name"] in states:
                    folder, now = states[entry["name"]]
                    entry.update(dir=str(folder), version="1.2.3", state=now, root="home")
                    if now != "ready":
                        entry.update(endpoint=None, credential=None)
            return found

        h.directory = directory
    for folder in folders:
        states[folder.name] = (folder, state)
        h.add_peer(folder.name, {}, push=False)
    h.push()


# ── welcome.get and welcome.set ──────────────────────────────────────────────


def test_a_fresh_computer_sees_the_welcome_once(run, home):
    h = run()
    assert h.call(*GUIDE, "welcome.get") == {"shown": False, "reason": None, "guide": True}
    assert h.call(*GUIDE, "welcome.set") == {"shown": True, "reason": None}
    assert h.call(*GUIDE, "welcome.get") == {"shown": True, "reason": None, "guide": True}
    assert json.loads((home / ".core" / "welcome.json").read_text())["shown"] is True


@pytest.mark.parametrize("peer,answer", [
    ("nix.mcp@2", {"clients.last": {"name": "Claude", "at": "2026-12-01T00:00:00Z"}}),
    ("nix.agent@1", {"in_use": {"soul_written": True, "tools_saved": False}}),
    ("nix.agent@1", {"in_use": {"soul_written": False, "tools_saved": True}}),
    ("nix.memory@1", {"memories.list": [{"id": "s1", "tags": ["ech0"]}, {"id": "m1", "tags": []}]}),
])
def test_a_computer_in_use_never_sees_it(run, peer, answer):
    h = run(peers={**FRESH, peer: answer})
    assert h.call(*GUIDE, "welcome.get") == {"shown": True, "reason": "in_use", "guide": True}


def test_one_yes_is_enough_even_when_another_part_cannot_answer(run):
    h = run(peers={"nix.agent@1": {"in_use": {"soul_written": True, "tools_saved": False}}})
    assert h.call(*GUIDE, "welcome.get")["reason"] == "in_use"


def test_while_memoria_starts_it_is_not_decided_yet_and_then_it_is(run, home, tmp_path):
    peers = {k: v for k, v in FRESH.items() if k != "nix.memory@1"}
    memory = plugin_folder(tmp_path / "plugins", "memory")
    h = run(peers=peers, before=lambda h: list_folders(h, memory, state="starting"))
    with pytest.raises(Unavailable, match="not decided yet"):
        h.call(*GUIDE, "welcome.get")
    assert not (home / ".core" / "welcome.json").exists()
    h.add_peer("memory", {"nix.memory@1": FRESH["nix.memory@1"]}, push=False)
    list_folders(h, memory, state="ready")
    assert h.call(*GUIDE, "welcome.get") == {"shown": False, "reason": None, "guide": True}


def test_without_memoria_after_the_start_nothing_is_decided_in_this_run(run, home):
    h = run(peers={k: v for k, v in FRESH.items() if k != "nix.memory@1"})
    assert h.call(*GUIDE, "welcome.get") == {"shown": True, "reason": None, "guide": True}
    assert not (home / ".core" / "welcome.json").exists()


def test_starting_is_bounded(run, tmp_path, monkeypatch):
    h = run(peers={k: v for k, v in FRESH.items() if k != "nix.memory@1"})
    list_folders(h, plugin_folder(tmp_path / "plugins", "memory"), state="starting")
    monkeypatch.setattr(welcome_handler, "STARTING_MAX_S", 0.0)
    assert h.call(*GUIDE, "welcome.get") == {"shown": True, "reason": None, "guide": True}


@pytest.mark.parametrize("who,door", [("agent", "nix.mcp"), ("outside", "nix.entry")])
def test_only_the_person_or_a_plugin_marks_it_shown(run, home, who, door):
    h = run(peers={**FRESH, "nix.entry@1": {}})
    with pytest.raises(Refused):
        h.call(*GUIDE, "welcome.set", requester={"who": who, "via": "mcp"}, caller=peer_name(door))
    assert not (home / ".core" / "welcome.json").exists()
    assert h.call(*GUIDE, "welcome.set", requester={"who": "owner", "via": "panel", "click": True},
                  caller=peer_name("nix.entry"))["shown"] is True


def test_whose_word_is_believed(run, home):
    """SEAMS.md 14:52: `who: agent` is believed from any caller (it only lowers); `who: owner` from a plugin that is
    not the door is `who: plugin` unless the door confirms its proof (a plugin may write the flag either way)."""
    h = run(peers={**FRESH, "nix.entry@1": {"requester.check": lambda proof=None: {"requester": None}}})
    with pytest.raises(Refused):
        h.call(*GUIDE, "welcome.set", requester={"who": "agent", "via": "mcp"})
    assert h.call(*GUIDE, "welcome.set", requester={"who": "owner", "click": True, "proof": "unknown-proof-0123456789"})["shown"] is True


# ── packages.guide and guides.all ────────────────────────────────────────────


def test_ech0s_own_guide_and_one_plugins(run, tmp_path):
    h = run(peers={"nix.marketplace@1": {"plugins.list": {"plugins": [{"name": "notes", "origin": "local"}]}}})
    notes = plugin_folder(tmp_path / "plugins", "notes", guide={"format": 1, "steps": [STEP]},
                          tools=[{"name": "notes_save", "description": "Saves a note."}])
    bare = plugin_folder(tmp_path / "plugins", "bare", summary={"es": "Algo.", "en": "Something."})
    list_folders(h, notes, bare)
    core = h.call(*GUIDE, "packages.guide", {"name": "ech0"})
    assert core and all(set(s) >= {"title", "text", "place"} for s in core)
    assert h.call(*GUIDE, "packages.guide", {"name": "notes"}) == [{**STEP, "place": None}]
    assert h.call(*GUIDE, "packages.guide", {"name": "bare"}) is None
    assert h.call(*GUIDE, "packages.guide", {"name": "ghost"}) is None
    listed = h.call(*GUIDE, "guides.all")
    assert [g["name"] for g in listed] == ["ech0", "bare", "guide", "notes"]
    assert listed[0]["source"] == "core" and listed[0]["author"] == "nix"
    by = {g["name"]: g for g in listed}
    assert by["notes"]["source"] == "local" and by["notes"]["author"] == "ana" and by["notes"]["version"] == "1.2.3"
    assert by["notes"]["tools"] == [{"name": "notes_save", "description": "Saves a note."}]
    assert by["bare"]["steps"] is None and by["bare"]["summary"] == {"es": "Algo.", "en": "Something."}
    assert by["bare"]["source"] == "store"


def test_a_guide_that_does_not_pass_says_why(run, tmp_path):
    h = run(peers={})
    bad = plugin_folder(tmp_path / "plugins", "bad", guide={"format": 1, "steps": []})
    list_folders(h, bad)
    [entry] = [g for g in h.call(*GUIDE, "guides.all") if g["name"] == "bad"]
    assert entry["steps"] is None and "guide.schema.json" in entry["problem"]


def test_a_step_may_open_a_screen_only_its_plugin_holds(run, tmp_path):
    step = {**STEP, "place": "/v1/pins"}
    root = tmp_path / "plugins"
    pins = plugin_folder(root, "pins", guide={"format": 1, "steps": [step]}, screens=["pins"])
    house = plugin_folder(root, "house", author="nix", guide={"format": 1, "steps": [{**STEP, "place": "/v1/ajustes"}]})
    h = run(peers={})
    list_folders(h, pins, house)
    assert h.call(*GUIDE, "packages.guide", {"name": "pins"})[0]["place"] == "/v1/pins"
    assert h.call(*GUIDE, "packages.guide", {"name": "house"})[0]["place"] == "/v1/ajustes"
    # A second plugin declares the same screen: the name is held for nobody, and the step is refused.
    rival = plugin_folder(root, "rival", screens=["pins"])
    list_folders(h, pins, house, rival)
    assert h.call(*GUIDE, "packages.guide", {"name": "pins"}) is None


def test_a_file_outside_the_plugins_folder_is_never_read(run, tmp_path):
    secret = tmp_path / "secret.json"
    secret.write_text(json.dumps({"format": 1, "steps": [STEP]}))
    sneaky = plugin_folder(tmp_path / "plugins", "sneaky")
    (sneaky / "guide.json").symlink_to(secret)
    h = run(peers={})
    list_folders(h, sneaky)
    assert h.call(*GUIDE, "packages.guide", {"name": "sneaky"}) is None


# ── the two tools' words ─────────────────────────────────────────────────────


def test_the_fallback_tools_say_what_ech0_said():
    """The words, schema and annotations of app/welcome_fallback.py (0.35.0), kept as plain data."""
    core = pytest.importorskip("ech0.app.welcome_fallback")
    for mine, theirs in zip(welcome_tools.TOOLS, core.TOOLS, strict=True):
        theirs = theirs.model_dump(by_alias=True, exclude_none=True)
        assert mine["name"] == theirs["name"] and mine["description"] == theirs["description"]
        assert mine["input_schema"] == theirs["inputSchema"]
        assert mine["annotations"] == theirs["annotations"]
    assert welcome_tools.NONE == core.NONE


def test_live_as_its_own_process(tmp_path, home):
    with Harness(PLUGIN, peers=FRESH, home=home, mode="process", env={"PYTHONDONTWRITEBYTECODE": "1"}) as h:
        assert h.call(*GUIDE, "welcome.get") == {"shown": False, "reason": None, "guide": True}
        assert h.call(*GUIDE, "welcome.set")["shown"] is True
        assert h.call(*GUIDE, "packages.guide", {"name": "ech0"})
        assert h.call(*GUIDE, "guides.all")[0]["name"] == "ech0"
        assert {t["name"] for t in h.tools()} == {"welcome", "welcome_step", "guides"}
        assert h.call(*GUIDE, "journey.get")["status"] in ("new", "offered")


def test_before_the_first_directory_it_is_not_decided_yet(home):
    """At setup the base's first directory may not have arrived: nothing is known of the plugins it asks, so the
    welcome is «not decided yet» rather than undecided for the whole run (integration: the settle thread's first ask)."""
    from backend.adapters.plugin_folders import PluginFolders

    class NoDirectory:
        home = None

        def directory(self):
            return None

        def call(self, *a, **k):
            raise Unavailable("nobody yet")

        def requester(self):
            return None

    ctx = NoDirectory()
    ctx.home = home
    welcome = welcome_handler.Welcome(ctx, PluginFolders(ctx))
    with pytest.raises(Unavailable, match="not decided yet"):
        welcome.welcome_get()
    assert not (home / ".core" / "welcome.json").exists()


def test_the_card_contract_is_there_from_ready_while_the_journey_waits(run):
    """INTEGRATION I25: the runtime serves nix.cards@1 from the first set_card; the journey's first state may wait for
    its peers, so Guide says «no card» in setup and a plugin's `get` never hears «guide does not provide nix.cards»."""
    def slow_last():
        time.sleep(1.5)
        return None

    h = run(peers={**FRESH, "nix.mcp@2": {"clients.last": slow_last}})
    assert h.call("nix.cards", 1, "get") == {"card": None}

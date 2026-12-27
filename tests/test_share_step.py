"""«Compártelo en el Marketplace» (plan M2.5), the step after the practice plugin. Moved from 0.35.0's root
tests/test_share_step.py (it left with the core, uefi-build/cutover/TESTS.md): the lines Guide holds by itself, in
one process. The step explains and links only:
- the practice plugin is never suggested for publishing: the AI's step says to use no tool to prepare, send or
  publish anything, the practice plugin keeps its name, and never names plugin_publish or renaming;
- nothing is published, sent or opened without the person's click: Guide's code never names a publishing write, and
  the step's screen only links to fixed places;
- «No quiero publicar» is a decision: the step is done and nothing is listed as left.
The practice plugin made, installed by the click and used by the AI with plugin-maker and nix-mcp, end to end, is
the whole set's (scripts/e2e_set.py); here the make step is marked done as the screen would.
"""

from __future__ import annotations

import json
import re

import backend
from backend.domain import welcome_flag

from test_guide_one_process import FOLDER as GUIDE, SHOWN

SHARE = "share"
NAME = "my-greeting"  # the practice plugin's name in the AI's step


def _to_share(make_ctx):
    welcome_flag.forget_undecided()
    ctx = make_ctx(SHOWN)
    backend.setup(ctx)
    table = ctx.provided[("nix.guide", 1)]
    table["journey.start"]()
    for step in ("about", "plugins", "ai", "make"):
        table["journey.mark"](step=step, state="done")
    assert table["journey.get"]()["step"] == SHARE
    return ctx, table


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;:])\s+", text) if s]


def test_the_ai_reads_the_share_step_and_it_never_publishes_or_renames(make_ctx):
    ctx, _table = _to_share(make_ctx)
    step = ctx.tools["welcome"]["handler"]({})["step"]
    assert {k: step[k] for k in ("id", "title", "number", "of")} == {
        "id": SHARE, "title": "Share it in the Marketplace", "number": 5, "of": 6}
    script = json.dumps(step, ensure_ascii=False)
    assert script.replace("›", "").isascii()
    for word in ("Marketplace", "nix.cm", "creator", "the person's own step", "keeps its name"):
        assert word in script, word
    assert step["tools"].startswith("none: nothing is prepared, sent or published")
    assert step["done_with"] == {"action": "complete", "step": SHARE}
    assert "plugin_publish" not in script and "rename" not in script.lower()
    for line in step["explain"]:
        for sentence in _sentences(line):
            if NAME in sentence:
                assert sentence.startswith(f"{NAME} is practice"), sentence


def test_the_ai_walking_the_step_moves_on_and_writes_nothing(make_ctx):
    ctx, table = _to_share(make_ctx)
    before = len(ctx.calls)
    moved = ctx.tools["welcome_step"]["handler"]({"action": "complete", "step": SHARE})
    assert moved["step"]["id"] == "more"
    assert [s["state"] for s in table["journey.get"]()["steps"] if s["id"] == SHARE] == ["done"]
    # Walking the step writes nothing anywhere (no draft, no store, no publishing): only the make row's reads, and the
    # live channel's notice that the journey moved (a screen reads again; nothing is kept).
    asked = {(c[0], c[2]) for c in ctx.calls[before:]}
    assert asked <= {("nix.marketplace", "plugins.list"), ("nix.maker", "sources.list"), ("nix.mcp", "clients.last"),
                     ("nix.agent", "in_use"), ("nix.memory", "memories.list"), ("nix.account", "connections.list"),
                     ("nix.live", "push")}


def test_declining_is_a_decision_and_nothing_is_left(make_ctx):
    _ctx, table = _to_share(make_ctx)
    moved = table["journey.mark"](step=SHARE, state="done")  # «No quiero publicar»: what the screen sends
    assert moved["step"] == "more"
    assert [s for s in table["journey.get"]()["steps"] if s["state"] in ("skipped", "later")] == []
    table["journey.restart"]()
    assert table["journey.get"]()["step"] == "about"


def test_guides_code_never_names_a_publishing_write():
    """Guide only links to Marketplace › Publicar: it never publishes, registers a key or prepares a draft."""
    writes = ("publishing.publish", "publishing.register_key", "publishing.new_key", "marketplace.publish",
              "marketplace.connect", "marketplace.newKey", "connect_publishing", "plugin_publish")
    for path in sorted((GUIDE / "backend").rglob("*.py")) + [GUIDE / "ui" / "screen.js"]:
        text = path.read_text(encoding="utf-8")
        for word in writes:
            assert word not in text, f"{path.name}: {word}"


def test_the_share_step_screen_links_with_fixed_places_only():
    screen = (GUIDE / "ui" / "screen.js").read_text(encoding="utf-8")
    assert 'const PORTAL = "https://www.nix.cm/my/ech0";' in screen
    assert 'go("/v1/tienda#publicar")' in screen and "#publicar/" not in screen
    assert screen.count("window.open(") == 1 and 'window.open(PORTAL, "_blank", "noopener")' in screen


def test_the_words_are_the_plans():
    words = json.loads((GUIDE / "ui" / "i18n.json").read_text(encoding="utf-8"))
    es, en = words["es"], words["en"]
    assert (es["step.share"], en["step.share"]) == ("Compártelo en el Marketplace", "Share it in the Marketplace")
    assert es["share.lead"] == "En el Marketplace la gente encuentra plugins de NIX y de otros creadores."
    assert en["share.lead"] == "In the Marketplace people find plugins by NIX and by other creators."
    assert (es["share.nix"], en["share.nix"]) == ("Mira lo que hizo NIX", "See what NIX made")
    assert es["share.not_creator"] == "Para publicar, primero te haces creador en nix.cm y NIX lo aprueba."
    assert en["share.not_creator"] == "To publish, you become a creator first at nix.cm and NIX approves it."
    assert (es["share.become"], en["share.become"]) == ("Quiero ser creador", "I want to be a creator")
    assert (es["share.publish"], en["share.publish"]) == ("Publicar", "Publish")
    assert (es["share.decline"], en["share.decline"]) == ("No quiero publicar", "I don't want to publish")
    assert es["share.declined"] == "Cuando quieras, está en Marketplace › Publicar."
    assert en["share.declined"] == "Whenever you want, it's in Marketplace › Publish."
    assert not any("Mac" in v for v in (*es.values(), *en.values()))


def test_guides_own_guide_counts_six_steps():
    guide = json.loads((GUIDE / "guide.json").read_text(encoding="utf-8"))
    journey = next(s for s in guide["steps"] if s.get("place") == "/v1/guias#recorrido")
    assert journey["text"]["es"].startswith("Seis pasos cortos:")
    assert "cómo compartir en el Marketplace" in journey["text"]["es"]
    assert journey["text"]["en"].startswith("Six short steps:") and "how to share in the Marketplace" in journey["text"]["en"]
    assert "compartirlo" not in journey["text"]["es"] and "sharing it" not in journey["text"]["en"]

"""Areyto beside the chat (guide 2.3.0, Hector 31-dec-2026; four concepts since 2.3.1): its screen, `guias`, is a surface, so the AI lists it
(nix-ui's surface_list), opens it beside the chat (surface_open), moves to a key concept's page (its places) and opens
one plugin's guide by its name (the `abrir` action). The declaration is the plugin's own surfaces.json, read by nix-ui's
domain/surfaces.py; the matching of a name is its own slice (ui/features/surface). Beside the chat a row's tap draws
its page in the same place: the address of the page under it never changes."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
SURFACES = json.loads((PLUGIN / "surfaces.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((PLUGIN / "ech0.json").read_text(encoding="utf-8"))
WORDS = json.loads((PLUGIN / "ui" / "i18n.json").read_text(encoding="utf-8"))
SCREEN = (PLUGIN / "ui" / "screen.js").read_text(encoding="utf-8")
DOMAIN = PLUGIN / "ui" / "features" / "surface" / "domain.js"
HOME_DOMAIN = PLUGIN / "ui" / "features" / "home" / "domain.js"
NIX_UI_RULES = PLUGIN.parent / "nix-ui" / "backend" / "domain" / "surfaces.py"
NODE = shutil.which("node")
# The same address screen.js loads (with ?v=<version>), so each module is one instance, as in the app.
V = "?v=" + json.loads((PLUGIN / "ech0.json").read_text(encoding="utf-8"))["version"]
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed here")
CONCEPTS = ["core", "plugins", "store", "orbit"]
INTERNAL = ("nix-marketplace", "nix-ui", "nix-mcp", "plugin-maker", "nix.guide", "guide.json", "guias", "surface")


def _texts(value):
    if isinstance(value, dict):
        if set(value) == {"es", "en"} and all(isinstance(v, str) for v in value.values()):
            yield value
        else:
            for v in value.values():
                yield from _texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v)


def test_the_one_surface_is_areytos_placed_screen():
    assert list(SURFACES) == ["guias"]
    assert "guias" in MANIFEST["placement"]["screens"]
    spec = SURFACES["guias"]
    assert spec["title"] == {"es": "Areyto", "en": "Areyto"}
    assert spec["summary"]["es"] and spec["summary"]["en"]


def test_its_places_are_the_home_and_each_key_concept_named_as_the_home_names_it():
    places = SURFACES["guias"]["places"]
    assert places[0] == {"view": "", "label": {"es": "Areyto", "en": "Areyto"}}
    assert [p["view"] for p in places[1:]] == [f"concepto/{k}" for k in CONCEPTS]
    for p, k in zip(places[1:], CONCEPTS):
        assert p["label"] == {"es": WORDS["es"][f"concept.{k}.title"], "en": WORDS["en"][f"concept.{k}.title"]}
    assert "recorrido" not in {p["view"] for p in places}  # opening the journey starts it: a place changes nothing


def test_its_one_action_opens_a_plugins_guide_by_its_name_and_changes_nothing():
    actions = SURFACES["guias"]["actions"]
    assert [a["id"] for a in actions] == ["abrir"]
    abrir = actions[0]
    assert abrir["label"]["es"] == "Abrir la guía de un plugin"
    assert not abrir.get("changes")
    assert list(abrir["input"]) == ["nombre"] and abrir["input"]["nombre"]["type"] == "text"


def test_every_visible_word_fits_and_names_nothing_internal():
    for text in _texts(SURFACES):
        for lang in ("es", "en"):
            assert 0 < len(text[lang]) <= 120, text
            assert "Mac" not in text[lang] and not any(word in text[lang] for word in INTERNAL), text


@pytest.mark.skipif(not NIX_UI_RULES.is_file(), reason="nix-ui is not beside this plugin")
def test_nix_ui_reads_it_whole_as_a_surface():
    spec = importlib.util.spec_from_file_location("nix_ui_surface_rules", NIX_UI_RULES)
    rules = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rules)

    class Plugin:
        name, ready, ficha, surfaces = "guide", True, MANIFEST, SURFACES

        def placement(self):
            return MANIFEST["placement"]

    found = rules.of_plugin(Plugin())
    assert list(found) == ["guias"]
    guias = found["guias"]
    assert guias["title"] == {"es": "Areyto", "en": "Areyto"}
    assert len(guias["places"]) == 1 + len(CONCEPTS)
    assert [a["id"] for a in guias["actions"]] == ["abrir"] and guias["actions"][0]["input"]["nombre"]["type"] == "text"
    assert guias["summary"] == SURFACES["guias"]["summary"]


def _node(body: str):
    script = (f"Promise.all([import({json.dumps(DOMAIN.as_uri() + V)}), import({json.dumps(HOME_DOMAIN.as_uri() + V)})])"
              f".then(([d, h]) => {{ {body} }});")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


GUIDES = [{"name": "memory", "author": "nix", "title": {"es": "Memoria", "en": "Memory"}},
          {"name": "nix-marketplace", "author": "nix"},
          {"name": "acme-pins", "author": "acme", "source": "store", "title": {"es": "Pines Acme", "en": "Acme pins"}},
          {"name": "acme-notes", "author": "acme", "source": "store", "title": {"es": "Notas Acme", "en": "Acme notes"}}]
TITLES = "(g) => (g.title ? g.title.es : (g.name === 'nix-marketplace' ? 'Marketplace' : g.name))"


@needs_node
def test_a_guide_is_found_by_its_title_or_name_without_accents_or_capitals():
    got = _node(f"const g = {json.dumps(GUIDES)}; const t = {TITLES};"
                " const f = (n) => d.guideNamed(g, n, t);"
                " console.log(JSON.stringify([f('memoria'), f('MARKETPLACE'), f('acme-pins'), f('pines'), f('acme'), f('nada'), f('  ')]));")
    memory, store, pins, pins_part, several, none, empty = got
    assert memory == {"name": "memory", "title": "Memoria"}
    assert store == {"name": "nix-marketplace", "title": "Marketplace"}
    assert pins == {"name": "acme-pins", "title": "Pines Acme"}
    assert pins_part == {"name": "acme-pins", "title": "Pines Acme"}
    assert several == {"several": ["Pines Acme", "Notas Acme"]}
    assert none == {"none": True} and empty == {"none": True}


@needs_node
def test_accents_do_not_matter():
    got = _node("const g = [{name: 'guide', author: 'nix', title: {es: 'Guía rápida'}}];"
                " console.log(JSON.stringify(d.guideNamed(g, 'guia rapida', (x) => x.title.es)));")
    assert got == {"name": "guide", "title": "Guía rápida"}


@needs_node
def test_beside_the_chat_a_fragment_is_drawn_in_place_and_anything_else_navigates():
    got = _node("console.log(JSON.stringify([d.inPlace('#concepto/orbit', true), d.inPlace('#', true), d.inPlace('#memory', true),"
                " d.inPlace('/v1/tienda', true), d.inPlace('#memory', false), d.inPlace('', true), d.inPlace(null, true)]));")
    assert got == ["concepto/orbit", "", "memory", None, None, None, None]


def test_the_screen_registers_the_action_and_draws_in_place_beside_the_chat():
    assert 'feature("ui/features/surface/domain.js")' in SCREEN
    assert re.search(r'shell\.screen\("guias", \{[^}]*\bactions\b', SCREEN)
    assert "async abrir(" in SCREEN
    assert "frame.inSide" in SCREEN
    # Never the address of the page beside it: no location.hash nor history writes of its own.
    assert "location.hash =" not in SCREEN and "history.pushState" not in SCREEN and "location.reload" not in SCREEN

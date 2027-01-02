"""Areyto's home (guide 2.2.0, Hector 30-dec-2026): the Marketplace's hero card, then «Primeros pasos» (the journey's
steps, each with where it stands), «Conceptos clave» and «Plugins» (every installed plugin's guide), rows with a name
and ›. Its own feature modules (ui/features/home, ui/features/concepts), Graphite only; screen.js wires them. Only the
screen changed: the guide format, the data and the AI's tools stay as they were."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
HOME = PLUGIN / "ui" / "features" / "home"
CONCEPTS = PLUGIN / "ui" / "features" / "concepts"
SCREEN = (PLUGIN / "ui" / "screen.js").read_text(encoding="utf-8")
WORDS = json.loads((PLUGIN / "ui" / "i18n.json").read_text(encoding="utf-8"))
NODE = shutil.which("node")
# The same address screen.js loads (with ?v=<version>), so each module is one instance, as in the app.
V = "?v=" + json.loads((PLUGIN / "ech0.json").read_text(encoding="utf-8"))["version"]
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed here")
STEPS = ["about", "plugins", "ai", "make", "share", "more"]
KEYS = ["core", "plugins", "store", "orbit"]

# A small page: elements with their attributes, children and click listeners; nothing drawn. Words come from the real
# ui/i18n.json, in Spanish.
FAKE = """
class E { constructor(tag, attrs, kids) { this.tag = tag; this.attrs = attrs || {}; this.kids = kids.filter((k) => k !== null && k !== undefined); this.on = {}; }
  addEventListener(t, f) { this.on[t] = f; } replaceChildren(...k) { this.kids = k; } click() { (this.on.click || this.attrs.onclick || (() => {}))(); }
  text() { return this.kids.map((k) => (typeof k === "string" ? k : k.text())).join("|"); }
  find(f) { if (f(this)) return [this]; return this.kids.filter((k) => typeof k !== "string").flatMap((k) => k.find(f)); } }
const el = (tag, attrs, ...kids) => new E(tag, attrs, kids);
const T = WORDS;
const w = (key, values) => { let t = T.es[key]; if (t === undefined) throw new Error("no word " + key);
  for (const [k, v] of Object.entries(values || {})) t = t.split(`{${k}}`).join(String(v)); return t; };
const went = [];
const ports = { el, w, go: (to) => went.push(to), titleOf: (g) => (g.title ? g.title.es : g.name) };
"""


def _node(body: str):
    script = ("const WORDS = " + json.dumps(WORDS) + ";\n" + FAKE
              + f"Promise.all([import({json.dumps((HOME / 'domain.js').as_uri() + V)}), import({json.dumps((HOME / 'view.js').as_uri() + V)}),"
              f" import({json.dumps((CONCEPTS / 'view.js').as_uri() + V)})]).then(([d, v, c]) => {{ {body} }});")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


JOURNEY = {"status": "on", "step": "ai", "total": 6, "steps": [
    {"id": "about", "state": "done"}, {"id": "plugins", "state": "skipped"}, {"id": "ai", "state": "todo"},
    {"id": "make", "state": "later"}, {"id": "share", "state": "todo"}, {"id": "more", "state": "todo"}]}
GUIDES = [{"name": "mine", "author": "me", "source": "local", "steps": [{}]},
          {"name": "other", "author": "acme", "source": "store", "title": {"es": "Otro", "en": "Other"}},
          {"name": "memory", "author": "nix", "title": {"es": "Memoria", "en": "Memory"}, "steps": [{}, {}, {}]}]


def _home(journey=JOURNEY, permissions="null"):
    return _node(f'const holder = el("div", {{}}); v.drawHome(ports, holder, {{journey: {json.dumps(journey)}, guides: {json.dumps(GUIDES)}, steps: {json.dumps(STEPS)}, permissions: {permissions}}});'
                 ' const page = holder.kids[0];'
                 ' const sections = page.kids.slice(1);'
                 ' const rows = (s) => s.find((e) => e.tag === "gr-row").map((r) => [r.text(), r.attrs.status || null]);'
                 ' page.find((e) => e.tag === "gr-row" && e.attrs.interactive).forEach((r) => r.click());'
                 ' console.log(JSON.stringify({first: [page.kids[0].tag, page.kids[0].attrs.class, page.kids[0].text()],'
                 ' sections: sections.map((s) => [s.attrs["data-section"], s.kids[0].tag, s.kids[0].text()]),'
                 ' rows: sections.map(rows), went,'
                 ' buttons: page.find((e) => e.tag === "gr-button").length}));')


@needs_node
def test_the_home_is_the_hero_card_then_the_three_sections_in_hectors_order():
    got = _home()
    assert got["first"] == ["div", "g-areyto-card", "|Aprende a usar ECH0 y tus plugins"]
    assert got["sections"] == [["getting_started", "gr-section-title", "Primeros pasos"],
                               ["concepts", "gr-section-title", "Conceptos clave"],
                               ["plugins", "gr-section-title", "Plugins"]]


@needs_node
def test_each_section_is_one_card_whose_rows_are_flush_as_the_marketplaces():
    got = _node(f'const holder = el("div", {{}}); v.drawHome(ports, holder, {{journey: {json.dumps(JOURNEY)}, guides: {json.dumps(GUIDES)}, steps: {json.dumps(STEPS)}}});'
                ' const sections = holder.kids[0].kids.slice(1);'
                ' console.log(JSON.stringify(sections.map((s) => [s.kids[1].tag, s.kids[1].kids[0].tag,'
                ' s.find((e) => e.tag === "gr-row").every((r) => r.attrs.flush === true)])));')
    assert got == [["gr-card", "gr-stack", True]] * 3


@needs_node
def test_primeros_pasos_is_connect_your_ai_grant_permissions_and_first_goals():
    """guide 2.4.0 (Hector 2-jan-2027): no journey card, no «1 de 6», no «Seguir»; three rows in his order."""
    got = _home()
    assert got["rows"][0] == [["Conecta tu IA|Sigues aquí|›", None], ["Dar permisos|›", None], ["Primeros objetivos|›", None]]
    assert got["buttons"] == 0


@needs_node
def test_connect_your_ai_shows_done_as_before_and_permissions_show_done_only_when_known_given():
    done_ai = {**JOURNEY, "step": "share", "steps": [dict(s, state="done") if s["id"] == "ai" else s for s in JOURNEY["steps"]]}
    assert _home(done_ai, "true")["rows"][0][:2] == [["Conecta tu IA|›", "good"], ["Dar permisos|›", "good"]]
    assert _home(done_ai, "false")["rows"][0][1] == ["Dar permisos|›", None]


@needs_node
def test_first_goals_is_done_once_every_goal_is():
    all_done = {**JOURNEY, "status": "done", "step": None, "steps": [dict(s, state="done") for s in JOURNEY["steps"]]}
    assert _home(all_done)["rows"][0][2] == ["Primeros objetivos|›", "good"]


@needs_node
def test_each_row_opens_its_place():
    got = _home()
    assert got["went"] == ["#recorrido/ai", "/v1/accesos", "#objetivos", *(f"#concepto/{k}" for k in KEYS),
                           "#memory", "#other", "#mine"]


@needs_node
def test_first_goals_lists_the_journeys_goals_each_where_it_stands_and_opens_the_journey_on_it():
    got = _node(f'const holder = el("div", {{}}); v.drawGoals(ports, holder, {{journey: {json.dumps(JOURNEY)}, steps: {json.dumps(STEPS)}}});'
                ' const page = holder.kids[0]; const rows = page.find((e) => e.tag === "gr-row"); rows.forEach((r) => r.click());'
                ' console.log(JSON.stringify([page.kids[0].tag, rows.map((r) => [r.text(), r.attrs.status || null]), went,'
                ' page.find((e) => e.tag === "gr-hero").length]));')
    assert got[0] == "gr-card"
    assert got[1] == [["Haz tu primer plugin con tu IA|Para después|›", None], ["Compártelo en el Marketplace|›", None],
                      ["Sigue aprendiendo en Areyto|›", None]]
    assert got[2] == ["#recorrido/make", "#recorrido/share", "#recorrido/more"]
    assert got[3] == 0  # no hero added


@needs_node
def test_permissions_are_given_only_when_the_system_says_both_and_nothing_is_left_to_give_again():
    cases = [
        {"mac": True, "permisos": {"accessibility": True, "screen_recording": True}, "regrant": []},
        {"mac": True, "permisos": {"accessibility": True, "screen_recording": False}, "regrant": []},
        {"mac": True, "permisos": {"accessibility": True, "screen_recording": True}, "regrant": [{"id": "screen"}]},
        {"mac": True, "permisos": None},
        {"mac": False, "permisos": {"accessibility": True, "screen_recording": True}},
        None,
    ]
    got = _node(f'console.log(JSON.stringify({json.dumps(cases)}.map((c) => d.permissionsGiven(c))));')
    assert got == [True, False, False, None, None, None]


@needs_node
def test_the_concepts_are_four_rows_with_one_line_and_the_plugins_list_nix_first():
    rows = _home()["rows"]
    assert [r[0] for r in rows[1]] == [
        "Núcleo|La base de ECH0 en tu computadora.|›", "Plugins|Todo lo que ECH0 hace viene en plugins.|›",
        "Marketplace|La tienda de plugins de ECH0.|›",
        "Orbit|Tu ECH0 en todas tus computadoras.|›"]
    assert [r[0] for r in rows[2]] == ["Memoria|3 pasos|›", "Otro|Este plugin aún no trae guía|›", "mine|1 paso|›"]


@needs_node
def test_with_no_journey_read_getting_started_still_shows_its_rows_with_no_state():
    got = _node(f'const holder = el("div", {{}}); v.drawHome(ports, holder, {{journey: null, guides: [], steps: {json.dumps(STEPS)}}});'
                ' const page = holder.kids[0];'
                ' console.log(JSON.stringify([page.kids.map((k) => k.attrs["data-section"] || k.attrs.class),'
                ' page.kids[1].find((e) => e.tag === "gr-row").map((r) => [r.text(), r.attrs.status || null])]));')
    assert got == [["g-areyto-card", "getting_started", "concepts"],
                   [["Conecta tu IA|›", None], ["Dar permisos|›", None], ["Primeros objetivos|›", None]]]


@needs_node
def test_a_concept_opens_its_page_with_its_words():
    got = _node('const holder = el("div", {}); c.drawConcept(ports, holder, "orbit"); const page = holder.kids[0];'
                ' console.log(JSON.stringify([page.kids[0].tag, page.kids[0].attrs.heading, page.kids[0].attrs.lead, page.kids[1].text()]));')
    assert got[:3] == ["gr-hero", "Orbit", "Tu ECH0 en todas tus computadoras."]
    assert got[3].startswith("En Orbit ves cada computadora")


@needs_node
def test_the_views_of_the_fragment():
    got = _node(f'console.log(JSON.stringify([d.conceptOf("concepto/orbit"), d.conceptOf("concepto/nada"), d.conceptOf("orbit"),'
                f' d.stepOf("recorrido/make", {json.dumps(STEPS)}), d.stepOf("recorrido/nada", {json.dumps(STEPS)}), d.stepOf("recorrido", {json.dumps(STEPS)})]));')
    assert got == ["orbit", "", "", "make", "", ""]


def test_every_concept_and_section_has_both_languages_and_no_internal_names():
    es, en = WORDS["es"], WORDS["en"]
    keys = [f"home.{k}" for k in ("lead", "getting_started", "concepts", "plugins", "next", "skipped", "later",
                                  "permissions", "goals")]
    keys += [f"concept.{k}.{p}" for k in KEYS for p in ("title", "line", "text")]
    for key in keys:
        assert es.get(key) and en.get(key), key
    assert (es["home.getting_started"], en["home.getting_started"]) == ("Primeros pasos", "Getting started")
    assert (es["home.concepts"], en["home.concepts"]) == ("Conceptos clave", "Core concepts")
    assert (es["home.permissions"], en["home.permissions"]) == ("Dar permisos", "Grant permissions")
    assert (es["home.goals"], en["home.goals"]) == ("Primeros objetivos", "First goals")
    internal = ("nix-marketplace", "nix-ui", "nix-mcp", "plugin-maker", "nix.guide", "guide.json")
    for key in keys:
        for text in (es[key], en[key]):
            assert "Mac" not in text and not any(word in text for word in internal), key


def test_the_screen_wires_the_slices_and_loads_them_at_this_version():
    version = json.loads((PLUGIN / "ech0.json").read_text(encoding="utf-8"))["version"]
    assert f'const VERSION = "{version}";' in SCREEN
    for path in ("ui/features/home/domain.js", "ui/features/home/view.js", "ui/features/concepts/view.js"):
        assert f'feature("{path}")' in SCREEN and (PLUGIN / path).is_file()
    assert "listView" not in SCREEN  # the old list is the home now
    assert 'view === "objetivos"' in SCREEN and "goalsView" in SCREEN  # «Primeros objetivos»' own page (2.4.0)
    # The hero card is the Marketplace's: its gradient and its spacing; no name under the line (2.3.1).
    assert "linear-gradient(180deg, var(--backdrop-base, #000), var(--backdrop-arch, #7f735d))" in SCREEN
    assert "padding: 96px 24px" in SCREEN and "-name {" not in SCREEN

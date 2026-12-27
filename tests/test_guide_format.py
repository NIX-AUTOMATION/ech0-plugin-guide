"""The guide format (docs/marketplace/guide-format.md): guide.json at a package's root, 1 to 8 plain-text steps.

Ported from ECH0's core (contexts/packaging/domain/test_guide_format.py, 0.35.0) to Guía's copy of the reader
(domain/guide_format.py, domain/schema.py and assets/guide.schema.json)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.application.guides import schema as bundled_guide_schema
from backend.domain.guide_format import GuideRefused, read_guide

ROOT = Path(__file__).resolve().parents[3]


def _step(title="Qué hace", text="Guarda lo que importa.", **extra) -> dict:
    return {"title": {"es": title, "en": "What it does"}, "text": {"es": text, "en": "It keeps what matters."}, **extra}


def _guide(*steps) -> bytes:
    return json.dumps({"format": 1, "steps": list(steps) or [_step()]}).encode()


def _read(data: bytes, author: str = "ana") -> list[dict]:
    return read_guide(data, author, bundled_guide_schema())


def test_the_bundled_guide_schema_is_the_docs_schema_byte_for_byte():
    bundled = (Path(__file__).resolve().parents[1] / "backend" / "assets" / "guide.schema.json").read_bytes()
    docs = ROOT / "docs" / "marketplace" / "guide.schema.json"
    if not docs.is_file():  # the docs of API 3 are leaving the repository: then Guide's copy is the only one
        pytest.skip("no docs/marketplace/guide.schema.json in this checkout")
    assert bundled == docs.read_bytes()


def test_a_valid_guide_reads_as_its_steps():
    steps = _read(_guide(_step(place="#lista"), _step("Cómo usarlo", "Pídeselo a tu IA.\nEn una línea.")))
    assert [s["title"]["es"] for s in steps] == ["Qué hace", "Cómo usarlo"]
    assert steps[0]["place"] == "#lista" and steps[1]["place"] is None
    assert steps[1]["text"]["es"] == "Pídeselo a tu IA.\nEn una línea."


def test_a_missing_language_falls_back_to_the_other():
    one = {"title": {"es": "Solo español"}, "text": {"en": "Only English."}}
    steps = _read(_guide(one))
    assert steps[0]["title"] == {"es": "Solo español", "en": "Solo español"}
    assert steps[0]["text"] == {"es": "Only English.", "en": "Only English."}


@pytest.mark.parametrize("data, why", [
    (_guide(*[_step()] * 9), "steps"),
    (json.dumps({"format": 1, "steps": []}).encode(), "steps"),
    (_guide(_step(title="T" * 61)), "title"),
    (_guide(_step(text="t" * 401)), "text"),
    (_guide(_step(text="Mira <b>esto</b>")), "text"),
    (_guide(_step(text="Abre https://nix.cm")), "text"),
    (_guide(_step(text="Abre www.nix.cm")), "text"),
    (_guide(_step(title="Dos\nlíneas")), "title"),
    (_guide(_step(title="invisible​")), "title"),
    (_guide(_step(text="Café")), "NFC"),
    (_guide(_step(picture="guide/1.webp")), "picture"),
    (_guide(_step(place="ui/index.html")), "place"),
    (json.dumps({"format": 2, "steps": [_step()]}).encode(), "format"),
    (b"{not json", "JSON"),
    (b"\xff\xfe", "UTF-8"),
    (b"x" * (64 * 1024 + 1), "64 KiB"),
])
def test_a_guide_out_of_bounds_is_refused(data, why):
    with pytest.raises(GuideRefused, match=why):
        _read(data)


def test_a_shell_route_is_a_place_only_in_a_package_by_nix():
    route = _guide(_step(place="/v1/ajustes#conectar"))
    assert _read(route, "nix")[0]["place"] == "/v1/ajustes#conectar"
    with pytest.raises(GuideRefused, match="place"):
        _read(route, "ana")


# ── format 2 (spec core-connector v2 §3.7) ────────────────────────────────────────────────────────────────────────
def _guide2(*steps) -> bytes:
    return json.dumps({"format": 2, "steps": list(steps) or [_step()]}).encode()


def test_format_2_passes_kind_and_data_through_untouched():
    data = {"items": ["abrir", "escribir"], "n": 2, "nested": {"ok": True}}
    steps = read_guide(_guide2(_step(kind="acme.checklist", data=data), _step()), "acme", bundled_guide_schema(),
                       ech0="0.27.0")
    assert steps[0]["kind"] == "acme.checklist" and steps[0]["data"] == data
    assert "kind" not in steps[1] and "data" not in steps[1]


def test_format_1_reads_as_today_and_carries_no_kind():
    assert _read(_guide()) == [{"title": {"es": "Qué hace", "en": "What it does"},
                                "text": {"es": "Guarda lo que importa.", "en": "It keeps what matters."}, "place": None}]
    with pytest.raises(GuideRefused, match="guide.schema.json"):
        _read(_guide(_step(kind="acme.checklist")))
    with pytest.raises(GuideRefused, match="guide.schema.json"):
        _read(_guide(_step(data={})))


@pytest.mark.parametrize("ech0", [None, "0.26.2", "0.27", "x"])
def test_format_2_needs_ech0_0_27(ech0):
    with pytest.raises(GuideRefused, match="0.27.0"):
        read_guide(_guide2(), "acme", bundled_guide_schema(), ech0=ech0)


@pytest.mark.parametrize("step, why", [
    (_step(kind="acme.checklist", data={"t": "x" * 4097}), "4 KiB"),
    (_step(data={"a": 1}), "without a kind"),
    (_step(kind="Acme.x"), "guide.schema.json"),
    (_step(kind="nodot"), "guide.schema.json"),
    (_step(kind="acme.list", data=[1, 2]), "guide.schema.json"),
])
def test_format_2_bounds(step, why):
    with pytest.raises(GuideRefused, match=why):
        read_guide(_guide2(step), "acme", bundled_guide_schema(), ech0="0.27.0")


def test_a_declared_screen_is_a_place_for_any_package():
    route = _guide2(_step(place="/v1/pins#hoy"))
    assert read_guide(route, "acme", bundled_guide_schema(), screens=["pins"], ech0="0.27.0")[0]["place"] == \
        "/v1/pins#hoy"
    with pytest.raises(GuideRefused, match="place"):
        read_guide(route, "acme", bundled_guide_schema(), screens=["other"], ech0="0.27.0")
    with pytest.raises(GuideRefused, match="place"):
        read_guide(_guide(_step(place="/v1/ajustes")), "acme", bundled_guide_schema(), screens=["pins"])


def test_the_example_plugin_s_guide_is_format_2_and_opens_its_own_screen():
    folder = Path(__file__).resolve().parent / "vectors" / "acme-pins"  # examples/ API 3 copy, kept as a vector
    manifest = json.loads((folder / "ech0.json").read_text())
    screens = [s["name"] for s in json.loads((folder / "connector.json").read_text())["screens"]]
    steps = read_guide((folder / "guide.json").read_bytes(), manifest["author"], bundled_guide_schema(),
                       screens=screens, ech0=manifest["ech0"])
    assert steps[0]["place"] == "/v1/pins" and steps[0]["kind"] == "acme.checklist"

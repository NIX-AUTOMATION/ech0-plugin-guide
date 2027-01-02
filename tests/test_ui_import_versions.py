"""Every module of Areyto's screen is loaded with the plugin's version in its address (guide 2.4.1, 2-jan-2027).

screen.js imports its feature modules with `?v=<version>`; a static relative import inside them without that query let
the app's WebView reuse a module cached from an older version (2.4.0 opened with «Importing binding name 'AI_STEP' is
not found»). So every relative import under ui/ carries `?v=<version from ech0.json>`, the same address everywhere (one
instance per module), and screen.js' VERSION is ech0.json's version."""

from __future__ import annotations

import json
import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
UI = PLUGIN / "ui"
VERSION = json.loads((PLUGIN / "ech0.json").read_text(encoding="utf-8"))["version"]

# `import ... from "./x.js"`, `export ... from "../x.js"`, `import "./x.js"` and `import("./x.js")`.
RELATIVE = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)["'](\.{1,2}/[^"']+)["']""")


def _relative_imports():
    for path in sorted(UI.rglob("*.js")):
        for spec in RELATIVE.findall(path.read_text(encoding="utf-8")):
            yield path, spec


def test_screen_version_is_the_plugin_version():
    screen = (UI / "screen.js").read_text(encoding="utf-8")
    found = re.findall(r"""const VERSION = ["']([^"']+)["']""", screen)
    assert found == [VERSION], f"screen.js VERSION {found} != ech0.json {VERSION}"


def test_every_relative_import_carries_the_version():
    found = list(_relative_imports())
    assert found, "no relative imports found under ui/ (the pattern no longer matches)"
    bad = [f"{p.relative_to(PLUGIN)}: {s}" for p, s in found if not s.endswith(f"?v={VERSION}")]
    assert not bad, "relative imports without ?v=" + VERSION + ":\n" + "\n".join(bad)

"""The guides Guía reads: ECH0's own and every plugin's `guide.json`, checked by the guide format
(domain/guide_format.py), for the journey, the Guías screen and the store's descriptions.

Copied from ECH0's core (contexts/marketplace/application/guides.py, 0.35.0: `packages.guide` and `GET
/plugins/guides`), where the core read each installed package; now each plugin's files are read from its folder
(adapters/plugin_folders.py), and no plugin reads another plugin's code.

- `guide(name)`: one plugin's steps (or ECH0's, `CORE`), or None: no file, or one that does not pass.
- `guides()`: ECH0's first, then every plugin the base lists, by name, each with its author, version, where it comes
  from (`core`, `store`, `local`), its steps or None (with the reason when the file is there and does not pass), and
  what its `ech0.json` says (`title`, `summary`, `tools`), for a plugin that brings no guide. Plain text.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from ech0_plugin.platform import version as ech0_version

from ..adapters.plugin_folders import PluginFolders
from ..domain.guide_format import FILE as GUIDE_FILE
from ..domain.guide_format import GuideRefused, read_guide

CORE = "ech0"
HOUSE = "nix"
TEXT_MAX = 300
TOOLS_MAX = 64
MANIFEST_FILE = "ech0.json"
CONNECTOR_FILE = "connector.json"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
# ECH0's own screens: a plugin's guide never points one of these at itself (contexts/plugins CORE_SCREENS, 0.35.0).
CORE_SCREENS = frozenset({"plugins", "instalar", "emparejar", "entrar", "plugin", "rescate", "rescue"})


def schema() -> dict:
    """The guide format's schema ECH0 ships (docs/marketplace/guide.schema.json, copied into assets/)."""
    return json.loads((ASSETS / "guide.schema.json").read_text(encoding="utf-8"))


def _pair(raw: object) -> dict | None:
    """{es, en} when both are short strings, else None."""
    if not isinstance(raw, dict):
        return None
    es, en = raw.get("es"), raw.get("en")
    if not isinstance(es, str) or not isinstance(en, str) or not es.strip() or not en.strip() or \
            len(es) > TEXT_MAX or len(en) > TEXT_MAX:
        return None
    return {"es": es, "en": en}


def _json(data: bytes | None) -> dict | None:
    try:
        found = json.loads(data.decode("utf-8")) if data else None
    except (UnicodeDecodeError, ValueError):
        return None
    return found if isinstance(found, dict) else None


class Guides:
    """The guides over the directory's plugin folders. `origin(name)` says `local` for a plugin made on this computer
    (the store's record, asked of nix-marketplace), else anything."""

    def __init__(self, folders: PluginFolders, origin: Callable[[], dict[str, str]] = dict) -> None:
        self.folders = folders
        self.origins = origin

    def core_steps(self) -> list[dict]:
        return read_guide((ASSETS / "core.guide.json").read_bytes(), HOUSE, schema())

    def manifest(self, name: str) -> dict:
        return _json(self.folders.file(name, MANIFEST_FILE)) or {}

    def about(self, name: str, manifest: dict | None = None) -> dict:
        """What `name`'s ech0.json says: {title, summary, tools}. Nothing readable: Nones."""
        manifest = self.manifest(name) if manifest is None else manifest
        tools = []
        for tool in manifest.get("tools") if isinstance(manifest.get("tools"), list) else []:
            if isinstance(tool, dict) and isinstance(tool.get("name"), str) and isinstance(tool.get("description"), str):
                tools.append({"name": tool["name"][:TEXT_MAX], "description": tool["description"][:TEXT_MAX]})
            if len(tools) == TOOLS_MAX:
                break
        return {"title": _pair(manifest.get("title")), "summary": _pair(manifest.get("summary")), "tools": tools}

    def _screens(self, name: str) -> list[str]:
        """The screen names `name`'s connector.json declares (unchecked beyond their shape)."""
        connector = _json(self.folders.file(name, CONNECTOR_FILE)) or {}
        screens = connector.get("screens") if isinstance(connector.get("screens"), list) else []
        return [s["name"] for s in screens if isinstance(s, dict) and isinstance(s.get("name"), str)]

    def held(self, name: str) -> list[str]:
        """The screens `name` declares and holds here: never one of ECH0's own, nor one another plugin also declares
        (a name two declare is held for nobody)."""
        mine = self._screens(name)
        if not mine:
            return []
        others: set[str] = set()
        for other in self.folders.names():
            if other != name:
                others.update(self._screens(other))
        return [s for s in mine if s not in CORE_SCREENS and s not in others]

    def _source(self, name: str) -> str:
        try:
            origin = self.origins().get(name)
        except Exception:  # boundary: plugin — nix-marketplace; without it a plugin counts as the store's
            origin = None
        return "local" if origin == "local" else "store"

    def _read(self, name: str) -> dict | None:
        entry = self.folders.entry(name)
        if entry is None:
            return None
        manifest = self.manifest(name)
        if not manifest:
            return None  # a folder without a readable ech0.json is no plugin the base would list
        author = manifest.get("author") if isinstance(manifest.get("author"), str) else ""
        version = entry.get("version") if isinstance(entry.get("version"), str) else manifest.get("version")
        found: dict = {"name": name, "author": author, "version": version if isinstance(version, str) else "",
                       "source": self._source(name), "steps": None, **self.about(name, manifest)}
        data = self.folders.file(name, GUIDE_FILE)
        if data is not None:
            try:
                found["steps"] = read_guide(data, author, schema(), screens=self.held(name),
                                            ech0=manifest.get("ech0"))
            except GuideRefused as err:
                found["problem"] = str(err)[:300]
        return found

    def guide(self, name: object) -> list[dict] | None:
        """`packages.guide`: the steps of `name`'s guide, or None."""
        if name == CORE:
            return self.core_steps()
        if not isinstance(name, str):
            return None
        found = self._read(name)
        return found["steps"] if found else None

    def guides(self) -> list[dict]:
        """`guides.all`: ECH0's guide, then every plugin's, by name."""
        listed = [{"name": CORE, "author": HOUSE, "version": ech0_version.actual(), "source": "core",
                   "steps": self.core_steps(), "title": {"es": "ECH0", "en": "ECH0"}, "summary": None, "tools": []}]
        for name in self.folders.names():
            found = self._read(name)
            if found is not None:
                listed.append(found)
        return listed

"""Guía by NIX, a plugin of its own process under the base (base/spec/SPEC.md, API 4; it runs on
sdk/python/ech0_plugin): the first journey, its card on Inicio, the «Guías» screen in Ajustes, the welcome tools for
the AI, and since 2.0.0 what ECH0's core did for it: the welcome flag (`welcome.get`, `welcome.set`, which were
`ech0.system`'s), each plugin's guide (`packages.guide`, `ech0.marketplace`'s) and every guide (`guides.all`, the core's
`GET /plugins/guides`).

It serves nix.guide v1 (its connector.json) for ECH0's welcome screen, Home and Ajustes › Guías, its card as nix.cards
v1 and its tools and instruction line as nix.tools v1. It asks, each optional and bounded: nix-mcp (`nix.mcp@2`
`clients.last`), Agente (`nix.agent@1` `in_use`) and Memoria (`nix.memory@1` `memories.list`) for the welcome's «in
use» rule; Cuenta NIX (`nix.account@1` `connections.list`) whether an AI is connected; nix-marketplace
(`nix.marketplace@1` `plugins.list`) the installed plugins and their origin; plugin-maker (`nix.maker@1`
`sources.list`) what the AI made. It reads each plugin's guide.json, ech0.json and connector.json from the folder the
base's directory gives (adapters/plugin_folders.py), as data, and hears ToolCalled from the principal AI door.

Until 1.6.0 it ran inside ECH0, set up twice (the panel's process served the contract and the card, the MCP server's
the AI's side). Now one setup does both, over the same files it always kept: <home>/plugin-data/guide/journey.json
(adapters/journey_file.py) and <home>/.core/welcome.json (domain/welcome_flag.py). Its words are ui/i18n.json
(adapters/words.py).

The backend is a hexagon: domain/ (the rules, the card, the welcome flag, the guide format; pure), ports/, adapters/,
application/ and features/. This entry point wires them.
"""

from __future__ import annotations

from pathlib import Path

from ech0_plugin.platform import live

from .adapters import words
from .adapters.journey_file import JourneyFile
from .adapters.plugin_folders import PluginFolders
from .application.guides import Guides
from .features.ai_side.handler import AISide
from .features.journey.handler import Guide
from .features.welcome.handler import Welcome

GUIDE = ("nix.guide", 1)
MARKETPLACE = ("nix.marketplace", 1)
ORIGIN_WAIT_S = 3.0


def origins(ctx) -> dict[str, str]:
    """Each plugin's origin as nix-marketplace's record says it (local, store, ...); {} without it."""
    found = ctx.call(*MARKETPLACE, "plugins.list", {}, timeout=ORIGIN_WAIT_S) or {}
    rows = found.get("plugins") if isinstance(found, dict) else None
    return {r["name"]: str(r.get("origin")) for r in rows or [] if isinstance(r, dict) and isinstance(r.get("name"), str)}


def setup(ctx):
    texts = words.texts()
    folders = PluginFolders(ctx)
    guides = Guides(folders, lambda: origins(ctx))
    welcome = Welcome(ctx, folders)
    guide = Guide(ctx, JourneyFile(Path(ctx.data_dir)), texts, flag=welcome.welcome_get, guides=guides,
                  told=lambda kind: live.push(ctx, GUIDE[0], kind))
    side = AISide(ctx, guide, texts)
    guide.serve_card()
    ctx.provide(*GUIDE, {**guide.table(), **welcome.table(),
                         "packages.guide": lambda name=None: guides.guide(name),
                         "guides.all": guides.guides})
    ctx.on_stop(guide.stop)
    ctx.on_stop(side.stop)
    guide.begin()
    side.begin()
    ctx.log.info(f"guide {ctx.version} up")

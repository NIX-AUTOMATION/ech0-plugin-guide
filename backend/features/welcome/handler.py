"""`nix.guide` v1 welcome.get and welcome.set (what `ech0.system` answered in ECH0's core, app/system_contract.py
and app/http.py `_welcome_in_use`, 0.35.0), and the «in use» rule over the plugins that know each part of it.

The rule asks, each bounded: nix-mcp whether an AI client ever connected (`nix.mcp` v2 `clients.last`:
`{at, name}` or null; SEAMS.md 14:35), Agente whether a
Soul is written or tools made (`nix.agent` v1 `in_use`), Memoria for memories that are not the factory ones (`nix.memory`
v1 `memories.list`). Any yes is a yes. A plugin that is absent or does not answer makes the rule unable to tell
(`NotKnown`): while the base still starts plugins (bounded by STARTING_MAX_S after Guía started) welcome.get answers
`unavailable` («not decided yet»), and after that the welcome is not shown in this run and nothing is written.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from ech0_plugin import errors
from ech0_plugin.platform import door

from ...adapters.plugin_folders import PluginFolders
from ...domain import welcome_flag

ASK_S = 2.0
STARTING_MAX_S = 90.0
SEED_TAG = "ech0"  # Memoria's factory memories carry this tag: they are not the person's
NOT_FOR = frozenset({"agent", "outside"})


class Welcome:
    def __init__(self, ctx: Any, folders: PluginFolders, clock: Callable[[], float] = time.monotonic) -> None:
        self.ctx = ctx
        self.folders = folders
        self.clock = clock
        self.since = clock()

    def table(self) -> dict[str, Callable[..., object]]:
        return {"welcome.get": self.welcome_get, "welcome.set": self.welcome_set}

    # ── the «in use» rule ──────────────────────────────────────────────────────────────────────────────────────────
    def _ask(self, contract: str, version: int, operation: str, arguments: dict | None = None) -> Any:
        try:
            return self.ctx.call(contract, version, operation, arguments or {}, timeout=ASK_S)
        except Exception as err:  # boundary: plugin — absent or slow: this part is not known now
            raise welcome_flag.NotKnown(f"{contract} {operation}: {type(err).__name__}") from err

    def _client_connected(self) -> bool:
        """nix-mcp's `clients.last`: the last AI program that connected (`{at, name}`), or null for none ever."""
        found = self._ask("nix.mcp", 2, "clients.last")
        return isinstance(found, dict) and bool(found.get("at") or found.get("name"))

    def _agent(self) -> dict:
        found = self._ask("nix.agent", 1, "in_use")
        return found if isinstance(found, dict) else {}

    def _memories(self) -> int:
        rows = self._ask("nix.memory", 1, "memories.list", {"limit": 10})
        if not isinstance(rows, list):
            raise welcome_flag.NotKnown("nix.memory memories.list: not a list")
        return sum(1 for m in rows if isinstance(m, dict) and SEED_TAG not in (m.get("tags") or []))

    def in_use(self) -> bool:
        """Any part that says yes decides yes; otherwise a part that could not answer makes it NotKnown."""
        unknown: list[welcome_flag.NotKnown] = []

        def part(fn: Callable[[], Any]) -> Any:
            try:
                return fn()
            except welcome_flag.NotKnown as err:
                unknown.append(err)
                return None

        agent = part(self._agent) or {}
        if welcome_flag.in_use(lambda: bool(part(self._client_connected)),
                               lambda: agent.get("soul_written") is True,
                               lambda: agent.get("tools_saved") is True,
                               lambda: 0):
            return True
        if (part(self._memories) or 0) > 0:
            return True
        if unknown:
            raise unknown[0]
        return False

    def starting(self) -> bool:
        """Whether ECH0's plugins are still starting (bounded): the welcome then answers «not decided yet». Before the
        base's first directory nothing is known of them, so they count as starting."""
        if self.clock() - self.since >= STARTING_MAX_S:
            return False
        try:
            known = self.ctx.directory() is not None
        except Exception:  # noqa: BLE001 - boundary: no directory yet
            known = False
        return not known or self.folders.starting()

    # ── the operations ─────────────────────────────────────────────────────────────────────────────────────────────
    def welcome_get(self) -> dict:
        # `guide`: whether a plugin provides nix.guide now; it is this one, so the screen asks it the journey.
        try:
            found = welcome_flag.state(self.ctx.home, self.in_use, self.starting)
        except welcome_flag.NotKnown as err:
            raise errors.Unavailable(f"the welcome is not decided yet: ECH0's plugins are still starting ({err})") from err
        return {**found, "guide": True}

    def welcome_set(self) -> dict:
        requester = door.asked_by(self.ctx)
        if requester.get("who") in NOT_FOR:
            raise errors.Refused("esto solo lo decides tú, desde ECH0")
        try:
            return welcome_flag.mark_shown(self.ctx.home)
        except OSError as err:
            raise errors.Failed(f"no pude guardarlo: {err}") from err

"""Guide's side of nix.guide v1 (its connector.json): the journey kept in journey.json, its card on Inicio
(nix.cards v1), the check that the AI is connected, and the guides (application/guides.py, read here).

How the journey starts on this computer, decided once and then kept in journey.json:
1. journey.json is there: it is the journey.
2. The old welcome's bienvenida.json is in ECH0's home (0.23 and before): this computer already used ECH0, so the
   journey is offered («Nuevo: Guías»). The old file is read this one time and left where it is.
3. Otherwise the welcome flag, Guide's own since 2.0.0 (features/welcome: `welcome.get`, whose first read applies the
   «in use» rule over nix-mcp, Agente and Memoria): not shown yet → new (the welcome hands over with journey.start);
   shown → offered.
While the flag cannot be decided (ECH0's plugins still starting), nothing is decided or written: journey.get answers a
new journey, and a short wait in the background (`settle`) decides it as soon as it can, so Inicio's card shows with
nobody asking. Every check of another plugin takes «not here» (ech0_plugin.Unavailable, or any error) as an answer.

«Haz tu primer plugin con tu IA» (plan M2.4) is checked here from what the plugins that know it say:
nix-marketplace's `plugins.list` (the installed plugins with `local` and `installed_at`) and plugin-maker's
`sources.list` («Hechos con tu IA», the plugins the AI wrote on this computer), and the calls Guide's AI side kept in
journey.json as it heard ToolCalled (rules.make_view). The step is done by itself when it passes: on each journey.get,
and by a light watch of journey.json while the step waits, so it is done even with no screen open. Guide never
installs anything: «Instalar» is the person's click in the panel.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from ...domain import card as cards
from ...domain import rules
from ...ports.journey import JourneyStore
from ...ports.plugin_side import PluginSide

NAME = "guide"
ACCOUNT = ("nix.account", 1)  # connections.list: the AI programs connected to this computer
MARKETPLACE = ("nix.marketplace", 1)  # plugins.list: the installed plugins, local or not, and when
MAKER = ("nix.maker", 1)  # sources.list: «Hechos con tu IA»
ACCOUNT_WAIT_S, LIST_WAIT_S, SOURCES_WAIT_S = 15.0, 10.0, 5.0
CORE_GUIDE = "ech0"  # ECH0's own guide (packages.guide "ech0")
NAME_MAX = 64


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _home_of(data_dir: str) -> Path | None:
    """ECH0's home, from Guide's data folder <home>/plugin-data/guide."""
    folder = Path(data_dir)
    return folder.parent.parent if folder.parent.name == "plugin-data" else None


NO_MAKE = {"written": False, "installed": False, "used": False, "plugin": None, "install": None}


class Guide:
    def __init__(self, ctx: PluginSide, file: JourneyStore, texts: dict, flag=None, guides=None, clock=_now,
                 pause: float = 0.5, attempts: int = 240, told=None) -> None:
        """`file`: journey.json (adapters/journey_file.py); `texts`: the screen's words, {es, en} (adapters/words.py);
        `flag()`: the welcome flag (features/welcome `welcome_get`; raises while it cannot be decided); `guides`: the
        guides (application/guides.py `Guides`)."""
        self.ctx = ctx
        # `told(kind)`: the journey changed, said on the live channel (ports/events.py); the screen reads it again.
        self.told = told or (lambda kind: None)
        self.flag = flag
        self.guides = guides
        self.clock = clock
        self.pause = pause
        self.attempts = attempts
        self.file = file
        self.texts = texts
        self.home = _home_of(ctx.data_dir)
        self._finished_now = False  # the journey ended while this ECH0 runs: its card shows the finish
        self._card_now: object = ()  # what set_card got last (() before the first)
        self._card_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._watcher: threading.Thread | None = None

    # ── the contract's table ────────────────────────────────────────────────────────────────────────────────────
    def table(self) -> dict:
        return {
            "journey.get": self.journey_get,
            "journey.start": lambda: self._write(rules.start),
            "journey.mark": lambda step, state: self._write(lambda s, now: rules.mark(s, step, state, now)),
            "journey.skip_all": lambda: self._write(rules.skip_all),
            "journey.restart": lambda: self._write(rules.restart),
            "journey.hide": lambda: self._write(rules.hide),
            "guides.list": self.guides_list,
            "guides.get": self.guides_get,
        }

    # ── the state ───────────────────────────────────────────────────────────────────────────────────────────────
    def _old_welcome(self) -> object | None:
        if self.home is None:
            return None
        try:
            return json.loads((self.home / rules.OLD_WELCOME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _decide(self) -> dict | None:
        """A first state for this computer (steps 2 and 3 above), or None while the core's flag cannot be read."""
        now = self.clock()
        imported = rules.from_old_welcome(self._old_welcome(), now)
        if imported is not None:
            return imported
        if self.flag is None:
            return None
        try:
            flag = self.flag()
        except Exception:  # boundary: the welcome flag cannot be decided yet (its peers still starting)
            return None
        if not isinstance(flag, dict):
            return None
        if flag.get("shown") is False:
            return rules.fresh(rules.NEW, now)
        return rules.fresh(rules.OFFERED, now, reason=rules.IN_USE if flag.get("reason") == rules.IN_USE else None)

    def _state(self) -> tuple[dict, bool]:
        """(the state, whether it is decided and kept)."""
        def keep_or_decide(found):
            return None if rules.parse(found) is not None else self._decide()

        kept = rules.parse(self.file.read())
        if kept is None:
            self.file.change(keep_or_decide)
            kept = rules.parse(self.file.read())
        if kept is None:
            return rules.fresh(rules.NEW, self.clock()), False
        return kept, True

    def _write(self, change) -> dict:
        before: dict = {}

        def apply(found):
            state = rules.parse(found) or self._decide() or rules.fresh(rules.NEW, self.clock())
            before["status"] = state["status"]
            return change(state, self.clock())

        state = rules.parse(self.file.change(apply))
        self._after(before.get("status"), state)
        return rules.view(state)

    def _after(self, before: str | None, state: dict) -> None:
        if state["status"] == rules.DONE and before != rules.DONE:
            self._finished_now = True
        self._show_card(state)
        self.told("journey.changed")

    def serve_card(self) -> None:
        """No card yet, said at once: the runtime serves `nix.cards@1` from the first `set_card`, and the journey's
        first state may wait (its file, its peers), so the contract is there from ready (INTEGRATION I25)."""
        with self._card_lock:
            if self._card_now == ():
                self.ctx.set_card(None)
                self._card_now = None

    def _show_card(self, state: dict) -> None:
        wanted = cards.build(self.texts, state, self._finished_now)
        with self._card_lock:
            if wanted == self._card_now:
                return
            self.ctx.set_card(wanted)
            self._card_now = wanted

    # ── reads ───────────────────────────────────────────────────────────────────────────────────────────────────
    def _ai(self) -> dict:
        """Whether an AI is connected (nix.account connections.list), its name, and whether the list could not be
        read for want of internet (the router did not answer)."""
        try:
            found = self.ctx.call(*ACCOUNT, "connections.list", {}, timeout=ACCOUNT_WAIT_S)
        except Exception:  # boundary: plugin — Cuenta NIX; none: not known, so not connected
            return {"connected": False, "name": None, "offline": False}
        rows = found.get("conexiones") if isinstance(found, dict) else None
        rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        if rows:
            name = rows[0].get("client_name")
            return {"connected": True, "name": name[:60] if isinstance(name, str) and name.strip() else None,
                    "offline": False}
        return {"connected": False, "name": None, "offline": bool(isinstance(found, dict) and found.get("router_error"))}

    def _installed(self) -> list:
        """nix-marketplace's plugins.list rows, or [] when it cannot say."""
        try:
            found = self.ctx.call(*MARKETPLACE, "plugins.list", {}, timeout=LIST_WAIT_S) or {}
        except Exception:  # boundary: plugin — the Marketplace; not here: no row ticks, the step never blocks
            return []
        rows = found.get("plugins") if isinstance(found, dict) else None
        return rows if isinstance(rows, list) else []

    def _workspace(self) -> list:
        """«Hechos con tu IA» as make_view reads it ({name, prepared, installed}), from plugin-maker's sources.list
        ({name, version, title, installed, waiting}): a source is written (prepared); it is installed when its
        version is placed and none waits for the person's click. [] when plugin-maker cannot say."""
        try:
            found = self.ctx.call(*MAKER, "sources.list", {}, timeout=SOURCES_WAIT_S) or {}
        except Exception:  # boundary: plugin — the plugin maker; not here: no row ticks, the step never blocks
            return []
        rows = found.get("sources") if isinstance(found, dict) else None
        return [{"name": r["name"], "prepared": True, "installed": r.get("installed") is True and not r.get("waiting")}
                for r in rows or [] if isinstance(r, dict) and isinstance(r.get("name"), str)]

    def _make(self, state: dict) -> dict:
        """The make step's rows (rules.make_view); none when the Marketplace and the maker cannot say."""
        return rules.make_view(state, self._installed(), self._workspace())

    def _made(self, state: dict) -> dict:
        """The make check passed: the step is done (once), and the card follows."""
        before = state["status"]
        state = rules.parse(self.file.change(lambda found: rules.made(rules.parse(found) or state, self.clock())))
        self._after(before, state)
        return state

    def check_make(self) -> None:
        """The watch's look: while the step waits and a call was kept, check it (no screen needs to be open)."""
        state = rules.parse(self.file.read())
        if (state is None or state["status"] != rules.ON or state["steps"][rules.MAKE]["state"] != rules.TODO
                or not state.get("calls")):
            return
        if self._make(state)["used"]:
            self._made(state)

    def journey_get(self) -> dict:
        state, kept = self._state()
        ai = self._ai()
        if kept and ai["connected"] and state["steps"]["ai"]["state"] != rules.DONE_STEP:
            before = state["status"]
            state = rules.parse(self.file.change(lambda found: rules.ai_connected(rules.parse(found) or state,
                                                                                  self.clock())))
            self._after(before, state)
        elif kept:
            self._show_card(state)
        make = self._make(state) if kept else dict(NO_MAKE)
        if kept and make["used"] and state["steps"][rules.MAKE]["state"] == rules.TODO:
            state = self._made(state)
        return {**rules.view(state), "ai": ai, "make": make}

    def _guide(self, name: str) -> list | None:
        if self.guides is None:
            return None
        try:
            steps = self.guides.guide(name)
        except Exception as err:  # boundary: a plugin's own files; one that cannot be read has no guide
            self.ctx.log.warning(f"the guide of {name[:64]} was not read: {type(err).__name__}")
            return None
        return steps if isinstance(steps, list) else None

    def guides_get(self, name: object) -> dict:
        if not isinstance(name, str) or not name or len(name) > NAME_MAX:
            raise ValueError("guides.get takes a plugin's name")
        return {"name": name, "steps": self._guide(name)}

    def guides_list(self) -> list[dict]:
        """ECH0's guide, Guide's own, then every plugin the base lists (by name), each with its number of steps."""
        names = [CORE_GUIDE, NAME]
        try:
            rows = self.guides.folders.names() if self.guides is not None else []
        except Exception:  # boundary: the directory not there yet: no rows
            rows = []
        for n in rows:
            if isinstance(n, str) and n not in names and len(n) <= NAME_MAX:
                names.append(n)
        return [{"name": n, "steps": len(self._guide(n) or [])} for n in names]

    # ── the start and the stop ──────────────────────────────────────────────────────────────────────────────────
    def begin(self) -> None:
        """At setup: a kept journey shows its card at once; one not decided yet is decided in the background. The make
        step's watch starts either way."""
        self._watcher = threading.Thread(target=self._watch, name="ech0-guide-make-watch", daemon=True)
        self._watcher.start()
        kept = rules.parse(self.file.read())
        if kept is not None:
            self._show_card(kept)
            return
        self._thread = threading.Thread(target=self.settle, name="ech0-guide-settle", daemon=True)
        self._thread.start()

    def _stamp(self) -> object:
        try:
            found = self.file.path.stat()
            return (found.st_mtime_ns, found.st_size)
        except OSError:
            return None

    def _watch(self) -> None:
        """journey.json changes when Guide's AI side keeps a call: the make check looks again (a stat each pause)."""
        seen = None
        while not self._stop.wait(self.pause):
            stamp = self._stamp()
            if stamp == seen:
                continue
            seen = stamp
            self.told("journey.changed")  # the AI side kept a call: the screen reads the journey again
            try:
                self.check_make()
            except Exception as err:  # boundary: plugin — its calls into ECH0's contracts; the next change tries again
                self.ctx.log.warning(f"the first plugin's step was not checked: {type(err).__name__}")

    def settle(self) -> None:
        for _ in range(self.attempts):
            if self._stop.is_set():
                return
            try:
                state, kept = self._state()
                if kept:
                    self._show_card(state)
                    return
            except Exception as err:  # boundary: plugin — its calls into ECH0's contracts; try again in a moment
                self.ctx.log.warning(f"the journey is not decided yet: {type(err).__name__}")
            if self._stop.wait(self.pause):
                return

    def stop(self) -> None:
        self._stop.set()
        for thread in (self._thread, self._watcher):
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=5)

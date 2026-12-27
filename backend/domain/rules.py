"""The first journey's rules, pure over the state dict that journey.json keeps (the plan's journey, version 1).

Steps (ECH0 0.25): about, plugins, ai, make («Haz tu primer plugin con tu IA», plan M2.4), share («Compártelo en el
Marketplace», plan M2.5: it explains and links, and is done on «Seguir» or «No quiero publicar»), more. Each is todo,
done, skipped or later. A journey kept before a step existed gets it to do (parse). The journey's status is one of:

- new: nobody started it yet (a fresh computer, before the welcome);
- on: on its way (the welcome's «Empezar», «Seguir» in Guías, or any step marked);
- done: no step is left to do (a step left for later still lets it end; «Sigue aprendiendo» lists it);
- skipped: «Saltar todo»;
- hidden: «Ocultar» or «Ahora no» on Inicio's card (the steps are kept);
- offered: someone who already used ECH0 (the core's «in use» rule, or the old welcome's file): the one-time
  «Nuevo: Guías» card, never the journey.

Times are ISO strings the caller passes in, so nothing here reads the clock.

The make check (`make_view`): the step is done by itself once a plugin made on this computer (the local store's, signed
with this computer's local author key: packages.list's `local`) was installed after the journey started, and one of
its tools answered the AI without an error after that. Guide's AI side keeps each such call as it hears it
(`record_call`): the plugin's name, the tool's name, ok and the time, never the arguments, only while the step waits,
and only the last few.
"""

from __future__ import annotations

import copy
import re
from datetime import datetime

FORMAT = 1
STEPS = ("about", "plugins", "ai", "make", "share", "more")
MAKE = "make"
SHARE = "share"
PRACTICE = "my-greeting"  # the plugin the journey's card asks the AI for; any plugin made with the AI counts
CALLS_MAX = 8
PLUGIN_NAME = re.compile(r"^[a-z][a-z0-9-]{1,38}[a-z0-9]\Z")  # ech0.schema.json's name rule
TOOL_MAX = 120

TODO, DONE_STEP, SKIPPED_STEP, LATER = "todo", "done", "skipped", "later"
STEP_STATES = (TODO, DONE_STEP, SKIPPED_STEP, LATER)
MARKS = (DONE_STEP, SKIPPED_STEP, LATER)  # what journey.mark may set

NEW, ON, DONE, SKIPPED, HIDDEN, OFFERED = "new", "on", "done", "skipped", "hidden", "offered"
STATUSES = (NEW, ON, DONE, SKIPPED, HIDDEN, OFFERED)

IN_USE = "in_use"
OLD_WELCOME = "bienvenida.json"


def fresh(status: str, now: str, reason: str | None = None) -> dict:
    """A new state with every step to do."""
    if status not in STATUSES:
        raise ValueError(f"no status {status!r}")
    return {"format": FORMAT, "status": status, "reason": reason, "steps": {s: {"state": TODO, "at": None} for s in STEPS},
            "created_at": now, "started_at": now if status == ON else None, "ended_at": None}


def parse(data: object) -> dict | None:
    """The state as journey.json holds it, checked; None when it is not one (then it is decided again)."""
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("status") not in STATUSES:
        return None
    steps = data.get("steps")
    if not isinstance(steps, dict):
        return None
    out = {"format": FORMAT, "status": data["status"], "reason": IN_USE if data.get("reason") == IN_USE else None,
           "steps": {}, "created_at": _time(data.get("created_at")), "started_at": _time(data.get("started_at")),
           "ended_at": _time(data.get("ended_at"))}
    for step in STEPS:
        found = steps.get(step)
        state = found.get("state") if isinstance(found, dict) else None
        out["steps"][step] = ({"state": state, "at": _time(found.get("at"))} if state in STEP_STATES
                              else {"state": TODO, "at": None})
    if isinstance(data.get("imported"), dict):
        out["imported"] = dict(data["imported"])
    calls = [_call(c) for c in data.get("calls")] if isinstance(data.get("calls"), list) else []
    if any(calls):
        out["calls"] = [c for c in calls if c][-CALLS_MAX:]
    return out


def _tool_of(plugin: object, tool: object) -> bool:
    """Whether `tool` is a tool name of the plugin `plugin`, as the AI sees it: «<plugin with _ for ->__<tool>»."""
    if not isinstance(plugin, str) or not PLUGIN_NAME.match(plugin) or "--" in plugin:
        return False
    prefix = plugin.replace("-", "_") + "__"
    return isinstance(tool, str) and tool.startswith(prefix) and len(prefix) < len(tool) <= TOOL_MAX


def _call(found: object) -> dict | None:
    """One kept call, exactly its four keys, or None when it is not one."""
    if not isinstance(found, dict) or found.get("ok") is not True or _time(found.get("at")) is None:
        return None
    if not _tool_of(found.get("plugin"), found.get("tool")):
        return None
    return {"plugin": found["plugin"], "tool": found["tool"], "ok": True, "at": found["at"]}


def _time(value: object) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= 40 else None


def current(state: dict) -> str | None:
    """The step that comes now: the first one still to do; None when none is."""
    return next((s for s in STEPS if state["steps"][s]["state"] == TODO), None)


def resolved(state: dict) -> int:
    return sum(1 for s in STEPS if state["steps"][s]["state"] != TODO)


def left(state: dict) -> list[dict]:
    """The steps skipped or left for later, which «Sigue aprendiendo en Guías» offers again."""
    return [{"id": s, "state": state["steps"][s]["state"]} for s in STEPS
            if state["steps"][s]["state"] in (SKIPPED_STEP, LATER)]


def view(state: dict) -> dict:
    """journey.get's answer (without the live checks the service adds)."""
    out = {"status": state["status"], "step": current(state),
           "steps": [{"id": s, "state": state["steps"][s]["state"], "at": state["steps"][s]["at"]} for s in STEPS],
           "done": resolved(state), "total": len(STEPS)}
    if state.get("reason") == IN_USE:
        out["reason"] = IN_USE
    return out


def _copy(state: dict) -> dict:
    return copy.deepcopy(state)


def _end_if_nothing_left(state: dict, now: str) -> dict:
    if current(state) is None and state["status"] in (NEW, ON, OFFERED, HIDDEN):
        state["status"] = DONE
        state["ended_at"] = now
    return state


def start(state: dict, now: str) -> dict:
    """The welcome's «Empezar», or «Seguir» in Guías: on, where it was left. A journey that ended with nothing left
    to do (after «Saltar todo») begins again; a finished one stays finished («Volver a empezar» is restart)."""
    s = _copy(state)
    if s["status"] == DONE:
        return s
    if current(s) is None:
        return restart(s, now)
    if s["status"] != ON:
        s["status"] = ON
        s["started_at"] = s["started_at"] or now
        s["ended_at"] = None
    return s


def mark(state: dict, step: object, how: object, now: str) -> dict:
    """One step done, skipped or left for later. Marking one turns the journey on; with nothing left it is done."""
    if step not in STEPS:
        raise ValueError(f"the journey has no step {str(step)[:40]!r}: it has {', '.join(STEPS)}")
    if how not in MARKS:
        raise ValueError(f"a step is marked {', '.join(MARKS)}, not {str(how)[:40]!r}")
    s = _copy(state)
    s["steps"][step] = {"state": how, "at": now}
    if s["status"] in (NEW, OFFERED, HIDDEN, SKIPPED):
        s["status"] = ON
        s["started_at"] = s["started_at"] or now
        s["ended_at"] = None
    return _end_if_nothing_left(s, now)


def skip_all(state: dict, now: str) -> dict:
    """«Saltar todo»: what was left is skipped; what was done stays done."""
    s = _copy(state)
    for step in STEPS:
        if s["steps"][step]["state"] == TODO:
            s["steps"][step] = {"state": SKIPPED_STEP, "at": now}
    s["status"] = SKIPPED
    s["ended_at"] = now
    return s


def restart(state: dict, now: str) -> dict:
    """«Volver a empezar»: every step to do again, on."""
    s = _copy(state)
    s["steps"] = {step: {"state": TODO, "at": None} for step in STEPS}
    s.pop("calls", None)
    s["status"] = ON
    s["started_at"] = now
    s["ended_at"] = None
    return s


def hide(state: dict, now: str) -> dict:
    """«Ocultar» / «Ahora no» / «Cerrar» on Inicio's card: no card; the steps are kept for Guías."""
    s = _copy(state)
    s["status"] = HIDDEN
    s["hidden_at"] = now
    return s


def ai_connected(state: dict, now: str) -> dict:
    """An AI is connected (ech0.account connections.list is not empty): the ai step is done, whatever it was."""
    if state["steps"]["ai"]["state"] == DONE_STEP:
        return state
    s = _copy(state)
    s["steps"]["ai"] = {"state": DONE_STEP, "at": now}
    if s["status"] == ON:
        return _end_if_nothing_left(s, now)
    return s


def record_call(state: dict, plugin: object, tool: object, now: str) -> dict | None:
    """Guide heard (ToolCalled) a tool of `plugin` answer the AI without an error: kept while the journey is on and
    its make step waits (the last CALLS_MAX). None when there is nothing to keep, so nothing is written."""
    if state["status"] != ON or state["steps"][MAKE]["state"] != TODO or not _tool_of(plugin, tool):
        return None
    s = _copy(state)
    s["calls"] = (s.get("calls") or [])[-(CALLS_MAX - 1):] + [{"plugin": plugin, "tool": tool, "ok": True, "at": now}]
    return s


def _epoch(value: object) -> float | None:
    try:
        return datetime.fromisoformat(value).timestamp() if isinstance(value, str) else None
    except ValueError:
        return None


def make_view(state: dict, plugins: object, workspace: object) -> dict:
    """The make step's three rows from what is really there: `plugins` as nix.marketplace plugins.list lists the
    installed ones (name, local, installed_at), `workspace` «Hechos con tu IA» (name, prepared, installed; from
    nix.maker sources.list).

    - written: a plugin of the local store is ready (plugin_install_local prepared it), or one is already installed;
    - installed: a plugin made on this computer was installed after the journey started;
    - used: a tool of that plugin answered the AI after it was installed;
    - plugin: the one the rows speak of; install: the one «Instalar» installs (the practice plugin first)."""
    rows = [p for p in plugins if isinstance(p, dict)] if isinstance(plugins, list) else []
    folders = [w for w in workspace if isinstance(w, dict)] if isinstance(workspace, list) else []
    started = _epoch(state.get("started_at"))
    after = [] if started is None else [
        p for p in rows if p.get("local") is True and isinstance(p.get("installed_at"), int)
        and not isinstance(p.get("installed_at"), bool) and p["installed_at"] >= int(started)]
    after.sort(key=lambda p: p["installed_at"])
    used = None
    for call in state.get("calls") or []:
        at = _epoch(call.get("at"))
        found = next((p for p in after if p.get("name") == call.get("plugin")), None)
        if found is not None and at is not None and int(at) >= found["installed_at"]:
            used = found["name"]
    ready = [w.get("name") for w in folders if w.get("prepared") is True and w.get("installed") is not True
             and isinstance(w.get("name"), str)]
    install = PRACTICE if PRACTICE in ready else (ready[0] if ready else None)
    plugin = used or (after[-1]["name"] if after else install)
    return {"written": bool(after) or any(w.get("prepared") is True for w in folders), "installed": bool(after),
            "used": used is not None, "plugin": plugin, "install": None if after else install}


def made(state: dict, now: str) -> dict:
    """The make check passed: the make step is done, whatever it was (the journey ends if nothing is left)."""
    if state["steps"][MAKE]["state"] == DONE_STEP:
        return state
    s = _copy(state)
    s["steps"][MAKE] = {"state": DONE_STEP, "at": now}
    if s["status"] == ON:
        return _end_if_nothing_left(s, now)
    return s


def from_old_welcome(old: object, now: str) -> dict | None:
    """The one-time import of the old welcome's file (bienvenida.json, ECH0 0.23 and before). Its steps (agent,
    memory, artifact…) are not this journey's: what it says is that this computer already used ECH0, so it becomes
    the «Nuevo: Guías» card (offered, in use), never the journey. None when it is not a state."""
    if not isinstance(old, dict):
        return None
    s = fresh(OFFERED, now, reason=IN_USE)
    why = old.get("motivo")
    s["imported"] = {"file": OLD_WELCOME, "finished": bool(old.get("terminada")),
                     "why": why if isinstance(why, str) and len(why) <= 40 else None}
    return s

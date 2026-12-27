"""Guide's side for the AI (plan M2.3), served as nix.tools v1 (sdk/python/ech0_plugin): the AI walks the same first
journey the screen shows, through the same journey.json, so the chat and the screen never disagree.

- `welcome`: where the person is (the journey's status, the step that comes now) and that step as data: what it is
  about, what the person does and which call completes it (Guide 1.6.0: no script for the AI to follow).
- `welcome_step`: complete, skip or leave for later the step that comes now, or skip the whole journey. The screen's
  next look shows it (it reads journey.get every few seconds while it is open).
- `guides`: the guides ECH0 read (its own and each plugin's), in Spanish and English, for when the person asks what a
  plugin does or how to use it.
- One line in the AI's instructions while the journey is on, kept up to date by a light watch of journey.json.
- «Haz tu primer plugin con tu IA» (plan M2.4): it hears ToolCalled (the event nix-mcp sends every plugin whose ficha
  lists it) and, while that step waits, keeps in journey.json each call of a plugin's tool that answered without an
  error: the plugin's name, the tool's name, ok and the time, never the arguments. The journey's side decides from it
  whether the step is done (Guide.check_make).

These keep the names the AI already knows: its ficha's privileges.tools (kernel/privileges.py). The script never
renames a plugin the person made and never publishes anything: that is always the person's own step in ECH0."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path

from ...domain import rules
from ...ports.plugin_side import PluginSide

NAME_MAX = 64

TOOLS = {
    "welcome": {
        "description": (
            "ECH0's first journey: where the person is in it. Returns the journey's status "
            "(new, on, done, skipped, hidden, offered, or none when no journey runs on this computer), the current "
            "step with its number, what it is about, what the person does and which welcome_step call completes it."
        ),
        "input_schema": {"type": "object", "properties": {}},
        "annotations": {"title": "ECH0 welcome", "readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
    },
    "welcome_step": {
        "description": (
            "Moves ECH0's first journey forward; the screen on the computer moves with it. action complete (with "
            "the current `step`) marks it done; skip skips it; later leaves it for later; skip_all ends the "
            "journey at once."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["complete", "skip", "later", "skip_all"]},
                "step": {"type": "string", "description": "The current step's id, from `welcome`."},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
        "annotations": {"title": "Advance the ECH0 welcome", "readOnlyHint": False, "destructiveHint": False,
                        "idempotentHint": False, "openWorldHint": False},
    },
    "guides": {
        "description": (
            "The guides of ECH0 and of each plugin: what it does and how to use it, in Spanish and English. "
            "Without `name`, the list of guides; with `name` (a plugin's name, or ech0 for ECH0 itself), that "
            "guide's steps."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "maxLength": NAME_MAX,
                                    "description": "A plugin's name, or ech0 for ECH0 itself."}},
            "additionalProperties": False,
        },
        "annotations": {"title": "ECH0 guides", "readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
    },
}

ACTIONS = {"complete": rules.DONE_STEP, "skip": rules.SKIPPED_STEP, "later": rules.LATER}

# What `welcome` answers for the step that comes now: data, never a script for the AI to follow (MCP plan of
# 6-dec-2026, section 6). `explain`: what the step is about; `person_does`: the person's own clicks; `done_with`: the
# `welcome_step` call that completes it; `later_with`, when there is one, the call that leaves it for later.
WAY = {"by": "conversation", "pace": "one step at a time", "questions": "yes/no", "language": "the person's",
       "skip": "the person can skip a step or the whole journey at any moment (welcome_step skip or skip_all)"}

STEPS = {
    "about": {"explain": ["ECH0 and the person's things live on their computer.",
                          "Their AI connects to ECH0 and gains memory, tools and a place to create.",
                          "Everything ECH0 does comes in plugins the person chooses, and they can make their own."],
              "done_with": {"action": "complete", "step": "about"}},
    "plugins": {"explain": ["NIX's plugins come with ECH0, already work and update from the Marketplace.",
                            "The screen shows each one with its version, and Update when a new version is ready."],
                "person_does": ["Installing, updating or removing a plugin: their own click in ECH0."],
                "done_with": {"action": "complete", "step": "plugins"}},
    "ai": {"explain": ["The AI is connected to ECH0, so this step is done."],
           "done_with": {"action": "complete", "step": "ai"}},
    "make": {"explain": ["A plugin gives ECH0 something new to do: the AI writes it and the person installs it."],
             "example": {"plugin": "my-greeting", "tool": "greet", "does": "greets the person by their name",
                         "made_with": ["plugin_create", "plugin_write", "plugin_install_local"],
                         "guide": "guide.json says in Spanish and English what it does and how to use it",
                         "then_runs": "my_greeting__greet"},
             "person_does": ["Install (Instalar) on this step's screen in ECH0; the AI never installs it.",
                             "A new chat when my_greeting__greet does not show up yet."],
             "done_with": "by itself once the plugin's tool answers; welcome shows it",
             "later_with": {"action": "later", "step": "make",
                            "when": "ECH0's screen says plugins cannot run on this computer yet"}},
    "share": {"explain": ["In ECH0's Marketplace people find plugins by NIX and by other creators; this step's screen "
                          "shows what NIX made.",
                          "Publishing is the person's own step: they become a creator at nix.cm, where NIX approves "
                          "them, then publish from ECH0, Marketplace › Publish (Publicar).",
                          "my-greeting is practice: it keeps its name and stays on their computer."],
              "tools": "none: nothing is prepared, sent or published for the Marketplace in this step",
              "done_with": {"action": "complete", "step": "share"}},
    "more": {"explain": ["Every plugin brings its own guide, in ECH0 under Settings › Areyto; the guides tool reads "
                         "any of them."],
             "done_with": {"action": "complete", "step": "more"}, "ends_journey": True},
}

NOT_ON = {
    rules.NEW: {"offer": True, "note": "The person has not started the journey; ECH0's welcome screen offers it. "
                                       "Completing or skipping the step below starts it."},
    rules.SKIPPED: {"offer": False, "note": "The person skipped the journey. It waits in ECH0 under Ajustes › Areyto "
                                           "(Settings › Areyto); completing a step here starts it again."},
    rules.HIDDEN: {"offer": False, "note": "The person hid the journey's card. It waits in ECH0 under Ajustes › Areyto "
                                          "(Settings › Areyto)."},
    rules.OFFERED: {"offer": False, "note": "The person used ECH0 before the journey existed, so it is not offered. "
                                            "It waits in ECH0 under Ajustes › Areyto (Settings › Areyto)."},
}

FINISHED = {"offer": False, "note": "The journey is finished; the guides tool reads what each plugin does."}

LINE = ("The person is on ECH0's first journey (step {n} of {total}: {title}); `welcome` gives that step.")

NOT_DECIDED = "ECH0 is still starting on this computer; welcome answers in a moment."


def _titles(texts: dict) -> dict:
    """The steps' English titles, from the words the screen shows (ui/i18n.json)."""
    words = texts["en"]
    return {step: words.get(f"step.{step}", step) for step in rules.STEPS}


def _refused(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}


class AISide:
    """The tools and the line, over Guide's own journey (features/journey: Guide, which also serves nix.guide in the
    panel), handed in by the entry point."""

    def __init__(self, ctx: PluginSide, guide, texts: dict, pause: float = 2.0) -> None:
        self.ctx = ctx
        self.guide = guide
        self.pause = pause
        self._titles = _titles(texts)
        self._line: tuple[str | None, object] = (None, None)  # (the text, its undo)
        self._line_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._seen: object = None

    def begin(self) -> None:
        for name, handler in (("welcome", self.welcome), ("welcome_step", self.welcome_step),
                              ("guides", self.guides)):
            tool = TOOLS[name]
            try:
                # NIX's reviewed package keeps the name the AI knows, and with it its title and hints.
                self.ctx.add_tool(name, tool["description"], tool["input_schema"], handler,
                                  read_only=tool["annotations"]["readOnlyHint"], annotations=tool["annotations"])
            except ValueError:
                # Any other copy (one made on this computer): its annotations are ECH0's own, it says read_only.
                self.ctx.add_tool(name, tool["description"], tool["input_schema"], handler,
                                  read_only=tool["annotations"]["readOnlyHint"])
        self.ctx.on_event("ToolCalled", self.heard)
        self.refresh()
        self._thread = threading.Thread(target=self._watch, name="ech0-guide-ai-line", daemon=True)
        self._thread.start()

    def heard(self, event) -> None:
        """A tool answered the AI (ToolCalled: its payload {name, ok, duration_ms, at}; SEAMS.md 14:33). Believed only
        from the principal provider of nix.mcp@2 (14:33): anything else is dropped without a word. A plugin's tool
        (`<plugin>__<tool>`) that answered without an error is kept for the make check while that step waits; nothing
        else is, and never the arguments."""
        publisher = self.ctx.caller()
        if publisher is None or publisher != self.ctx.principal("nix.mcp", 2):
            return
        read = event.get if isinstance(event, dict) else lambda key, default=None: getattr(event, key, default)
        name, ok, at = read("name"), read("ok", False), read("at")
        self.ctx.log.info(f"ToolCalled heard: {str(name)[:120]} ok={ok is True}")
        if ok is not True or not isinstance(name, str) or "__" not in name:
            return
        plugin = name.split("__", 1)[0].replace("_", "-")
        when = (datetime.fromtimestamp(at, timezone.utc).isoformat(timespec="seconds")
                if isinstance(at, (int, float)) else self.guide.clock())

        def keep(found):
            state = rules.parse(found)
            return rules.record_call(state, plugin, name, when) if state is not None else None

        self.guide.file.change(keep)

    # ── what the AI reads ───────────────────────────────────────────────────────────────────────────────────────
    def _answer(self, state: dict) -> dict:
        view = rules.view(state)
        out: dict = {"status": view["status"], "steps": [{"id": s["id"], "state": s["state"]} for s in view["steps"]]}
        step = view["step"]
        if step is not None and view["status"] in (rules.ON, rules.NEW):
            out["step"] = {"id": step, "title": self._titles[step], "number": rules.STEPS.index(step) + 1,
                           "of": len(rules.STEPS)}
        if view["status"] == rules.ON and step is not None:
            out["way"] = WAY
            out["step"] = {**out["step"], **STEPS[step]}
        elif view["status"] in NOT_ON:
            out.update(NOT_ON[view["status"]])
            if "step" in out:
                out["step"] = {**out["step"], **STEPS[out["step"]["id"]]}
        else:
            out.update(FINISHED)
        return out

    def welcome(self, _arguments: dict) -> dict:
        state, _kept = self.guide._state()
        self.refresh(state)
        return self._answer(state)

    def welcome_step(self, arguments: dict) -> dict:
        state, kept = self.guide._state()
        if not kept:
            return _refused(NOT_DECIDED)
        action = arguments.get("action")
        if action == "skip_all":
            self.guide._write(rules.skip_all)
        else:
            now = rules.current(state)
            if now is None:
                return _refused(f"No step of the journey is left to do (it is {state['status']}).")
            if arguments.get("step") != now:
                return _refused(f"The current step is `{now}`, not the one given.")
            how = ACTIONS[action]
            # Marked only if it is still the step that comes now (the person may have moved on the screen meanwhile).
            self.guide._write(lambda s, at: rules.mark(s, now, how, at) if rules.current(s) == now else s)
        state, _kept = self.guide._state()
        self.refresh(state)
        return self._answer(state)

    def guides(self, arguments: dict) -> dict:
        name = arguments.get("name")
        if name is None:
            return {"guides": self.guide.guides_list()}
        return self.guide.guides_get(name)

    # ── the line in the AI's instructions ───────────────────────────────────────────────────────────────────────
    def _wanted(self, state: dict) -> str | None:
        step = rules.current(state)
        if state["status"] != rules.ON or step is None:
            return None
        return LINE.format(n=rules.STEPS.index(step) + 1, total=len(rules.STEPS), title=self._titles[step])

    def refresh(self, state: dict | None = None) -> None:
        """The line as the journey is now: added while it is on (with its step), taken away otherwise."""
        if state is None:
            state = rules.parse(self.guide.file.read())
        wanted = self._wanted(state) if state is not None else None
        with self._line_lock:
            text, undo = self._line
            if wanted == text:
                return
            if undo is not None:
                undo()
            self._line = (wanted, self.ctx.add_instructions(wanted) if wanted else None)

    def _stamp(self) -> object:
        try:
            found = Path(self.guide.file.path).stat()
            return (found.st_mtime_ns, found.st_size)
        except OSError:
            return None

    def _watch(self) -> None:
        """journey.json changes when the person moves on the screen: the line follows."""
        while not self._stop.wait(self.pause):
            stamp = self._stamp()
            if stamp == self._seen:
                continue
            self._seen = stamp
            try:
                self.refresh()
            except Exception as err:  # boundary: plugin — its calls into ECH0's contracts; the next look tries again, n
                self.ctx.log.warning(f"the journey's line was not refreshed: {type(err).__name__}")

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=5)

"""`welcome` and `welcome_step` as ECH0 named them when no journey runs: their words and the answer
`{"status": "none"}`.

Copied from ECH0's core (app/welcome_fallback.py, 0.35.0), where the MCP server listed the two tools while Guía did
not run, with the same definition as Guía's own, and answered that there is no journey on this computer. Guía keeps
the words here, as plain data (no MCP library), and answers `none` itself when its journey cannot be read. A host
that lists the two tools while no Guía runs (nix-mcp) copies them from here; a test keeps them equal to Guía's.
"""

from __future__ import annotations

WELCOME, STEP = "welcome", "welcome_step"
NAMES = (WELCOME, STEP)
NONE = {"status": "none"}

TOOLS = (
    {
        "name": WELCOME,
        "description": (
            "ECH0's first journey: where the person is in it. Returns the journey's status "
            "(new, on, done, skipped, hidden, offered, or none when no journey runs on this computer), the current "
            "step with its number, what it is about, what the person does and which welcome_step call completes it."
        ),
        "input_schema": {"type": "object", "properties": {}},
        "annotations": {"title": "ECH0 welcome", "readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": STEP,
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
)

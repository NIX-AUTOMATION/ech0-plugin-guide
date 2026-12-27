"""The words Guide's screen shows (ui/i18n.json), read once: the card and the AI's step titles use the same ones."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

TEXTS = Path(__file__).resolve().parents[2] / "ui" / "i18n.json"


@lru_cache(maxsize=1)
def texts() -> dict:
    data = json.loads(TEXTS.read_text(encoding="utf-8"))
    return {"es": data["es"], "en": data["en"]}

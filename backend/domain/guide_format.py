"""The guide format (docs/marketplace/guide-format.md): `guide.json` at a package's root, a file and not a key of
`ech0.json`, so older ECH0 versions and the store's manifest rules never see it.

`read_guide` is what ECH0 shows of it: the schema (guide.schema.json, the validator ECH0 ships), then the rules the
schema cannot say (Unicode NFC; a shell route as `place` only in a package by author `nix` or for a screen the package
declares in its connector.json; format 2 only for a package that needs ECH0 0.27.0 or later, and a step's `data` at
most 4 KiB), then each step with both languages (a missing one falls back to the other), `place` or None, and in
format 2 its `kind` and `data` when it carries them, untouched (spec core-connector v2 §3.7). Anything else is `GuideRefused`, and the person
sees the package's own description instead. Pure: the caller reads the bytes from the plugin's folder.

Copied from ECH0's core (contexts/packaging/domain/guide.py, 0.35.0): Guía reads every plugin's guide.json now.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterable, Mapping

from .schema import Validator

FILE = "guide.json"
MAX_BYTES = 64 * 1024
# The author whose packages may point a step at one of the shell's own screens (/v1/…): NIX, the house.
HOUSE = "nix"
LANGS = ("es", "en")
# Format 2 (spec core-connector v2 §3.7): a step may carry `kind` and `data`, for packages that need ECH0 0.27.0 or later.
FORMAT_2_ECH0 = (0, 27, 0)
DATA_MAX = 4 * 1024


class GuideRefused(ValueError):
    """The file is not a guide ECH0 shows: the message says why, for the author."""


def _texts(texts: Mapping) -> dict[str, str]:
    """Both languages: one that is missing is the other one's text."""
    es, en = texts.get("es"), texts.get("en")
    return {"es": es if es is not None else en, "en": en if en is not None else es}


def _release(text: object) -> tuple[int, ...] | None:
    parts = text.split(".") if isinstance(text, str) else []
    return tuple(int(p) for p in parts) if len(parts) == 3 and all(p.isdigit() for p in parts) else None


def read_guide(data: bytes, author: str, schema: Mapping, screens: Iterable[str] = (),
               ech0: object = None) -> list[dict]:
    """The steps of a guide.json, each {title{es,en}, text{es,en}, place or None} (and, in format 2, `kind` and
    `data` when the step carries them). `screens` are the screen names the package declares in its connector.json
    (a step may open `/v1/<one of them>`), `ech0` its manifest's `ech0` (a format 2 guide needs 0.27.0 or later).
    Raises GuideRefused."""
    if len(data) > MAX_BYTES:
        raise GuideRefused(f"{FILE} is larger than 64 KiB")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as err:
        raise GuideRefused(f"{FILE} is not UTF-8") from err
    try:
        guide = json.loads(text)
    except ValueError as err:
        raise GuideRefused(f"{FILE} is not JSON: {err}") from err
    problem = Validator(schema).error(guide)
    if problem:
        raise GuideRefused(f"{FILE} does not pass guide.schema.json: {problem}")
    if guide["format"] == 2 and ((_release(ech0) or (0,)) < FORMAT_2_ECH0):
        raise GuideRefused(f"a {FILE} of format 2 is for a package that needs ECH0 0.27.0 or later "
                           "(set \"ech0\" in ech0.json)")
    declared = {s for s in screens if isinstance(s, str)}
    steps = []
    for i, step in enumerate(guide["steps"], 1):
        for field in ("title", "text"):
            for lang, value in step[field].items():
                if unicodedata.normalize("NFC", value) != value:
                    raise GuideRefused(f"step {i}'s {field} ({lang}) is not in Unicode NFC")
        place = step.get("place")
        if place is not None and place.startswith("/v1/") and author != HOUSE and \
                place[len("/v1/"):].split("#", 1)[0] not in declared:
            raise GuideRefused(f"step {i}'s place is one of ECH0's own screens, which only a package by {HOUSE} "
                               "or one that declares that screen in its connector.json names")
        read = {"title": _texts(step["title"]), "text": _texts(step["text"]), "place": place}
        if "data" in step and "kind" not in step:
            raise GuideRefused(f"step {i} carries data without a kind")
        if "data" in step and len(json.dumps(step["data"], ensure_ascii=False, separators=(",", ":"))
                                  .encode("utf-8")) > DATA_MAX:
            raise GuideRefused(f"step {i}'s data is larger than 4 KiB")
        for key in ("kind", "data"):
            if key in step:
                read[key] = step[key]
        steps.append(read)
    return steps

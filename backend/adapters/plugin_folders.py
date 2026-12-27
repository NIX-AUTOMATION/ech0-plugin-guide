"""Every plugin's own files, read from its folder as the base's directory gives it (`dir`).

In ECH0's core the guides were read from the install records (contexts/plugins `package_file`); in API 4 each plugin
is a folder the base lists, so Guía reads a plugin's guide.json, ech0.json and connector.json there, as data: a file
larger than MAX_BYTES, one that is not a regular file or one whose path leaves the folder (a link) is not read.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

MAX_BYTES = 256 * 1024
# The states of a plugin the base found and may run: anything else (invalid, unsupported, shadowed) is no plugin here.
LISTED = frozenset({"starting", "ready", "stopped", "failed", "held"})


class PluginFolders:
    """The plugins of the directory `ctx` holds now, and their files."""

    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx

    def _entries(self) -> dict[str, dict]:
        directory = self.ctx.directory() or {}
        found: dict[str, dict] = {}
        for entry in directory.get("plugins") or []:
            if not isinstance(entry, dict) or entry.get("state") not in LISTED:
                continue
            name, folder = entry.get("name"), entry.get("dir")
            if isinstance(name, str) and name and isinstance(folder, str) and folder:
                found[name] = entry
        return found

    def names(self) -> list[str]:
        return sorted(self._entries())

    def entry(self, name: str) -> dict | None:
        return self._entries().get(name)

    def file(self, name: str, rel: str) -> bytes | None:
        """The file `rel` of plugin `name`, or None (no such plugin, no such file, or one that is not read)."""
        entry = self.entry(name)
        if entry is None:
            return None
        return read_inside(Path(entry["dir"]), rel)

    def starting(self) -> bool:
        """Whether a plugin of the directory is still on its way up (starting, or failed and tried again)."""
        directory = self.ctx.directory() or {}
        return any(isinstance(e, dict) and e.get("state") in ("starting", "failed") for e in directory.get("plugins") or [])


def read_inside(folder: Path, rel: str) -> bytes | None:
    """`folder/rel` as bytes when it is a regular file inside `folder` (links resolved) of at most MAX_BYTES."""
    try:
        root = folder.resolve(strict=True)
        target = (root / rel).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if root not in target.parents or not target.is_file():
        return None
    try:
        if os.path.getsize(target) > MAX_BYTES:
            return None
        return target.read_bytes()
    except OSError:
        return None

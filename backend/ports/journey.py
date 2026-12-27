"""journey.json (adapters/journey_file.py): read, and changed under its lock."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol


class JourneyStore(Protocol):
    path: Path

    def read(self) -> object | None: ...

    def change(self, fn: Callable[[object | None], dict | None]) -> dict | None: ...

"""journey.json in Guide's own data folder (<home>/plugin-data/guide/): read, and changed only under a file lock
with an atomic write (a temporary file in the same folder, then a rename), so Guide's threads (and an older Guide
that ran inside ECH0, on the same file) never see half a file or lose a write. Standard library only: a plugin's
backend travels on its own."""

from __future__ import annotations

import json
import os
import secrets
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

FILE = "journey.json"
LOCK = "journey.lock"


@contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    with open(path, "a") as handle:
        if os.name == "nt":  # pragma: no cover - Windows
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class JourneyFile:
    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / FILE
        self._lock = threading.Lock()

    def read(self) -> object | None:
        """What the file holds, or None when there is none or it cannot be read."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _write(self, data: dict) -> None:
        tmp = self.folder / f"{FILE}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def change(self, fn: Callable[[object | None], dict | None]) -> dict | None:
        """`fn(what the file holds now)` under the lock; what it returns (a dict) is written. None writes nothing."""
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self._lock, _file_lock(self.folder / LOCK):
            new = fn(self.read())
            if new is not None:
                self._write(new)
            return new

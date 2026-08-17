"""Short, path-scoped queues for file-backed stores.

The application intentionally keeps network work outside these queues. Only a
single read/modify/write transaction for the same backing file may run at once;
unrelated files continue in parallel.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
from threading import RLock
import time
from typing import Iterator


class FileOperationQueue:
    def __init__(self) -> None:
        # A fixed stripe table avoids lock-registry churn while retaining
        # parallelism for unrelated files. The same normalized path always
        # maps to the same re-entrant queue.
        self._stripes = tuple(RLock() for _ in range(64))

    @contextmanager
    def acquire(self, path: str | Path) -> Iterator[None]:
        # Do not call Path.resolve(): on Windows its canonical result can
        # change while an atomically replaced target briefly does not exist.
        key = os.path.normcase(os.path.abspath(os.fspath(path)))
        operation_lock = self._stripes[hash(key) % len(self._stripes)]
        with operation_lock:
            yield


file_operation_queue = FileOperationQueue()


def atomic_replace(source: str | Path, target: str | Path, attempts: int = 8) -> None:
    """Replace a file atomically, tolerating brief Windows scanner/indexer locks."""
    for attempt in range(attempts):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.005 * (2 ** attempt))


def read_text_with_retry(path: str | Path, *, encoding: str = "utf-8", attempts: int = 8) -> str:
    """Read through brief Windows file locks without treating them as empty data."""
    for attempt in range(attempts):
        try:
            return Path(path).read_text(encoding=encoding)
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.005 * (2 ** attempt))
    raise RuntimeError("unreachable")

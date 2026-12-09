"""Cross-process lock built on exclusive file creation (no fcntl/msvcrt needed).

O_CREAT | O_EXCL is atomic on local filesystems on Windows and Linux. A lock older
than ``stale_after_s`` is treated as abandoned (for example after a crash) and taken over.
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

from owasp_hunting_mcp.exceptions import IndexLockedError


@contextlib.contextmanager
def exclusive_lock(
    path: Path, timeout_s: float = 30.0, stale_after_s: float = 900.0, poll_s: float = 0.1
) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if _is_stale(path, stale_after_s):
                with contextlib.suppress(OSError):
                    path.unlink()
                continue
            if time.monotonic() >= deadline:
                raise IndexLockedError(
                    "Another process is building the index. Try again shortly."
                ) from None
            time.sleep(poll_s)
            continue
        break
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"pid": os.getpid(), "created": time.time()}, fh)
        yield
    finally:
        with contextlib.suppress(OSError):
            path.unlink()


def _is_stale(path: Path, stale_after_s: float) -> bool:
    try:
        age = time.time() - path.stat().st_mtime
    except OSError:
        return False
    return age > stale_after_s

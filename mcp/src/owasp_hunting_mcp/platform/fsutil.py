"""Atomic file writes and replacement that tolerate Windows sharing violations."""

from __future__ import annotations

import contextlib
import os
import shutil
import tempfile
import time
from pathlib import Path

REPLACE_ATTEMPTS = 20
REPLACE_DELAY_S = 0.05


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write to a temp file in the same directory, fsync, then rename over ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        replace_with_retry(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def replace_with_retry(src: Path, dst: Path) -> None:
    """os.replace is atomic on both platforms, but Windows raises PermissionError while
    another process holds ``dst`` open. Retry briefly before giving up."""
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            src.replace(dst)
            return
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(REPLACE_DELAY_S)


def remove_tree_best_effort(path: Path) -> bool:
    """Delete a directory; on Windows a file may still be open, so failures are tolerated."""
    try:
        shutil.rmtree(path)
        return True
    except FileNotFoundError:
        return True
    except OSError:
        return False

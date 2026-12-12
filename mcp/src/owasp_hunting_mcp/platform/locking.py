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
from typing import Any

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
    """A lock is abandoned when its owner process has exited, or when it is older than the limit.

    The owner PID is written at creation. If the file is unreadable (a crash between create and
    write), only the age rule applies.
    """
    try:
        age = time.time() - path.stat().st_mtime
    except OSError:
        return False
    if age > stale_after_s:
        return True
    try:
        owner = int(json.loads(path.read_text(encoding="utf-8"))["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return owner != os.getpid() and not _process_alive(owner)


def _process_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_process_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    return True


def _windows_process_alive(pid: int) -> bool:  # pragma: no cover - Windows only
    import ctypes

    # Windows-only ctypes names: resolved dynamically so type checking is platform-independent.
    win_dll: Any = getattr(ctypes, "WinDLL")  # noqa: B009
    get_last_error: Any = getattr(ctypes, "get_last_error")  # noqa: B009
    kernel32 = win_dll("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if handle:
        kernel32.CloseHandle(handle)
        return True
    return bool(get_last_error() == 5)  # ERROR_ACCESS_DENIED: the process exists

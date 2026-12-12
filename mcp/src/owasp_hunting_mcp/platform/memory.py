"""Process memory usage without third-party dependencies."""

from __future__ import annotations

import sys
from pathlib import Path


def rss_bytes() -> dict[str, int | None]:
    """Current and peak resident set size in bytes, or None where unavailable."""
    if sys.platform.startswith("linux"):
        return _linux()
    if sys.platform == "win32":  # pragma: no cover - exercised on Windows runners
        return _windows()
    return _resource_peak()  # pragma: no cover - macOS (future)


def _linux() -> dict[str, int | None]:
    current = peak = None
    try:
        for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
            if line.startswith("VmRSS:"):
                current = int(line.split()[1]) * 1024
            elif line.startswith("VmHWM:"):
                peak = int(line.split()[1]) * 1024
    except OSError:  # pragma: no cover - /proc not mounted
        return _resource_peak()
    return {"current": current, "peak": peak}


def _resource_peak() -> dict[str, int | None]:  # pragma: no cover - fallback
    try:
        import resource

        peak_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        factor = 1 if sys.platform == "darwin" else 1024
        return {"current": None, "peak": int(peak_kb * factor)}
    except (ImportError, OSError):
        return {"current": None, "peak": None}


def _windows() -> dict[str, int | None]:  # pragma: no cover - Windows only
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    psapi = ctypes.WinDLL("psapi")
    kernel32 = ctypes.WinDLL("kernel32")
    handle = kernel32.GetCurrentProcess()
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
        return {"current": None, "peak": None}
    return {"current": int(counters.WorkingSetSize), "peak": int(counters.PeakWorkingSetSize)}

"""Process memory and timing helpers. Unavailable values are ``None``, never guessed."""

from __future__ import annotations

import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def _proc_status_bytes(field: str, path: Path = Path("/proc/self/status")) -> int | None:
    try:
        for line in path.read_text(encoding="ascii", errors="replace").splitlines():
            if line.startswith(field + ":"):
                parts = line.split()
                if len(parts) >= 3 and parts[2].lower() == "kb":
                    return int(parts[1]) * 1024
    except (OSError, ValueError):
        return None
    return None


def _windows_memory() -> tuple[int | None, int | None]:  # pragma: no cover - Windows only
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
    try:
        windll = ctypes.windll  # type: ignore[attr-defined,unused-ignore]
        process = windll.kernel32.GetCurrentProcess()
        ok = windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb)
    except (AttributeError, OSError):
        return None, None
    if not ok:
        return None, None
    return int(counters.WorkingSetSize), int(counters.PeakWorkingSetSize)


def process_memory() -> tuple[int | None, int | None]:
    """(current resident set size, peak resident set size) in bytes, where available."""
    if sys.platform == "win32":  # pragma: no cover - Windows only
        return _windows_memory()
    return _proc_status_bytes("VmRSS"), _proc_status_bytes("VmHWM")


class Stopwatch:
    def __init__(self) -> None:
        self.elapsed = 0.0


@contextmanager
def timed() -> Iterator[Stopwatch]:
    watch = Stopwatch()
    start = time.perf_counter()
    try:
        yield watch
    finally:
        watch.elapsed = time.perf_counter() - start

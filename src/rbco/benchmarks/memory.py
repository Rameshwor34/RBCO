"""Process-level memory measurement for benchmark reporting.

Two different quantities are easy to confuse:

- ``tracemalloc`` peak: bytes allocated by Python objects tracked by the
  tracemalloc tracer. It excludes the interpreter, extension modules,
  ``Fraction``-free C buffers, and almost all allocator overhead, so it
  under-reports the optimizer's true footprint.
- resident set size (RSS): the whole process's resident memory. It
  includes the interpreter, imported modules, and fragmentation, so it
  over-reports the marginal cost of one search.

Neither is a proof of asymptotic memory behaviour. Reporting both, and
saying which one is which, is the only honest option.
"""

from __future__ import annotations

import os
import sys


def process_rss_bytes() -> int | None:
    """Return the resident set size of this process, or ``None``.

    ``None`` means "this platform has no supported measurement", never
    "zero". Supported: Windows (psapi) and Linux (``/proc/self/statm``).
    """

    if sys.platform.startswith("win"):
        return _windows_rss_bytes()

    if os.path.exists("/proc/self/statm"):
        return _proc_rss_bytes()

    return None


def _proc_rss_bytes() -> int | None:
    try:
        with open("/proc/self/statm", "r", encoding="ascii") as handle:
            fields = handle.read().split()
    except OSError:
        return None

    if len(fields) < 2:
        return None

    try:
        resident_pages = int(fields[1])
    except ValueError:
        return None

    return resident_pages * os.sysconf("SC_PAGE_SIZE")


def _windows_rss_bytes() -> int | None:
    import ctypes
    from ctypes import wintypes

    class _ProcessMemoryCounters(ctypes.Structure):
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

    counters = _ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(_ProcessMemoryCounters)

    try:
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except OSError:
        return None

    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_ProcessMemoryCounters),
        wintypes.DWORD,
    ]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE

    succeeded = psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(),
        ctypes.byref(counters),
        counters.cb,
    )

    if not succeeded:
        return None

    return int(counters.WorkingSetSize)

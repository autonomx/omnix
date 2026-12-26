"""How much RAM this process, or the ones it started, may hold for a while (Windows).

Weights are read through mapped files: every page read stays in RAM until the whole part is on the graphics card, which
for a planner of 3.4 GB is 3.4 GB that nobody needs any more. Under a limit Windows drops the pages that were copied; they
are on the disk already, so nothing is written anywhere.
"""
from __future__ import annotations

import logging
import os
import threading
from collections.abc import Iterator, Set
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)
_MIN_OFF, _MAX_ON, _MAX_OFF = 0x2, 0x4, 0x8
_LEAST = 64 * 1024 * 1024


_SET_QUOTA = 0x0100
_PROCESSES = 0x2


def _kernel32() -> Any:
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    for step in (kernel32.Process32FirstW, kernel32.Process32NextW):
        step.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    change = kernel32.SetProcessWorkingSetSizeEx
    change.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32]
    change.restype = ctypes.c_int
    return kernel32


def _limit(most: int, flags: int, pid: int = 0) -> bool:
    kernel32 = _kernel32()
    if not pid:
        return bool(kernel32.SetProcessWorkingSetSizeEx(kernel32.GetCurrentProcess(), _LEAST, most, flags))
    process = kernel32.OpenProcess(_SET_QUOTA, 0, pid)
    if not process:
        return False
    try:
        return bool(kernel32.SetProcessWorkingSetSizeEx(process, _LEAST, most, flags))
    finally:
        kernel32.CloseHandle(process)


def _started_by(pid: int, but: Set[int] = frozenset()) -> set[int]:
    """The processes this one started, and those that they started, leaving out ``but`` and theirs."""
    import ctypes

    class Entry(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32), ("usage", ctypes.c_uint32), ("pid", ctypes.c_uint32), ("heap", ctypes.c_size_t),
            ("module", ctypes.c_uint32), ("threads", ctypes.c_uint32), ("parent", ctypes.c_uint32),
            ("priority", ctypes.c_long), ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 260)]

    kernel32, entry = _kernel32(), Entry()
    entry.size = ctypes.sizeof(Entry)
    every = kernel32.CreateToolhelp32Snapshot(_PROCESSES, 0)
    parents: dict[int, int] = {}
    try:
        more = kernel32.Process32FirstW(every, ctypes.byref(entry))
        while more:
            parents[entry.pid] = entry.parent
            more = kernel32.Process32NextW(every, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(every)
    found, looked_at = set[int](), {pid}
    while looked_at:
        looked_at = {child for child, parent in parents.items() if parent in looked_at} - found - but - {pid}
        found |= looked_at
    return found


@contextmanager
def held_to(gb: float) -> Iterator[None]:
    """At most ``gb`` of RAM inside the block; elsewhere than on Windows, or when it is refused, nothing changes."""
    most = int(gb * 1024 ** 3)
    limited = os.name == "nt" and _limit(most, _MIN_OFF | _MAX_ON)
    if os.name == "nt" and not limited:
        logger.warning("The engine's RAM could not be limited while it loads")
    try:
        yield
    finally:
        if limited:
            _limit(most, _MIN_OFF | _MAX_OFF)


@contextmanager
def children_held_to(gb: float) -> Iterator[None]:
    """At most ``gb`` of RAM for each process this one starts inside the block, and for those that they start."""
    if os.name != "nt":
        yield
        return
    most, held, over = int(gb * 1024 ** 3), set[int](), threading.Event()
    # Windows gives a dead process's number to a new one, so another program's children can look like ours. Whatever is
    # there now is left alone. A process we start could still be given such a number: its supposed children would be held
    # to the limit too, until the load is over.
    before = _started_by(os.getpid())

    def hold() -> None:
        while not over.wait(0.1):
            held.update(pid for pid in _started_by(os.getpid(), before) - held if _limit(most, _MIN_OFF | _MAX_ON, pid))

    holding = threading.Thread(target=hold, name="music-load-ram", daemon=True)
    holding.start()
    try:
        yield
    finally:
        over.set()
        holding.join()
        for pid in held:
            _limit(most, _MIN_OFF | _MAX_OFF, pid)

"""How much RAM this process may hold for a while (Windows).

Weights are read through mapped files: every page read stays in RAM until the whole part is on the graphics card, which
for a planner of 3.4 GB is 3.4 GB that nobody needs any more. Under a limit Windows drops the pages that were copied; they
are on the disk already, so nothing is written anywhere.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager

logger = logging.getLogger(__name__)
_MIN_OFF, _MAX_ON, _MAX_OFF = 0x2, 0x4, 0x8
_LEAST = 64 * 1024 * 1024


def _limit(most: int, flags: int) -> bool:
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    change = kernel32.SetProcessWorkingSetSizeEx
    change.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32]
    change.restype = ctypes.c_int
    return bool(change(kernel32.GetCurrentProcess(), _LEAST, most, flags))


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

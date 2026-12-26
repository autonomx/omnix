"""The engine's RAM while it reads its weights."""
from __future__ import annotations

import ctypes
import mmap
import os
import subprocess
import sys
import time

import psutil
import pytest

from services.music.working_set import children_held_to, held_to

MB = 1024 * 1024


def _is_limited() -> bool:
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    least, most, flags = ctypes.c_size_t(), ctypes.c_size_t(), ctypes.c_uint32()
    assert kernel32.GetProcessWorkingSetSizeEx(ctypes.c_void_p(kernel32.GetCurrentProcess()), ctypes.byref(least),
                                               ctypes.byref(most), ctypes.byref(flags))
    return bool(flags.value & 0x4)


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_pages_already_read_leave_the_ram_under_a_limit_and_not_after_it(tmp_path):
    path = tmp_path / "weights"
    with path.open("wb") as file:
        for number in range(400):
            file.write(bytes([number % 251]) * MB)
    me = psutil.Process()
    before = me.memory_info().rss

    def read() -> tuple[int, int]:
        with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            total = sum(mapped[place] for place in range(0, len(mapped), 4096))
            return total, me.memory_info().rss - before

    free_total, free_rss = read()
    with held_to((before + 100 * MB) / 1024 ** 3):
        held_total, held_rss = read()
        assert _is_limited()
    assert held_total == free_total
    assert free_rss > 350 * MB
    assert held_rss < 150 * MB
    # Not measured: after it, Windows may still take pages back when the PC is short of RAM.
    assert not _is_limited()


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_a_process_started_inside_is_held_too_and_let_go_after_it() -> None:
    """The limit is each process's own: what it holds over it leaves the RAM."""
    code = (f"import sys\nheld = bytearray(300 * {MB})\nfor place in range(0, len(held), 4096): held[place] = 1\n"
            "print('full', flush=True)\nsys.stdin.readline()\n"
            "for place in range(0, len(held), 4096): held[place] = 2\nprint('again', flush=True)\nsys.stdin.readline()\n")

    def start() -> subprocess.Popen[str]:
        return subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def all_of(process: subprocess.Popen[str]) -> list[psutil.Process]:
        return [psutil.Process(process.pid), *psutil.Process(process.pid).children(recursive=True)]

    started: list[psutil.Process] = []
    there = start()
    child = None
    try:
        assert there.stdout is not None and there.stdout.readline().strip() == "full"
        started = all_of(there)
        with children_held_to(100 / 1024):
            child = start()
            assert child.stdin is not None and child.stdout is not None
            assert child.stdout.readline().strip() == "full"
            time.sleep(1.0)
            inside = all_of(child)
            assert max(process.memory_info().rss for process in inside) < 130 * MB
            # What was there before isn't ours to hold: a number can be given again, and point to another's process.
            assert max(process.memory_info().rss for process in started) > 250 * MB
            started += inside
        child.stdin.write("\n")
        child.stdin.flush()
        assert child.stdout.readline().strip() == "again"
        assert max(process.memory_info().rss for process in inside) > 250 * MB
    finally:
        for process in started:
            if process.is_running():
                process.kill()
        for each in (there, child):
            if each is not None:
                each.kill()
                each.wait()

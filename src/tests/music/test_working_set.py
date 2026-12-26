"""The engine's RAM while it reads its weights."""
from __future__ import annotations

import mmap
import os

import psutil
import pytest

from services.music.working_set import held_to

MB = 1024 * 1024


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
    assert held_total == free_total
    assert free_rss > 350 * MB
    assert held_rss < 150 * MB
    assert read()[1] > 250 * MB

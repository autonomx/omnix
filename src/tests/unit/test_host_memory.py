"""How much memory is left: Windows' page file grows, and a load may count on it (``app.models.host_memory``)."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from app.models import host_memory

GIB = 1024 ** 3
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the page file is Windows'")


@pytest.fixture
def machine(monkeypatch):
    import winreg

    values = {"files": [r"c:\pagefile.sys 32768 49152"], "disk": 160 * GIB}
    monkeypatch.setattr(host_memory, "_windows_status", lambda: (7 * GIB, 20 * GIB, 32 * GIB, 64 * GIB))
    monkeypatch.setattr(winreg, "QueryValueEx", lambda key, name: (values["files"], 7))
    monkeypatch.setattr(host_memory.shutil, "disk_usage", lambda path: SimpleNamespace(free=values["disk"]))
    return values


def test_the_page_files_growth_counts(machine):
    assert host_memory.available_commit_bytes() == 20 * GIB
    assert host_memory.commit_with_growth_bytes() == 36 * GIB


def test_growth_stops_before_the_disk_is_full(machine):
    machine["disk"] = 14 * GIB
    assert host_memory.commit_with_growth_bytes() == 24 * GIB
    machine["disk"] = 5 * GIB
    assert host_memory.commit_with_growth_bytes() == 20 * GIB


@pytest.mark.parametrize("files", [[r"?:\pagefile.sys"], [r"c:\pagefile.sys 0 0"], [], [r"c:\p.sys 1 9999999", r"d:\p.sys 1 9999999"]])
def test_an_unknown_end_counts_as_none(machine, files):
    machine["files"] = files
    assert host_memory.commit_with_growth_bytes() == 20 * GIB

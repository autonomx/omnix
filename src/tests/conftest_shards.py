"""One suite over several CI jobs: ``--shard 2/4`` runs the second of four parts.

Every selected test is in exactly one part. Neighbours go to different parts, so the long tests of one file are spread
as well. Tests of one ``xdist_group`` stay together: they were grouped because they can't run at the same time.
"""
from __future__ import annotations

import re
import zlib
from typing import Any

import pytest


def shard_of(value: str) -> tuple[int, int] | None:
    """``"2/4"`` as (2, 4); ``None`` when nothing was asked for."""
    if not value:
        return None
    match = re.fullmatch(r"(\d+)/(\d+)", value)
    if match is None or not 1 <= int(match[1]) <= int(match[2]):
        raise pytest.UsageError(f"--shard wants a part such as 2/4, not {value!r}")
    return int(match[1]), int(match[2])


def _group(item: Any) -> str:
    marker = item.get_closest_marker("xdist_group")
    if marker is None:
        return ""
    return str(marker.args[0] if marker.args else marker.kwargs.get("name", "default"))


def keep_shard(config: Any, items: list[Any]) -> None:
    """Leave only this part's tests in ``items``. Call it after ``-m`` and ``-k`` have chosen theirs."""
    shard = shard_of(config.getoption("--shard"))
    if shard is None:
        return
    part, parts = shard
    kept, others, position = [], [], 0
    for item in items:
        group = _group(item)
        if group:
            place = zlib.crc32(group.encode()) % parts
        else:
            place, position = position % parts, position + 1
        (kept if place == part - 1 else others).append(item)
    items[:] = kept
    config.hook.pytest_deselected(items=others)


__all__ = ["keep_shard", "shard_of"]

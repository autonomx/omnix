"""``--shard``: every selected test runs in exactly one part, and grouped tests stay together."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.conftest_shards import keep_shard, shard_of


class _Item:
    def __init__(self, name: str, group: str = "") -> None:
        self.name, self.group = name, group

    def get_closest_marker(self, name: str):
        return SimpleNamespace(args=(self.group,), kwargs={}) if self.group and name == "xdist_group" else None


def _part(names: list[tuple[str, str]], shard: str) -> tuple[list[str], list[str]]:
    dropped: list[str] = []
    config = SimpleNamespace(
        getoption=lambda _name: shard,
        hook=SimpleNamespace(pytest_deselected=lambda items: dropped.extend(item.name for item in items)))
    items = [_Item(name, group) for name, group in names]
    keep_shard(config, items)
    return [item.name for item in items], dropped


NAMES = [(f"test_{index}", "accounts" if index % 5 == 0 else "") for index in range(23)]


def test_the_parts_together_are_the_whole_suite() -> None:
    parts = [_part(NAMES, f"{part}/4") for part in (1, 2, 3, 4)]
    assert sorted(name for kept, _dropped in parts for name in kept) == sorted(name for name, _group in NAMES)
    assert all(len(kept) + len(dropped) == len(NAMES) for kept, dropped in parts)


def test_a_group_is_in_one_part() -> None:
    grouped = {name for name, group in NAMES if group}
    assert [bool(grouped & set(_part(NAMES, f"{part}/4")[0])) for part in (1, 2, 3, 4)].count(True) == 1


def test_without_a_shard_nothing_is_left_out() -> None:
    assert _part(NAMES, "") == ([name for name, _group in NAMES], [])


@pytest.mark.parametrize("value", ["0/4", "5/4", "2", "a/b"])
def test_a_part_that_does_not_exist_is_refused(value: str) -> None:
    with pytest.raises(pytest.UsageError):
        shard_of(value)

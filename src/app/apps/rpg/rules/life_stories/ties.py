"""What belongs together in one chapter (docs/rpg/design/life-stories.md, section 4). Pure."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s


def groups(events: Sequence[Mapping[str, Any]]) -> list[list[dict[str, Any]]]:
    """The events put together by cause, not by day: those that share an id, one through another. In the order each
    group began."""
    sets: list[tuple[set[str], list[dict[str, Any]]]] = []
    for event in events:
        ids = {*_l(event.get("ids")), _s(event.get("id"))}
        joined = [one for one in sets if one[0] & ids]
        rows = [row for _, kept in joined for row in kept]
        sets = [one for one in sets if not any(one is other for other in joined)]
        sets.append((ids.union(*(one[0] for one in joined)), [*rows, dict(event)]))
    order = {_s(event.get("id")): place for place, event in enumerate(events)}
    made = [sorted(rows, key=lambda row: order[_s(row.get("id"))]) for _, rows in sets]
    return sorted(made, key=lambda rows: order[_s(rows[0].get("id"))])


__all__ = ["groups"]

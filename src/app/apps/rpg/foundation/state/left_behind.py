"""The turns an undo, or a return to a save point, left behind (rewind.md).

A return puts the game back and leaves the record of what was told as it is, so whoever writes or judges new words
would still read a turn that no longer happened. The campaign keeps their numbers, as ranges ``{"from", "to"}``: the
earlier game's own list, since a save point can lie on a line that was itself left behind and counts again once it is
returned to, and every turn after that game's last. The last range is open until the return is recorded and closes it
with its own number, which is no scene either. One that ends before the oldest telling still kept is dropped.

The page's history, exports and audits read the whole record; everything that reads recent turns for new words reads
``turns_told``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l

TURNS_LEFT_BEHIND = "turns_left_behind"  # under ``runtime_state``, beside the timeline it is read with


def after_return(earlier_runtime: Mapping[str, Any]) -> list[dict[str, int]]:
    """The ranges once the game of ``earlier_runtime`` is put back: its own, and all that was told since."""
    last = max(_i(earlier_runtime.get("interaction_seq")),
               _i(_d(earlier_runtime.get("interaction_timeline")).get("last_sequence")))
    return [*_ranges(earlier_runtime), {"from": last + 1}]


def closed(runtime: Mapping[str, Any], sequence: int, oldest: int) -> list[dict[str, int]]:
    """The ranges once the turn ``sequence`` is recorded, ``oldest`` being the first one still kept."""
    rows = [row if "to" in row else {**row, "to": sequence} for row in _ranges(runtime)]
    return [row for row in rows if row["to"] >= oldest]


def _ranges(runtime: Mapping[str, Any]) -> list[dict[str, int]]:
    return [{key: _i(row.get(key)) for key in ("from", "to") if key in row}
            for row in map(_d, _l(runtime.get(TURNS_LEFT_BEHIND))) if "from" in row]


def turns_told(runtime: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The turns kept that still count, oldest first: those the timeline alone still holds, then the recent ones."""
    recent = [row for row in _l(runtime.get("recent_interactions")) if isinstance(row, Mapping)]
    held = {row.get("interaction_id") for row in recent}
    older = [row for row in _l(_d(runtime.get("interaction_timeline")).get("events"))
             if isinstance(row, Mapping) and (not recent or row.get("interaction_id") and row["interaction_id"] not in held)]
    ranges = _ranges(runtime)
    return [row for row in [*older, *recent] if not _left(ranges, _i(row.get("sequence")))]


def as_before(runtime: Mapping[str, Any], sequence: int) -> dict[str, Any]:
    """The record as it stood before the turn ``sequence`` was recorded: its rows, and the ranges closed by then."""
    def earlier(rows: Any) -> list[Any]:
        return [row for row in map(_d, _l(rows)) if _i(row.get("sequence")) < sequence]

    return {**runtime, "recent_interactions": earlier(runtime.get("recent_interactions")),
            "interaction_timeline": {"events": earlier(_d(runtime.get("interaction_timeline")).get("events"))},
            TURNS_LEFT_BEHIND: [row for row in _ranges(runtime) if "to" in row and row["to"] < sequence]}


def _left(ranges: list[dict[str, int]], sequence: int) -> bool:
    return sequence > 0 and any(row["from"] <= sequence and ("to" not in row or sequence <= row["to"]) for row in ranges)


__all__ = ["TURNS_LEFT_BEHIND", "after_return", "as_before", "closed", "turns_told"]

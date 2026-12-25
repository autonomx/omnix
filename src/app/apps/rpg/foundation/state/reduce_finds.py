"""Reductions of reading and old stories (finds-and-old-stories.md, section 7): the ``finds`` part's, by its own
arithmetic, and a thing's other name wherever it lies."""
from __future__ import annotations

from typing import Any

from . import finds_book as _finds_book
from .changes import StateChange, ThingRecognized
from .reduce_shown import _show_party, _show_worn
from .reduce_table import writes
from .reduce_writer import _FINDS, _items, _key, _PLAYER, _STORE, _write_items, _Writer, ChangeRejected

FINDS_CHANGES = (*_finds_book.FINDS_CHANGES, ThingRecognized)


@writes(*FINDS_CHANGES)
def _finds(writer: _Writer, change: StateChange) -> None:
    if isinstance(change, ThingRecognized):
        _recognized(writer, change)
        return
    environment = writer.get(("simulation_state", "environment"))
    minute = int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)
    try:
        writer.set(_FINDS, _finds_book.apply(writer.get(_FINDS) or {}, change, minute=minute))
    except _finds_book.FindsRefused as error:
        raise ChangeRejected(str(error)) from error


def _recognized(writer: _Writer, change: ThingRecognized) -> None:
    """The thing's own row, in the pack, lent, in the law's keeping or on a place's ground: found by its lasting key."""
    def named(row: Any) -> bool:
        return isinstance(row, dict) and str(row.get("clue") or "") == change.key

    def renamed(rows: Any) -> list[Any]:
        return [{**row, "name": change.name, **({"description": change.description} if change.description else {})}
                if named(row) else row for row in rows]

    items = _items(writer)
    if any(map(named, items)):
        _write_items(writer, renamed(items))
        worn = writer.get(_STORE + ("equipment",))
        ids = {_key(item) for item in items if named(item)}
        for slot, item_id in (worn if isinstance(worn, dict) else {}).items():
            if item_id in ids:
                _show_worn(writer, str(slot), change.name)
        return
    companions = writer.get(_PLAYER + ("party_state", "companions"))
    rows = [dict(row) for row in companions if isinstance(row, dict)] if isinstance(companions, list) else []
    lent = False
    for row in rows:
        inventory = row.get("inventory")
        if isinstance(inventory, dict) and any(map(named, inventory.get("items") or ())):
            row["inventory"], lent = {**inventory, "items": renamed(inventory["items"])}, True
    if lent:
        writer.set(_PLAYER + ("party_state", "companions"), rows)
        _show_party(writer)
        return
    held = writer.get(("simulation_state", "law", "held"))
    if isinstance(held, list) and any(map(named, held)):
        writer.set(("simulation_state", "law", "held"), renamed(held))
        return
    grounds = writer.get(("simulation_state", "world_items", "by_location"))
    for place_id, ground in (grounds if isinstance(grounds, dict) else {}).items():
        if isinstance(ground, list) and any(map(named, ground)):
            writer.set(("simulation_state", "world_items", "by_location", place_id), renamed(ground))
            return
    raise ChangeRejected(f"{change.key} is nowhere to be recognized")

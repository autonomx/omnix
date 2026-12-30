"""How a companion was when the hero last saw them (docs/rpg/design/after-hollowmere-plan.md, section 8). Pure.

The note is made as the two part and kept on the member's row as ``last_seen``: the hero leaves the place where they wait,
or they are taken from the hero's side. It isn't made when they are told to wait, since the hero may stay, or come back
and heal them. While they are away their panels read it, never the row of today; it goes when they are together again.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_dict as _d, safe_list as _l, safe_str as _s

LAST_SEEN = "last_seen"
_KEPT = ("hp", "max_hp", "level", "picks", "needs", "conditions")


def noted(row: Mapping[str, Any], at: int) -> dict[str, Any]:
    """A member's row with how they are now as the hero's last sight of them, at the campaign minute ``at``."""
    inventory = _d(row.get("inventory"))
    held = {_s(_d(item).get("item_id") or _d(item).get("id")): _d(item) for item in _l(inventory.get("items"))}
    worn = [{"slot": _s(slot), "name": _s(held[_s(item_id)].get("name")) or _s(item_id),
             "lent": held[_s(item_id)].get("owner") == "hero"}
            for slot, item_id in sorted(_d(inventory.get("equipment")).items()) if _s(item_id) in held]
    return {**row, LAST_SEEN: {"at": at, **{key: copy_state(row[key]) for key in _KEPT if row.get(key) not in (None, [], {})},
                               **({"gear": worn} if worn else {})}}


def forgotten(row: Mapping[str, Any]) -> dict[str, Any]:
    """A member's row without the note: they are with the hero again."""
    return {key: value for key, value in row.items() if key != LAST_SEEN}


def left_behind(rows: Sequence[Any], place: str, at: int, held: Mapping[str, Any]) -> list[Any]:
    """The member rows as the hero leaves ``place``: those waiting there are noted as they are; one ``held`` there isn't,
    since the hero may never have found them."""
    return [noted(row, at) if isinstance(row, dict) and place and row.get("waiting_at") == place
            and row.get("npc_id") not in held else row for row in rows]


__all__ = ["LAST_SEEN", "forgotten", "left_behind", "noted"]

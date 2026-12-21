"""The ``homes`` part (docs/rpg/design/lives-that-change.md, section 3; undertakings.md, Q-720): where the world's
people live now, when they moved, and the few goods each holds of their own. Written by its changes alone, through the
reducer. Pure.

- ``living``: by person, ``{"settlement", "since", "from"}``, someone who moved (``HomeMoved``); at most
  ``LIVING_MOST``. Everyone else lives where the world wrote them.
- ``goods``: by person, ``{group: units}``, what they hold of their own (``GoodsHeld``): a haul, a load bought;
  ``GROUPS_MOST`` groups a person, ``UNITS_MOST`` units of one, ``HOLDERS_MOST`` people in all.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

LIVING, GOODS = "living", "goods"
LIVING_MOST = 200
HOLDERS_MOST = 200
GROUPS_MOST = 3
UNITS_MOST = 20


class HomesRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def part_of(part: Mapping[str, Any] | None) -> dict[str, Any]:
    raw = _d(part)
    return {GOODS: {_s(npc): dict(sorted(_d(rows).items())) for npc, rows in sorted(_d(raw.get(GOODS)).items())},
            LIVING: {_s(npc): dict(_d(row)) for npc, row in sorted(_d(raw.get(LIVING)).items())}}


def apply(part: Mapping[str, Any] | None, change: Any) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.changes import GoodsHeld, HomeMoved

    out = part_of(part)
    if isinstance(change, HomeMoved):
        living = out[LIVING]
        if change.settlement == change.from_settlement:
            raise HomesRefused("a move is to another settlement")
        if change.npc_id not in living and len(living) >= LIVING_MOST:
            raise HomesRefused("no room for another home")
        living[change.npc_id] = {"settlement": change.settlement, "since": change.day, "from": change.from_settlement}
        out[LIVING] = dict(sorted(living.items()))
    elif isinstance(change, GoodsHeld):
        goods = out[GOODS]
        rows = dict(goods.get(change.npc_id) or {})
        units = int(rows.get(change.group) or 0) + change.delta
        if units < 0:
            raise HomesRefused(f"{change.npc_id} holds {int(rows.get(change.group) or 0)} of {change.group}")
        if units > UNITS_MOST:
            raise HomesRefused("more than a person can keep")
        if units:
            if change.group not in rows and len(rows) >= GROUPS_MOST:
                raise HomesRefused("a person keeps three kinds of goods at most")
            rows[change.group] = units
        else:
            rows.pop(change.group, None)
        if rows:
            if change.npc_id not in goods and len(goods) >= HOLDERS_MOST:
                raise HomesRefused("no room for another's goods")
            goods[change.npc_id] = dict(sorted(rows.items()))
        else:
            goods.pop(change.npc_id, None)
        out[GOODS] = dict(sorted(goods.items()))
    else:
        raise HomesRefused(f"not a homes change: {type(change).__name__}")
    return out


__all__ = ["GOODS", "GROUPS_MOST", "HOLDERS_MOST", "HomesRefused", "LIVING", "LIVING_MOST", "UNITS_MOST", "apply",
           "part_of"]

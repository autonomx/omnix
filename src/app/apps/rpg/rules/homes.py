"""Where the world's people live now, and the goods they hold of their own (docs/rpg/design/lives-that-change.md,
section 3; undertakings.md, Q-720). Pure reads of the ``homes`` part (``foundation/state/homes_book.py``).

A person who moved lives in their new settlement: ``word.reputation.person_settlement`` asks here first, and so
``undertakings.people.residents`` and everything that reads it follow; ``routines.days_of`` gives them a day at home
there, with work found there over it; the market pays their new town's households.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import homes_book as B


def _part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.homes_of(simulation))


def living(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """By person, those who moved: ``{"settlement", "since", "from"}``."""
    return {_s(npc): _d(row) for npc, row in sorted(_d(_part(simulation).get(B.LIVING)).items())}


def moved_to(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The settlement someone moved to, or '' when they live where the world wrote them."""
    return _s(_d(_d(_part(simulation).get(B.LIVING)).get(npc_id)).get("settlement"))


def left(simulation: Mapping[str, Any], npc_id: str, home: str) -> str:
    """The settlement someone who lived in ``home`` moved to since, or '' when they live there still. Being elsewhere
    for a while, on the road or at the hero's side, is no move."""
    now = moved_to(simulation, npc_id)
    return now if home and now != home else ""


def goods_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, int]:
    """What someone holds of their own: ``{group: units}``."""
    return {_s(group): int(units or 0) for group, units in
            sorted(_d(_d(_part(simulation).get(B.GOODS)).get(npc_id)).items())}


def room_for(simulation: Mapping[str, Any], npc_id: str, group: str) -> int:
    """How many more units of ``group`` someone can keep: ``UNITS_MOST`` of one, ``GROUPS_MOST`` groups, and room
    for another holder (``homes_book``); 0 when none."""
    goods = _d(_part(simulation).get(B.GOODS))
    rows = goods_of(simulation, npc_id)
    if group not in rows and (len(rows) >= B.GROUPS_MOST or (not rows and len(goods) >= B.HOLDERS_MOST)):
        return 0
    return max(0, B.UNITS_MOST - rows.get(group, 0))


def room_to_move(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the part has room for ``npc_id``'s home: one who moved before always has (``LIVING_MOST``)."""
    rows = _d(_part(simulation).get(B.LIVING))
    return npc_id in rows or len(rows) < B.LIVING_MOST


__all__ = ["goods_of", "left", "living", "moved_to", "room_for", "room_to_move"]

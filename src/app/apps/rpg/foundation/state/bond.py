"""A member's bond with the hero, read in tiers (docs/rpg/design/party.md, 2).

The bond is the relation row's trust (-100 to 100), one store; the party reads it in tiers. Shared by the party's
rules and the reducer (which shows a member's tier on the play screen, never the number).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections

LEAVING, STRAINED, AT_EASE, FRIEND, DEVOTED = "leaving", "strained", "at ease", "friend", "devoted"
TIERS = (LEAVING, STRAINED, AT_EASE, FRIEND, DEVOTED)  # lowest first
STRAINED_AT, AT_EASE_AT, FRIEND_AT, DEVOTED_AT = -15, 10, 40, 70  # the lowest bond of each tier above leaving
HISTORY_KEPT = 20  # the trust moves kept on a relation row, newest last


def tier(trust: int) -> str:
    """The tier a bond is in: below -15 leaving; -15 to 9 strained; 10 to 39 at ease; 40 to 69 friend; 70 up devoted."""
    if trust < STRAINED_AT:
        return LEAVING
    if trust < AT_EASE_AT:
        return STRAINED
    if trust < FRIEND_AT:
        return AT_EASE
    return FRIEND if trust < DEVOTED_AT else DEVOTED


def at_least(trust: int, wanted: str) -> bool:
    """Whether a bond is in ``wanted``'s tier or above."""
    return TIERS.index(tier(trust)) >= TIERS.index(wanted)


def held_back(simulation: Mapping[str, Any], npc_id: str) -> int:
    """How trust in the hero has moved, unshown, with somebody who has seen through a look
    (stealth-and-intrigue.md, section 7)."""
    return int(_d(_d(_sections.intrigue_of(simulation)).get("held")).get(npc_id) or 0)


def shown_trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in the hero as the hero could know it: without what they keep to themself (``held``)."""
    row = _d(_d(simulation.get("relationship_state")).get(npc_id))
    try:
        return int(row.get("trust") or row.get("score") or 0)
    except (TypeError, ValueError):
        return 0


def own_trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in the hero, whomever they take the hero for now."""
    held = held_back(simulation, npc_id)
    own = shown_trust(simulation, npc_id)
    return max(-100, min(100, own + held)) if held else own


__all__ = ["AT_EASE", "AT_EASE_AT", "DEVOTED", "DEVOTED_AT", "FRIEND", "FRIEND_AT", "HISTORY_KEPT", "LEAVING",
           "STRAINED", "STRAINED_AT", "TIERS", "at_least", "held_back", "own_trust", "shown_trust", "tier"]

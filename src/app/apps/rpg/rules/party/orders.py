"""A member's standing orders (party.md, section 3): what the hero asks of them, and how the line says it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import CompanionOrdered
from app.apps.rpg.rules.party.members import member
from app.apps.rpg.rules.player.requests import RequestOutcome

# A companion's standing orders (EV-9: the reading names one), and how the hero's line says it.
ORDERS = {"watch": "keep watch", "guard": "stand guard", "stay": "wait here", "follow": "follow", "scout": "scout ahead",
          "flank": "flank the foe"}


def order(simulation: Mapping[str, Any], npc_id: str, stance: str = "") -> RequestOutcome | None:
    """A standing order to a companion, one of ``ORDERS`` (unnamed or unknown: follow); ``None`` when the person
    spoken to is not one (then it is talk)."""
    companion = member(simulation, npc_id)
    if companion is None:
        return None
    stance = stance if stance in ORDERS else "follow"
    words = ORDERS[stance]
    name = _s(companion.get("name")) or npc_id
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance)],
                          [f"{name} will {words}." if stance != "follow" else f"{name} follows your lead."], minutes=0)


__all__ = ["ORDERS", "order"]

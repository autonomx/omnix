"""A member's standing orders (party.md, section 3): what the hero asks of them, and how the line says it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionOrdered, CompanionReturned
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.party.members import active_members, limit, member
from app.apps.rpg.rules.player.requests import RequestOutcome

# A companion's standing orders (EV-9: the reading names one), and how the hero's line says it.
ORDERS = {"watch": "keep watch", "guard": "stand guard", "stay": "wait here", "follow": "follow", "scout": "scout ahead",
          "flank": "flank the foe"}


def order(simulation: Mapping[str, Any], npc_id: str, stance: str = "") -> RequestOutcome | None:
    """A standing order to a companion, one of ``ORDERS`` (unnamed or unknown: follow); ``None`` when the person
    spoken to is not one (then it is talk). ``stay`` leaves them waiting here, outside the active count; ``follow``
    to one waiting here brings them back (``come_back``), if the party has room (party.md, 3)."""
    companion = member(simulation, npc_id)
    if companion is None:
        return None
    stance = stance if stance in ORDERS else "follow"
    name = _s(companion.get("name")) or npc_id
    if _s(companion.get("waiting_at")):
        if stance == "follow":
            return come_back(simulation, npc_id)
        if _s(companion.get("waiting_at")) != routines.hero_location(simulation):
            return RequestOutcome([], [f"{name} is waiting at {_place(simulation, _s(companion.get('waiting_at')))}."],
                                  refused=True, minutes=0)
        if stance == "stay":
            return RequestOutcome([], [f"{name} is already waiting here."], refused=True, minutes=0)
        return RequestOutcome([], [f"{name} is waiting here: ask them to come with you first."], refused=True,
                              minutes=0)
    words = ORDERS[stance]
    if stance == "stay":
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance,
                                                waiting_at=routines.hero_location(simulation),
                                                since=routines.clock(simulation))],
                              [f"{name} will wait here for you."], minutes=0)
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance)],
                          [f"{name} will {words}." if stance != "follow" else f"{name} follows your lead."], minutes=0)


def come_back(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A waiting member asked to come: they come when the hero is where they wait and the party has room."""
    companion = member(simulation, npc_id) or {}
    name = _s(companion.get("name")) or npc_id
    at = _s(companion.get("waiting_at"))
    if at != routines.hero_location(simulation):
        return RequestOutcome([], [f"{name} is waiting at {_place(simulation, at)}."], refused=True, minutes=0)
    if len(active_members(simulation)) >= limit(simulation):
        return RequestOutcome([], [f"Your party is full: {name} can come when someone else waits or goes."],
                              refused=True, minutes=0)
    return RequestOutcome([CompanionReturned(npc_id=npc_id, limit=limit(simulation))],
                          [f"{name} comes with you again."], minutes=0)


def _place(simulation: Mapping[str, Any], location_id: str) -> str:
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    return _s(row.get("name")) or "the place you left them"


__all__ = ["ORDERS", "come_back", "order"]

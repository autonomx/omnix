"""A member's standing orders (party.md, section 3): what the hero asks of them, and how the line says it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionOrdered, CompanionReturned
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids
from app.apps.rpg.rules.health.effects import abed
from app.apps.rpg.rules.party.members import active_members, limit, member
from app.apps.rpg.rules.player.requests import RequestOutcome

# A companion's standing orders (EV-9: the reading names one), and how the hero's line says it.
ORDERS = {"watch": "keep watch", "guard": "stand guard", "stay": "wait here", "follow": "follow", "scout": "scout ahead",
          "flank": "flank the foe", "strike": "strike at"}  # strike: one turn, at a foe named (party.md, 3)


def order(simulation: Mapping[str, Any], npc_id: str, stance: str = "", *, target: str = "") -> RequestOutcome | None:
    """A standing order to a companion, one of ``ORDERS`` (unnamed or unknown: follow); ``None`` when the person
    spoken to is not one (then it is talk). ``stay`` leaves them waiting here, outside the active count; ``follow``
    to one waiting here brings them back (``come_back``), if the party has room (party.md, 3). ``guard`` may name one
    of the party to guard (``target``); ``strike``, or any order naming a foe in the fight, aims their next blow."""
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
    fight = _d(_sections.combat_state_of(simulation))
    foes = set(living_enemy_ids(dict(fight))) if fight.get("active") is True else set()
    if target in foes or stance == "strike":  # their next blow, at the foe named: one turn
        if target not in foes:
            return RequestOutcome([], [f"There is no foe like that for {name} to strike."], refused=True, minutes=0)
        foe = _s(_d(_d(fight.get("participants")).get(target)).get("name")) or "that foe"
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=ORDERS["strike"], stance="strike", target=target)],
                              [f"{name} will go for {foe}."], minutes=0)
    words = ORDERS[stance]
    if stance == "guard" and target and target != "player":
        ward = member(simulation, target)
        if ward is None or target == npc_id or _s(ward.get("waiting_at")):
            return RequestOutcome([], [f"{name} can guard you, or someone travelling with you."], refused=True,
                                  minutes=0)
        ward_name = _s(ward.get("name")) or target
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=f"guard {ward_name}", stance="guard",
                                                target=target)], [f"{name} will guard {ward_name}."], minutes=0)
    if stance == "stay":
        if fight.get("active") is True:  # in a fight they fight on: one made to wait would leave it unfinished
            return RequestOutcome([], [f"{name} can wait when the fight is over."], refused=True, minutes=0)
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
    if abed(simulation, npc_id):  # disease-and-medicine.md, section 8
        return RequestOutcome([], [f"{name} is gravely ill, and can't get up to go with you."], refused=True, minutes=0)
    if len(active_members(simulation)) >= limit(simulation):
        return RequestOutcome([], [f"Your party is full: {name} can come when someone else waits or goes."],
                              refused=True, minutes=0)
    return RequestOutcome([CompanionReturned(npc_id=npc_id, limit=limit(simulation))],
                          [f"{name} comes with you again."], minutes=0)


def _place(simulation: Mapping[str, Any], location_id: str) -> str:
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    return _s(row.get("name")) or "the place you left them"


__all__ = ["ORDERS", "come_back", "order"]

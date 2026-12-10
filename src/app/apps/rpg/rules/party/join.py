"""Joining and leaving the party (party.md, sections 1 and 6).

Pure rules: they read the campaign and say what happens as changes, and the facts to tell.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionJoined, CompanionLeft
from app.apps.rpg.rules.party.members import all_members, limit, member, person
from app.apps.rpg.rules.player.requests import RequestOutcome


def join(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    found = person(simulation, npc_id)
    name = _s(found.get("name")) or npc_id
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    if member(simulation, npc_id) is not None:
        return RequestOutcome(lines=[f"{name} already travels with you."], refused=True, minutes=0)
    if npc_id not in present:
        return RequestOutcome(lines=[f"{name} is not here to ask."], refused=True, minutes=0)
    if len(all_members(simulation)) >= limit(simulation):
        return RequestOutcome(lines=[f"Your party is full; {name} cannot join it."], refused=True, minutes=0)
    return RequestOutcome([CompanionJoined(npc_id=npc_id, name=name, role=_s(found.get("role")) or "companion")],
                          [f"{name} joins your party."])


def leave(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    companion = member(simulation, npc_id)
    name = _s(person(simulation, npc_id).get("name")) or npc_id
    if companion is None:
        return RequestOutcome(lines=[f"{name} is not in your party."], refused=True, minutes=0)
    return RequestOutcome([CompanionLeft(npc_id=npc_id)], [f"{_s(companion.get('name')) or name} leaves your party."])


__all__ = ["join", "leave"]

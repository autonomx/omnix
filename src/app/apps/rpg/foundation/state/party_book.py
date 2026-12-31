"""The party as the campaign keeps it (party.md): the member rows and who is with the hero now, each read in one place.
``rules/party/members.py`` has the rules on them: a member's bond and the party's size.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.captives_book import held
from app.apps.rpg.foundation.state.member_path import powers_held
from app.apps.rpg.foundation.state.reads import hero_location, party_of as _party


def all_members(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every member row, in the order they joined."""
    return [_d(row) for row in _l(_party(simulation).get("companions"))]


def active_members(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The members travelling with the hero: every row but those told to wait somewhere (party.md, 3). The readers of
    who is with the hero now (the fight, witnessing, rest, stakes, where people are) read these, and the size limit
    counts them."""
    return [row for row in all_members(simulation) if not _s(row.get("waiting_at"))]


def waiting_members(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The members told to wait, each at their ``waiting_at``; one who is held somewhere waits for nobody."""
    taken = held_members(simulation)
    return [row for row in all_members(simulation) if _s(row.get("waiting_at")) and row.get("npc_id") not in taken]


def held_members(simulation: Mapping[str, Any]) -> frozenset[str]:
    """The members held by somebody (stealth-and-intrigue.md, 15): neither with the hero nor waiting."""
    return frozenset(held(_sections.intrigue_of(simulation)))


def is_away(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether a member is out of the hero's sight: held, or waiting anywhere but where the hero is."""
    waiting = _s(row.get("waiting_at"))
    return bool(waiting) and (_s(row.get("npc_id")) in held_members(simulation) or waiting != hero_location(simulation))


def members_away(simulation: Mapping[str, Any]) -> frozenset[str]:
    """The ids of the members the hero can't see: how they are today is told nowhere (after-hollowmere-plan.md, 8)."""
    return frozenset(_s(row.get("npc_id")) for row in all_members(simulation) if is_away(simulation, row))


def member(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any] | None:
    return next((row for row in all_members(simulation) if row.get("npc_id") == npc_id), None)


def relation(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's relation row with the hero: their trust, and their last bond moves with the deed and leaning that
    made each (``history``, newest last)."""
    return _d(_d(simulation.get("relationship_state")).get(npc_id))


def person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's world record with their campaign index row over it."""
    world = _d(_sections.world_model_of(simulation))
    return {**_d(_d(world.get("npcs")).get(npc_id)), **_d(_d(_sections.npc_index_of(simulation)).get(npc_id))}


# A companion's standing orders (EV-9: the reading names one), and how the hero's line says it.
ORDERS = {"watch": "keep watch", "guard": "stand guard", "stay": "wait here", "follow": "follow", "scout": "scout ahead",
          "flank": "flank the foe", "back": "hang back", "strike": "strike at"}  # strike: one turn, at a foe named (party.md, 3)


def personal_stories(simulation: Mapping[str, Any]) -> set[str]:
    """The world's quests that are someone's own story: offered by the party's own rule only, never in ordinary talk."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return {_s(_d(row).get("personal_story")) for row in people.values() if _s(_d(row).get("personal_story"))}


def powers_of(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """The powers a member of the party has, as the world's tree wrote them."""
    return powers_held(member(simulation, npc_id) or {})


__all__ = ["ORDERS", "active_members", "all_members", "held_members", "member", "person", "personal_stories",
           "powers_of", "relation", "waiting_members"]

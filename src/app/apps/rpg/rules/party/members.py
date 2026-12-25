"""Who is in the party (party.md): the member rows, read in one place, and the party's size limit.

Pure reads of the campaign. ``all_members`` is every row, ``active_members`` those travelling with the hero (not
told to wait: ``waiting_at`` empty), ``waiting_members`` the others, and ``bond`` a member's trust, the relation row's
one number (party.md, 2). The size limit is the campaign's ``party_size`` setting (party.md, 3): active members
only, the hero not counted; waiting members are outside it. The joining rule reads it and its change carries it.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

from app.apps.rpg.foundation.state.bond import FRIEND_AT as FRIEND

DEFAULT_SIZE = 3  # members besides the hero (party.md, section 3): the setting's default
WAITING_BOND_AFTER = 7  # days a member waits before their bond falls, -1 a day from the eighth (party.md, 2)


def _party(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))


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
    held = held_members(simulation)
    return [row for row in all_members(simulation) if _s(row.get("waiting_at")) and row.get("npc_id") not in held]


def held_members(simulation: Mapping[str, Any]) -> frozenset[str]:
    """The members held by somebody (stealth-and-intrigue.md, 15): neither with the hero nor waiting."""
    from app.apps.rpg.foundation.state.captives_book import held

    return frozenset(held(_sections.intrigue_of(simulation)))


def member(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any] | None:
    return next((row for row in all_members(simulation) if row.get("npc_id") == npc_id), None)


def relation(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's relation row with the hero: their trust, and their last bond moves with the deed and leaning that
    made each (``history``, newest last)."""
    return _d(_d(simulation.get("relationship_state")).get(npc_id))


def bond(simulation: Mapping[str, Any], npc_id: str) -> int:
    """A member's bond: their trust with the hero, the relation row's one number (party.md, 2)."""
    from app.apps.rpg.rules.intrigue.esteem import own_trust

    return own_trust(simulation, npc_id)


def travelling(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What a member with the hero knows of the party, for their words: who else is in it, and how each of them stands,
    in words. {} for anyone else. Asked how they were, a companion the hero had just patched up answered as a stranger
    at a counter."""
    from app.apps.rpg.foundation.state.reducer import member_need_words
    from app.apps.rpg.rules.wording import health_words

    def stands(row: Mapping[str, Any]) -> str:
        return ", ".join(word for word in (health_words(int(row.get("hp") or 0), int(row.get("max_hp") or 0)),
                                           *member_need_words(dict(row))) if word)

    rows = active_members(simulation)
    own = next((row for row in rows if row.get("npc_id") == npc_id), None)
    if own is None:
        return {}
    told = {"how_they_are": stands(own),
            "others_in_the_party": [{key: value for key, value in (("name", _s(row.get("name"))), ("how_they_are", stands(row)))
                                     if value} for row in rows if row is not own]}
    return {"with_the_hero": True, **{key: value for key, value in told.items() if value}}


def limit(simulation: Mapping[str, Any]) -> int:
    """How many active members the party holds besides the hero: the campaign's ``party_size`` setting."""
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "party_size") or DEFAULT_SIZE


def person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's world record with their campaign index row over it."""
    world = _d(_sections.world_model_of(simulation))
    return {**_d(_d(world.get("npcs")).get(npc_id)), **_d(_d(_sections.npc_index_of(simulation)).get(npc_id))}


__all__ = ["DEFAULT_SIZE", "FRIEND", "WAITING_BOND_AFTER", "active_members", "all_members", "bond", "held_members", "limit", "member", "relation",
           "person", "travelling", "waiting_members"]

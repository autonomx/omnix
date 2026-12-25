"""Who is in the party (party.md): the member rows, read in one place, and the party's size limit.

Pure reads of the campaign. ``all_members`` is every row, ``active_members`` those travelling with the hero (not
told to wait: ``waiting_at`` empty), ``waiting_members`` the others, and ``bond`` a member's trust, the relation row's
one number (party.md, 2). The size limit is the campaign's ``party_size`` setting (party.md, 3): active members
only, the hero not counted; waiting members are outside it. The joining rule reads it and its change carries it.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s

from app.apps.rpg.foundation.state.bond import FRIEND_AT as FRIEND, own_trust
from app.apps.rpg.foundation.state.party_book import active_members

WAITING_BOND_AFTER = 7  # days a member waits before their bond falls, -1 a day from the eighth (party.md, 2)


def bond(simulation: Mapping[str, Any], npc_id: str) -> int:
    """A member's bond: their trust with the hero, the relation row's one number (party.md, 2)."""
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


__all__ = ["DEFAULT_SIZE", "FRIEND", "WAITING_BOND_AFTER", "active_members", "bond", "limit", "travelling"]

"""Who is in the party (party.md): the member rows, read in one place, and the party's size limit.

Pure reads of the campaign. ``all_members`` is every row, ``active_members`` those travelling with the hero (not
told to wait: ``waiting_at`` empty), ``waiting_members`` the others, and ``bond`` a member's trust, the relation row's
one number (party.md, 2). The size limit is the campaign's ``party_size`` setting (party.md, 3): active members
only, the hero not counted; waiting members are outside it. The joining rule reads it and its change carries it.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s

from app.apps.rpg.foundation.state.bond import FRIEND_AT as FRIEND, own_trust
from app.apps.rpg.foundation.state.kin import kin_of
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.reads import hero_location
from app.apps.rpg.foundation.state.reducer import member_need_words
from app.apps.rpg.rules.wording import health_words

THEIR_DAYS = "spent on the road with the hero, and not at their own work or home"
WAITING_BOND_AFTER = 7  # days a member waits before their bond falls, -1 a day from the eighth (party.md, 2)


THIS_PLACE = "a place they know well or care for, and have something to say about"


def bond(simulation: Mapping[str, Any], npc_id: str) -> int:
    """A member's bond: their trust with the hero, the relation row's one number (party.md, 2)."""
    return own_trust(simulation, npc_id)


def travelling(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What a member with the hero knows of the party, for their words: who else is in it, and how each of them stands,
    in words. {} for anyone else. Asked how they were, a companion the hero had just patched up answered as a stranger
    at a counter; announced as having something to say about the place they came to, another put it off when asked, for
    nothing told her of it; asked how the day was, one who had fought beside the hero since the morning told of a shift at her old
    work (the Hollowmere playtest)."""
    def stands(row: Mapping[str, Any]) -> str:
        return ", ".join(word for word in (health_words(int(row.get("hp") or 0), int(row.get("max_hp") or 0)),
                                           *member_need_words(dict(row))) if word)

    rows = active_members(simulation)
    kin = kin_of(simulation, "hero")  # told who is "Mother" to the hero, a companion doesn't take the word for theirs
    own = next((row for row in rows if row.get("npc_id") == npc_id), None)
    if own is None:
        return {}
    spoken_of = f"place:{hero_location(simulation)}" in map(_s, _l(own.get("remarked")))  # ``voice.interjection``
    told = {"how_they_are": stands(own),
            "this_place": THIS_PLACE if spoken_of else "",
            "others_in_the_party": [{key: value for key, value in (("name", _s(row.get("name"))), ("how_they_are", stands(row)),
                                                                   ("to_the_hero", _s(kin.get(_s(row.get("npc_id")), {}).get("word"))))
                                     if value} for row in rows if row is not own]}
    return {"with_the_hero": True, "their_days": THEIR_DAYS, **{key: value for key, value in told.items() if value}}


__all__ = ["FRIEND", "WAITING_BOND_AFTER", "active_members", "bond", "travelling"]

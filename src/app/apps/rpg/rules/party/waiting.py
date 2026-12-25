"""Members made to wait when the party's size is lowered below those travelling (party.md, 3). Pure.

The settings rule asks this with the document as its ``party_size`` change leaves it (a settings turn leads to no
consequence steps): when more members travel with the hero than it allows, those who joined last wait where they stand
(``CompanionOrdered`` ``stay``). Nobody is dismissed; a waiting member comes again when asked where they wait and the
party has room. Not in a fight: the setting is refused there when it would make anyone wait.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import CompanionOrdered, SettingsChanged, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.settings import party_size as limit
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.party_book import ORDERS


def overflow(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The members past a lowered party size, those who joined last, left waiting here."""
    if not any(isinstance(change, SettingsChanged) and "party_size" in change.settings for change in applied):
        return [], []
    travelling = active_members(simulation)
    over = len(travelling) - limit(simulation)
    if over <= 0:
        return [], []
    staying = sorted(travelling, key=lambda row: int(row.get("joined_at") or 0))[-over:]
    here, now = routines.hero_location(simulation), routines.clock(simulation)
    names = [_s(row.get("name")) or _s(row.get("npc_id")) for row in staying]
    told = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return ([CompanionOrdered(npc_id=_s(row.get("npc_id")), order=ORDERS["stay"], stance="stay", waiting_at=here,
                              since=now) for row in staying],
            [f"{told} will wait here for you: the party is smaller now."])


__all__ = ["overflow"]

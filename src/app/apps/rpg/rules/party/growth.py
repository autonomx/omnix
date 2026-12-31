"""A member's growth (party.md, 5): their level follows the hero's, one behind and never above, and their most
health grows with it by their calling's table (``fight.member_health``), keeping what their path added. Pure: it
reads the campaign and returns changes and the lines to tell.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import CompanionLevelled, StateChange
from app.apps.rpg.foundation.state.party_book import all_members, members_away, person
from app.apps.rpg.rules.combat.fighters import member_health, member_level
from app.apps.rpg.rules.party.paths import on_rising


def levelled(simulation: Mapping[str, Any], hero_level: int) -> tuple[list[StateChange], list[str]]:
    """Each member brought up to the hero's level less one (``fight.member_level``), on the hero's rise to
    ``hero_level``: their most health grows by their calling's table, the rise added to what they have."""
    level = member_level(hero_level)
    changes: list[StateChange] = []
    names: list[str] = []
    after: list[str] = []
    away = members_away(simulation)  # they grow too, and their card says so once they are together again
    for row in all_members(simulation):
        npc_id, was = _s(row.get("npc_id")), max(1, int(row.get("level") or 1))
        if not npc_id or level <= was:
            continue
        found = person(simulation, npc_id) or {"role": row.get("role")}
        grown = member_health(found, level) - member_health(found, was)
        changes.append(CompanionLevelled(npc_id=npc_id, level=level,
                                         max_hp=max(1, int(row.get("max_hp") or 1) + grown)))
        picked, said = on_rising(simulation, row, level)  # after the level, so the pick's level has been reached
        changes += picked
        if npc_id not in away:
            names.append(_s(row.get("name")) or npc_id)
            after += said
    if not names:
        return changes, []
    told = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return changes, [f"{told} {'grows' if len(names) == 1 else 'grow'} with you, to level {level}.", *after]


__all__ = ["levelled"]

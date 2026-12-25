"""Those held, and help from outside, as the play screen shows them (docs/rpg/design/stealth-and-intrigue.md, section 18).
Pure.

A companion of the hero's is always shown; anybody else only once the hero found them or a power told of them. Where
they are is said once it is ``known``; before that, only what the power named.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.foundation.state.party_book import member


def _asked_for(simulation: Mapping[str, Any]) -> set[str]:
    """Whom an active quest of the hero's asks to be freed: its own text says by what day."""
    from app.apps.rpg.rules.quest.progress import hero_ways

    found: set[str] = set()
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        if quest.get("status") == "active" and stage < len(steps):
            found |= {_s(condition["freed"]) for _, way, _ in hero_ways(simulation, steps[stage]) for condition in way
                      if condition.get("freed")}
    return found


def captives_card(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Those held whom the hero knows to be: ``name``, ``by``, and the ``price``, ``where`` and ``until`` as far as they
    know them; ``companion`` marks one of the party, whose own card says it."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.intrigue.freeing import name_of, place_name

    out: list[dict[str, Any]] = []
    asked = None
    for npc_id, row in sorted(captives.rows(simulation).items()):
        known, told = row.get("known") is True, _s(row.get("told_as"))
        companion = bool(member(simulation, npc_id))
        if not (known or told or companion):
            continue
        card: dict[str, Any] = {"npc_id": npc_id, "name": name_of(simulation, npc_id)}
        if companion:
            card["companion"] = True
        where = place_name(simulation, _s(row.get("place_id"))) if known else told
        if where:
            card["where"] = where
        if known:
            card["by"] = captives.holders(simulation, npc_id)
            if row.get("why") != "accomplice":  # a law lets a helper out by itself, for nothing
                card["price"] = coins(captives.ransom_of(simulation, npc_id), simulation)
        if row.get("why") == "accomplice":
            card["until"] = "They let them go in the morning, at eight."
        elif row.get("why") == "authored":
            asked = _asked_for(simulation) if asked is None else asked
            person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
            day = _d(person.get("captive")).get("until_day")
            if day and npc_id in asked:
                card["until"] = f"They will wait until day {day}."
        out.append(card)
    return out


def help_card(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Who came by the cells and what they brought, while the hero is held; {} otherwise."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.crime.cells_ways import BROUGHT, brought
    from app.apps.rpg.rules.intrigue.freeing import name_of

    row = brought(simulation)
    if not row or not cells.held(simulation):
        return {}
    return {"name": name_of(simulation, _s(row.get("npc_id"))), "brought": BROUGHT.get(_s(row.get("brings")), "help")}


__all__ = ["captives_card", "help_card"]

"""An author changes someone outright (docs/rpg/design/conduct-and-character.md, section 6; Q-840, Q-856, Q-858). Pure.

A ``fact_effects`` row whose effect is ``character`` (``{"npc": id, "trait": name, "delta": 1 or -1}``, or ``{"npc",
"leaning", "stance": "for" or "against"}``) moves that person one step each time its condition comes true: when it
didn't hold in the facts the campaign held as it was loaded, before anything was folded in, and holds at the turn's
end. Only the two ends of a turn are compared. It needs no roll, neither waits for the limits nor uses them up, and
works for someone ``settled`` too.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import CharacterChanged, StateChange
from app.apps.rpg.rules.character import now as N
from app.apps.rpg.rules.character import table as T


def move_of(effect: Mapping[str, Any]) -> N.Move | None:
    """The one step an effect names, or None for one that names none."""
    if _s(effect.get("trait")):
        delta = effect.get("delta")
        return N.Move(_s(effect.get("trait")), step=delta) if delta in (1, -1) else None
    stance = _s(effect.get("stance"))
    return N.Move(_s(effect.get("leaning")), stance=stance) if effect.get("leaning") and stance in ("for", "against") \
        else None


def written(simulation: Mapping[str, Any], facts_at_load: Mapping[str, Mapping[str, Any]] | None) -> list[StateChange]:
    """The changes of character whose condition came true this turn. Nothing where no facts were recorded at the load:
    that never means that none held."""
    from app.apps.rpg.rules.consequences import fact_effects, holds, world_facts

    if facts_at_load is None:
        return []
    facts = world_facts(simulation)
    today = K.today(simulation)
    made: list[StateChange] = []
    for row in fact_effects(simulation):
        effect, when = _d(row.get("character")), _d(row.get("when"))
        move, npc_id = move_of(effect), _s(effect.get("npc"))
        if move is None or not when or holds(when, facts_at_load) or not holds(when, facts):
            continue
        if not isinstance(K.people(simulation).get(npc_id), Mapping) or not K.alive(simulation, npc_id) \
                or K.is_minor(simulation, npc_id):
            continue
        change = N.made(simulation, npc_id, move, {"event": T.AUTHOR}, today, uses=False)
        if change is not None:  # the next one sees what this one made of them
            made.append(change)
            simulation = _after(simulation, change)
    return made


def _after(simulation: Mapping[str, Any], change: CharacterChanged) -> dict[str, Any]:
    return {**simulation, "characters": B.apply(_sections.characters_of(simulation), change)}


__all__ = ["move_of", "written"]

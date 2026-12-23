"""How far a person trusts whoever they take the hero for (stealth-and-intrigue.md, section 7): ``trust_met``, for the
readers that ask "as they see it"; ``standing_met``, the standing of their group with that somebody; which memories a
person has of the hero, and of the guise in front of them; and ``shown_to_hero``, what the hero could know of it all.
Nothing here is stored. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.seen_as import Seen, THE_HERO, coat_known, disguised, seen_as

RESPECTED = 20  # a group's standing with somebody in its own dress (``consequences.standing_band``)


def seen(simulation: Mapping[str, Any], npc_id: str) -> Seen:
    """``seen_as``, after one lookup for a hero nobody can take for somebody else."""
    return seen_as(simulation, npc_id) if disguised(simulation) else THE_HERO


def shown_trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in the hero as the hero could know it: without what they keep to themself (``held``)."""
    row = _d(_d(simulation.get("relationship_state")).get(npc_id))
    try:
        return int(row.get("trust") or row.get("score") or 0)
    except (TypeError, ValueError):
        return 0


def own_trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in the hero, whomever they take the hero for now."""
    held = S.held(simulation, npc_id)
    own = shown_trust(simulation, npc_id)
    return max(-100, min(100, own + held)) if held else own


def trust_met(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in whoever they take the hero for: a guise's own, from none; else theirs in the hero."""
    whom = seen(simulation, npc_id)
    if not whom.fooled:
        return own_trust(simulation, npc_id)
    row = S.taken(simulation, npc_id)
    same = _s(row.get("look")) == whom.look and _s(row.get("name")) == whom.name
    return int(row.get("trust") or 0) if same else 0


def standing_met(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int] | None:
    """The group a person answers for and its standing with whoever they take the hero for: a stranger's, or one of
    their own's in dress that passes for it."""
    from app.apps.rpg.rules.consequences import standing_with
    from app.apps.rpg.rules.intrigue.guise import passes_for

    group = standing_with(simulation, npc_id)
    if group is None or not seen(simulation, npc_id).fooled:
        return group
    return group[0], RESPECTED if group[0] in passes_for(simulation) else 0


def of_the_hero(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any]) -> bool:
    """Whether a memory is one they know to be of the hero: unmarked, of a guise they saw through at the time, or of a
    look they have found out since."""
    guise = _d(row.get("guise"))
    look = _s(guise.get("look"))
    if not look or row.get("knew") is True:
        return True
    if look == B.FACE:  # a false name on a bare face is found out name by name
        return _d(S.looked(simulation, npc_id, look).get("names")).get(_s(guise.get("name"))) == B.KNOWS
    return S.looked(simulation, npc_id, look).get("seen") == B.KNOWS or coat_known(simulation, npc_id, look)


def of_the_guise(whom: Seen, row: Mapping[str, Any]) -> bool:
    """Whether a memory is of ``whom``, a guise: of the same look, by the same name or before one was given."""
    guise = _d(row.get("guise"))
    return bool(guise) and row.get("knew") is not True and _s(guise.get("look")) == whom.look and (
        _s(guise.get("name")) in ("", whom.name))


def shown_to_hero(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, list[dict[str, Any]]]:
    """How they take the hero and what they remember of them, for the browser (section 7): the same whatever a guise has
    done, and whether or not they have quietly seen through one."""
    from app.apps.rpg.rules.consequences import standing_with
    from app.apps.rpg.rules.dialogue.plan import stance_of
    from app.apps.rpg.rules.people_memory import memories_shown

    return stance_of(shown_trust(simulation, npc_id), standing_with(simulation, npc_id)), memories_shown(simulation, npc_id)


__all__ = ["RESPECTED", "of_the_guise", "of_the_hero", "own_trust", "seen", "shown_to_hero",
           "shown_trust", "standing_met", "trust_met"]

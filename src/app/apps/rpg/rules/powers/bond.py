"""Powers that are lent (docs/rpg/design/powers.md, section 9, Q-769): one of a faith works while its user stands well with
the creed it names, one of a patron while that person's trust in the hero is not below neutral. Belief answers for the
creed (``rules/belief/acts.in_good_standing``). The line for a refusal never says why, and nothing says a god acted. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

UNANSWERED = "You haven't made this right yet, and the words don't come."
NOT_LENT = "You reach for what was lent to you, and it isn't there."


def creed_of(ability: Mapping[str, Any]) -> str:
    return _s(_d(ability.get("needs")).get("creed"))


def patron_of(ability: Mapping[str, Any]) -> str:
    return _s(_d(ability.get("needs")).get("patron"))


def holds(simulation: Mapping[str, Any], ability: Mapping[str, Any], npc_id: str = "") -> bool:
    """Whether the bond behind a power holds here and now, for the hero or a companion; True for one with no bond. Of a
    companion only the creed they hold is known, and no person lends to them (section 8)."""
    creed, patron = creed_of(ability), patron_of(ability)
    if npc_id:
        from app.apps.rpg.rules.belief.creeds import creed_of as theirs

        return not patron and (not creed or theirs(simulation, npc_id) == creed)
    if creed:
        from app.apps.rpg.rules.belief.acts import in_good_standing

        return in_good_standing(simulation, creed)
    if patron:
        from app.apps.rpg.rules.dialogue.disposition import trust_of

        return trust_of(simulation, patron) >= 0
    return True


def refusal(simulation: Mapping[str, Any], ability: Mapping[str, Any], npc_id: str = "") -> str:
    """The line for a power whose bond doesn't hold; "" when it does."""
    if holds(simulation, ability, npc_id):
        return ""
    if npc_id:
        people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
        return f"{_s(_d(people.get(npc_id)).get('name')) or 'They'} can't call on {_s(ability.get('name'))}: it isn't theirs to ask for."
    return UNANSWERED if creed_of(ability) else NOT_LENT


def needs(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """What the growth tree says a lent power asks for while its bond doesn't hold; "" once it does."""
    if holds(simulation, ability):
        return ""
    creed, patron = creed_of(ability), patron_of(ability)
    if creed:
        from app.apps.rpg.rules.belief.world import creed as creed_row

        return f"good standing with {_s(creed_row(simulation, creed).get('name')) or 'its faith'}"
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(patron))
    return f"the trust of {_s(person.get('name')) or 'who lends it'}"


__all__ = ["NOT_LENT", "UNANSWERED", "creed_of", "holds", "needs", "patron_of", "refusal"]

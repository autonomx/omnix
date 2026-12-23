"""Which culture applies (belief-and-culture.md, section 5.2).

**Local culture**, a place's settlement's (else its region's), governs what happens there: hospitality and its
taboo, the culture's taboos for acts done there, festivals kept there. **Home culture** (``culture_of``), a person's
first home settlement's, else its region's, governs what is theirs: their funeral, their household's family customs,
and which culture they belong to for judging and culture standing. A traveller keeps theirs wherever they stand.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import kinship as K

from . import creeds as C
from . import world as W

# The outsiders term (section 5.2): a person of a warm culture gives +1 to the willingness toward a hero they have
# not met, a cold one -1.
OUTSIDERS_TERM = {"warm": 1, "ordinary": 0, "cold": -1}


def local_culture(simulation: Mapping[str, Any], place: str) -> str:
    return W.local_culture(simulation, place)


def culture_of(simulation: Mapping[str, Any], person: str) -> str:
    """The culture ``person`` belongs to: their first home's ("" where it names none; none for the hero)."""
    if not person or person == K.HERO or not W.cultures(simulation):
        return ""
    return W.local_culture(simulation, C.first_home(simulation, person))


def hospitality(simulation: Mapping[str, Any], place: str) -> str:
    return str(W.culture(simulation, local_culture(simulation, place)).get("hospitality") or "ordinary")


def culture_taboos(simulation: Mapping[str, Any], culture_id: str) -> list[str]:
    """A culture's taboos (section 5.1): its own, and ``harm_host`` where it keeps guest-right."""
    row = W.culture(simulation, culture_id)
    taboos = [str(item) for item in row.get("taboos") or ()]
    return [*taboos, W.HARM_HOST] if row.get("hospitality") == "guest_right" else taboos


def family_custom(simulation: Mapping[str, Any], person: str, field: str) -> Any:
    """One field of the family customs that govern ``person``'s household: their home culture's, else the world's
    (field by field; ``ages`` is the world's alone, Q-482). The hero's household reads the culture of the place the
    hero's home is in, else the world's."""
    if field == "ages":
        return K.customs(simulation).get("ages")
    if person == K.HERO:
        home = str(_d(K.family_of(simulation).get("home")).get("place") or "")
        culture_id = W.local_culture(simulation, home) if home else ""
    else:
        culture_id = culture_of(simulation, person)
    own = _d(W.culture(simulation, culture_id).get("family_customs"))
    return own[field] if field in own else K.customs(simulation).get(field)


# A culture's manner of naming (section 5.2), as the newborn's writer is told it.
NAMING_WORDS = {
    "given": "a given name alone",
    "given_family": "a given name, then the family's name",
    "patronymic": "a given name, then the father's given name made a patronymic",
    "matronymic": "a given name, then the mother's given name made a matronymic",
    "house": "a given name, then the name of the house the family belongs to",
    "single": "one single name",
}


def naming_of(simulation: Mapping[str, Any], person: str) -> str:
    """How ``person``'s home culture names its newborns, in words ("" where it names no manner)."""
    kind = str(W.culture(simulation, culture_of(simulation, person)).get("naming") or "")
    return NAMING_WORDS.get(kind, "")


def outsiders_term(simulation: Mapping[str, Any], person: str) -> int:
    """The willingness term of ``person``'s culture toward a hero they have not met: no relationship row with the
    hero; the first row ends it, whatever its trust."""
    from app.apps.rpg.rules.dialogue.disposition import relation_known
    from app.apps.rpg.rules.intrigue import state as intrigue
    from app.apps.rpg.rules.intrigue.esteem import seen

    if intrigue.taken(simulation, person) if seen(simulation, person).fooled else relation_known(simulation, person):
        return 0
    return OUTSIDERS_TERM.get(str(W.culture(simulation, culture_of(simulation, person)).get("outsiders") or ""), 0)


__all__ = ["NAMING_WORDS", "OUTSIDERS_TERM", "culture_of", "culture_taboos", "family_custom", "hospitality",
           "local_culture", "naming_of", "outsiders_term"]

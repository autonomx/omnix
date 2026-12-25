"""The hero's standing with a creed and with a culture where they are asked, and the willingness terms they give
(belief-and-culture.md, sections 7.4 and 7.5, and the outsiders term of 5.2). Read only: nothing is stored.

A creed's standing reads what has arrived of word at the settlement (judged by the creed's tenets alone), the
``profaned`` records against it that still count and are not forgiven, the hero's rites in the last 30 days and a
``renounced`` record of it. A culture's reads only its ``profaned`` records, leaving out those that also offend the
person's own creed (their creed term judges those). Light leaves out profanation, renouncing and every negative term.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K

from . import creeds as C
from . import cultures as U
from app.apps.rpg.foundation.state import belief_record as St
from . import world as W

HEARD_CAP = 2  # what was heard there, judged by the tenets: -2..+2
PROFANED_CAP, STRICT_PROFANED_CAP = 3, 5  # profanation's points, at most
RITE_DAYS = 30
TIERS = ((4, "revered"), (2, "welcome"), (-1, "unremarked"), (-3, "doubted"))  # else shunned
CULTURE_TIERS = ((0, "unremarked"), (-2, "doubted"))  # else shunned
CREED_TERM = {"revered": 2, "welcome": 1, "unremarked": 0, "doubted": -1, "shunned": -2, "anathema": -2}
CULTURE_TERM = {"unremarked": 0, "doubted": -1, "shunned": -2}
ANATHEMA = "anathema"
PROFANED, RENOUNCED = "profaned", "renounced"


def _heard(simulation: Mapping[str, Any], settlement: str, day: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Word's reputation of the hero at ``settlement`` and the records that have arrived there and still count."""
    from app.apps.rpg.foundation.state import word_book as WS
    from app.apps.rpg.rules.word.reputation import reputation

    read = reputation(simulation, settlement, day)
    rows = WS.words(simulation)
    return read, [rows[_s(item.get("word_id"))] for item in read["words"] if _s(item.get("word_id")) in rows]


def _violates(row: Mapping[str, Any], kind: str, holder: str) -> bool:
    return any(_s(_d(entry).get("kind")) == kind and _s(_d(entry).get("id")) == holder
               for entry in _l(_d(row.get("belief")).get("violations")))


def _cap(simulation: Mapping[str, Any]) -> int:
    return STRICT_PROFANED_CAP if W.mode(simulation) == "strict" else PROFANED_CAP


def _within(day: int, last: int | None) -> bool:
    return last is not None and 0 <= day - last < RITE_DAYS


def points(simulation: Mapping[str, Any], creed_id: str, settlement: str, day: int) -> int:
    """The creed's points at ``settlement`` on ``day`` (section 7.4)."""
    from app.apps.rpg.rules.word.reputation import PROFANE as PROFANE_TRAIT, sign_by

    read, arrived = _heard(simulation, settlement, day)
    tenets = W.tenets(simulation, creed_id)
    # the ``profane`` trait is profanation's own line below, against the creed it offended and forgiven by it: never
    # counted here as well
    score = max(-HEARD_CAP, min(HEARD_CAP, sum(sign_by(tenets, trait) for trait in read["traits"]
                                               if trait != PROFANE_TRAIT)))
    if W.judging_on(simulation):
        forgiven = St.forgiven_through(simulation, creed_id)
        profaned = sum(1 for row in arrived if _s(row.get("act")) == PROFANED and _violates(row, "creed", creed_id)
                       and (forgiven is None or int(row.get("minute") or 0) > forgiven))
        score -= min(_cap(simulation), profaned)
        if any(_s(row.get("act")) == RENOUNCED and _s(_d(row.get("belief")).get("creed")) == creed_id
               for row in arrived):
            score -= 1
    last = St.last_days(simulation, creed_id)
    kept = 1 if _within(day, last.get("service")) else 0
    walked = 1 if _within(day, last.get("pilgrimage")) else 0
    score += min(2, kept + 2 * walked)
    score += 1 if _within(day, last.get("offering")) else 0
    return score


def _anathema(simulation: Mapping[str, Any], creed_id: str, settlement: str, day: int) -> bool:
    """An anathema against the hero in force for this creed whose word has arrived at the settlement."""
    rows = _d(_d(_sections.politics_of(simulation)).get("anathemas"))
    words = {_s(row.get("word")) for row in map(_d, rows.values())
             if _s(row.get("subject")) == K.HERO and _s(row.get("creed")) == creed_id}
    from app.apps.rpg.foundation.state import word_book as WS
    from app.apps.rpg.rules.word.telling import arrived

    return any(word and arrived(WS.word(simulation, word), settlement, day) for word in sorted(words))


def standing(simulation: Mapping[str, Any], creed_id: str, settlement: str, day: int) -> str:
    """The hero's standing with ``creed_id`` at ``settlement``: revered, welcome, unremarked, doubted, shunned, or
    anathema."""
    if not creed_id or not W.creed(simulation, creed_id):
        return "unremarked"
    if _anathema(simulation, creed_id, settlement, day):
        return ANATHEMA
    score = points(simulation, creed_id, settlement, day)
    return next((name for floor, name in TIERS if score >= floor), "shunned")


def culture_points(simulation: Mapping[str, Any], culture_id: str, person: str, day: int) -> int:
    """A culture's points with ``person`` where they are (section 7.5): its ``profaned`` records heard there,
    leaving out those that also offend the person's own creed."""
    if not W.judging_on(simulation):
        return 0
    from app.apps.rpg.rules.word.reputation import person_settlement

    own = C.creed_of(simulation, person)
    _read, arrived = _heard(simulation, person_settlement(simulation, person), day)
    count = sum(1 for row in arrived if _s(row.get("act")) == PROFANED and _violates(row, "culture", culture_id)
                and not (own and _violates(row, "creed", own)))
    return -min(_cap(simulation), count)


def culture_standing(simulation: Mapping[str, Any], culture_id: str, person: str, day: int) -> str:
    score = culture_points(simulation, culture_id, person, day) if culture_id else 0
    return next((name for floor, name in CULTURE_TIERS if score >= floor), "shunned")


def creed_term(simulation: Mapping[str, Any], npc_id: str, day: int) -> int:
    """A believer's willingness term from standing where they are: held to +-1 for an observant believer, to 0 for a
    lax one; Light keeps only a positive term."""
    from app.apps.rpg.rules.word.reputation import person_settlement

    creed_id, devotion = C.belief_of(simulation, npc_id)
    if not creed_id or devotion in ("none", "lax"):
        return 0
    term = CREED_TERM[standing(simulation, creed_id, person_settlement(simulation, npc_id), day)]
    if devotion == "observant":
        term = max(-1, min(1, term))
    return term if W.judging_on(simulation) else max(0, term)


def culture_term(simulation: Mapping[str, Any], npc_id: str, day: int) -> int:
    return CULTURE_TERM[culture_standing(simulation, U.culture_of(simulation, npc_id), npc_id, day)]


def willingness_terms(simulation: Mapping[str, Any], npc_id: str, day: int | None = None) -> int:
    """Belief's terms in a person's willingness toward the hero: creed, culture, and the culture's outsiders term;
    0 in a world with no creed and no culture."""
    if not W.any_belief(simulation):
        return 0
    from app.apps.rpg.rules.intrigue.esteem import seen

    if seen(simulation, npc_id).fooled:  # a creed has no standing with somebody nobody has met: outsiders alone
        return U.outsiders_term(simulation, npc_id)
    day = K.today(simulation) if day is None else day
    return (creed_term(simulation, npc_id, day) + culture_term(simulation, npc_id, day)
            + U.outsiders_term(simulation, npc_id))


__all__ = ["ANATHEMA", "CREED_TERM", "CULTURE_TERM", "RITE_DAYS", "TIERS", "creed_term", "culture_points",
           "culture_standing", "culture_term", "points", "standing", "willingness_terms"]

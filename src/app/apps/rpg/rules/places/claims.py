"""The narrator's claims about the world's buildings (building-and-places.md, section 13): that one is in ruins or
whole, boarded up or open, that the work on it is finished or isn't. Pure.

Only the places with something to say are looked at: those that aren't sound, or that the hero believes aren't, and
those with a work open or lately ended. Each is checked by its own name (Q-14), against what the **hero** knows of it
(``known.known_condition``), in the narrator's own words and never in what somebody says. As in ``fact_claims``, a
doubtful sentence passes, and a claim is refused in the same words whether it is untrue or only unheard of."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import places_book as B
from app.apps.rpg.rules.fact_claims import CLAUSE, SENTENCE, SPOKEN, hedged, name_pattern
from app.apps.rpg.rules.life_claims import NAME_LEAST
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules.places.known import known_condition
from app.apps.rpg.foundation.state.place_condition import conditions

RUINED, BOARDED, HURT, OPEN, WHOLE, DONE, UNDONE = "ruined", "boarded", "hurt", "open", "whole", "done", "undone"
SAYS = {RUINED: "in ruins", BOARDED: "out of use", HURT: "damaged", OPEN: "open", WHOLE: "whole again",
        DONE: "the work on it finished", UNDONE: "the work on it unfinished"}
# What may be said of a place, by how the hero knows it to be.
_MAY = {B.SOUND: {OPEN, WHOLE}, B.DAMAGED: {OPEN, HURT}, B.SHUT: {BOARDED, HURT}, B.RUINED: {RUINED, BOARDED, HURT}}


def _works(simulation: Mapping[str, Any]) -> dict[str, set[str]]:
    """What may be said of the work on each place that has one open or lately ended: nothing of one the hero can't
    know of."""
    from app.apps.rpg.rules.places.works_told import spoken_of

    return {place: ({DONE, WHOLE} if done else {UNDONE}) if knows else set()
            for place, (done, knows) in spoken_of(simulation).items()}


def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Each place there is something to check of, by name: ``may`` holds what may be said of it, and ``work`` whether
    there is a work to speak of. Two places of one name: either may be meant."""
    works = _works(simulation)
    part = _sections.place_works_of(simulation)
    hurt = {*conditions(simulation), *B.rows(part, B.HERO_KNOWS)}
    ids = hurt | set(works)
    if not ids:
        return {}
    locations = _d(C.world_of(simulation).get("locations"))
    ids |= {place for place, row in locations.items() if _s(_d(row).get("site_id")) in hurt}  # the rooms in them
    names: dict[str, list[str]] = {}
    for place, row in sorted(locations.items()):
        name = re.sub(r"^(?:the)\s+", "", _s(_d(row).get("name")).strip(), flags=re.I)
        if len(name) >= NAME_LEAST and name[:1].isupper():
            names.setdefault(name, []).append(place)
    found: dict[str, dict[str, Any]] = {}
    for name, places in names.items():
        if ids.isdisjoint(places):
            continue
        may: set[str] = set()
        for place in places:
            may |= _MAY.get(known_condition(simulation, place), set()) | works.get(place, set())
        found[name] = {"may": sorted(may), "work": any(place in works for place in places)}
    return found


_IS = r"(?:is|was|are|were|stands?|stood|lies|lay|sits?|sat|remains?|looks?|looked|'s|\u2019s)"
_HAS = r"(?:has|had|has\s+been|had\s+been|was|is)"
_HOW = r"(?:\s+(?:now|still|all|just|already|finally|at\s+last|once\s+more|again|badly|half|partly|mostly|quite|completely|" \
       r"entirely|little\s+more\s+than|nothing\s+but|only))*"
_WHOLLY = _HOW.replace("badly|half|partly|mostly|", "")  # half built isn't built
_WHOLE_WORD = r"(?=\s*(?:[.,;:!?)\u2014]|$)|\s+(?:now|again|and|at\s+last|once\s+more|since|after|with|by|from|in|on|" \
              r"at|for\s+good|to)\b)"
_AFTER: dict[str, str] = {  # what follows the name
    RUINED: rf"(?:{_IS}{_HOW}\s+(?:in\s+ruins|ruined|(?:a|an|the)\s+(?:\w+\s+)?(?:ruin|shell|heap\s+of\s+(?:rubble|ash(?:es)?|"
            rf"stones?))|rubble|razed|levelled|gutted|gone\s+to\s+ash(?:es)?)|{_HAS}{_HOW}\s+(?:burn(?:ed|t)\s+"
            rf"(?:down|to\s+the\s+ground)|collapsed|fallen\s+in|come\s+down)|burn(?:ed|t)\s+(?:down|to\s+the\s+ground)|"
            rf"collapsed)",
    BOARDED: rf"{_IS}{_HOW}\s+(?:boarded(?:\s+up)?|out\s+of\s+use|abandoned|(?:closed|shut)\s+(?:for\s+good|up\s+since))",
    HURT: rf"(?:{_IS}{_HOW}\s+(?:damaged|scorched|charred|burn(?:ed|t)|missing\s+(?:half\s+)?(?:its|the)\s+roof))",
    OPEN: rf"{_IS}{_HOW}\s+(?:open(?:\s+(?:for\s+(?:business|trade|custom)|again))?|back\s+in\s+(?:use|business))",
    WHOLE: rf"{_IS}{_WHOLLY}\s+(?:whole|intact|undamaged|unharmed|unscathed|untouched|(?:as\s+)?good\s+as\s+new|repaired|"
           rf"rebuilt|mended|restored|standing\s+again)|{_HAS}{_WHOLLY}\s+(?:been\s+)?(?:repaired|rebuilt|mended|restored)",
    DONE: rf"{_IS}{_WHOLLY}\s+(?:finished|complete|completed|built)|{_HAS}{_WHOLLY}\s+been\s+(?:finished|completed)",
    UNDONE: rf"{_IS}{_HOW}\s+(?:unfinished|half[-\s]built|half[-\s]finished|half[-\s]done|not\s+yet\s+(?:finished|done))",
}
_BEFORE: dict[str, str] = {  # what comes before it
    RUINED: r"(?:the\s+)?(?:ruins?|rubble|ashes|(?:\w+\s+)?shell|(?:charred\s+|burnt\s+)?remains|what\s+(?:is|was)\s+left)"
            r"\s+of\s+(?:the\s+)?",
}
_SPOKEN_OF = {
    RUINED: r"ruin|burn|shell|rubble|collaps|gutted|raz", BOARDED: r"board|out\s+of\s+use|closed|shut|abandon",
    HURT: r"damag|burn|scorch|char|roof|crack", OPEN: r"\bopen|business|\bin\s+use",
    WHOLE: r"whole|repair|rebuil|mend|restor|undamaged|intact", DONE: r"finish|complet|built|done",
    UNDONE: r"unfinish|half|not\s+yet|work",
}


def claimed(text: str, known: Mapping[str, Mapping[str, Any]], evidence: Iterable[str] = ()) -> list[str]:
    """What ``text`` claims of a place that the hero couldn't know, as ``"<name>: <what>"``. ``evidence`` is what the
    turn tells, line by line: a sentence of it that speaks so of the same place bears the claim out."""
    told = [sentence for line in evidence for sentence in SENTENCE.split(line)]
    found: list[str] = []
    names = sorted(known, key=lambda name: (-len(name), name))
    for sentence in SENTENCE.split(SPOKEN.sub(" ", text)):
        if sentence.rstrip().endswith("?"):
            continue
        for clause in CLAUSE.split(sentence):
            for name in names:
                if name not in clause:
                    continue
                held = known[name]
                for what in SAYS:
                    if what in _l(held.get("may")) or what in (DONE, UNDONE) and held.get("work") is not True:
                        continue
                    match = re.search(rf"{name_pattern(name)}\s*(?i:{_AFTER[what]}){_WHOLE_WORD}", clause)
                    if match is None and what in _BEFORE:
                        match = re.search(rf"(?i:{_BEFORE[what]}){name_pattern(name)}", clause)
                    if match is None or hedged(clause, match, sentence) or _told_of(name, what, told):
                        continue
                    if (said := f"{name}: {SAYS[what]}") not in found:
                        found.append(said)
    return found


def _told_of(name: str, what: str, told: Iterable[str]) -> bool:
    lowered = name.casefold()
    return any(lowered in sentence.casefold() and re.search(_SPOKEN_OF[what], sentence, re.I) for sentence in told)


__all__ = ["SAYS", "claimed", "facts"]

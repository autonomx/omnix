"""What the narrator is told of sickness, and its claims checked against it (disease-and-medicine.md, section 9; Q-14).

``telling`` is the party's conditions in the world's words and the outbreak where the hero stands, as the place's mood:
never a course's future. ``facts`` and ``claimed`` refuse a narration that says someone fell ill or was cured when no
turn committed it, by subject and for precision over reach, as ``rules/life_claims.py`` does for lives and deaths
(whose check refuses an uncommitted death of a sickness as any other).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.life_claims import NAME_LEAST, _counts, _ENDS, _SENTENCE, name_words
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health.effects import HERO, rows_of
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.party_book import all_members

YOU = "you"
_ILLNESS = r"(?i:fever|flu|pox|plague|cough|flux|sickness|illness|infection|contagion)"
_ILL = r"(?i:ill|sick|feverish|poorly|unwell|bedridden)"
_VERY = r"(?i:(?:very|gravely|badly|quite|terribly|dangerously)\s+)?"
_AFTER = rf"(?:{_ENDS}|(?=\s+(?i:with\s+(?:a|the)\s+{_ILLNESS}|again|now|today|and)\b))"
# The rules' own words for either, in the turn's evidence: the prose may then say so of whom it likes.
_SAID_ILL = re.compile(rf"\b(?:{_ILL}|{_ILLNESS}|ailing|coughing|poisoned|infected)\b")
_SAID_CURED = re.compile(r"\b(?i:cured?|cures|recover\w*|no longer (?:ill|sick)|well again|over the|passes|clears?)\b")


def telling(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """``party`` (who, and how they are, in words) and ``place`` (the outbreak there, as a mood); {} for neither."""
    from app.apps.rpg.rules.health import outbreaks
    from app.apps.rpg.rules import illness_kits as kits
    from app.apps.rpg.rules.health.words import told
    from app.apps.rpg.rules.routines import clock, hero_location
    from app.apps.rpg.foundation.state import word_book as W

    now, world = clock(simulation), _d(_sections.world_model_of(simulation))
    party = []
    for who, name in ((HERO, "the hero"), *((_s(row.get("npc_id")), _s(row.get("name")) or "a companion")
                                            for row in all_members(simulation))):
        if words := told(simulation, rows_of(simulation, who), now):
            party.append(f"{name}: {', '.join(words)}")
    found: dict[str, Any] = {"party": party} if party else {}
    settlement = settlement_of(world, hero_location(simulation))
    here = outbreaks.at(simulation, settlement, now // DAY) if settlement else []
    if here:
        heard = W.heard(simulation, f"outbreak:{_s(here[0].get('id'))}")
        found["place"] = f"{kits.label(simulation, _s(here[0].get('kind'))) if heard else 'a sickness'} is going round here"
    return found


def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """The hero (``you``) and each named person, by their name and each word of a longer one: whether they are ill as
    anyone could know, and whether they are getting over an illness or have; ``word`` as in ``family.claims.facts``."""
    from app.apps.rpg.rules.routines import clock

    now = clock(simulation)
    found = {YOU: {**_how(rows_of(simulation, HERO), now), "word": False}}
    for person, row in sorted(K.people(simulation).items()):
        name = _s(_d(row).get("name")).strip()
        if len(name) < NAME_LEAST or person == K.HERO:
            continue
        mine = _how(rows_of(simulation, person), now)
        for key, word in name_words(name):
            held = found.setdefault(key, {"ill": False, "cured": False, "word": True})
            held["ill"] |= mine["ill"]
            held["cured"] |= mine["cured"]
            held["word"] &= word
    return found


def _how(rows: Any, now: int) -> dict[str, bool]:
    rows = [_d(row) for row in _l(list(rows or ()))]
    stages = {C.stage(row, now) for row in C.courses(rows)}
    kinds = {_s(row.get("kind")) for row in rows}
    return {"ill": bool(stages & {C.SICK, C.GRAVE, C.RECOVERING} or kinds & {"sick", "poisoned"}
                        or any(row.get("known") is True for row in C.courses(rows))),
            "cured": bool(stages & {C.RECOVERING, C.OVER} or C.IMMUNE in kinds)}


def _patterns(name: str) -> dict[str, list[re.Pattern[str]]]:
    you = name == YOU
    who = r"\b(?i:you)\b" if you else rf"\b{re.escape(name)}\b(?!['’]s)"
    whose = r"\b(?i:your)" if you else rf"\b{re.escape(name)}['’]s"
    be = r"(?i:are|is|was|were|have\s+been|has\s+been|have|has|had)"
    return {
        "ill": [re.compile(rf"{who}\s+(?:{be}\s+)?(?i:are|is|fall|falls|fell|fallen|lie|lies|lay|look|looks|take|took|taken)\s+{_VERY}{_ILL}{_AFTER}"),
                re.compile(rf"{who}\s+(?:{be}\s+)?(?i:caught|catch|catches|contracts?|contracted|come\s+down\s+with|comes\s+down\s+with|came\s+down\s+with)\s+"
                           rf"(?i:a|an|the)\s+(?:\w+\s+)?{_ILLNESS}\b"),
                re.compile(rf"{whose}\s+{_ILLNESS}\b(?!\s+(?i:dream|pitch))")],
        "cured": [re.compile(rf"{who}\s+{be}\s+(?i:(?:now|fully|finally|quite)\s+)?(?i:cured|recovered)(?!\s+(?i:from\s+the\s+(?:shock|fall|blow|climb|surprise)|your|his|her|their|the))\b"),
                  re.compile(rf"{whose}\s+{_ILLNESS}\s+(?i:breaks|broke|has\s+broken|is\s+gone|has\s+gone|has\s+passed|passes|lifts|lifted|has\s+lifted|leaves)\b"),
                  re.compile(rf"{who}\s+(?:{be}\s+)?(?i:shake|shakes|shook|shaken)\s+off\s+(?i:the|a)\s+{_ILLNESS}\b")],
    }


def claimed(text: str, known: Mapping[str, Mapping[str, bool]], evidence_text: str = "") -> list[str]:
    """What ``text`` claims that nobody committed, as ``"<who> <ill | cured>"``."""
    said_ill, said_cured = _SAID_ILL.search(evidence_text), _SAID_CURED.search(evidence_text)
    found: list[str] = []
    sentences = _SENTENCE.split(text)
    for name, held in sorted(known.items(), key=lambda item: (-len(item[0]), item[0])):
        if name != YOU and name not in text:
            continue
        word = held.get("word") is True
        whole = word and any(other in text for other, row in known.items()
                             if other != name and row.get("word") is not True and name in other.split())
        for what, patterns in _patterns(name).items():
            if held.get(what) or (said_ill if what == "ill" else said_cured):
                continue
            if any(_counts(match, sentence, word=word, whole=whole)
                   for sentence in sentences for pattern in patterns for match in pattern.finditer(sentence)):
                found.append(f"{name} {what}")
    return found


__all__ = ["YOU", "claimed", "facts", "telling"]

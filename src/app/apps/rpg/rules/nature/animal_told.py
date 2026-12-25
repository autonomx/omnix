"""The hero's animal as others are told of it (living-nature.md, sections 7 and 8): the narrator, the check of what the
prose claims of it, and its card on the play screen. Pure.

``told`` is what stands: its name and kind, where it is, whether it is hurt or hungry, and how it is with the hero in
one word made from its trust. The trust's own number is never told, nor what it will do next.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.animal_book import STAYING, WITH
from app.apps.rpg.rules.family.claims import _SENTENCE, _counts
from app.apps.rpg.rules.nature import animals, winning

_BESIDE = (r"(?:at|by|to) (?:your|the hero's) (?:side|heels?|feet|knee)|beside (?:you|the hero)|next to (?:you|the hero)")
_DIED = r"(?:is|lies|falls|lay|fell|drops|dropped|was) dead|(?:is|was) (?:killed|slain)|dies|died"
_HEROS = r"(?:your|the hero's)"
# Words of a creature's name that say what kind of a beast it is in every world: said with "your", they claim one.
_COMMON = frozenset({"wolf", "dog", "hound", "cat", "bear", "fox", "hawk", "falcon", "horse", "boar"})


def told(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The animal as it stands, in words; {} for none."""
    from app.apps.rpg.rules.routines import clock

    row = animals.animal(simulation)
    if not row:
        return {}
    away = row.get("state") == animals.AWAY
    return {"name": _s(row.get("name")), "kind": _kind(simulation, row), "where": _where(simulation, row),
            "at_side": bool(animals.at_side(simulation)),
            "hurt": away or animals.hurt(row), "hungry": not away and animals.hungry(row, clock(simulation) // animals.DAY),
            "manner": animals.manner(row)}


def _kind(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    return _s(animals.definition(simulation, row).get("name")) or "animal"


def _where(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    if row.get("state") == animals.AWAY:
        return "gone off to mend; it will be back"
    if row.get("place") == WITH:
        return "at your side"
    place = animals.place_name(simulation, _s(row.get("place_id")))
    if row.get("place") == STAYING:
        return f"staying at {place}"
    return "waiting for you outside" if animals.at_hand(simulation) else f"waiting for you at {place}"


# -- what the prose may claim ---------------------------------------------------------------------------------------------
def facts(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What a claim about an animal of the hero's is checked against: ``beasts``, the words for the world's beasts that
    aren't the hero's in any way; ``own``, those for theirs, and the ``name`` they gave it; and whether it is at their side."""
    from app.apps.rpg.rules import ecology
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows

    row = animals.animal(simulation)
    kind = _kind(simulation, row) if row else ""
    name = _s(row.get("name")) if _s(row.get("name")).casefold() != kind.casefold() else ""
    rides = [_s(definition_of(simulation, ride_id_of(one)).get("name")) for one in ride_rows(simulation)]
    theirs = {word for one in (kind, name, *rides) for word in _words(one)}
    if rides:  # whatever it is called, a hero with a mount may be said to have a horse
        theirs.add("horse")
    beasts = _COMMON.union(*(_words(_s(kind.get("name"))) for kind in ecology.definitions(simulation).values()
                             if winning.told_a_beast(kind)))
    return {"beasts": sorted(beasts - theirs), "own": sorted(_words(kind)), "name": name,
            "at_side": bool(animals.at_side(simulation))}


def _words(name: str) -> set[str]:
    """A beast's whole name, and its last word where that is a common one ("grey wolf": "wolf")."""
    whole = " ".join(name.casefold().split())
    last = whole.rsplit(" ", 1)[-1]
    return {word for word in (whole, last if last in _COMMON else "") if word}


def claimed(text: str, known: Mapping[str, Any], evidence_text: str = "") -> list[str]:
    """What ``text`` claims of an animal of the hero's that isn't so: one they haven't, theirs at their side when it
    isn't, or theirs dead, which it never is. What the turn's evidence says itself is no claim."""
    found = []
    for beast in map(str, _l(known.get("beasts"))):
        form = rf"\b{_HEROS} {re.escape(beast)}\b"
        if _says(text, form) and not re.search(form, evidence_text, re.I):
            found.append(f"a {beast} of the hero's")
    own, name = [str(word) for word in _l(known.get("own"))], _s(known.get("name"))
    if own:  # another of its kind may stand or die there: only "your wolf", or the name it was given, means the hero's
        whose = rf"\b(?:{_HEROS} (?:{'|'.join(map(re.escape, own))}){rf'|(?-i:{re.escape(name)})' if name else ''})\b(?!['’]s)"
        called = name or f"the hero's {own[-1]}"
        if not known.get("at_side") and _says(text, rf"{whose}[^.!?;]{{0,40}}\b(?:{_BESIDE})", evidence_text):
            found.append(f"{called} at the hero's side")
        if _says(text, rf"{whose} (?:{_DIED})\b", evidence_text):
            found.append(f"{called} dead")
    return found


def _says(text: str, form: str, evidence_text: str = "") -> bool:
    pattern = re.compile(form, re.I)
    return not pattern.search(evidence_text) and any(
        _counts(match, part, word=False, whole=True) for part in _SENTENCE.split(text) for match in pattern.finditer(part))


# -- its card (section 8) -------------------------------------------------------------------------------------------------
def card(simulation: Mapping[str, Any], orders: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The animal's card in the Party panel; ``orders`` are the scene cards for what it can be told now. {} for none."""
    held = told(simulation)
    if not held:
        return {}
    row = animals.animal(simulation)
    return {**held, "hp": int(row.get("hp") or 0), "max_hp": int(row.get("max_hp") or 0), "guards": row.get("guards") is True,
            "orders": [dict(_d(one)) for one in orders]}


__all__ = ["card", "claimed", "facts", "told"]

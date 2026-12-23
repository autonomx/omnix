"""Of whom kin are told (stealth-and-intrigue.md, section 7, "Kin who hear of it"): news of a killing, an attack or a
quest done names whoever its teller took the hero for. Pure.

- A teller who openly takes the hero for the hero: ``blamed``, as ever. Any other: ``guise``, the look and the name, and
  not ``blamed``, one who has seen through it and says nothing too. Nobody saw it: neither.
- A false name on a bare face is no guise for a killing or an attack, since the face was seen; for a quest it is.
- A hearer who saw a killing goes by their own eyes.
- ``turned_out``: whether the look is the hero's for somebody by now, which makes the news the hero's.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import THE_HERO, Reading, Taken, in_look


def _row(whom: Taken) -> dict[str, Any]:
    return {"blamed": True} if whom.openly else {"blamed": False, "guise": whom.guise}


def _by_face(whom: Taken) -> Taken:
    """What was done to a face is the face's, whatever it was called."""
    return THE_HERO if whom.look == B.FACE else whom


@dataclass(frozen=True)
class Told:
    """Of whom one piece of news is told: ``row``, and of a killing what those who saw it saw themselves."""

    row: Mapping[str, Any]
    eyes: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)

    def to(self, hearer: str) -> dict[str, Any]:
        return dict(self.eyes.get(hearer) or self.row)


def of_a_killing(simulation: Mapping[str, Any], saw: Sequence[str], whom: Reading) -> Told:
    """``saw``: who saw the hero do it. One who openly knows the hero tells everybody; else the look is told of."""
    seen = {npc: _by_face(whom.of(simulation, npc)) for npc in saw}
    if not seen:
        return Told({"blamed": False})
    tells = next((one for one in seen.values() if one.openly), None) or next(
        (one for one in seen.values() if one.name), None) or next(iter(seen.values()))
    return Told(_row(tells), {npc: _row(one) for npc, one in seen.items()})


def of_an_attack(simulation: Mapping[str, Any], victim: str, whom: Reading) -> Told:
    return Told(_row(_by_face(whom.of(simulation, victim))))


def of_a_rescue(simulation: Mapping[str, Any], freed: str, whom: Reading) -> Told:
    """Kin hear of a rescue from the one who was freed: of the hero only when they openly take them for the hero."""
    return Told(_row(whom.of(simulation, freed)))


def of_a_quest_done(simulation: Mapping[str, Any], giver: str, quest_id: str, whom: Reading) -> Told:
    from app.apps.rpg.rules.intrigue.as_seen import of_a_quest

    return Told(_row(of_a_quest(simulation, giver, quest_id, whom, done=True)))


def _of(row: Mapping[str, Any]) -> tuple[str, str]:
    """Of whom a record was told as it was sent, to tell one piece of news from another."""
    guise = _d(row.get("guise"))
    look = _s(guise.get("look"))
    return (look, _s(guise.get("name")) if look == B.FACE else "") if look else (B.HERO if row.get("blamed") else "", "")


def its_id(sent: Mapping[str, Mapping[str, Any]], base: str, of: Mapping[str, Any]) -> str:
    """The record's id: ``base``, or with ``:2``, ``:3`` where the same people have news of somebody else that day; ""
    where they have this news already. It never names the look, since ids are sent to the browser."""
    number, record_id = 1, base
    while record_id in sent:
        if _of(sent[record_id]) == _of(of):
            return ""
        number += 1
        record_id = f"{base}:{number}"
    return record_id


def turned_out(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the look a record names is the hero's for its recipient by now: they found it out (for a killing, though
    they keep it to themself), or the law or the settlement where they live has the hero's name for it."""
    guise, to = _d(row.get("guise")), _s(row.get("to"))
    look = _s(guise.get("look"))
    if not look or row.get("blamed") is True or row.get("event") == "rescued":  # good is never moved (Q-912)
        return False
    whom = in_look(simulation, to, look, _s(guise.get("name")))
    if whom.openly or (whom.knew and row.get("event") == "killed"):
        return True
    tied = _d(S.guise(simulation, look).get("tied"))
    if not tied:
        return False
    from app.apps.rpg.rules.crime.law import law_at
    from app.apps.rpg.rules.word.reputation import person_settlement

    settlement = person_settlement(simulation, to)
    return settlement in tied or bool(settlement and law_at(simulation, settlement) in tied)


def heard_as(simulation: Mapping[str, Any], row: Mapping[str, Any], about: str) -> str:
    """What the recipient of a landed record heard, after "I heard"; ``about``: the name of whom it happened to."""
    event, guise = _s(row.get("event")), _d(row.get("guise"))
    if event == "died":
        return f"{about} died"
    if row.get("blamed") and row.get("named") is not None:  # it was told of somebody else first
        return f"it was the hero who {event} {about}"
    who = "somebody"
    if row.get("blamed"):
        who = "the hero"
    elif guise:
        who = _s(guise.get("name")) or S.words(simulation, _s(guise.get("look"))) or who
    return {"killed": f"{who} killed {about}", "attacked": f"{who} attacked {about}",
            "rescued": f"{who} freed {about}",
            "quest": f"{who} did {about} a good turn"}.get(event, f"news of {about}")


__all__ = ["Told", "heard_as", "its_id", "of_a_killing", "of_a_quest_done", "of_a_rescue", "of_an_attack", "turned_out"]

"""``organize``: people of one settlement who share a grievance press it on their polity together
(docs/rpg/design/lives-that-change.md, section 4, Q-729 and Q-730). Pure.

It answers its leader's open ``short`` (the polity's relief: ``scarcity``) or a ``wronged`` from an act nobody was
held for (its law: ``crime``), when two more adults of the settlement have the same grievance open; up to four more
join. A talk, the leader with each of them; done, ``OthersPetitioned`` weighs on that issue at the polity's next
sitting, half a hero's petition a person, and a crowd of five or more is noticed (Q-730): word of it, released in
their settlement (``word.records.told``). It never decides a sitting nor starts a rising, and in a world without a
government it does nothing. The trouble stays open: a petition is no answer yet.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import OthersPetitioned, StateChange
from app.apps.rpg.rules.undertakings.kinds import talk as T
from app.apps.rpg.foundation.state.settlements import settlement_at as settlement_of
from app.apps.rpg.foundation.state.authorities import sovereign_of

KIND = "organize"
ANSWERS = ("short", "wronged")
LAWLESS = False
JOINED = 2  # the others who must join the leader: three at least (Q-730)
JOINED_MOST = 4  # five in all at most
CROWD = 5  # a crowd the ruler's people notice


def weight(character: Any) -> int:
    return character.trait("candour") + character.trait("temper")


def issue_of(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> str:
    """The issue a trouble is a grievance on, or ''."""
    from app.apps.rpg.rules.crime.others import acts

    kind = _s(trouble.get("kind"))
    if kind == "short":
        return "scarcity"
    cause = _d(trouble.get("cause"))
    if kind == "wronged" and _s(cause.get("from")) == "act":
        act = _d(acts(simulation).get(_s(cause.get("act"))))
        doers = _d(act.get("doers"))
        if act and not any(_s(_d(doer).get("state")) in ("held", "served") for doer in doers.values()):
            return "crime"  # the watch left it unanswered
    return ""


def polity_of(simulation: Mapping[str, Any], settlement: str) -> str:
    """The polity that sits over the settlement and has a sitting to press, or ''."""
    from app.apps.rpg.foundation.state import politics_book as P

    if not P.has_politics(simulation):
        return ""
    polity_id = sovereign_of(simulation, settlement)
    return polity_id if polity_id and P.polity(simulation, polity_id) else ""


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    return bool(issue_of(simulation, trouble))


def _grieved(simulation: Mapping[str, Any], settlement: str, issue: str) -> list[str]:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.undertakings.people import residents, unasked
    from app.apps.rpg.rules.undertakings.troubles import open_of

    never = unasked(simulation, lawless=False)
    return [npc for npc in residents(simulation).get(settlement) or () if not K.is_minor(simulation, npc)
            and npc not in never and any(issue_of(simulation, row) == issue for row in open_of(simulation, npc))]


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(issue, the two to four who join) for each grievance of theirs two more here share, while the polity has no
    people's petition already waiting."""
    from app.apps.rpg.foundation.state import politics_book as P
    from app.apps.rpg.rules.undertakings.troubles import open_of

    polity_id = polity_of(simulation, settlement)
    if not polity_id or _d(P.polity(simulation, polity_id).get("people_petition")):
        return []
    issues = sorted({issue_of(simulation, row) for row in open_of(simulation, npc_id)} - {""})
    out = []
    for issue in issues:
        others = [one for one in _grieved(simulation, settlement, issue) if one != npc_id]
        if len(others) >= JOINED:
            out.append((issue, sorted(others)[:JOINED_MOST]))
    return out


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    issue, others = trade
    polity_id = polity_of(simulation, settlement)
    if issue != issue_of(simulation, trouble) or len(others) < JOINED or not polity_id:
        return None
    steps = T.talks(simulation, [(npc_id, one, T.place_for(simulation, one, settlement)) for one in others],
                    settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"issue": issue, "polity": polity_id, "joined": list(others)}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import politics_book as P

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    polity_id, issue = _s(aim.get("polity")), _s(aim.get("issue"))
    row = P.polity(simulation, polity_id)
    if not row or _d(row.get("people_petition")):  # gone, or another petition waits already
        return T.ended(undertaking, today, "dropped", {"waiting": polity_id})
    who = [T.leader(undertaking), *map(_s, aim.get("joined") or ())]
    return [OthersPetitioned(polity_id=polity_id, issue=issue, who=who, day=today),
            *_crowd(simulation, undertaking, row, issue, len(who), today),
            *T.ended(undertaking, today, "worked", {"petitioned": polity_id})]


def _crowd(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], polity: Mapping[str, Any], issue: str,
           count: int, today: int) -> list[StateChange]:
    """A crowd of five or more pressing their polity is noticed (Q-730): word released where they live, naming none
    of them."""
    from app.apps.rpg.rules.meeting_places import public_places
    from app.apps.rpg.rules.politics.day import ISSUE_WORDS
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.word import records as R

    settlement = _s(undertaking.get("settlement"))
    if count < CROWD or not settlement:
        return []
    hero = hero_location(simulation)
    places = public_places(simulation, settlement)[:1]  # told at a public place, and heard at once by the hero in town
    if not places:
        return []
    if hero and hero not in places and settlement_of(simulation, hero) == settlement:
        places.append(hero)
    name = _s(polity.get("name")) or "their rulers"
    made, _ = R.told(simulation, f"crowd:{_s(undertaking.get('id'))}", f"A crowd of {count} pressed {name} on "
                     f"{ISSUE_WORDS.get(issue, issue)}.", places, source="politics", weight=2, day=today,
                     hero_at=hero)
    return made


__all__ = ["ANSWERS", "CROWD", "JOINED_MOST", "KIND", "LAWLESS", "begun", "follows", "issue_of", "means", "polity_of", "raised", "settled",
           "takes", "weight"]

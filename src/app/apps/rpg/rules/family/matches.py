"""A match, and the causes a marriage or a feud gives a relation between polities (docs/rpg/design/family.md, sections
5, 6 and 10; Q-382, Q-431). Pure.

- **Offered** through politics' ``marriage`` move: where a polity's kit has it, its ruler (or their regent) is with
  the hero and trusts them (50), it offers a person of its house. Never forced: the hero accepts or declines.
- **The person says yes only by code,** from their marriage wish, never their romance: ``wants``, ``willing`` or
  ``for_house``; grown and alive; neither they nor the hero with a current partner or a standing ``separated`` tie,
  and no grandfathered conflict. The first such member of the polity by id, never its ruler.
- **Accepted:** ``MatchMade``, a ``partner`` tie ``wed`` at once with no romance stage (a loveless marriage is a real
  outcome). Where the hero rules a polity of their own, the two are allied by the marriage (a cause, Q-431).
- **Declined:** standing with that polity falls by its kit (a ruler's house takes it hardest), and it offers no other
  match for 30 days.
- **A match's end** (ended, not separated, or a death) removes only the marriage's cause; the relation is read again
  from what is left. The house that gave the spouse takes the leaver's standing cost when the hero leaves.
- **A match's polities at war:** the spouse asks to end it (family's day rule).
- **A feud's rival:** an avenger who holds an office of a polity, against a hero who rules another, sets a ``rival``
  cause between them for the feud's life.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    MatchDeclined, MatchMade, RelationCaused, StandingChanged, StateChange,
)

WILLING = ("wants", "willing", "for_house")
OFFER_TRUST = 50
DECLINED_DAYS = 30
DECLINE_COST = {"feudal": 3, "imperial": 3, "clan": 2, "warlord": 2}  # standing lost, by kit; 1 elsewhere
LEAVER_STANDING = 5


def _polities(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import politics_book as S

    return S.polities(simulation)


def _kit(simulation: Mapping[str, Any], polity_id: str) -> str:
    return _s(_d(_polities(simulation).get(polity_id)).get("kit"))


def _ruler(simulation: Mapping[str, Any], polity_id: str) -> str:
    from app.apps.rpg.foundation.state import politics_book as S

    offices = _d(_d(_polities(simulation).get(polity_id)).get("offices"))
    return next((S.acting(_d(office)) for _, office in sorted(offices.items())
                 if _s(_d(office).get("kind")) in ("ruler", "chair") and S.acting(_d(office))), "")


def _free(simulation: Mapping[str, Any], person: str) -> bool:
    return not K.partner_free(simulation, person, "wed") and not any(
        tie.get("state") == "separated" for tie in K.partner_ties(simulation, person))


def hero_polity(simulation: Mapping[str, Any]) -> str:
    """The polity whose rule the hero holds, or ""."""
    from app.apps.rpg.rules.politics.government import rules

    return next((pid for pid, _ in rules(simulation)), "")


def candidate(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The person a polity would offer the hero, or "" (none may, or the hero may not wed)."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.foundation.state.kin import conflicts
    from app.apps.rpg.rules import political_kits as kits
    from app.apps.rpg.rules.politics.succession import members

    from app.apps.rpg.rules.settings import family_on

    kit = kits.KITS.get(_kit(simulation, polity_id))
    if not family_on(simulation):  # no match with Family Off (Q-395)
        return ""
    if kit is None or "marriage" not in kit.moves or conflicts(simulation) or not _free(simulation, K.HERO):
        return ""
    declined = _d(K.family_of(simulation).get("matches_declined")).get(polity_id)
    if isinstance(declined, int) and K.today(simulation) < declined + DECLINED_DAYS:
        return ""
    ruler = _ruler(simulation, polity_id)
    for person in members(simulation, polity_id):
        if (person in (ruler, K.HERO) or K.is_minor(simulation, person) or not _free(simulation, person)
                or profile_of(simulation, person).marriage not in WILLING):
            continue
        return person
    return ""


def offers(simulation: Mapping[str, Any], present: list[str]) -> list[tuple[str, str, dict[str, str]]]:
    """The matches open now: (id, name, what the act needs), an accept and a decline for each polity whose ruler is
    here and trusts the hero."""
    from app.apps.rpg.rules.politics.government import trust_with_hero

    out: list[tuple[str, str, dict[str, str]]] = []
    for pid, row in sorted(_polities(simulation).items()):
        ruler = _ruler(simulation, pid)
        if not ruler or ruler not in present or trust_with_hero(simulation, ruler) < OFFER_TRUST:
            continue
        person = candidate(simulation, pid)
        if not person:
            continue
        name = _s(_d(K.people(simulation).get(person)).get("name")) or "one of their house"
        house = _s(_d(row).get("name")) or pid
        out += [(f"politics:match:{pid}:{person}", f"Accept {house}'s offer of a match with {name}",
                 {"kind": "match", "polity": pid, "person": person}),
                (f"politics:decline_match:{pid}", f"Decline {house}'s offer of a match",
                 {"kind": "decline_match", "polity": pid})]
    return out


def made(simulation: Mapping[str, Any], polity_id: str, person: str, day: int
         ) -> tuple[list[StateChange], list[str], bool]:
    """The match accepted: (changes, lines, refused)."""
    if candidate(simulation, polity_id) != person:
        return [], ["That match is not on offer now."], True
    a, b = sorted((K.HERO, person))
    tie = {"id": f"kin:match:{a}:{b}:{day}", "kind": "partner", "a": K.HERO, "b": person, "state": "wed",
           "since": day, "by": "match"}
    out: list[StateChange] = [MatchMade(tie=tie, polity_id=polity_id, day=day)]
    mine = hero_polity(simulation)
    if mine and mine != polity_id:
        out.append(RelationCaused(key="|".join(sorted((mine, polity_id))), cause_id=tie["id"],
                                  cause={"state": "ally", "kind": "marriage", "since": day}))
    name = _s(_d(K.people(simulation).get(person)).get("name")) or "your match"
    return out, [f"The match is made: you and {name} are wed, by the word of their house."], False


def declined(simulation: Mapping[str, Any], polity_id: str, day: int) -> tuple[list[StateChange], list[str], bool]:
    if not candidate(simulation, polity_id):
        return [], ["There is no match on offer to decline."], True
    cost = DECLINE_COST.get(_kit(simulation, polity_id), 1)
    return ([MatchDeclined(polity_id=polity_id, day=day),
             StandingChanged(group_id=polity_id, delta=-cost, source="match_declined")],
            ["You decline the match. It is not forgotten."], False)


def ended(simulation: Mapping[str, Any], tie: Mapping[str, Any], *, by_hero: bool = False) -> list[StateChange]:
    """A match's end: its marriage cause removed from the relation it made, and, the hero leaving, the giving house's
    standing cost."""
    polity_id = _s(tie.get("match"))
    if not polity_id:
        return []
    from app.apps.rpg.foundation.state import politics_book as S

    out: list[StateChange] = []
    tie_id = _s(tie.get("id"))
    for key, row in sorted(S.part(simulation, S.RELATIONS).items()):
        if tie_id in _d(_d(row).get("causes")):
            out.append(RelationCaused(key=key, cause_id=tie_id, cause=None))
    if by_hero and polity_id in _polities(simulation):
        out.append(StandingChanged(group_id=polity_id, delta=-LEAVER_STANDING, source="match_left"))
    return out


def at_war(simulation: Mapping[str, Any], tie: Mapping[str, Any]) -> bool:
    """A match whose giving house is at war with the hero's own polity."""
    from app.apps.rpg.rules.politics.relations import WAR, state_of

    polity_id, mine = _s(tie.get("match")), hero_polity(simulation)
    return bool(polity_id and mine and mine != polity_id and state_of(simulation, mine, polity_id) == WAR)


def war_since(simulation: Mapping[str, Any], tie: Mapping[str, Any]) -> int:
    """The day the match's houses went to war (their relation's ``since``), or -1 when they aren't at war."""
    from app.apps.rpg.foundation.state import politics_book as P
    from app.apps.rpg.rules.politics.relations import key

    if not at_war(simulation, tie):
        return -1
    row = _d(P.part(simulation, P.RELATIONS).get(key(hero_polity(simulation), _s(tie.get("match")))))
    since = row.get("since")
    return since if isinstance(since, int) and not isinstance(since, bool) else 0


def _office_polity(simulation: Mapping[str, Any], person: str) -> str:
    return next((pid for pid, row in sorted(_polities(simulation).items())
                 if any(_s(_d(office).get("holder")) == person for office in _d(_d(row).get("offices")).values())), "")


def feud_rival(simulation: Mapping[str, Any], feud: Mapping[str, Any], *, open_: bool) -> list[StateChange]:
    """A feud's ``rival`` cause (section 10's seventh request): set when an office holder swears it against a hero who
    rules another polity, removed when it ends."""
    cause_id = _s(feud.get("id"))
    if not open_:  # wherever it was set: the avenger may have lost their office, or the hero their rule, since
        from app.apps.rpg.foundation.state import politics_book as S

        return [RelationCaused(key=key, cause_id=cause_id, cause=None)
                for key, row in sorted(S.part(simulation, S.RELATIONS).items())
                if cause_id in _d(_d(row).get("causes"))]
    theirs, mine = _office_polity(simulation, _s(feud.get("avenger"))), hero_polity(simulation)
    if not theirs or not mine or theirs == mine:
        return []
    key = "|".join(sorted((theirs, mine)))
    return [RelationCaused(key=key, cause_id=cause_id, cause={"state": "rival", "kind": "feud",
                                                              "since": K.today(simulation)})]


__all__ = ["DECLINED_DAYS", "DECLINE_COST", "LEAVER_STANDING", "OFFER_TRUST", "WILLING", "at_war", "candidate",
           "declined", "ended", "feud_rival", "hero_polity", "made", "offers"]

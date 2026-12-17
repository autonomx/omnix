"""The ``kin`` mechanic: what the hero does with a person about marriage, a home and children (docs/rpg/design/
family.md, sections 6 to 8). Pure; code decides every answer.

- **wed** (Q-379): a ``couple`` partner says yes by their ``marriage`` wish (``wants`` or ``willing``), at a place of
  the world's ``family_customs.wedding_places`` (anywhere where it names none), with their elder kin's blessing where
  the custom is ``kin_blessing`` (each parent with a regard row at 0 or more). ``Wed``, the partner's own children
  made stepchildren (``by: step``), and the guests' memories.
- **end_marriage** (Q-404): the hero ends it (both, where the spouse's request stands); ``separated`` where the
  customs say marriages can't end; the leaver's cost when the hero ends it alone: the spouse −10, their kin −5.
- **home** (Q-397): the hero's house here, or the spouse's own home when the hero stands in it.
- **keep_home**: a spouse at home keeps it while the hero travels (they leave the party, as waiting).
- **child** (Q-384): a partner (``couple`` or ``wed``) agrees by their ``children`` wish, with a home; expecting for
  the family pace's term (Q-386).
- **adopt** / **foster** (Q-385): a child of the world with no living parent (adopt) or whose parents live (foster),
  with a home; their care begins at the home.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ChildExpected, ClosenessChanged, HomeSet, KinTied, MarriageEnded, MemoryNoted, RegardChanged, StateChange, Wed,
)
from app.apps.rpg.rules.player.requests import RequestOutcome

TERM_DAYS = {"brisk": 60, "lifelike": 270}  # a season at Brisk, nine months at Lifelike (Q-386)
LEAVER_COST, KIN_LEAVER_COST = -10, -5
GUEST_REGARD = 30
TAKEN_IN_START, TAKEN_IN_MOST = 20, 50


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "They"


def _trust(simulation: Mapping[str, Any], person: str) -> int | None:
    row = _d(simulation.get("relationship_state")).get(person)
    if not isinstance(row, Mapping):
        return None
    value = row.get("trust", row.get("score"))
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _present(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.routines import companions, present_now

    return npc_id in present_now(simulation)[1] or npc_id in companions(simulation)


def _no(line: str) -> RequestOutcome:
    return RequestOutcome(lines=[line], refused=True, minutes=0)


def home_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(K.family_of(simulation).get("home"))


def _place_kind_ok(simulation: Mapping[str, Any], place: str) -> bool:
    wanted = [_s(kind).casefold() for kind in _l(K.customs(simulation).get("wedding_places")) if _s(kind)]
    if not wanted:
        return True
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    words = " ".join(_s(row.get(key)) for key in ("kind", "type", "name", "category")).casefold()
    return any(kind in words for kind in wanted)


def wed(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.dialogue.profiles import marriage_wish, profile_of
    from app.apps.rpg.rules.family.kin import conflicts

    name, day = _name(simulation, npc_id), K.today(simulation)
    tie = K.partner_tie(simulation, K.HERO, npc_id)
    if tie.get("state") == "wed":
        return _no(f"You and {name} are already wed.")
    if tie.get("state") != "couple":
        return _no(f"{name} and you are not a couple; a wedding comes after a vow.")
    if conflicts(simulation):
        return _no("You are bound to two people. One of these must end first.")
    if marriage_wish(profile_of(simulation, npc_id)) not in ("wants", "willing"):
        return RequestOutcome(lines=[f"{name} will not marry: it is not in them, not this way."])
    for person, other in ((K.HERO, npc_id), (npc_id, K.HERO)):
        why = K.partner_free(simulation, person, "wed", other=other)
        if why:
            return _no(f"There can be no wedding: {why.replace(K.HERO, 'you')}.")
    place = _here(simulation)
    if not _place_kind_ok(simulation, place):
        kinds = ", ".join(_s(kind) for kind in _l(K.customs(simulation).get("wedding_places")))
        return _no(f"A wedding here is not done where you stand: it wants a {kinds}.")
    if _s(K.customs(simulation).get("blessing")) == "kin_blessing":
        elders = [other for other, word in K.close_kin(simulation, npc_id).items() if word == "parent"
                  and other != K.HERO]
        cold = [other for other in elders if (_trust(simulation, other) or 0) < 0]
        if cold:
            return RequestOutcome(lines=[f"{name}'s {('kin' if len(cold) > 1 else _name(simulation, cold[0]))} "
                                         "must bless it first, and they do not think well of you yet."])
    made: list[StateChange] = [Wed(tie_id=_s(tie.get("id")), day=day, place=place)]
    for child, word in K.close_kin(simulation, npc_id).items():
        if word == "child" and child != K.HERO and K.HERO not in K.close_kin(simulation, child):
            a = K.HERO
            made.append(KinTied(tie={"id": f"kin:step:{child}:{a}", "kind": "parent", "a": a, "b": child,
                                     "by": "step", "since": day}))
            start = max(0, min(TAKEN_IN_MOST, TAKEN_IN_START + int((_trust(simulation, child) or 0) / 4)))
            made.append(ClosenessChanged(npc_id=child, with_id=K.HERO, delta=start, reason="stepchild", day=day))
    from app.apps.rpg.rules.people_memory import memory_per_person
    from app.apps.rpg.rules.routines import present_now

    guests = sorted({*K.close_kin(simulation, npc_id), *(other for other in present_now(simulation)[1]
                                                          if (_trust(simulation, other) or 0) >= GUEST_REGARD)}
                    - {K.HERO, npc_id})
    for guest in [npc_id, *guests]:
        if guest in K.people(simulation):
            made.append(MemoryNoted(npc_id=guest, memory_id=f"memory:wedding:{guest}:{day}", day=day + 1,
                                    kind="saw", subject=K.HERO, event="wedding",
                                    text=f"I saw the hero wed {name}." if guest != npc_id else "The hero and I were wed.",
                                    importance=4, keep=memory_per_person(simulation)))
    return RequestOutcome(made, [f"You and {name} are wed, before those who came to see it."], minutes=60)


def end_marriage(simulation: Mapping[str, Any], npc_id: str, *, with_romance: bool = True) -> RequestOutcome:
    """The hero ends a marriage (Q-404); the romance ends with it, as romance's ``part`` at a spouse does
    (``with_romance`` false where the romance's ending is what brought this)."""
    name, day = _name(simulation, npc_id), K.today(simulation)
    tie = K.partner_tie(simulation, K.HERO, npc_id)
    if tie.get("state") != "wed":
        return _no(f"You and {name} are not married.")
    asked = npc_id in _d(K.family_of(simulation).get("requests"))
    separated = K.customs(simulation).get("marriages_end") is False
    made: list[StateChange] = [MarriageEnded(tie_id=_s(tie.get("id")), day=day, by="both" if asked else "hero",
                                             separated=separated)]
    if not asked:  # the leaver's cost: the hero left alone
        made.append(RegardChanged(npc_id=npc_id, name=name, delta=LEAVER_COST, reason="marriage_left"))
        for kin in K.close_kin(simulation, npc_id):
            if kin not in (K.HERO, npc_id) and _trust(simulation, kin) is not None:
                made.append(RegardChanged(npc_id=kin, name=_name(simulation, kin), delta=KIN_LEAVER_COST,
                                          reason="marriage_left"))
    told = [f"You and {name} are separated: still married by their custom, and neither may marry again."
            if separated else f"Your marriage to {name} is ended."]
    from app.apps.rpg.rules.party.romance import PAST, ending, stage_of

    if with_romance and stage_of(simulation, npc_id) in PAST:
        ended, said = ending(simulation, npc_id, by="hero", reason="marriage_ended")
        made += ended
        told += said
    return RequestOutcome(made, told)


def set_home(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.crime.law import settlement_of
    from app.apps.rpg.rules.economy.property import keeps_here

    here, day = _here(simulation), K.today(simulation)
    world = _d(_sections.world_model_of(simulation))
    holding = keeps_here(simulation)
    spouse_home = _s(_d(K.people(simulation).get(npc_id)).get("location_id"))
    if holding:
        home = {"place": here, "kind": "holding", "holding_id": holding}
    elif K.current_partner(simulation, K.HERO) == npc_id and spouse_home == here:
        home = {"place": here, "kind": "partner", "holding_id": ""}
    else:
        return _no("You have no home to make here: a house or room of your own, or your partner's own home.")
    return RequestOutcome([HomeSet(home={**home, "settlement": settlement_of(world, here), "since": day,
                                         "keeper": _s(home_of(simulation).get("keeper"))})],
                          ["This is your home now."])


def keep_home(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.foundation.state.changes import CompanionLeft
    from app.apps.rpg.rules.routines import companions

    name, home = _name(simulation, npc_id), home_of(simulation)
    if not home:
        return _no("You have no home for anyone to keep.")
    if K.current_partner(simulation, K.HERO) != npc_id:
        return _no(f"{name} is not your partner, to keep your home.")
    made: list[StateChange] = [HomeSet(home={**home, "keeper": npc_id})]
    if npc_id in companions(simulation):
        made.insert(0, CompanionLeft(npc_id=npc_id, reason="dismissed", home_id=_s(home.get("place"))))
    return RequestOutcome(made, [f"{name} will keep the home while you are away."])


def ask_child(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.dialogue.profiles import children_wish, profile_of
    from app.apps.rpg.rules.family.kin import conflicts

    name, day = _name(simulation, npc_id), K.today(simulation)
    if K.partner_tie(simulation, K.HERO, npc_id).get("state") not in K.CURRENT:
        return _no(f"You and {name} are not a couple.")
    if conflicts(simulation):
        return _no("You are bound to two people. One of these must end first.")
    if not home_of(simulation):
        return RequestOutcome(lines=[f"{name} wants a home for a child first."])
    if children_wish(profile_of(simulation, npc_id)) == "never":
        return RequestOutcome(lines=[f"{name} does not want children."])
    expecting = _d(K.family_of(simulation).get("expecting"))
    if any(npc_id in _l(_d(row).get("parents")) for row in expecting.values()):
        return _no(f"You and {name} are already expecting.")
    term = TERM_DAYS[K.pace(simulation)]
    parents = sorted((K.HERO, npc_id))
    return RequestOutcome([ChildExpected(expecting={"id": f"expecting:{npc_id}:{day}", "parents": parents,
                                                    "day": day, "due": day + term})],
                          [f"{name} says yes. A child is coming, in {term} days."])


def clock_start(simulation: Mapping[str, Any], npc_id: str, day: int) -> dict[str, Any]:
    """An approximate child's clock start when taken in (section 4, Q-403): from the middle of their stage, on the
    world's calendar, never an exact age; nothing for a child who has a birth date already (they keep it)."""
    if K.born_of(simulation, npc_id):
        return {}
    ages = {**K.AGES, **{key: value for key, value in _d(K.customs(simulation).get("ages")).items()
                         if isinstance(value, int) and not isinstance(value, bool) and value > 0}}
    middle = {"infant": K.INFANT_YEARS / 2, "young_child": (K.INFANT_YEARS + ages["youth"]) / 2,
              "adolescent": (ages["youth"] + ages["adult"]) / 2}.get(K.stage_of(simulation, npc_id, day), 0)
    return {"day": day - int(middle * K.year_days(simulation)), "exact": False} if middle else {}


def take_in(simulation: Mapping[str, Any], npc_id: str, *, way: str) -> RequestOutcome:
    name, day = _name(simulation, npc_id), K.today(simulation)
    if not K.is_minor(simulation, npc_id):
        return _no(f"{name} is grown, and no child to take in.")
    if not home_of(simulation):
        return _no("You need a home to take a child into.")
    parents = [other for other, word in K.close_kin(simulation, npc_id).items() if word == "parent"]
    guardians = [K.other_end(tie, npc_id) for tie in K.ties_of(simulation, npc_id) if tie.get("kind") == "guardian"
                 and _s(tie.get("b")) == npc_id]
    if K.HERO in parents or K.HERO in guardians:
        return _no(f"{name} is already in your care.")
    if way == "adopt" and (parents or guardians):
        return _no(f"{name} has family living; fostering, not adoption, is what could be asked.")
    if way == "foster" and not parents and not _d(K.people(simulation).get(npc_id)).get("needs_fostering"):
        return _no(f"{name} has no parent living; adoption is what could be asked.")
    tie = ({"id": f"kin:adopted:{npc_id}:hero:{day}", "kind": "parent", "a": K.HERO, "b": npc_id, "by": "adoption",
            "since": day} if way == "adopt" else
           {"id": f"kin:foster:{npc_id}:hero:{day}", "kind": "guardian", "a": K.HERO, "b": npc_id, "as": "foster",
            "since": day})
    start = max(0, min(TAKEN_IN_MOST, TAKEN_IN_START + int((_trust(simulation, npc_id) or 0) / 4)))
    from app.apps.rpg.foundation.state.changes import CareChanged

    return RequestOutcome([KinTied(tie=tie), ClosenessChanged(npc_id=npc_id, with_id=K.HERO, delta=start,
                                                              reason="taken_in", day=day),
                           CareChanged(npc_id=npc_id, care={"state": "cared", "since": day,
                                                            "home": _s(home_of(simulation).get("place"))},
                                       born=clock_start(simulation, npc_id, day))],
                          [f"{name} is yours to raise now." if way == "adopt" else f"{name} is in your care now."])


def act(simulation: Mapping[str, Any], npc_id: str, what: str) -> RequestOutcome:
    """The ``kin`` reading's act on a person."""
    from app.apps.rpg.rules.settings import family_on

    if not family_on(simulation):
        return _no("Family is off in this campaign's settings.")
    if npc_id not in K.people(simulation):
        return _no("There is no one by that name to ask.")
    if what in ("wed", "child", "end_marriage", "keep_home") and K.is_minor(simulation, npc_id):
        return _no(f"{_name(simulation, npc_id)} is a child.")
    if what in ("wed", "adopt", "foster") and not _present(simulation, npc_id):
        return _no(f"{_name(simulation, npc_id)} is not here.")
    if what == "wed":
        return wed(simulation, npc_id)
    if what == "end_marriage":
        return end_marriage(simulation, npc_id)
    if what == "home":
        return set_home(simulation, npc_id)
    if what == "keep_home":
        return keep_home(simulation, npc_id)
    if what == "child":
        return ask_child(simulation, npc_id)
    if what in ("adopt", "foster"):
        return take_in(simulation, npc_id, way=what)
    return _no("That is nothing the family rules know.")

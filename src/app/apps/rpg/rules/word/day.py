"""The word's tick (news-and-reputation.md, section 13). Pure.

Two parts in the day scheduler (``session/turn/world_tick.py``), which reduces after every step, so each reads what
the steps before it changed:

- ``segment``, after the law's tick and the curfew in each segment: an offence's held word released or struck by
  crime's answer (``crime/record.report_due``), dated by the day it settled; a body no law recorded, found by the first
  person whose day brings them to the place awake;
- ``daily``, last in each day's turn-over: releases due that day; lies and denials exposed on their own evidence
  (their ``lied`` word made or told on); the caravans read (living-world.md, section 3: cargoes taken at departure,
  brought at arrival); the world's old word dropped, never a word a cargo keeps or the day brought.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, WordDropped, WordHushed, WordTransmitted
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.settlements import settlement_of

DROP_DAYS = 60  # the world's word is dropped this long after its last arrival (Q-425)


def segment(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """Held word released or struck; bodies no law recorded found."""
    changes: list[StateChange] = [*_held(simulation, after=after)]
    changes += _identified(simulation, pending=changes)
    changes += _bodies(simulation, before=before, after=after)
    return changes, []


def _identified(simulation: Mapping[str, Any], *, pending: list[StateChange]) -> list[StateChange]:
    """An offence's word whose case the law has identified as the hero's (section 4): an ``identified`` transmission,
    named, from the case's settlement on the identification's day; once. A word still held waits for its release."""
    from app.apps.rpg.foundation.state import law_book as LB
    from app.apps.rpg.rules.crime import law as L

    held = set(S.part(simulation, S.HELD)) - {change.word_id for change in pending if isinstance(change, WordTransmitted)}
    cases: dict[str, dict[str, Any]] = {}
    for by_law in _d(L.state(simulation).get(LB.CASES)).values():
        for incident, case in _d(by_law).items():
            cases[incident] = _d(case)
    if not cases:
        return []
    world = T.world_of(simulation)
    out: list[StateChange] = []
    for word_id, row in sorted(S.words(simulation).items()):
        case = cases.get(_s(row.get("incident")))
        if not case or not case.get("identified") or word_id in held:
            continue
        if any(_s(item.get("kind")) == "identified" for item in S.transmissions(row)):
            continue
        sent = [item for item in S.transmissions(row) if _s(item.get("kind")) in {"release", "found"}]
        weight = int(sent[0].get("weight") or 1) if sent else R.release_weight(
            simulation, _s(row.get("act")), _l(row.get("subjects")), onlookers=0, witnesses=0, counted=False)
        day = int(_d(case.get("identified")).get("day") or case.get("known_day") or 0)
        origin = T.unit(world, _s(case.get("place_id"))) or _s(row.get("settlement"))
        if origin:
            out.append(R.transmit(simulation, word_id, kind="identified", origin=origin, day=day, weight=weight,
                                  named=True, teller="law"))
    return out


def _held(simulation: Mapping[str, Any], *, after: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import law_book as LB
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import record as CR

    out: list[StateChange] = []
    for word_id, row in sorted(S.part(simulation, S.HELD).items()):
        row = _d(row)
        act_id = _s(row.get("act_id"))
        act = {**LB.act(L.state(simulation), act_id), "act_id": act_id}
        day = int(row.get("day") or 0)
        turned = after >= (day + 1) * T.MINUTES_PER_DAY  # held at the day's turn-over at the latest
        if CR.answer_open(simulation, act) and not turned:
            continue
        if not CR.report_due(simulation, act) and not CR.answer_open(simulation, act):
            out.append(WordHushed(word_id=word_id))
            continue
        settled = min(after // T.MINUTES_PER_DAY, day + 1) if turned else after // T.MINUTES_PER_DAY
        out.append(WordTransmitted(word_id=word_id, released="held", transmission=T.transmission(
            simulation, kind="release", origin=_s(row.get("settlement")), day=max(day, settled),
            weight=int(row.get("weight") or 1), named=row.get("named") is True, start_band="here", minute=after)))
    return out


def _bodies(simulation: Mapping[str, Any], *, before: int, after: int) -> list[StateChange]:
    """A death record no law recorded (a finishing in the wilds, outside any law, or of a lawful target), found by the
    first person whose day brings them to the place awake: a ``found`` transmission from its settlement."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import notice as N

    pending = [(word_id, row) for word_id, row in sorted(S.words(simulation).items())
               if word_id.startswith("death:") and not S.transmissions(row) and word_id not in S.part(simulation, S.HELD)
               and int(row.get("minute") or 0) < after]
    if not pending:
        return []
    world = T.world_of(simulation)
    people = _d(world.get("npcs"))
    party = set(routines.companions(simulation))
    where = routines.whereabouts(simulation, after, since=before)
    out: list[StateChange] = []
    for word_id, row in pending:
        place = _s(row.get("place"))
        dead = word_id.removeprefix("death:")
        if _s(row.get("incident")):
            continue  # an act the law recorded: crime's discovery finds it (crime/discover.py)
        finder = next((npc for npc, at in sorted(where.items()) if at.location_id == place and npc in people
                       and npc not in party and npc != dead and not N.asleep(world, npc, after)), "")
        if not finder:
            continue
        settlement = settlement_of(world, place) or T.nearest_settlement(simulation, place, after)[0]
        if settlement:
            out += R.found(simulation, word_id, settlement=settlement, day=after // T.MINUTES_PER_DAY, minute=after)
    return out


def daily(simulation: Mapping[str, Any], *, day: int) -> tuple[list[StateChange], list[str]]:
    """The day's word: releases due, lies and denials exposed on their own evidence, old word dropped."""
    from app.apps.rpg.rules.word import brought

    changes: list[StateChange] = [*_due(simulation, day)]
    changes += _exposures(simulation, day, changes)
    changes += brought.caravans(simulation, day=day, pending=changes)
    changes += _dropped(simulation, day, kept=brought.pinned(simulation, changes))
    return changes, []


def _due(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    out: list[StateChange] = []
    for word_id, rows in sorted(S.part(simulation, S.DUE).items()):
        for row in _l(rows):
            row = _d(row)
            when = int(row.get("day") or 0)
            if when > day:
                continue
            out.append(WordTransmitted(word_id=word_id, released="due", transmission={
                **T.transmission(simulation, kind=_s(row.get("kind")) or "release", origin=_s(row.get("settlement")),
                                 day=when, weight=int(row.get("weight") or 1), named=row.get("named") is True,
                                 start_band=_s(row.get("start_band")) or "here", teller=_s(row.get("teller")) or "world",
                                 minute=day * T.MINUTES_PER_DAY)}))
    return out


def complete_for(simulation: Mapping[str, Any], person: str) -> bool:
    """Whether the world's record of a person is complete (section 7): always in a campaign begun with word; in one
    upgraded from before it, only for a person who came into the world after the upgrade."""
    records = S.records(simulation)
    if records.get("upgraded") is not True:
        return True
    return person not in {_s(item) for item in _l(records.get("people_before"))}


def contradicted_at_home(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the world's state at a made-up deed's subject's home contradicts it (section 7)."""
    from app.apps.rpg.rules.ecology import master_beaten

    act = _s(row.get("act"))
    subjects = [_s(item) for item in _l(row.get("subjects"))]
    if not subjects:
        return False
    subject = subjects[0]
    world = T.world_of(simulation)
    person = _d(_d(world.get("npcs")).get(subject))
    if person:
        if person.get("dead") is True:
            return False
        return act in R.LETHAL or complete_for(simulation, subject)
    if R.master(simulation, subject):
        return act == "defeated" and not master_beaten(simulation, subject)
    if R.creature_rank(simulation, subject) in R.BOSS_RANKS:
        return act == "defeated" and R.beaten_count(simulation, subject) == 0
    return False


def _exposures(simulation: Mapping[str, Any], day: int, pending: list[StateChange]) -> list[StateChange]:
    out: list[StateChange] = []
    words = S.words(simulation)
    for word_id, row in sorted(words.items()):
        if row.get("true") is False and not word_id.startswith("lie:"):
            target = words.get(_s(row.get("contradicts")), {})
            if target:  # a false claim: where its deed happened, if its witnesses saw who did it
                places = (sorted({_s(item.get("origin")) for item in S.transmissions(target)
                                  if _s(item.get("kind")) == "release"}) if _l(target.get("witnesses")) else [])
            else:  # a made-up deed: at its subject's home, where the world's state there contradicts it
                places = [_s(row.get("home"))] if _s(row.get("home")) and contradicted_at_home(simulation, row) else []
            for place in places:
                arrived = [Tl.arrival(item, place) for item in S.transmissions(row)]
                arrived = [when for when in arrived if when is not None and when <= day]
                if arrived:
                    out += R.expose(simulation, word_id, place, min(arrived), pending=[*pending, *out])
        denied = [item for item in S.transmissions(row) if _s(item.get("kind")) == "denied"]
        if denied:
            for place in sorted({key for item in denied for key in _d(item.get("reach"))}):
                when = Tl.denial_exposed(row, place, day)
                if when is not None:
                    out += R.expose(simulation, f"deny:{word_id}", place, when, pending=[*pending, *out])
    return out


def _dropped(simulation: Mapping[str, Any], day: int, *, kept: set[str] = frozenset()) -> list[StateChange]:
    """The world's word past its clock (Q-425), but never ``kept`` (in a caravan's cargo, or brought today)."""
    words = S.words(simulation)
    heard = S.part(simulation, S.HEARD)
    kept_lies = {_s(row.get("contradicts")) for row in words.values() if row.get("true") is False}
    from app.apps.rpg.rules import later
    from app.apps.rpg.rules.politics.anathema import in_force_words

    # a landing's word while it tells the fact as it is and the hero does not know it (delayed-consequences.md, 3)
    kept = {*kept, *in_force_words(simulation), *later.words_kept(simulation)}  # an anathema's word while it is in force (belief-and-culture.md, 10.2)
    gone = []
    for word_id, row in sorted(words.items()):
        if (S.about_hero(row) or word_id in heard or word_id in kept_lies or word_id.startswith("death:")
                or word_id in S.part(simulation, S.HELD) or word_id in S.part(simulation, S.DUE) or word_id in kept):
            continue
        arrivals = [when for item in S.transmissions(row) for when in _d(item.get("reach")).values()
                    if isinstance(when, int)]
        last = max(arrivals) if arrivals else int(row.get("day") or 0)
        if last + DROP_DAYS < day:
            gone.append(word_id)
    return [WordDropped(word_ids=gone)] if gone else []


__all__ = ["DROP_DAYS", "complete_for", "contradicted_at_home", "daily", "segment"]

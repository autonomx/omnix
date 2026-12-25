"""What a turn means for the story threads (docs/rpg/design/main-story.md, 2 to 4, 7). Pure.

After the quest rule has judged the turn, ``arc_turn`` reads its changes for each thread's act: a stage completed
stamps the clock (``ArcProgressed``) and reveals the parts its way names (``ArcRevealed``, with a retitle when the
title comes out); an act's end goes into the record with the ending taken, moves the force's ground, and asks for
the next act, or ends the thread (its finale, act 20) or puts it to sleep (``dormant_until``); a held or offered act
closed by another story is recorded as an interruption and replaced (Q-120). It also wakes a sleeping thread whose
condition holds, recording the crossing that brought it about (Q-114), and asks for an author's act 1 when the
prologue ends.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ArcCrossed,
    ArcDormant,
    ArcEnded,
    ArcJobWanted,
    ArcProgressed,
    ArcRecorded,
    ArcRetitled,
    ArcRevealed,
    ArcWoke,
    QuestStatusChanged,
    QuestStepCompleted,
    StateChange,
)
from app.apps.rpg.foundation.state import arc_book as _threads
from app.apps.rpg.rules.arc.clock import ground_changes, prologue_over
from app.apps.rpg.rules.arc.growth import candidate_asked, stories_ended, woven
from app.apps.rpg.rules.arc.setup import withheld_offers

COMPLETED_GROUND, FAILED_GROUND = -2, 2  # section 3's table


def _ways_taken(quest: Mapping[str, Any]) -> list[str]:
    steps = [_d(step) for step in _l(quest.get("steps"))]
    branches = {int(_d(row).get("stage") or 0): int(_d(row).get("branch") or 0)
                for row in _l(_d(quest.get("progress")).get("branches"))}
    labels = []
    for index, step in enumerate(steps[:int(_d(quest.get("progress")).get("stage") or 0)]):
        ways = [_d(way) for way in _l(step.get("any_of"))] or [step]
        way = ways[branches.get(index, 0)] if branches.get(index, 0) < len(ways) else ways[0]
        if _s(way.get("label")):
            labels.append(_s(way["label"]))
    return labels


def _taken_way(quest: Mapping[str, Any], change: QuestStepCompleted) -> dict[str, Any]:
    step = next((_d(row) for row in _l(quest.get("steps")) if _s(_d(row).get("id")) == change.step_id), {})
    ways = [_d(way) for way in _l(step.get("any_of"))]
    return ways[change.branch] if ways and change.branch is not None and change.branch < len(ways) else step


def _reveals(row: Mapping[str, Any], quest: Mapping[str, Any], way: Mapping[str, Any]) -> list[StateChange]:
    """The parts a way taken reveals (section 2): the link with the act's working premise and title; the title
    retitles the card (Q-116)."""
    thread_id, known = _s(row.get("id")), set(_threads.revealed(row))
    throughline = _d(row.get("throughline"))
    changes: list[StateChange] = []
    for part in _l(way.get("reveals")):
        part = _s(part)
        if part not in _threads.PARTS or part in known:
            continue
        known.add(part)
        if part == "link":
            changes.append(ArcRevealed(thread_id=thread_id, part="link", link=_s(_d(quest.get("arc")).get("link")),
                                       title=_s(quest.get("title"))))
        else:
            changes.append(ArcRevealed(thread_id=thread_id, part=part))  # type: ignore[arg-type]
        if part == "title" and _s(throughline.get("title")):
            changes.append(ArcRetitled(thread_id=thread_id, title=_s(throughline["title"])))
    return changes


def _ending(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.consequences import fact_value
    from app.apps.rpg.rules.quest.story import ending_fact

    key = _s(fact_value(simulation, ending_fact(_s(quest.get("quest_id")))))
    return next((_d(row) for row in _l(quest.get("endings")) if _s(_d(row).get("key")) == key), {})


def _act_ended(simulation: Mapping[str, Any], row: Mapping[str, Any], quest: Mapping[str, Any], status: str,
               now: int, revision: int) -> list[StateChange]:
    """An act's end (section 3's table): the record, the ground, and what comes next."""
    thread_id, quest_id = _s(row.get("id")), _s(quest.get("quest_id"))
    act = int(_d(quest.get("arc")).get("act") or 0)
    if status == "expired":  # closed while held or offered: an interruption, and a replacement (Q-120)
        offered = quest.get("offered_at_minute") is not None  # a held act the hero never saw stays unnamed
        return [ArcRecorded(thread_id=thread_id, entry={"kind": "interruption", "quest_id": quest_id, "act": act,
                                                        "title": _s(quest.get("title")), "offered": offered,
                                                        "minute": now}),
                ArcJobWanted(thread_id=thread_id, job="act", act=act, revision=revision, minute=now)]
    ending = _ending(simulation, quest)
    facts = [_s(_d(fact).get("fact")) for step in _l(quest.get("steps"))
             for way in (_l(_d(step).get("any_of")) or [step]) for fact in _l(_d(way).get("sets"))]
    entry = {"kind": "act", "quest_id": quest_id, "act": act, "title": _s(quest.get("title")),
             "scope": _s(_d(quest.get("arc")).get("scope")), "status": status, "ways": _ways_taken(quest),
             "ending": {"key": _s(ending.get("key")), "title": _s(ending.get("title")), "told": _s(ending.get("told"))},
             "facts": [fact for fact in dict.fromkeys(facts) if fact], "cast": list(_threads.cast_of({"acts": [
                 next((_d(item) for item in _l(row.get("acts")) if _s(_d(item).get("quest_id")) == quest_id), {})]})),
             "minute": now}
    changes: list[StateChange] = [ArcRecorded(thread_id=thread_id, entry=entry)]
    # Each recurring person's line (section 2a): who came back in this act, and what they have become.
    changes += [ArcRecorded(thread_id=thread_id, entry={"kind": "person", "act": act, "person": _s(back.get("person")),
                                                        "name": _s(back.get("name")), "line": _s(back.get("line"))})
                for back in map(_d, _l(quest.get("returning"))) if _s(back.get("person"))]
    finale = quest.get("finale") is True or (row.get("main") is not True and act >= _threads.MAX_ACTS)
    if isinstance(ending.get("ground"), int):
        delta = int(ending["ground"]) - int(row.get("ground") or 0)
    else:
        delta = COMPLETED_GROUND if status == "completed" else FAILED_GROUND
    if not finale:
        changes += ground_changes(row, delta, minute=now, reason=f"act {act} {status}", revision=revision)
        if any(isinstance(change, ArcEnded) for change in changes):
            return changes  # the act's failure gave the force its win
    if finale:
        changes.append(ArcEnded(thread_id=thread_id, outcome="resolved",
                                ending=(_s(ending.get("told")) or _s(ending.get("title")))[:600]))
        if row.get("main") is True:
            changes.append(ArcJobWanted(thread_id=thread_id, job="sequel", act=0, revision=revision, minute=now))
        return changes
    until = _d(quest.get("dormant_until"))
    if until and not _woken(simulation, until):
        return [*changes, ArcDormant(thread_id=thread_id, until=until, minute=now)]
    return [*changes, ArcJobWanted(thread_id=thread_id, job="act", act=act + 1, revision=revision, minute=now)]


def _woken(simulation: Mapping[str, Any], until: Mapping[str, Any]) -> bool:
    """Whether a sleeping thread's condition holds (section 7)."""
    from app.apps.rpg.rules.consequences import moved_people, world_facts
    from app.apps.rpg.rules.pressures import escalated
    from app.apps.rpg.rules.routines import hero_location

    if _s(until.get("fact") or until.get("thread_fact")):
        fact = _s(until.get("fact") or until.get("thread_fact"))
        return _d(world_facts(simulation).get(fact)).get("value", object()) == until.get("value", True)
    if _s(until.get("pressure")):
        return escalated(simulation, _s(until["pressure"]))
    if _s(until.get("reach")):
        return hero_location(simulation) == _s(until["reach"])
    if _s(until.get("person")):
        moved = moved_people(simulation).get(_s(until["person"]))
        return bool(moved) and moved[0] == _s(until.get("at"))
    return False


def _waking_source(simulation: Mapping[str, Any], until: Mapping[str, Any]) -> str:
    """What last moved a sleeping thread's condition to hold: the fact's writer (a quest, or one of its steps), the
    act behind a pressure's last move, or the effect that moved the person; "" when nothing of a story did."""
    from app.apps.rpg.rules.consequences import fact_effects, world_facts
    from app.apps.rpg.rules.pressures import last_move_source

    if _s(until.get("pressure")):
        return _s(last_move_source(simulation, _s(until["pressure"])).get("quest_id"))
    if _s(until.get("fact") or until.get("thread_fact")):
        return _s(_d(world_facts(simulation).get(_s(until.get("fact") or until.get("thread_fact")))).get("source"))
    if _s(until.get("person")):
        moving = [row for row in fact_effects(simulation) if _s(_d(row.get("whereabouts")).get("npc")) == _s(until["person"])
                  and _s(_d(row.get("whereabouts")).get("location")) == _s(until.get("at"))]
        return _s(_d(moving[-1].get("source")).get("quest_id")) if moving else ""
    return ""


def _wake_crossing(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[StateChange]:
    """The crossing that woke a thread, recorded now (Q-114), with the act whose change moved the condition there:
    the fact's writer, the pressure's last mover, the person's mover. A condition something else met (a pressure that
    escalated by itself, a fact another story set) records none."""
    thread_id = _s(row.get("id"))
    source = _waking_source(simulation, _d(row.get("dormant_until")))
    if not source:
        return []
    for other in _threads.threads(simulation):
        for act in _l(other.get("acts")):
            quest_id = _s(_d(act).get("quest_id"))
            if not quest_id or (source != quest_id and not source.startswith(f"{quest_id}:")):
                continue
            quest = _threads.quest_row(simulation, quest_id)
            waiting = [_d(item) for item in _l(quest.get("crossings_waiting")) if _s(_d(item).get("thread")) == thread_id]
            if waiting:
                return [ArcCrossed(thread_ids=[_s(other.get("id")), thread_id], through=_s(waiting[0].get("through")),
                                   quest_id=quest_id, changes=[_s(change) for change in _l(waiting[0].get("changes"))])]
    return []


def arc_turn(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, revision: int
             ) -> tuple[list[StateChange], list[str]]:
    """The threads' side of the turn: acts moved on, ended or closed; threads woken; an author's act 1 asked for."""
    from app.apps.rpg.rules.routines import clock

    now = clock(simulation)
    changes: list[StateChange] = []
    stepped = {change.quest_id: change for change in applied if isinstance(change, QuestStepCompleted)}
    steps = [change for change in applied if isinstance(change, QuestStepCompleted)]
    ended = {change.quest_id: change.status for change in applied if isinstance(change, QuestStatusChanged)
             and change.status in {"completed", "failed", "abandoned", "expired"}}
    for row in _threads.unresolved(simulation):
        thread_id, act = _s(row.get("id")), _threads.current_act(row)
        quest_id = _s(act.get("quest_id"))
        quest = _threads.quest_row(simulation, quest_id) if quest_id else {}
        if quest_id in stepped:
            changes.append(ArcProgressed(thread_id=thread_id, minute=now))
            for change in steps:
                if change.quest_id == quest_id:
                    changes += _reveals({**row, "revealed": [*_threads.revealed(row), *(
                        made.part for made in changes if isinstance(made, ArcRevealed) and made.thread_id == thread_id)]},
                        quest, _taken_way(quest, change))
        if quest_id in ended:
            changes += _act_ended(simulation, row, quest, ended[quest_id], now, revision)
            continue
        if _s(row.get("status")) == "dormant" and _woken(simulation, _d(row.get("dormant_until"))):
            changes += [*_wake_crossing(simulation, row), ArcWoke(thread_id=thread_id),
                        ArcJobWanted(thread_id=thread_id, job="act", act=_threads.act_number(row) + 1,
                                     revision=revision, minute=now)]
            continue
        if _s(row.get("status")) == "running" and prologue_over(simulation, row, now):
            changes.append(ArcJobWanted(thread_id=thread_id, job="act", act=1, revision=revision, minute=now))
    # The hero's other stories: woven into a thread, a woven one's ending, a finished one grown (sections 5, 7).
    changes += woven(simulation, applied)
    changes += stories_ended(simulation, applied, revision=revision, now=now)
    changes += candidate_asked(simulation, revision=revision, now=now)
    # The world's own seeds held back while the main story opened, offered where they are (Q-118).
    offers, lines = withheld_offers(simulation)
    return [*changes, *offers], lines


__all__ = ["arc_turn"]

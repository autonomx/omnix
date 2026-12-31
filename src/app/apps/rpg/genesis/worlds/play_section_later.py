"""A world's later facts, checked at release (docs/rpg/design/delayed-consequences.md, section 7): what refuses the
world (:func:`later_findings`) and what its editor only reports (:func:`later_notes`). A row's own shape is the
parser's (``FactWrite`` in ``world_play_sections``); these read the rows against each other and the world.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any, NamedTuple

from app.apps.rpg.rules.routines import beat_address

from .world_play_sections import FactEffect, FactWrite, WorldPlaySections

MAX_LATER_ROWS = 200  # of a world, so a campaign never holds more (Q-875)
HERO = "hero"
_NOTHING = object()


class Writes(NamedTuple):
    """The rows of one ``sets``: its source's address, whose they are (``quests``, ``routines``, ``deed_facts``), and, for a quest's
    step, the quest."""

    address: str
    section: str
    rows: tuple[FactWrite, ...]
    quest_id: str = ""


def written(sections: WorldPlaySections) -> Iterator[Writes]:
    """Every ``sets`` of the world. The ways of one step share its address, as they do in play."""
    for quest in sections.quests:
        for step in quest.steps:
            for way in step.ways:
                yield Writes(f"{quest.id}:{step.id}", "quests", way.sets, quest.id)
        yield Writes(quest.id, "quests", quest.sets)
    for routine in sections.routines:
        for goal in routine.goals:
            for beat in goal.beats:
                yield Writes(beat_address(routine.npc_id, goal.goal_id, beat.id), "routines", beat.sets)
    for entry in sections.deed_facts:
        yield Writes(f"deed:{entry.id}", "deed_facts", entry.sets)


def _later(sections: WorldPlaySections) -> list[tuple[Writes, FactWrite]]:
    return [(writes, row) for writes in written(sections) for row in writes.rows if row.after_days is not None]


def _sets_in(value: Any) -> Iterator[str]:
    """The facts any ``sets`` of the canon writes, its play sections' and its stories' alike."""
    if isinstance(value, Mapping):
        rows = value.get("sets")
        if isinstance(rows, (list, tuple)):
            yield from (str(row["fact"]) for row in rows if isinstance(row, Mapping) and row.get("fact"))
        for item in value.values():
            yield from _sets_in(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _sets_in(item)


def later_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *, npc_ids: set[str],
                   location_ids: set[str]) -> list[str]:
    """What keeps a world from publishing: two rows or deeds of one name, someone or somewhere it lacks, an ``unless`` nothing
    writes, rows of one ``sets`` that could land out of order, and more rows than a campaign may hold."""
    rows = _later(sections)
    found = [f"play_section_repeated_later_fact:{identity}"
             for identity, count in Counter(f"{writes.address}#{row.id}" for writes, row in rows).items() if count > 1]
    if len(rows) > MAX_LATER_ROWS:
        found.append(f"play_section_too_many_later_facts:{len(rows)}")
    found += [f"play_section_repeated_deed_fact:{identity}"
              for identity, count in Counter(entry.id for entry in sections.deed_facts).items() if count > 1]
    found += [f"play_section_unknown_person:deed_facts:{entry.who}" for entry in sections.deed_facts
              if entry.who and entry.who not in npc_ids]
    known = set(_sets_in(canon))
    for writes, row in rows:
        if row.needs_alive and row.needs_alive not in npc_ids:
            found.append(f"play_section_unknown_person:{writes.section}:{row.needs_alive}")
        found += [f"play_section_unknown_place:{writes.section}:{place}"
                  for place in (row.told_at if isinstance(row.told_at, tuple) else ()) if place not in location_ids]
        found += [f"play_section_unknown_fact:{writes.section}:{fact}" for fact in row.unless if fact not in known]
    for writes in written(sections):
        found += _out_of_order(writes)
    return found


def _out_of_order(writes: Writes) -> list[str]:
    """Rows about one fact that could fall on the same day or before one written above them: a later row must wait
    longer at least than each one before it does at most (one written at once counts as day 0)."""
    longest: dict[str, tuple[int, bool]] = {}
    found = []
    for row in writes.rows:
        least, most = row.waits
        waited, later = longest.get(row.fact, (-1, False))
        if least <= waited and (later or row.after_days is not None):
            found.append(f"play_section_later_facts_out_of_order:{writes.address}:{row.fact}")
        longest[row.fact] = (max(waited, most), later or row.after_days is not None)
    return found


def facts_read(sections: WorldPlaySections) -> set[str]:
    """Every fact something in the world's play reads."""
    facts = {fact for effect in sections.fact_effects for fact in effect.when}
    for quest in sections.quests:
        facts |= {*quest.requires, *quest.forbids}
        facts |= {condition.subject for step in quest.steps for way in step.ways for condition in way.conditions
                  if condition.kind == "fact"}
    for routine in sections.routines:
        for goal in routine.goals:
            facts |= {fact for beat in goal.beats for fact in beat.when}
            if goal.hire is not None and goal.hire.done_when.kind == "fact":
                facts.add(goal.hire.done_when.subject)
    facts |= {lever.action.partition(":")[2] for pressure in sections.pressures for lever in pressure.levers
              if lever.action.startswith("fact:")}
    facts |= {fact for outcome in _outcomes(sections) for fact in outcome.get("when") or {}}
    return facts | {fact for writes in written(sections) for row in writes.rows for fact in row.unless}


def _outcomes(sections: WorldPlaySections) -> list[Mapping[str, Any]]:
    """The author's outcomes for buildings (building-and-places.md, section 12)."""
    return list((sections.place_works or {}).get("place_outcomes") or ())


def _afar(effect: FactEffect) -> bool:
    """An effect the hero meets where it is: a price, a closed door, a place's line, a person's whereabouts, somebody
    held."""
    return any(part is not None for part in (effect.price, effect.closes, effect.place, effect.whereabouts, effect.captive))


def later_notes(sections: WorldPlaySections) -> list[str]:
    """What the editor reports without refusing: a later fact nobody would notice, or that the hero would hear of too
    early, too late or not at all."""
    rows = _later(sections)
    read = facts_read(sections)
    told = {row.fact for writes in written(sections) for row in writes.rows if row.told and not row.silent}
    found: list[str] = []

    def leads_to(row: FactWrite, what: Callable[[FactEffect], bool]) -> bool:
        return any(effect.when.get(row.fact) == row.value and row.fact in effect.when and what(effect)
                   for effect in sections.fact_effects)

    def met_afar(row: FactWrite) -> bool:
        return leads_to(row, _afar) or any((outcome.get("when") or {}).get(row.fact, _NOTHING) == row.value
                                           for outcome in _outcomes(sections))

    for writes, row in rows:
        name = f"{writes.address}#{row.id}"
        hangs = leads_to(row, lambda effect: effect.quest is not None and bool(effect.quest.opens)) or any(
            quest.requires.get(row.fact) == row.value and row.fact in quest.requires for quest in sections.quests)
        if row.silent and row.fact not in read:
            found.append(f"play_section_later_fact_unnoticed:{name}")
        if row.silent and met_afar(row):
            found.append(f"play_section_later_fact_unexplained:{name}")
        if row.silent and row.fact in told:
            found.append(f"play_section_later_fact_leaves_the_old_line:{name}")
        if row.told_at == HERO and (writes.section == "routines" or met_afar(row)):
            found.append(f"play_section_later_fact_known_at_once:{name}")
        if row.told_at != HERO and hangs:
            found.append(f"play_section_later_fact_quest_may_go_unheard:{name}")
    return [*found, *_after_the_deadline(sections)]


def _after_the_deadline(sections: WorldPlaySections) -> Iterable[str]:
    """A step that waits on a fact only this quest's own steps write, and only later than its deadline: the soonest is
    the midnight its least wait ends at, that many days less one after the deed."""
    writers: dict[tuple[str, Any], list[tuple[str, int]]] = {}
    for writes in written(sections):
        for row in writes.rows:
            writers.setdefault((row.fact, row.value), []).append((writes.quest_id, row.waits[0]))
    for quest in sections.quests:
        if quest.deadline_hours is None:
            continue
        for step in quest.steps:
            for condition in (condition for way in step.ways for condition in way.conditions if condition.kind == "fact"):
                by = writers.get((condition.subject, condition.value), [])
                if by and all(quest_id == quest.id and least and (least - 1) * 24 >= quest.deadline_hours
                              for quest_id, least in by):
                    yield f"play_section_later_fact_after_the_deadline:{quest.id}:{step.id}:{condition.subject}"


__all__ = ["MAX_LATER_ROWS", "Writes", "facts_read", "later_findings", "later_notes", "written"]

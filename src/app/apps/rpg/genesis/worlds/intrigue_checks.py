"""What a world says of disguises, courts and captives, held against the world (docs/rpg/design/stealth-and-intrigue.md,
section 17). Pure.

``intrigue_findings`` refuses a release that names what the world hasn't got, or a quest nobody could do.
``intrigue_notes`` refuses nothing. ``uses_intrigue`` says whether a world has any of it, for the version of its bundle:
an older install has to refuse such a world, not open it without its court.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.world.looks.people import work_words

from .lore_sections import _KINDS, _PLACE_KINDS, _of_kind, lore_rows
from .world_play_sections import QuestCondition, WorldPlaySections, group_ids_of

CONDITIONS = frozenset({"guise"})
GUARDED = frozenset({"when_trusted", "never"})


def ids(canon: Mapping[str, Any], section: str) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("id")): _d(row) for row in lore_rows(canon, section) if _s(_d(row).get("id"))}


def _passes(canon: Mapping[str, Any]) -> dict[str, str]:
    """Whom each thing of the world passes for, by the thing."""
    return {item: passes for item, row in ids(canon, "items").items() if (passes := _s(row.get("passes_for")))}


def is_a_trade(canon: Mapping[str, Any], trade: str, others: Iterable[str] = ()) -> bool:
    """Whether a word is a trade the world knows: somebody's work, by its whole words, one of the engine's own words for
    work, or (``others``) what the other side of the door says: a coat of a trade that calls somewhere, and a caller
    whose coat there is."""
    word = trade.replace("_", " ").strip().casefold()
    if not word:
        return False
    if word in work_words() or trade in set(others):
        return True
    whole = re.compile(rf"\b{re.escape(word)}\b")
    return any(whole.search(_s(row.get("role")).replace("_", " ").casefold()) for row in ids(canon, "characters").values())


def _asked(sections: WorldPlaySections) -> list[QuestCondition]:
    return [condition for quest in sections.quests for step in quest.steps for way in step.ways for condition in way.conditions
            if condition.kind in CONDITIONS]


def _who(canon: Mapping[str, Any], named: str, others: Iterable[str]) -> str:
    """What is wrong with a group or a trade that a row names: "" for nothing."""
    if named in group_ids_of(canon):
        return ""
    if ":" in named:  # an id, and no trade is one
        return "unknown_group"
    return "" if is_a_trade(canon, named, others) else "unknown_trade"


def intrigue_findings(canon: Mapping[str, Any], sections: WorldPlaySections,
                      locations: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    """What refuses a release, each as ``play_section_<what>:<section>:<which>``."""
    people, passes = ids(canon, "characters"), _passes(canon)
    calling = {_s(trade) for place in locations for trade in _l(place.get("callers"))} - {""}
    found = [f"play_section_{wrong}:items:{named}" for named in passes.values() if (wrong := _who(canon, named, calling))]
    found += [f"play_section_unknown_trade:places:{trade}" for trade in calling
              if not is_a_trade(canon, trade, passes.values())]
    for condition in _asked(sections):
        if condition.kind == "guise":
            if ":" in condition.subject and condition.subject not in group_ids_of(canon):
                found.append(f"play_section_unknown_group:quests:{condition.subject}")
            elif condition.subject not in passes.values():
                found.append(f"play_section_no_guise_for:quests:{condition.subject}")
            if condition.target not in people:
                found.append(f"play_section_unknown_person:quests:{condition.target or condition.subject}")
    return tuple(sorted(set(found)))


def intrigue_notes(canon: Mapping[str, Any], sections: WorldPlaySections,
                   locations: Sequence[Mapping[str, Any]]) -> list[str]:
    """What an author should know and may leave: a door only one group passes, whose dress there is none of; a thing that
    nobody would ever tell and one person alone knows; a world where no two people keep a thing between them."""
    passes = set(_passes(canon).values())
    return [*(f"play_section_no_dress_for:places:{_s(place.get('id'))}" for place in locations
              if _s(place.get("access")) == "restricted" and _s(place.get("group_id"))
              and _s(place.get("group_id")) not in passes), *_unheard(sections)]


def _unheard(sections: WorldPlaySections) -> list[str]:
    """What of the world's guarded facts nobody will ever overhear (section 12): it takes two who know a thing."""
    holders: dict[str, set[str]] = {}
    never: set[str] = set()
    for row in sections.knowledge:
        for fact in row.facts:
            if fact.shares in GUARDED:
                holders.setdefault(fact.fact_id, set()).add(row.npc_id)
            if fact.shares == "never":
                never.add(fact.fact_id)
    alone = [f"play_section_never_heard:knowledge:{fact}" for fact in sorted(never) if len(holders[fact]) < 2]
    return alone + ([] if any(len(held) > 1 for held in holders.values()) else ["play_section_nothing_shared:knowledge:world"])


# -- the version of a bundle -------------------------------------------------------------------------------------

def _rows_of(value: Any, section: str = "") -> Iterable[tuple[str, Mapping[str, Any]]]:
    """Every row of a world's data, however deep it is kept, with the section it is listed under."""
    if isinstance(value, Mapping):
        yield section, value
        for key, child in value.items():
            yield from _rows_of(child, str(key))
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _rows_of(child, section)


def _asks(step: Mapping[str, Any]) -> bool:
    """Whether a quest's step has one of the conditions, as the canon keeps them or as the editor does."""
    ways = [*_l(step.get("any_of")), *_l(step.get("ways")), step]
    rows = [row for way in ways for row in (way if isinstance(way, (list, tuple)) else [
        way, *_l(_d(way).get("all_of")), *_l(_d(way).get("conditions"))])]
    return any(_s(row.get("kind")) in CONDITIONS or any(isinstance(row.get(kind), str) and row[kind] for kind in CONDITIONS)
               for row in map(_d, rows))


def uses_intrigue(data: Any) -> bool:
    """Whether a world's exported data has any of what this module checks. It looks in the rows concerned, not for a word
    anywhere: lore may say "covers"."""
    for section, row in _rows_of(data):
        kind = _s(row.get("kind"))
        if (row.get("covers") is True or _s(row.get("passes_for")) or row.get("disguise_kit")) and (
                section == "items" or _of_kind(kind, _KINDS["items"])):
            return True
        if _l(row.get("callers")) and (section == "locations" or _of_kind(kind, _PLACE_KINDS)):
            return True
        if any(_asks(_d(step)) for step in _l(row.get("steps"))):
            return True
    return False


__all__ = ["CONDITIONS", "ids", "intrigue_findings", "intrigue_notes", "is_a_trade", "uses_intrigue"]

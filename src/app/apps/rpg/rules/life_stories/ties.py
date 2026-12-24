"""What belongs to a story, and what belongs together in one chapter (docs/rpg/design/life-stories.md, section 4). Pure.

**Something belongs only if ids tie it**: it is about the same trouble, plan, wish or loan, or its cause leads back to
one; or it is between the person and one of the story's people; or it is the same trouble come again. Where they live,
whether they are held and who has died always belong, for the person and for those people.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import events as E

KEYS = ("ids", "people", "troubles")
_THEIRS = (E.HOME, E.CELL, E.DEATH)
_BETWEEN = (E.PLAN, E.OVER, E.NEW, E.LOAN)


def tied(story: Mapping[str, Any], event: Mapping[str, Any]) -> bool:
    who, kind, npc = set(_l(event.get("who"))), _s(event.get("kind")), _s(story.get("npc_id"))
    people = set(_l(story.get("people")))
    if set(_l(event.get("ids"))) & set(_l(story.get("ids"))):
        return True
    if kind in _THEIRS:
        return _s(event.get("of")) in people | {npc} or npc in _d(event.get("kin"))
    if kind in _BETWEEN and npc in who and who & (people - {npc}):
        return True
    return kind == E.NEW and [_s(event.get("what")), _s(event.get("about"))] in _l(story.get("troubles")) \
        and _s((_l(event.get("who")) or [""])[0]) == npc


def belonging(story: Mapping[str, Any], events: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Those of a turn's events that are the story's, in the turn's order: one tied may tie the next."""
    grown, left, found = dict(story), [dict(one) for one in events], set()
    while True:
        more = [one for one in left if one["id"] not in found and tied(grown, one)]
        if not more:
            return [one for one in left if one["id"] in found]
        for one in more:
            found.add(one["id"])
            grown = grow(grown, one)


def grow(story: Mapping[str, Any], event: Mapping[str, Any]) -> dict[str, Any]:
    """The story once ``event`` is part of it: its ids and its people are the story's too."""
    npc, out = _s(story.get("npc_id")), dict(story)
    out["ids"] = list(dict.fromkeys([*_l(story.get("ids")), *_l(event.get("ids"))]))
    if _s(event.get("kind")) in _BETWEEN and npc in _l(event.get("who")):  # whom it is between them and
        out["people"] = [one for one in dict.fromkeys([*_l(story.get("people")), *_l(event.get("who"))])
                         if one != npc][:B.PEOPLE_MOST]
    if _s(event.get("kind")) in (E.NEW, E.OVER) and _s((_l(event.get("who")) or [""])[0]) == npc:
        again = [_s(event.get("what")), _s(event.get("about"))]
        out["troubles"] = [*(one for one in _l(story.get("troubles")) if one != again), again]
    return out


def bounded(story: Mapping[str, Any], still_open: Collection[str]) -> dict[str, Any]:
    """The story's ids and people made again from what it began with, the events it keeps and what is open still, so
    that neither grows with the years."""
    base = _d(story.get("base"))
    out = {**story, **{key: list(_l(base.get(key))) for key in KEYS}}
    for event in _l(story.get("events")):
        out = grow(out, event)
        out["ids"] = list(dict.fromkeys([*out["ids"], *_l(_d(event).get("led"))]))
    out["ids"] = out["ids"] + [one for one in _l(story.get("ids")) if one in still_open and one not in out["ids"]]
    return out


def based(story: Mapping[str, Any], events: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The story with what ``events`` tie to it made part of its base, as when a chapter has told them."""
    grown = {**story, **{key: _l(_d(story.get("base")).get(key)) for key in KEYS}}
    for event in events:
        grown = grow(grown, event)
        grown["ids"] = list(dict.fromkeys([*grown["ids"], *_l(event.get("led"))]))
    return {**story, "base": {key: grown[key] for key in KEYS}}


def groups(events: Sequence[Mapping[str, Any]]) -> list[list[dict[str, Any]]]:
    """The events put together by cause, not by day: those that share an id, one through another. In the order each
    group began."""
    sets: list[tuple[set[str], list[dict[str, Any]]]] = []
    for event in events:
        ids = {*_l(event.get("ids")), *_l(event.get("led")), _s(event.get("id"))}
        joined = [one for one in sets if one[0] & ids]
        rows = [row for _, kept in joined for row in kept]
        sets = [one for one in sets if not any(one is other for other in joined)]
        sets.append((ids.union(*(one[0] for one in joined)), [*rows, dict(event)]))
    order = {_s(event.get("id")): place for place, event in enumerate(events)}
    made = [sorted(rows, key=lambda row: order[_s(row.get("id"))]) for _, rows in sets]
    return sorted(made, key=lambda rows: order[_s(rows[0].get("id"))])


__all__ = ["KEYS", "based", "belonging", "bounded", "groups", "grow", "tied"]

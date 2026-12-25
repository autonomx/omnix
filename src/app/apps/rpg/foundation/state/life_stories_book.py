"""The ``life_stories`` part of the state (docs/rpg/design/life-stories.md, section 4): its shape, its limits and its
writes. It is a part of its own, not the quest log's: the player's view carries that log, and what the hero hasn't heard
of is in here.

- ``open``: the one story the player follows, {} when there is none. ``aside``: those put aside, the one left longest
  first. ``over``: those that ended, the oldest first, with their ``last`` chapter, the ``day`` and why they ended
  (``end``); ``again`` once the hero has learned something new about what it was about, ``closed`` for one that only
  had to make room, which is not over in any other sense.
- ``deeds``: what the hero did with people who could have a story, ``{npc: [row, ...]}``.

A story: ``{"id", "npc_id", "since", "opened", "concern", "ids", "goal", "wording", "events", "chapters"}``. ``opened``
is the trouble, wish or debt it began with, as a copy, with a ``picture`` of what the hero knew of the person then.
``concern`` is what it is about now (``rules/life_stories/bearing.py``) and ``ids`` what it has been about, that among
them. ``left`` is the day it was put aside, ``quiet`` the day from which nothing of it was open that the hero knew of,
``stirred`` the last day something came of it after the fourth chapter, ``did`` what else the hero did for the person or
against them. ``events`` are those no chapter has told, each as ``rules/life_stories/events.py`` makes it, with what it
``means`` for the concern, with ``learned`` once the hero knows of it and ``clear`` once they know enough to see that; a
chapter keeps the ones it told. The last chapter has the picture of that day (``now``).

A chapter's ``title`` and ``text`` are empty until it is written (``LifeStoryTold``). Until then it keeps the
``events`` it tells as they were (``told`` is what the hero knows of them), for a story that takes this one up, its ``tries``
and the day of the last (``tried_day``), and how many of them in a row reached no model (``unreached``). ``wording`` are
the sentences that said what the story is about, each with the chapter that brought it (``n``). A story that is over keeps
the chapters before the ``last`` as ``earlier``, only until that one is written.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import LifeStoriesKept, LifeStoryTold

if TYPE_CHECKING:
    from app.apps.rpg.foundation.state.changes import StateChange

OPEN, ASIDE, OVER, DEEDS = "open", "aside", "over", "deeds"
DEEDS_EACH = 3
DEEDS_PEOPLE = 30
ASIDE_MOST = 5
OVER_MOST = 20
UNHEARD_MOST = 40  # what the hero hasn't heard of, in one story however long: of each thing the first and the latest
UNHEARD_OVER = 6  # what a story that is over still notices
UNTOLD_ASIDE = 3  # in a story put aside or waiting, before the older ones are folded
CHAPTERS_MOST = 5


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    return {OPEN: dict(_d(raw.get(OPEN))), ASIDE: [dict(_d(row)) for row in _l(raw.get(ASIDE))],
            OVER: [dict(_d(row)) for row in _l(raw.get(OVER))],
            DEEDS: {_s(npc): [dict(_d(row)) for row in _l(rows)] for npc, rows in _d(raw.get(DEEDS)).items()}}


def stories(part: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The stories not over: the open one, then those put aside."""
    return [row for row in [_d(part.get(OPEN)), *(_d(one) for one in _l(part.get(ASIDE)))] if row]


def story_of(part: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return next((row for row in stories(part) if _s(row.get("npc_id")) == npc_id), {})


class LifeStoriesRefused(ValueError):
    """A record that could not be one."""


def tell(part: dict[str, Any], change: LifeStoryTold) -> None:
    """The words of one chapter, or that a try at them came to nothing. A chapter told isn't told again."""
    story = next((row for row in [*stories(part), *part[OVER]] if _s(row.get("id")) == change.story_id), None)
    if story is None:
        raise LifeStoriesRefused("no such life story")
    over = "last" in story
    rows = [dict(_d(row)) for row in ([story["last"]] if over else _l(story.get("chapters")))]
    row = next((one for one in rows if one.get("n") == change.n), None)
    if row is None or _s(row.get("text")):
        raise LifeStoriesRefused("no such chapter waits to be told")
    if change.failed:
        row |= {"tries": int(row.get("tries") or 0) + 1, "tried_day": change.day,
                "unreached": int(row.get("unreached") or 0) + 1 if change.failed == "unreached" else 0}
    elif not change.text or not change.title:
        raise LifeStoriesRefused("a chapter has a title and a text")
    else:
        row |= {"title": change.title, "text": change.text, **({"missing": list(change.missing)} if change.missing else {})}
        for key in ("events", "tries", "tried_day", "unreached"):
            row.pop(key, None)
        row["open"] = sorted(_l(row.get("open")), key=lambda one: _s(_d(one).get("id")) != change.lead)
        if change.wording:
            held = [*_l(story.get("wording")), {"n": change.n, "text": change.wording}]
            story["wording"] = sorted(held, key=lambda one: int(_d(one).get("n") or 0))[-CHAPTERS_MOST:]
        story["goal"] = _s(story.get("goal")) or change.goal
        if over:
            story.pop("earlier", None)
    if over:
        story["last"] = row
    else:
        story["chapters"] = [row if one.get("n") == change.n else one for one in rows]


def _checked(part: Mapping[str, Any]) -> None:
    held = stories(part)
    if any(not _s(row.get("id")) or not _s(row.get("npc_id")) for row in [*held, *part[OVER]]):
        raise LifeStoriesRefused("a life story is somebody's, by its id")
    if len({_s(row.get("npc_id")) for row in held}) != len(held):
        raise LifeStoriesRefused("nobody has two stories that aren't over")
    if len(part[ASIDE]) > ASIDE_MOST:
        raise LifeStoriesRefused(f"at most {ASIDE_MOST} stories are put aside")


def apply(raw: Any, change: StateChange) -> dict[str, Any]:
    if isinstance(change, LifeStoryTold):
        part = part_of(raw)
        tell(part, change)
        return part
    if not isinstance(change, LifeStoriesKept):
        raise LifeStoriesRefused(f"{change.type} is no change of the life stories")
    moved = {key: getattr(change, key) for key in (OPEN, ASIDE, OVER, DEEDS) if getattr(change, key) is not None}
    part = part_of({**_d(raw), **moved})
    _checked(part)
    return part


__all__ = ["ASIDE", "ASIDE_MOST", "CHAPTERS_MOST", "DEEDS", "DEEDS_EACH", "DEEDS_PEOPLE", "LifeStoriesRefused", "OPEN", "OVER",
           "OVER_MOST", "UNHEARD_MOST", "UNHEARD_OVER", "UNTOLD_ASIDE", "apply", "part_of", "stories", "story_of",
           "tell"]

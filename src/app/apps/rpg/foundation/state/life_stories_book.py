"""The ``life_stories`` part of the quest state (docs/rpg/design/life-stories.md, section 4): its shape and its limits.

- ``open``: the one story the player follows, {} when there is none. ``aside``: those put aside, the one left longest
  first. ``over``: those that ended, the oldest first, with their ``last`` chapter, the ``day`` and why they ended
  (``end``); ``again`` once the hero has learned something new about what it was about, ``closed`` for one that only
  had to make room, which is not over in any other sense.
- ``deeds``: what the hero did with people who could have a story, ``{npc: [row, ...]}``.

A story: ``{"id", "npc_id", "since", "opened", "base", "ids", "people", "troubles", "goal", "wording", "events",
"chapters"}``. ``opened`` is the trouble, wish or debt it began with, as a copy. ``ids``, ``people`` and ``troubles``
are what ties an event to it, and ``base`` the part of them that stays when an event has gone. ``left`` is the day it
was put aside, ``quiet`` the day from which nothing of it was open. ``events`` are those no chapter has told, each as
``rules/life_stories/events.py`` makes it, with ``learned`` once the hero knows of it; a chapter keeps the ones it told.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

OPEN, ASIDE, OVER, DEEDS = "open", "aside", "over", "deeds"
DEEDS_EACH = 3
DEEDS_PEOPLE = 30
ASIDE_MOST = 5
OVER_MOST = 20
UNHEARD_MOST = 40  # what the hero hasn't heard of, in one story however long: of each thing the first and the latest
UNHEARD_OVER = 6  # what a story that is over still notices
UNTOLD_ASIDE = 3  # in a story put aside or waiting, before the older ones are folded
CHAPTERS_MOST = 5
LED_MOST = 6  # the ids of the steps between that led to the latest
PEOPLE_MOST = 8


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


__all__ = ["ASIDE", "ASIDE_MOST", "CHAPTERS_MOST", "DEEDS", "DEEDS_EACH", "DEEDS_PEOPLE", "LED_MOST", "OPEN", "OVER",
           "OVER_MOST", "PEOPLE_MOST", "UNHEARD_MOST", "UNHEARD_OVER", "UNTOLD_ASIDE", "part_of", "stories", "story_of"]

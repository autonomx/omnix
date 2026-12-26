"""The campaign's ``belief`` section (belief-and-culture.md, section 15), read: the hero's creed and its history,
the rites' last days, pilgrimages, the penance, forgiveness, sanctuary and the day's taboos broken. Nothing about the
world's people's belief is stored here: it is derived (``creeds.py``).

``{"creed": {"held", "since", "past": [{"creed", "from", "to"}]}, "rites": {creed: {"service", "pilgrimage",
"offering"}}, "pilgrimages": {creed: count}, "pilgrimage": {...}, "penance": {...}, "forgiven_through": {creed: tick},
"sanctuary": {"held": {...}, "cooldowns": {place: minute}}, "broken_today": {day: [entry, ...]}}``. A ``from`` of
None is before the campaign (the wizard's choice).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

KEYS = ("creed", "rites", "pilgrimages", "pilgrimage", "penance", "forgiven_through", "sanctuary", "broken_today")


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.belief_of(simulation))


def hero_creed(simulation: Mapping[str, Any]) -> str:
    """The creed the hero holds now ("" for none)."""
    return _s(_d(section(simulation).get("creed")).get("held"))


def hero_since(simulation: Mapping[str, Any]) -> int | None:
    since = _d(section(simulation).get("creed")).get("since")
    return since if isinstance(since, int) and not isinstance(since, bool) else None


def history(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's past creeds, oldest first (pruned to those a grown child's coming of age needs, section 15)."""
    return [dict(row) for row in _l(_d(section(simulation).get("creed")).get("past")) if isinstance(row, Mapping)]


def covers(row: Mapping[str, Any], day: float) -> bool:
    """Whether a past creed entry covers ``day`` (from its start, None: before the campaign, to its end)."""
    start, end = row.get("from"), row.get("to")
    after_start = start is None or (isinstance(start, int) and day >= start)
    return after_start and isinstance(end, int) and day < end


def hero_creed_on(simulation: Mapping[str, Any], day: float) -> str:
    """The creed the hero held on ``day`` (``float('-inf')`` for before the campaign): the current entry from its
    ``since`` (None: from before the campaign), else the past entry that covers the day, else none."""
    since = hero_since(simulation)
    if since is None or day >= since:
        return hero_creed(simulation)
    return next((_s(row.get("creed")) for row in history(simulation) if covers(row, day)), "")


def last_days(simulation: Mapping[str, Any], creed_id: str) -> dict[str, int]:
    """A creed's last days (section 7.4): the last ``service`` kept and pilgrimage completed while holding it, the
    last ``offering`` made to it."""
    row = _d(_d(section(simulation).get("rites")).get(creed_id))
    return {key: int(value) for key, value in row.items() if isinstance(value, int) and not isinstance(value, bool)}


def pilgrimages_done(simulation: Mapping[str, Any], creed_id: str) -> int:
    return int(_d(section(simulation).get("pilgrimages")).get(creed_id) or 0)


def pilgrimage(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The pilgrimage under way (``{"creed", "destination", "begun", "deadline", "penance"}``), else {}."""
    return _d(section(simulation).get("pilgrimage"))


def penance(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The penance set (``{"creed", "kind", "through", "set", "deadline", ...}``), else {}."""
    return _d(section(simulation).get("penance"))


def forgiven_through(simulation: Mapping[str, Any], creed_id: str) -> int | None:
    point = _d(section(simulation).get("forgiven_through")).get(creed_id)
    return point if isinstance(point, int) and not isinstance(point, bool) else None


def sanctuary(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The sanctuary held (``{"place", "taken", "until"}``, minutes), else {}."""
    return _d(_d(section(simulation).get("sanctuary")).get("held"))


def cooldowns(simulation: Mapping[str, Any]) -> dict[str, int]:
    return {_s(place): int(until) for place, until in _d(_d(section(simulation).get("sanctuary")).get("cooldowns")).items()
            if isinstance(until, int) and not isinstance(until, bool)}


def broken_today(simulation: Mapping[str, Any], day: int) -> set[str]:
    """The everyday taboos broken on ``day`` (``"<holder kind>:<holder id>|<taboo>"``)."""
    return {_s(entry) for entry in _l(_d(section(simulation).get("broken_today")).get(str(day)))}


def everyday_key(holder_kind: str, holder_id: str, taboo: str) -> str:
    return f"{holder_kind}:{holder_id}|{taboo}"


__all__ = ["KEYS", "broken_today", "cooldowns", "covers", "everyday_key", "forgiven_through", "hero_creed", "hero_creed_on",
           "hero_since", "history", "last_days", "penance", "pilgrimage", "pilgrimages_done", "sanctuary", "section"]

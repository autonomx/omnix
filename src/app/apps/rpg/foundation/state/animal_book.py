"""The hero's animal and the beast they are winning, two parts of the hero's own state (living-nature.md, 5 and 6),
written by their changes alone.

- ``animal``: ``{id, creature, name, level, trust, place, place_id, hp, max_hp, state, away_until, fed_day, fed_over,
  cared_day, won_day, apart, guards}``. ``place`` is ``with`` the hero, ``waiting`` where it couldn't come along, or
  ``staying`` where it was told to; ``place_id`` is where it is, or was last. ``apart`` counts the nights it was left;
  ``{}`` when they have none;
- ``handling``: ``{creature, name, level, rank, affixes, place_id, first_day, last_day, days}``, ``days`` those won;
  ``{}`` when none is being won.
"""
from __future__ import annotations

from typing import Any, Final

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

ANIMAL, HANDLING = "animal", "handling"
WITH: Final = "with"
WAITING: Final = "waiting"
STAYING: Final = "staying"
_OVER = frozenset({"turned", "struck", "gone"})
_WON = frozenset({"success", "cost"})


class AnimalRefused(ValueError):
    """A change the hero's animal can't take."""


def handled(raw: Any, change: Any) -> dict[str, Any]:
    """The attempt after a try, {} once it is over. A try with another beast, or at another place, is a new one."""
    if change.went in _OVER:
        return {}
    held = _d(raw)
    same = held.get("creature") == change.creature and held.get("place_id") == change.place_id
    if same and int(held.get("last_day") or 0) >= change.day:
        raise AnimalRefused("a beast is handled once a day")
    row = dict(held) if same else {
        "creature": change.creature, "name": change.name, "level": change.level, "rank": change.rank,
        "affixes": list(change.affixes), "place_id": change.place_id, "first_day": change.day, "days": []}
    won = [change.day] if change.went in _WON else []
    return {**row, "last_day": change.day, "days": [*_l(row.get("days")), *won]}


def joined(raw: Any, change: Any) -> dict[str, Any]:
    if _d(raw):
        raise AnimalRefused("the hero keeps one animal at a time")
    row = dict(change.animal)
    if not all(_s(row.get(key)) for key in ("id", "creature", "name", "place_id")):
        raise AnimalRefused("an animal has an id, a creature it is of, a name and a place")
    if not all(isinstance(row.get(key), int) for key in ("level", "trust", "hp", "max_hp", "won_day")):
        raise AnimalRefused("an animal has its level, trust, health and the day it came")
    if row.get("place") not in (WITH, WAITING, STAYING):
        raise AnimalRefused("an animal is with the hero, waiting or staying")
    return row


def _own(raw: Any, change: Any) -> dict[str, Any]:
    row = _d(raw)
    if not row or row.get("id") != change.animal_id:
        raise AnimalRefused(f"the hero keeps no such animal: {change.animal_id}")
    return dict(row)


def changed(raw: Any, change: Any) -> dict[str, Any]:
    row = _own(raw, change)
    row.update(change.model_dump(mode="json", exclude_none=True, exclude={"type", "animal_id"}))
    row["hp"] = min(int(row.get("hp") or 0), int(row.get("max_hp") or 0))
    return row


def left(raw: Any, change: Any) -> None:
    _own(raw, change)


__all__ = ["ANIMAL", "AnimalRefused", "HANDLING", "STAYING", "WAITING", "WITH", "changed", "handled", "joined", "left"]

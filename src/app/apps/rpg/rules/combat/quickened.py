"""What quickens the hero for a while (docs/rpg/design/action-points.md, 2, Q-662): a drug's or an ability's points, for
three of the hero's turns in a fight.

It is a boost of the body's like any other (``survival``: ``boost:points``), so the largest running counts and never the
sum, and one taken before a fight waits an hour for it. The fight keeps its own count (``quickened`` on its section): it
begins with the turn after the one it was taken in, or with the fight's first, and once a turn has had it, it ends with
its turns or with the fight.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.changes import EffectEnded, EffectGained, StateChange
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.action_points import QUICKENED_TURNS

TARGET = "points"
KIND = f"{survival.BOOST}{TARGET}"
WEARS_OFF = "What quickened you wears off."


def words(amount: int) -> str:
    return f"+{amount} point{'' if amount == 1 else 's'} in each of your next {QUICKENED_TURNS} turns of a fight"


def gains(changes: Iterable[StateChange]) -> bool:
    """Whether an action's changes are the taking of something that quickens."""
    return any(isinstance(change, EffectGained) and change.kind == KIND for change in changes)


def enter(simulation: Mapping[str, Any], combat: dict[str, Any], *, taken: bool) -> None:
    """What quickens the hero, as this command finds it: ``taken`` by it, it counts from their next turn."""
    amount, note = survival.boost(simulation, TARGET), _d(combat.get("quickened"))
    if amount and (taken or not note):
        combat["quickened"] = {"amount": amount, "turns_left": QUICKENED_TURNS + (1 if taken else 0)}


def counts(combat: Mapping[str, Any]) -> int:
    """What it adds to the hero's turn as it begins."""
    note = _d(combat.get("quickened"))
    return int(note.get("amount") or 0) if 0 < int(note.get("turns_left") or 0) <= QUICKENED_TURNS else 0


def began(combat: Mapping[str, Any]) -> None:
    """A turn of the hero's has had it: it no longer waits for another fight."""
    note = combat.get("quickened")
    if isinstance(note, dict) and counts(combat):
        note["used"] = True


def hero_turn_over(combat: Mapping[str, Any]) -> None:
    note = combat.get("quickened")
    if isinstance(note, dict):
        note["turns_left"] = int(note.get("turns_left") or 0) - 1


def leave(simulation: Mapping[str, Any], combat: dict[str, Any], *, over: bool) -> list[StateChange]:
    """Its end, with its last turn, or with the fight when a turn has had it."""
    note = _d(combat.get("quickened"))
    done = bool(note) and (int(note.get("turns_left") or 0) <= 0 or over and note.get("used") is True)
    if over or done:
        combat.pop("quickened", None)
    return [EffectEnded(kind=KIND)] if done else []


__all__ = ["KIND", "TARGET", "WEARS_OFF", "began", "counts", "enter", "gains", "hero_turn_over", "leave", "words"]

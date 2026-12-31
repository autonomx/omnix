"""What the party has to eat and drink (party.md, 4): a word when it runs low, and one when it is gone.

The members with the hero eat and drink from the pack without being told to (Q-168), and no line is made of each sip. So
the game says when what is carried runs short, before anybody is hungry: food and drink each for itself, once when it is
low and once when it is gone. Both may come again after the party has filled up past that level. A hero alone, who eats
by choice, is told of their own hunger instead. Pure: it reads the campaign and returns changes and the lines to tell.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.changes import StateChange, SuppliesNoted
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.routines import hero_location

AWAKE_HOURS, ASLEEP_HOURS = 16, 8
LEVELS = ("", "low", "gone")  # each worse than the one before


def a_days(simulation: Mapping[str, Any], need: str) -> int:
    """What one body needs of ``need`` in a day in town, in points."""
    return (survival.expected_rise(simulation, need, AWAKE_HOURS * 60, "awake")
            + survival.expected_rise(simulation, need, ASLEEP_HOURS * 60, "asleep"))


def carried(simulation: Mapping[str, Any], need: str) -> int:
    """What the pack holds against ``need``, in points: food, or drinks and the waterskin's water."""
    held = sum(fed["points"] * int(item.get("qty", item.get("quantity", 1)) or 0)
               for item, fed in survival.edible(simulation, need))
    draught = survival.waterskin_draught(simulation) if need == "thirst" else {}
    return held + (draught["points"] * survival.body_of(simulation)["waterskin"]["draughts"] if draught else 0)


def low_under(simulation: Mapping[str, Any], need: str, bodies: int) -> int:
    """Under how many points what is carried is low: a day's for the whole party; of water never more than half of what
    the skins can hold, for one skin never holds two people's day and they would be warned at every well."""
    day = a_days(simulation, need) * bodies
    if need != "thirst":
        return day
    full = survival.WATERSKIN_DRAUGHTS * survival.waterskins(simulation) * (
        survival.SIZES_ML["draught"] // survival.ML_PER_POINT)
    return min(day, full // 2)


def level(simulation: Mapping[str, Any], need: str, bodies: int) -> str:
    held = carried(simulation, need)
    return "gone" if held <= 0 else "low" if held < low_under(simulation, need, bodies) else ""


def noted(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """How the party's food and drink stand, where that has got worse than it was last told, or is well again."""
    with_hero = survival.member_bodies(simulation)
    if not with_hero:
        return [], []
    told = _d(survival.body_of(simulation).get("supplies"))
    changes: list[StateChange] = []
    lines: list[str] = []
    for need in survival.WITHOUT:
        if not a_days(simulation, need):
            continue  # the campaign's own setting: nobody hungers, or thirsts
        was, now = str(told.get(need) or ""), level(simulation, need, len(with_hero) + 1)
        if now == was or (now and LEVELS.index(now) < LEVELS.index(was)):
            continue  # a little more than nothing is not filled up
        changes.append(SuppliesNoted(need=need, level=now))  # type: ignore[arg-type]
        if now:
            lines.append(_said(simulation, need, now))
    return changes, lines


def _said(simulation: Mapping[str, Any], need: str, now: str) -> str:
    if need == "hunger":
        return ("Your party has no food left in the pack." if now == "gone"
                else "Food is running low: the pack holds less than a day's for your party.")
    line = ("Your party has nothing left to drink." if now == "gone"
            else "Water is running low: there is little left to drink for your party.")
    here = survival.fills_freely(simulation, hero_location(simulation))
    return line + (" There is water here for the taking." if here else "")


__all__ = ["a_days", "carried", "level", "low_under", "noted"]

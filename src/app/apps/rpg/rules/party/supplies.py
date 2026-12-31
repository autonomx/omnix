"""What the party has to eat and drink (party.md, 4): a word when it runs low, and one when it is gone.

Nobody is told of each meal had unasked (Q-168; after-hollowmere-plan.md, 3), and no line is made of each sip. So the
game says when what is carried runs short, before anybody is hungry: food and drink each for itself, once when it is low
and once when it is gone. Both may come again after the pack is filled up past that level. A hero alone is told outside a
town only, where the pack is all they have. Pure: it reads the campaign and returns changes and the lines to tell.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, SuppliesNoted
from app.apps.rpg.foundation.state.party_book import active_members, waiting_members
from app.apps.rpg.foundation.state.reads import place_name
from app.apps.rpg.foundation.state.reducer import member_need_words
from app.apps.rpg.foundation.state.settlements import settlement_here
from app.apps.rpg.rules import larder, survival
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.wording import health_words, listed

AWAKE_HOURS, ASLEEP_HOURS = 16, 8
LEVELS = ("", "low", "gone")  # each worse than the one before


def a_days(simulation: Mapping[str, Any], need: str) -> int:
    """What one body needs of ``need`` in a day in town, in points."""
    return (survival.expected_rise(simulation, need, AWAKE_HOURS * 60, "awake")
            + survival.expected_rise(simulation, need, ASLEEP_HOURS * 60, "asleep"))


def carried(simulation: Mapping[str, Any], need: str) -> int:
    """What the pack holds against ``need``, in points: food, or drinks and the waterskin's water."""
    held = sum(fed["points"] * int(item.get("qty", item.get("quantity", 1)) or 0)
               for item, fed in larder.unasked(simulation, larder.HERO, need))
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
    body = survival.body_of(simulation)
    if not with_hero and body.get("enabled") is False:
        return [], []
    told = _d(body.get("supplies"))
    in_town = not with_hero and settlement_here(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    for need in survival.WITHOUT:
        if not a_days(simulation, need):
            continue  # the campaign's own setting: nobody hungers, or thirsts
        was, now = str(told.get(need) or ""), level(simulation, need, len(with_hero) + 1)
        if now == was or (now and LEVELS.index(now) < LEVELS.index(was)):
            continue  # a little more than nothing is not filled up
        if now and in_town:
            continue  # what a hero alone carries matters on the road
        changes.append(SuppliesNoted(need=need, level=now))  # type: ignore[arg-type]
        if now:
            lines.append(_said(simulation, need, now, alone=not with_hero))
    return changes, lines


def _said(simulation: Mapping[str, Any], need: str, now: str, *, alone: bool) -> str:
    who, for_whom = ("You have", "") if alone else ("Your party has", " for your party")
    if need == "hunger":
        return (f"{who} no food left in the pack." if now == "gone"
                else f"Food is running low: the pack holds less than a day's{for_whom}.")
    line = (f"{who} nothing left to drink." if now == "gone"
            else f"Water is running low: there is little left to drink{for_whom}.")
    here = survival.fills_freely(simulation, hero_location(simulation))
    return line + (" There is water here for the taking." if here else "")


def company_told(simulation: Mapping[str, Any]) -> list[str]:
    """Who travels with the hero and how each of them stands, who waits elsewhere, and how long the pack feeds them all:
    "Who is with me, and who do I have to feed?" was answered with what people say of the hero (the Hollowmere month)."""
    def stands(row: Mapping[str, Any]) -> str:
        words = ", ".join(word for word in (health_words(int(row.get("hp") or 0), int(row.get("max_hp") or 0)),
                                            *member_need_words(dict(row))) if word)
        return f"{_s(row.get('name'))} ({words})" if words else _s(row.get("name"))

    with_hero = active_members(simulation)
    lines = [f"With you: {listed([stands(row) for row in with_hero])}." if with_hero else "Nobody travels with you."]
    lines += [f"{_s(row.get('name'))} waits for you at {place_name(simulation, _s(row.get('waiting_at')))}."
              for row in waiting_members(simulation)]
    a_day = a_days(simulation, "hunger") * (len(with_hero) + 1)
    if a_day:
        days, whom = carried(simulation, "hunger") // a_day, "all of you" if with_hero else "you"
        lines.append(f"The food you carry feeds {whom} for about {days} day{'' if days == 1 else 's'}." if days
                     else f"The food you carry won't feed {whom} for a day.")
    return lines


__all__ = ["a_days", "carried", "company_told", "level", "low_under", "noted"]

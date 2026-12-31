"""Whether there is food and drink for the day ahead, while days pass (docs/rpg/design/after-hollowmere-plan.md, section 2).

Before each day the hours to the next midnight are added up for everybody who eats with the hero: what their hunger and
thirst will rise by, in the heat and with the illness they have, and what they are already owed over the level they eat
at. What the pack holds, what may be bought here with coin that isn't spoken for, and free water stand against it. A day
that can't be met is not begun, so nobody goes hungry in a line that said nothing of it. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules import survival, weather
from app.apps.rpg.rules.belief.course import fasting
from app.apps.rpg.rules.crime.cells import held as in_a_cell
from app.apps.rpg.rules.health import effects as health
from app.apps.rpg.rules.meals import feed
from app.apps.rpg.rules.meals.counter import Counter
from app.apps.rpg.rules.party.supplies import a_days, carried
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.survival_body import EFFECTS, effects_now

HOUR = 60
ENDLESS = 999  # days food or drink is said to last when nothing is used up
WORDS = {"hunger": "food", "thirst": "drink"}


@dataclass(frozen=True)
class Hours:
    """A part of the day ahead: from ``start``, ``minutes`` of one ``activity``."""

    start: int
    minutes: int
    activity: str


def wanting(simulation: Mapping[str, Any], hours: Sequence[Hours], *, spoken_for: int = 0) -> dict[str, str]:
    """The needs ``hours`` can't be met for, each with why it isn't bought (``Counter.why_not``: "off", "none", "coin",
    "owed"). ``spoken_for``: coin already meant for something else in those hours, such as the night's bed."""
    needed = {need: _needed(simulation, need, hours) for need in _counted(simulation)}
    short = {need: points - carried(simulation, need) for need, points in needed.items()}
    short = {need: points for need, points in short.items() if points > 0}
    if not short:
        return {}
    counter, spent, missing = Counter(simulation), spoken_for, {}
    spare = counter.purse() - sum(copper for _word, copper in counter.owed())
    for need, points in short.items():
        why = counter.why_not(need)
        served = counter.served(need)
        if not why and served is not None:
            portions = -(-points // max(1, int(served.fed["points"])))
            if served.left is not None and served.left < portions:
                why = "none"
            elif spent + served.price * portions > spare:
                why = "owed" if served.price * portions <= counter.purse() else "coin"
            else:
                spent += served.price * portions
        if why or served is None:
            missing[need] = why or "none"
    return missing


def lasts(simulation: Mapping[str, Any], need: str) -> int:
    """For how many whole days what is carried feeds the party, or gives it drink."""
    if need not in _counted(simulation):
        return ENDLESS
    a_day = a_days(simulation, need) * (1 + len(survival.member_bodies(simulation)))
    return carried(simulation, need) // a_day if a_day > 0 else ENDLESS


def runs_out(simulation: Mapping[str, Any], days: int) -> dict[str, tuple[int, str]]:
    """The needs that what is carried meets for fewer than ``days`` days and that can't be bought for here: for how many
    it does, and why nothing is bought."""
    counter = Counter(simulation)
    found = {need: (lasts(simulation, need), counter.why_not(need)) for need in _counted(simulation)}
    return {need: (last, why) for need, (last, why) in found.items() if last < days and why}


def coin_lasts(simulation: Mapping[str, Any], days: int, *, spoken_for: int) -> tuple[int, list[str]]:
    """For how many of ``days`` what is carried and the coin left after ``spoken_for`` feed the party where food and drink
    are bought, and the needs it is too little for the day after; (``days``, []) when it is enough."""
    counter = Counter(simulation)
    served = {need: row for need in _counted(simulation) if not counter.why_not(need) and (row := counter.served(need))}
    spare = counter.purse() - sum(copper for _word, copper in counter.owed()) - spoken_for
    mouths = 1 + len(survival.member_bodies(simulation))
    has = {need: carried(simulation, need) - _needed(simulation, need, ()) for need in served}  # what they are owed already first
    for day in range(1, days + 1):
        cost = {need: -(-max(0, a_days(simulation, need) * mouths * day - has[need]) // max(1, int(row.fed["points"])))
                * row.price for need, row in served.items()}
        if sum(cost.values()) > spare:
            return day - 1, [need for need, copper in sorted(cost.items()) if copper]
    return days, []


def _counted(simulation: Mapping[str, Any]) -> list[str]:
    """The needs that have to be met here: none while the campaign's are off; not thirst where water is free."""
    if survival.body_of(simulation).get("enabled") is False or in_a_cell(simulation):
        return []
    free = survival.fills_freely(simulation, hero_location(simulation))
    return [need for need in survival.WITHOUT if a_days(simulation, need) and not (need == "thirst" and free)]


def _needed(simulation: Mapping[str, Any], need: str, hours: Sequence[Hours]) -> int:
    """The points of ``need`` everybody has to be given over ``hours``. A body under the level it eats at is not
    counted as having that much in hand, so what is said to be enough is enough."""
    total = 0
    if not (need == "hunger" and hours and fasting(simulation, hours[0].start)):
        level = int(survival.body_of(simulation)[need])
        total = _rise(simulation, need, hours, health.HERO) + max(0, level - feed.hero_mark(simulation))
    for npc_id, _name, needs in survival.member_bodies(simulation):
        total += _rise(simulation, need, hours, npc_id) + max(0, int(needs[need]) - survival.MEMBER_EATS_AT)
    return total


def _rise(simulation: Mapping[str, Any], need: str, hours: Sequence[Hours], who: str) -> int:
    """What ``need`` rises by for one body, hour by hour, with its illnesses, and for the hero the heat."""
    rows = health.rows_of(simulation, who)
    skies = who == health.HERO and need == "thirst" and weather.scale(simulation) != "off"
    protects = weather.protection(simulation) if skies else frozenset()
    sick_until = max((int(row["expires_at"]) for row in effects_now(simulation) if row["kind"] == "sick"),
                     default=0) if who == health.HERO else 0
    total = 0  # hundredths of a point
    for part in hours:
        rate = survival.expected_rise(simulation, need, 100 * HOUR, part.activity)  # a hundred hours' points
        for since in range(part.start, part.start + part.minutes, HOUR):
            share = 100 if since >= sick_until else int(_d(EFFECTS["sick"]["rates"]).get(need, 100))
            share = share * health.need_rate(rows, need, since) // 100
            if skies and part.activity == "awake":
                share = weather.needs(simulation, weather.at(simulation, None, since), protects)[0].of(share)
            total += rate * share * min(HOUR, part.start + part.minutes - since) // (100 * HOUR)
    return -(-total // 100)


__all__ = ["ENDLESS", "WORDS", "Hours", "coin_lasts", "lasts", "runs_out", "wanting"]

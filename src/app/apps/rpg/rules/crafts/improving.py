"""Improving a piece of one's own (docs/rpg/design/professions.md, section 7). Pure.

The hero who knows a piece's trade makes it one tier better at its station, in half its hours, for goods and the
station's rent: no fee, no roll. What it costs and changes is asked first. A seller does it for coin
(``trade.improve``); the new piece is the same.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts import making, materials as M, recipes as R, trades as T
from app.apps.rpg.rules.crafts.asking import Questions
from app.apps.rpg.rules.economy.livelihood import Outcome


def last_tier(level: str) -> int:
    """The tier a level of the trade opens (3.2)."""
    from app.apps.rpg.rules.interactions.gear import MAX_TIERS

    return {C.LEARNING: 1, C.ABLE: 3, C.MASTER: MAX_TIERS}.get(level, 0)


def _piece(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """(a carried thing's snapshot, its recipe) when it is gear that somebody could make better; else empty ones."""
    from app.apps.rpg.rules.economy.carrying import is_hired
    from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
    from app.apps.rpg.rules.interactions.gear import used_up

    before = gear_of(simulation, item)
    if not _s(before.get("slot")) or before.get("unique") is True or used_up(_s(before.get("kind"))) or is_hired(item):
        return {}, {}
    made = R.recipe(simulation, M.definition_of(item))
    return ({}, {}) if made.get("refused") or made["shots"] or not made["trade"] else (before, made)


def can_be(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """Whether the hero's own trade lets them improve a carried thing; what it takes here is ``considered``'s."""
    from app.apps.rpg.rules.interactions.improving import one_tier

    if not T.held(simulation):
        return False
    before, made = _piece(simulation, item)
    return bool(made) and int(before.get("tiers") or 0) < last_tier(T.level(simulation, made["trade"])) \
        and one_tier(simulation, before) is not None


def _too_far(simulation: Mapping[str, Any], name: str, trade: str, tier: int) -> str:
    """Why the hero's level doesn't reach the piece's next tier; "" when it does."""
    from app.apps.rpg.rules.interactions.gear import MAX_TIERS

    if tier >= MAX_TIERS:
        return f"The {name} can be improved no further."
    word, level = T.word(simulation, trade), T.level(simulation, trade)
    if not level:
        return f"Improving the {name} asks for {word}, and you haven't begun to learn it."
    if tier < last_tier(level):
        return ""
    needs = next(T.LEVEL_WORDS[one] for one in T.LEVELS if last_tier(one) > tier)
    return f"The {name} is tier {tier}: to make it better still you would have to be {needs} in {word}."


def considered(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """A carried piece before the hero improves it: what goes into it, what it gains, and ``why`` it can't be done."""
    from app.apps.rpg.rules.interactions.gear import value_at
    from app.apps.rpg.rules.interactions.gear_items import band_of
    from app.apps.rpg.rules.interactions.improving import made_better

    name = _s(item.get("name")) or "that"
    before, made = _piece(simulation, item)
    if not made:
        return {"why": f"The {name} isn't a thing you could make better."}
    if why := _too_far(simulation, name, made["trade"], int(before.get("tiers") or 0)):
        return {"why": why}
    better = made_better(simulation, M.item_id(item), before)
    if better is None:
        return {"why": f"The {name} is as good as that work can make it."}
    slot, level, bands = _s(before["slot"]), int(before.get("level") or 1), band_of(simulation)
    # a piece from before places has none: its tier is an eighth of the band as well
    was, now = (float(before["position"]), float(better.after["position"])) if before.get("position") is not None \
        else (0.0, 1 / 8)
    units = R.work_units(simulation, made, value_at(slot, level, now, bands) - value_at(slot, level, was, bands))
    if not units:
        return {"why": f"Nothing tells what the {name} would be made better with."}
    minutes = made["hours"] * T.HOUR // 2
    out = {**made, "units": units, "items": {}, "piece": name, "minutes": minutes, "better": better}
    if short := making.short_of(simulation, out):
        return {**out, "why": making.short_line(simulation, out, short, to="improve")}
    why, keeper, own, rent = making.station_problem(simulation, name, made["station"], minutes, does="is improved")
    return {**out, "why": why, "keeper": keeper, "at_own": own, "rent": rent}


def improve(simulation: Mapping[str, Any], item_id: str, *, agreed: Iterable[str] = ()) -> Outcome:
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.economy.trade import _paid_to, coins

    item = next((row for row in M.pack(simulation) if M.item_id(row) == item_id), None)
    if item is None:
        return Outcome(lines=["You carry no such thing to improve."], refused=True)
    plan = considered(simulation, item)
    if plan["why"]:
        return Outcome(lines=[plan["why"]], refused=True)
    name, better, asks = plan["piece"], plan["better"], Questions(agreed)
    word = making.station_word(plan["station"])
    bare = word.split(" ", 1)[1]
    hours = "an hour" if plan["minutes"] == T.HOUR else f"{T.hours_told(plan['minutes'])} hours"
    where = f"at your own {bare}" if plan["at_own"] else f"at a rented {bare}, for {coins(plan['rent'], simulation)}"
    asks.ask(f"improve:{item_id}", f"Improving the {name} takes {hours} {where}, and {making.needs_told(simulation, plan)}. "
             f"It would be tier {better.change.tier} ({better.gains}), and sell for no more than it does now.")
    making.parts_asked(simulation, asks, M.parts_used(simulation, plan["units"], {}))
    if asked := asks.put(f"Improve the {name}", f"I improve the {name}.", {"craft": "improve", "target": item_id}):
        return asked
    changes = M.taken(simulation, plan["units"], {})
    if plan["rent"]:
        changes.append(PurseChanged(delta_copper=-plan["rent"], reason=f"rented {word}",
                                    counterparty=_paid_to(simulation, plan["keeper"])))
    changes += [better.change, T.spent(simulation, plan["minutes"])]
    at = where if plan["at_own"] else \
        f"at {_s(_d(plan['keeper']).get('provider_name'))}'s {bare} ({coins(plan['rent'], simulation)})"
    return Outcome(changes, [f"You work on the {name} for {hours} {at}, with {making.needs_told(simulation, plan)}: it is "
                             f"tier {better.change.tier} now ({better.gains})."], minutes=plan["minutes"])


__all__ = ["can_be", "considered", "improve", "last_tier"]

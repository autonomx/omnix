"""Taking a made thing apart (docs/rpg/design/professions.md, section 4.3). Pure.

At the station the thing is made at, in half the hours, the piece is gone. A third of what it is worth comes back as
goods; its pattern is learned on a check, and surely from the second piece of a kind on. What comes of it is asked
first: what of it can't be carried, and when it can teach nothing.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.crafts import knowing, making, materials as M, patterns as P, recipes as R, trades as T
from app.apps.rpg.rules.crafts.asking import Questions
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy.livelihood import Outcome

BACK_K = 300  # of the piece's value, what comes back as goods


def quest_things(simulation: Mapping[str, Any]) -> set[str]:
    """What the quests the hero has taken on ask to hold or to hand over, by definition."""
    from app.apps.rpg.foundation.state.changes_play import QUEST_TAKEN

    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, Mapping):
            found.update(_s(value.get(key)) for key in ("hold", "give") if isinstance(value.get(key), str))
            for one in value.values():
                walk(one)
        elif isinstance(value, list | tuple):
            for one in value:
                walk(one)

    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        if _s(_d(quest).get("status")) in QUEST_TAKEN:
            walk(_d(quest))
    return found - {""}


def kept_whole(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Why a carried thing isn't one to be taken to pieces; "" when it is."""
    from app.apps.rpg.rules.combat.shots import matters
    from app.apps.rpg.rules.economy.carrying import is_hired
    from app.apps.rpg.rules.interactions.items import is_worn

    name = _s(item.get("name")) or "that"
    if _d(item.get("gear")).get("unique") is True:
        return f"There is only one {name}: it isn't yours to take to pieces and lose."
    if is_hired(item):
        return f"The {name} is hired: it isn't yours to take apart."
    if matters(item) or _s(item.get("clue")) or M.definition_of(item) in quest_things(simulation):
        return f"You may need the {name} for what you have taken on."
    if is_worn(simulation, item):
        return f"You have the {name} on you: put it away first."
    return ""


def comes_back(simulation: Mapping[str, Any], item: Mapping[str, Any], made: Mapping[str, Any]) -> dict[str, int]:
    """The units of its recipe's groups that a piece gives back: 30% of its value (of what a shop asks for one, where
    that is less) in the recipe's shares, each rounded down, never more than went into it."""
    from app.apps.rpg.rules.interactions.gear_items import cheapest_offer

    value = _i(_d(item.get("gear")).get("value"))
    asked = cheapest_offer(simulation, made["id"])
    value = value if asked is None else min(value, asked)
    cost = sum(count * made["bases"][group] for group, count in made["units"].items())
    out = {}
    for group, count in sorted(made["units"].items()):
        share = count * made["bases"][group]
        units = min(count, value * BACK_K * share // (F.K * cost * made["bases"][group]) if cost else 0)
        if units:
            out[group] = units
    return out


def _carried(simulation: Mapping[str, Any], back: Mapping[str, int]) -> tuple[dict[str, int], dict[str, int]]:
    """(what of it the hero has room for, what stays behind)."""
    from app.apps.rpg.rules.economy.carrying import bulk_of, room

    free, kept, lost = room(simulation, market_trade.today(simulation)), {}, {}
    for group, count in sorted(back.items()):
        bulk = bulk_of(simulation, M.good_for(simulation, group)[0])
        some = count if not bulk else min(count, free // bulk)
        free -= some * bulk
        if some:
            kept[group] = some
        if count > some:
            lost[group] = count - some
    return kept, lost


def _told(simulation: Mapping[str, Any], units: Mapping[str, int]) -> str:
    return ", ".join(f"{count} × {M.input_name(simulation, group, {})}" for group, count in units.items())


def can_be(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """Whether a carried thing is one that is taken apart at all; what it takes here and now is ``considered``'s."""
    if kept_whole(simulation, item):
        return False
    made = R.recipe(simulation, M.definition_of(item))
    return not made.get("refused") and not made["shots"]


def considered(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """A carried thing before it is taken apart: what comes back, what it can teach, and ``why`` it can't be done."""
    name, definition_id = _s(item.get("name")) or "that", M.definition_of(item)
    if why := kept_whole(simulation, item):
        return {"why": why}
    made = R.recipe(simulation, definition_id)
    if made.get("refused") or made["shots"]:
        return {"why": f"{name} isn't a thing that was put together at a bench: there is nothing to take apart."}
    minutes = made["hours"] * T.HOUR // 2
    seen_one = _i(_d(T.part(simulation).get(C.APART)).get(definition_id)) > 0
    known = P.knows(simulation, definition_id)
    early = P.too_early(simulation, made) if made["pattern"] and not known else ""
    kept, lost = _carried(simulation, comes_back(simulation, item, made))
    why, keeper, own, rent = making.station_problem(simulation, name, made["station"], minutes, does="is taken apart")
    return {**made, "why": why, "keeper": keeper, "at_own": own, "rent": rent, "minutes": minutes, "kept": kept,
            "lost": lost, "early": early, "teaches": bool(made["pattern"] and not known and not early),
            "surely": seen_one, "piece": name}


def _questions(simulation: Mapping[str, Any], asks: Questions, item: Mapping[str, Any], plan: Mapping[str, Any]) -> None:
    from app.apps.rpg.rules.economy.trade import coins

    back = _told(simulation, plan["kept"]) or "nothing you could use again"
    where = making.station_word(plan["station"]).split(" ", 1)[1]
    where = f"at your own {where}" if plan["at_own"] else f"at a rented {where}, for {coins(plan['rent'], simulation)}"
    said = [f"Taking the {plan['piece']} apart takes {T.hours_told(plan['minutes'])} hour"
            f"{'s' if plan['minutes'] != T.HOUR else ''} {where}, and the piece is gone. You get back {back}."]
    if plan["lost"]:
        said.append(f"You have no room for {_told(simulation, plan['lost'])}: that would be left behind.")
    if plan["early"]:
        said.append(f"You wouldn't learn its pattern from it. {plan['early']}")
    elif plan["teaches"]:
        said.append("You would surely learn its pattern: you have seen the inside of one before." if plan["surely"]
                    else "You may learn from it how it is made.")
    else:
        said.append("There is nothing in it that you don't know.")
    asks.ask(f"apart:{M.item_id(item)}", " ".join(said))
    seen = knowing.known(simulation)
    if plan["teaches"] and plan["surely"]:
        seen = knowing.with_pattern(seen, plan["id"])
    making.last_asked(simulation, asks, {plan["id"]: 1}, plan["trade"], seen)


def _recognized(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """Its owner is here and awake, and knows the stolen thing on the bench for theirs."""
    from app.apps.rpg.rules.crime import goods, notice

    owner = goods.owner_of(item)
    if not owner or owner not in notice.present(simulation, "").awake:
        return [], []
    found = goods.recognized(simulation, item, by=owner)
    from app.apps.rpg.rules.crafts.teachers import name

    return found, ([f"{name(simulation, owner)} sees the {_s(item.get('name'))} on the bench and knows it for their own, "
                    "stolen from them."] if found else [])


def take_apart(simulation: Mapping[str, Any], item_id: str, *, turn_key: str, now: int, agreed: Iterable[str] = ()
               ) -> Outcome:
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PatternLearned, PieceTakenApart, PurseChanged
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.economy.trade import _paid_to, coins
    from app.apps.rpg.rules.interactions.items import pools_after_leaving

    item = next((row for row in M.pack(simulation) if M.item_id(row) == item_id), None)
    if item is None:
        return Outcome(lines=["You carry no such thing to take apart."], refused=True)
    plan = considered(simulation, item)
    if plan["why"]:
        return Outcome(lines=[plan["why"]], refused=True)
    asks = Questions(agreed)
    _questions(simulation, asks, item, plan)
    name = plan["piece"]
    if asked := asks.put(f"Take the {name} apart", f"I take the {name} apart.",
                         {"craft": "take_apart", "target": item_id}):
        return asked
    changes: list[Any] = [ItemRemoved(item_id=item_id, quantity=1, definition_id=plan["id"]),
                          *pools_after_leaving(simulation, item, 1)]
    word = making.station_word(plan["station"])
    if plan["rent"]:
        changes.append(PurseChanged(delta_copper=-plan["rent"], reason=f"rented {word}",
                                    counterparty=_paid_to(simulation, plan["keeper"])))
    changes += [M.good_row(simulation, group, count) for group, count in plan["kept"].items()]
    changes.append(T.spent(simulation, plan["minutes"]))
    lines, dice = [], ()
    learned, how = plan["teaches"] and plan["surely"], ""
    if plan["teaches"] and not plan["surely"]:
        target = making.difficulty(simulation, plan["rarity"], easier=1)
        terms = making.terms_of(simulation, plan["trade"])
        natural = rolls.d20(f"apart.{plan['id']}|{turn_key}").natural
        bonus = rolls.total(terms)
        learned = natural + bonus >= target
        how = f" (d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {natural + bonus} against {target})"
        dice = (die("Take apart", natural, bonus=bonus, against=target, result="success" if learned else "failure",
                    chosen=True, terms=terms),)
    hours = "an hour" if plan["minutes"] == T.HOUR else f"{T.hours_told(plan['minutes'])} hours"
    bare = word.split(" ", 1)[1]
    at = f"at your own {bare}" if plan["at_own"] else \
        f"at {_s(plan['keeper'].get('provider_name'))}'s {bare} ({coins(plan['rent'], simulation)})"
    back = _told(simulation, plan["kept"])
    lines.append(f"You take the {name} apart in {hours} {at}{how}. " + (f"You keep {back}." if back else
                                                                       "Nothing of it can be used again."))
    if learned:
        changes.append(PatternLearned(definition_id=plan["id"], how="apart", source="", quest="", at=now))
        lines.append(f"You see how it is made: you know the pattern of {plan['name']} now.")
    elif plan["teaches"]:
        lines.append("You don't see yet how it was done, but another one would show you.")
    trade = plan["trade"]
    if trade and T.free(simulation, trade) and not plan["surely"]:
        after = T.practised(simulation, trade, T.APART_POINTS)
        changes += [after.change] if after.change else []
        lines += after.lines
    changes.append(PieceTakenApart(definition_id=plan["id"]))
    known, said = _recognized(simulation, item)
    return Outcome([*changes, *known], [*lines, *said], minutes=plan["minutes"], rolls=dice)


__all__ = ["comes_back", "considered", "kept_whole", "quest_things", "take_apart"]

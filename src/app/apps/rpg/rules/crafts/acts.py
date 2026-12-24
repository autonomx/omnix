"""Everything the hero can do in a trade, by name (docs/rpg/design/professions.md, section 10). Pure.

``make`` a thing, ``take_apart`` or ``improve`` one, take a ``lesson``, learn a ``pattern``, ``study`` a named work, or ``leave`` a
trade. Each is an ``Outcome``: what it changes, its lines, its minutes, or a refusal, which may ask (section 6.1).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.rules.crafts import apart, improving, making, materials as M, patterns, recipes, teachers, trades as T
from app.apps.rpg.rules.crafts.asking import Questions
from app.apps.rpg.rules.economy.livelihood import Outcome

MAKE, TAKE_APART, LESSON, PATTERN, STUDY, LEAVE = "make", "take_apart", "lesson", "pattern", "study", "leave"
IMPROVE = "improve"
ACTS = (MAKE, TAKE_APART, IMPROVE, LESSON, PATTERN, STUDY, LEAVE)
STUDY_MINUTES = 120


def _no(line: str) -> Outcome:
    return Outcome(lines=[line], refused=True)


def named_work(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """The trade a carried thing is a named work of: a unique piece of the kinds that trade makes; "" for none."""
    if _d(item.get("gear")).get("unique") is not True:
        return ""
    trade = T.trade_of_kind(_s(_d(item.get("gear")).get("kind")))
    return "" if trade == T.MASONRY else trade


def why_no_study(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    name, trade = _s(item.get("name")) or "that", named_work(simulation, item)
    if not trade:
        return f"There is no master's hand in the {name} to study."
    held = T.held(simulation).get(trade)
    word = T.word(simulation, trade)
    if held is None:
        return f"You haven't begun to learn {word}: the {name} would tell you nothing yet."
    if held.get("master_met"):
        return f"You have learned the last of {word} already."
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return "Not in the middle of a fight."
    return T.too_long(simulation, STUDY_MINUTES)


def study(simulation: Mapping[str, Any], item_id: str) -> Outcome:
    """Two hours over a great piece of the trade (3.2): what there is to learn from it is the last of the trade."""
    item = next((row for row in M.pack(simulation) if M.item_id(row) == item_id), None)
    if item is None:
        return _no("You carry no such thing to study.")
    if why := why_no_study(simulation, item):
        return _no(why)
    trade = named_work(simulation, item)
    after = T.practised(simulation, trade, 0, master_met=M.definition_of(item))
    lines = [f"You study the {_s(item.get('name'))} for two hours, and find out how its maker did what nobody could "
             f"tell you: that is the last of {T.word(simulation, trade)}."]
    return Outcome([T.spent(simulation, STUDY_MINUTES), *([after.change] if after.change else [])],
                   [*lines, *after.lines], minutes=STUDY_MINUTES)


def leave(simulation: Mapping[str, Any], trade: str, agreed: Iterable[str]) -> Outcome:
    from app.apps.rpg.foundation.state.changes import TradeLeft

    held = T.held(simulation)
    if not trade and len(held) == 1:
        trade = next(iter(held))
    if not trade:
        words = " or ".join(T.word(simulation, one) for one in held)
        return _no(f"Which trade do you give up: {words}?" if held else "You have no trade to give up.")
    word = T.word(simulation, trade)
    if trade not in held:
        return _no(f"You never began to learn {word}.")
    asks = Questions(agreed)
    asks.ask(f"leave:{trade}", f"Giving up {word} loses what you have learned of it: you are "
             f"{T.LEVEL_WORDS[held[trade]['level']]}, with {T.practice(simulation, trade)} practice. The patterns you know "
             "stay with you, but are of no use until you have the level again.")
    if asked := asks.put(f"Give up {word}", f"I give up {word}.", {"craft": LEAVE, "trade": trade}):
        return asked
    return Outcome([TradeLeft(trade=trade, definitions=T.definitions_of(simulation, trade))],
                   [f"You give up {word}, and there is room for another trade."])


def told_first(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """The one line a campaign from before the trades is told, once (10.1)."""
    from app.apps.rpg.foundation.state.changes import TradesTold

    if T.part(simulation).get(C.UNTOLD) is not True:
        return [], []
    return [TradesTold()], ["What you make now belongs to a trade that you learn by doing it: common things anybody can "
                            "make, finer ones ask for skill and a pattern. What you could make before, you still can. "
                            "The Trades page of your character shows it."]


def act(simulation: Mapping[str, Any], what: str, *, target_id: str = "", second_id: str = "", trade: str = "",
        number: int = 0, turn_key: str, now: int, agreed: Iterable[str] = (),
        things: tuple[str, ...] = ()) -> Outcome:
    """One act of a trade. ``target_id``: the thing, or for a lesson who gives it; ``second_id``: who teaches a
    pattern (whoever here does, when nobody is named); ``things``: what is put into a piece by name."""
    from app.apps.rpg.rules.economy.crafting import definition_aimed_at

    if what == TAKE_APART:
        return apart.take_apart(simulation, target_id, turn_key=turn_key, now=now, agreed=agreed)
    if what == IMPROVE:
        return improving.improve(simulation, target_id, agreed=agreed)
    if what == STUDY:
        return study(simulation, target_id)
    if what == LEAVE:
        return leave(simulation, trade, agreed)
    if what == LESSON:
        return _lesson(simulation, target_id, trade)
    if what == PATTERN:
        return _pattern(simulation, definition_aimed_at(simulation, target_id), second_id, now)
    return making.craft(simulation, definition_aimed_at(simulation, target_id), turn_key=turn_key, number=number,
                        agreed=agreed, things=things)


def _lesson(simulation: Mapping[str, Any], npc_id: str, trade: str) -> Outcome:
    if not npc_id:  # nobody named: whoever here teaches it, the only one or the first who would
        able = [one for one in teachers.here(simulation) if (known := teachers.trades_taught(simulation, one))
                and (not trade or trade in known)]
        npc_id = next((one for one in able if teachers.will_teach(simulation, one)), able[0] if able else "")
        if not npc_id:
            return _no(f"Nobody here could teach you {T.word(simulation, trade)}." if trade else
                       "Nobody here has a trade to teach you.")
    return teachers.lesson(simulation, npc_id, trade)


def _whom(simulation: Mapping[str, Any], definition_id: str, willing: list[str]) -> Outcome:
    """Which of those here who teach a pattern the hero learns it from: what each asks, and a card for each (10)."""
    from app.apps.rpg.rules.economy.trade import coins

    thing, offers, cards = "", [], []
    for npc_id in willing:
        row = next(one for one in patterns.teaches(simulation, npc_id) if one["definition_id"] == definition_id)
        who, cost = teachers.name(simulation, npc_id), 0 if patterns.favour(simulation, npc_id)[0] else row["price"]
        thing = row["name"]
        hours = "an hour" if row["hours"] == 1 else f"{row['hours']} hours"
        offers.append(f"{who} in {hours}, {f'for {coins(cost, simulation)}' if cost else 'for nothing'}")
        cards.append({"label": f"Learn it from {who}", "command": f"I have {who} teach me to make {thing}.",
                      "family": "craft", "craft": PATTERN, "target": definition_id, "second": npc_id, "agreed": []})
    return Outcome(lines=[f"Who shall show you how {thing} is made? {'; '.join(offers)}."], refused=True,
                   asks=tuple(cards))


def _pattern(simulation: Mapping[str, Any], definition_id: str, npc_id: str, now: int) -> Outcome:
    if not npc_id:
        shown = {one: row for one in teachers.here(simulation) for row in patterns.teaches(simulation, one)
                 if row["definition_id"] == definition_id}
        willing = [one for one in shown if not teachers.why_not(simulation, one)]
        # only those whose lesson the day still holds, and none when the hero can't learn it from any of them
        able = [one for one in willing if not T.too_long(simulation, shown[one]["hours"] * T.HOUR)
                and not patterns.too_early(simulation, shown[one])]
        if len(able) > 1 and not patterns.knows(simulation, definition_id):
            return _whom(simulation, definition_id, able)
        npc_id = next(iter((*able, *willing, *shown)), "")
        if not npc_id:
            made = recipes.ingredients(simulation, definition_id)
            return _no(f"Nobody here could teach you how to make {made['name']}." if made else
                       "Nobody here could teach you how to make that.")
    return patterns.learn(simulation, npc_id, definition_id, now=now)


__all__ = ["ACTS", "IMPROVE", "LEAVE", "LESSON", "MAKE", "PATTERN", "STUDY", "STUDY_MINUTES", "TAKE_APART", "act", "named_work",
           "told_first", "why_no_study"]

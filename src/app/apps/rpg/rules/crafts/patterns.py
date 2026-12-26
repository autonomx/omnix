"""Patterns: who teaches one, what it takes, and what the hero may learn (docs/rpg/design/professions.md, section 4).
Pure.

A person teaches what their author gave them (``teaches_patterns``), or else what they themselves sell, in a trade they
are able in and up to the rarity their level opens.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.foundation.state.changes import PatternLearned, PurseChanged
from app.apps.rpg.rules.crafts import recipes as R, teachers, trades as T
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.livelihood import Outcome
from app.apps.rpg.rules.economy.offers import offered
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.quest import layers

HOURS = {"uncommon": 1, "rare": 2, "epic": 3, "legendary": 4}
PRICE_PART = 4  # a pattern costs a quarter of what the thing is worth
FINEST = ("epic", "legendary")
FINISHED = "completed"
HOURS_MOST = 10  # a day's work: a making that took longer could never be taught


def rows_of(raw: Any) -> list[dict[str, Any]]:
    """What a ``teaches_patterns`` list names, each as ``item_id`` with the author's ``price`` and ``hours`` if any."""
    rows = [{"item_id": one} if isinstance(one, str) else _d(one) for one in _l(raw)]
    return [row for row in rows if _s(row.get("item_id"))]


def _taught_row(simulation: Mapping[str, Any], definition_id: str, authored: Mapping[str, Any]) -> dict[str, Any]:
    made = R.ingredients(simulation, definition_id)
    if not made or not made["pattern"]:
        return {}
    price = authored.get("price")
    return {**{key: made[key] for key in ("trade", "rarity", "level", "name")}, "definition_id": definition_id,
            "price": _price(simulation, definition_id) if price is None else max(0, _i(price)),
            "hours": min(HOURS_MOST, max(0, _i(authored.get("hours")))) or HOURS.get(made["rarity"], 1)}


def _price(simulation: Mapping[str, Any], definition_id: str) -> int:
    return max(1, R.item_worth(simulation, definition_id) // PRICE_PART)


def teaches(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """The patterns somebody teaches: ``definition_id``, ``name``, ``price``, ``hours``, ``trade``, ``rarity``, and the
    ``level`` it asks of the hero."""
    someone = teachers.person(simulation, npc_id)
    if authored := rows_of(someone.get("teaches_patterns")):
        rows = [_taught_row(simulation, _s(row["item_id"]), row) for row in authored]
        return [row for row in rows if row]
    return [_taught_row(simulation, one, {}) for one in _shown(simulation, npc_id, sold_by(simulation))]


def sold_by(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """What every seller of the world sells, by who they are: a provider is a person, or names the one who keeps it."""
    world = _d(_sections.world_model_of(simulation))
    providers = _d(world.get("providers"))
    sold: dict[str, dict[str, None]] = {}
    for provider, _offer, added in offered(world):
        for who in {provider, _s(_d(providers.get(provider)).get("npc_id"))} - {""}:
            sold.setdefault(who, {})[_s(added.get("item_id") or added.get("definition_id"))] = None
    return {who: list(rows) for who, rows in sold.items()}


def _shown(simulation: Mapping[str, Any], npc_id: str, sold: Mapping[str, list[str]]) -> list[str]:
    """What somebody teaches of what they themselves sell."""
    able = teachers.trades_taught(simulation, npc_id) if sold.get(npc_id) else {}
    out = []
    for definition_id in sold.get(npc_id, ()) if able else ():
        made = R.ingredients(simulation, definition_id)
        if made and made["pattern"] and made["trade"] in able and T.opens(able[made["trade"]], made["rarity"]):
            out.append(definition_id)
    return out


def taught_ids(simulation: Mapping[str, Any], npc_id: str, sold: Mapping[str, list[str]]) -> list[str]:
    """The definitions whose pattern somebody teaches, without price or hours."""
    if authored := rows_of(teachers.person(simulation, npc_id).get("teaches_patterns")):
        return [_s(row["item_id"]) for row in authored]
    return _shown(simulation, npc_id, sold)


def knows(simulation: Mapping[str, Any], definition_id: str) -> bool:
    return definition_id in T.patterns(simulation)


def reaches(simulation: Mapping[str, Any], trade: str, level: str) -> bool:
    """Whether the hero's level in a trade is at least ``level``."""
    order = ("", *T.LEVELS)
    at = T.level(simulation, trade) if trade in T.held(simulation) else ""
    return order.index(at if at in order else "") >= order.index(level if level in order else "")


def early(simulation: Mapping[str, Any], made: Mapping[str, Any], masterpiece: str) -> bool:
    """Whether one who is only able may learn this epic or legendary pattern: it is what their masterpiece is to be, and
    they have learned none of its rarity yet (3.2). ``masterpiece`` is the rarity asked of one."""
    if made["rarity"] not in FINEST or made["rarity"] != masterpiece or T.level(simulation, made["trade"]) != C.ABLE:
        return False
    for definition_id, row in T.patterns(simulation).items():
        if _s(row.get("how")) == "before":
            continue
        other = R.ingredients(simulation, definition_id)
        if other and other["trade"] == made["trade"] and other["rarity"] == made["rarity"]:
            return False
    return True


def too_early(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> str:
    """Why the hero can't learn a pattern yet: "" when their level is enough, or their masterpiece asks for it."""
    from app.apps.rpg.rules.crafts import knowing

    if reaches(simulation, made["trade"], made["level"]):
        return ""
    if (made["rarity"] in FINEST and T.level(simulation, made["trade"]) == C.ABLE
            and early(simulation, made, knowing.masterpiece_rarity(simulation, made["trade"]))):
        return ""
    word, asks = T.word(simulation, made["trade"]), T.LEVEL_WORDS.get(made["level"], made["level"])
    if not T.held(simulation).get(made["trade"]):
        return f"You haven't begun to learn {word}; {made['name']} asks for one who is {asks} in it."
    return f"{made['name']} asks for one who is {asks} in {word}, and you aren't that yet."


def finished_for(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A quest the hero finished for somebody; "" for none."""
    return next((layers.quest_id_of(quest) for quest in layers.quests(simulation)
                 if (quest.get("finished") is True or _s(quest.get("status")) == FINISHED) and layers.giver_of(quest) == npc_id), "")


def favour(simulation: Mapping[str, Any], npc_id: str) -> tuple[bool, str]:
    """(whether somebody gives the hero a pattern for nothing, the quest it is for): once each (4.1)."""
    if npc_id in _d(T.part(simulation).get(C.FAVOURS)):
        return False, ""
    quest = finished_for(simulation, npc_id)
    return bool(quest) or teachers.is_friend(simulation, npc_id), quest


def learn(simulation: Mapping[str, Any], npc_id: str, definition_id: str, *, now: int) -> Outcome:
    """Somebody here teaches the hero a pattern."""
    from app.apps.rpg.rules.economy.trade import purse

    def no(line: str) -> Outcome:
        return Outcome(lines=[line], refused=True)

    who = teachers.name(simulation, npc_id)
    if npc_id not in teachers.here(simulation):
        return no(f"{who} isn't here, or is asleep.")
    if refused := teachers.why_not(simulation, npc_id):
        return no(refused)
    rows = teaches(simulation, npc_id)
    row = next((one for one in rows if one["definition_id"] == definition_id), None)
    if row is None:
        what = R.ingredients(simulation, definition_id)
        if what and not what["pattern"]:
            return no(f"Nobody has to teach you how to make {what['name']}: all it takes is the goods and a station.")
        listed = ", ".join(one["name"] for one in rows[:6])
        return no(f"{who} can't teach you that." + (f" They could show you: {listed}." if listed else ""))
    if knows(simulation, definition_id):
        return no(f"You know how to make {row['name']} already.")
    if early_yet := too_early(simulation, row):
        return no(f'"You\'d only spoil good metal," says {who}. {early_yet}' if row["trade"] == T.SMITHING else
                  f'"You\'d only spoil it," says {who}. {early_yet}')
    minutes = row["hours"] * T.HOUR
    if late := T.too_long(simulation, minutes):
        return no(late)
    # a favour is given once, so it isn't spent on what costs nothing anyway
    free, quest = favour(simulation, npc_id) if row["price"] else (False, "")
    cost = 0 if free else row["price"]
    if purse(simulation) < cost:
        return no(f"{who} asks {coins(cost, simulation)} to teach you {row['name']}; "
                  f"you have {coins(purse(simulation), simulation)}.")
    changes: list[Any] = [PurseChanged(delta_copper=-cost, reason=f"the pattern of {row['name']}",
                                       counterparty=market_trade.payee(simulation, npc_id, "sink:service"))] if cost else []
    changes += [T.spent(simulation, minutes),
                PatternLearned(definition_id=definition_id, how="favour" if free else "taught", source=npc_id,
                               quest=quest, at=now)]
    owed = (" for nothing, for what you did for them" if quest else " for nothing, as a friend") if free else \
        f" for {coins(cost, simulation)}" if cost else ""
    hours = "an hour" if row["hours"] == 1 else f"{T.hours_told(minutes)} hours"
    return Outcome(changes, [f"{who} shows you how {row['name']} is made, in {hours}{owed}. You know its pattern now."],
                   minutes=minutes)


__all__ = ["FINEST", "HOURS", "HOURS_MOST", "early", "favour", "finished_for", "knows", "learn", "reaches", "rows_of", "sold_by", "taught_ids", "teaches",
           "too_early"]

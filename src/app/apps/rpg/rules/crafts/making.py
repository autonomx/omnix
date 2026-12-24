"""Making a thing (docs/rpg/design/world-economy.md, section 14; professions.md, sections 3 to 6). Pure.

What is asked of the hero (a trade's level, a pattern, the goods, a station, the hours, the rent), the check, and what
comes of it: the piece, the practice, and sometimes a masterpiece.

- **The check:** a d20, the better of Intelligence and Dexterity and the trade's level, against a difficulty by how
  rare the thing is. Five or more over it, or a natural 20, is a rarity better; more than five under it, or a natural
  1, a rarity worse, never below common.
- **The step up never passes what the hero's level opens:** the piece gets its first improvement instead, and so does
  an uncommon one that comes out rare, since those two stand at the same place in their band. A thing that is used up
  is done with a unit less.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_str as _s
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.crafts import knowing, materials as M, parts, patterns as P, recipes as R, special, stands, trades as T
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts.asking import Questions
from app.apps.rpg.rules.economy import figures as F, market_trade
from app.apps.rpg.rules.economy.livelihood import Outcome, hourly_k

DIFFICULTY = {"common": "moderate", "uncommon": "moderate", "rare": "hard", "epic": "very_hard", "legendary": "very_hard"}
MARGIN = 5
SPOIL = {T.SMITHING: "You'd only spoil good metal.", T.CARPENTRY: "You'd only spoil good timber.",
         T.WEAVING: "You'd only spoil good cloth."}


def difficulty(simulation: Mapping[str, Any], rarity: str, *, easier: int = 0) -> int:
    """What a try is rolled against; ``easier`` steps down the table (taking apart: one)."""
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.settings import check_shift

    ladder = sorted(DIFFICULTIES.values())
    at = ladder.index(DIFFICULTIES[DIFFICULTY.get(rarity, "moderate")])
    return ladder[max(0, at - easier)] + check_shift(simulation)


def terms_of(simulation: Mapping[str, Any], trade: str) -> list[dict[str, Any]]:
    level = T.level(simulation, trade) if trade in T.held(simulation) else ""
    terms = [rolls.attribute_term(simulation, "intelligence", "dexterity")]
    if T.BONUS.get(level):
        terms.append({"label": T.word(simulation, trade).capitalize(), "value": T.BONUS[level]})
    return terms


def step_of(natural: int, total: int, target: int) -> int:
    return 1 if total >= target + MARGIN or natural == 20 else -1 if total < target - MARGIN or natural == 1 else 0


def odds(bonus: int, target: int) -> dict[str, int]:
    """How many in a hundred tries come out rougher, as meant and finer."""
    steps = [step_of(natural, natural + bonus, target) for natural in range(1, 21)]
    return {"rougher": steps.count(-1) * 5, "as_meant": steps.count(0) * 5, "finer": steps.count(1) * 5}


def may_make(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> str:
    """Why the hero's trade doesn't let them make a thing; "" when it does (sections 3.2, 4)."""
    name, trade = made["name"], made["trade"]
    row = T.patterns(simulation).get(made["id"])
    if made["pattern"] and row is None:
        return (f"You don't know how {name} is made. Its pattern can be learned from somebody who teaches it or from a "
                "writing, or found out by taking one apart.")
    if row is not None and row.get("how") == "before" or P.reaches(simulation, trade, made["level"]):
        return ""
    held = _d(T.held(simulation).get(trade))
    if (made["rarity"] in P.FINEST and held.get("level") == C.ABLE and _i(held.get("practice")) >= T.MASTER_AT
            and held.get("master_met") and not held.get("masterpiece")
            and knowing.masterpiece_rarity(simulation, trade) == made["rarity"]):
        return ""  # the piece that is to make them a master
    word, asks = T.word(simulation, trade), T.LEVEL_WORDS.get(made["level"], made["level"])
    if not held:
        begun = "" if T.free(simulation, trade) else f" {T.three_already(simulation, trade)}"
        return f"{name} asks for one who is {asks} in {word}, and you haven't begun to learn it.{begun}"
    return f"{SPOIL.get(trade, 'You would only spoil it.')} {name} asks for one who is {asks} in {word}."


def short_of(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> dict[str, int]:
    have = M.have(simulation, made["units"], made["items"])
    return {key: need - have[key] for key, need in {**made["units"], **made["items"]}.items() if need > have[key]}


def needs_told(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> str:
    return ", ".join(f"{count} × {M.input_name(simulation, key, made['items'])}"
                     for key, count in {**made["units"], **made["items"]}.items())


def short_line(simulation: Mapping[str, Any], made: Mapping[str, Any], short: Mapping[str, int], *, to: str = "make"
               ) -> str:
    lacks = ", ".join(f"{lack} more {M.input_name(simulation, key, made['items'])}" for key, lack in short.items())
    told = [line for line in (stands.where_told(simulation, key) for key in short if key in made["units"]) if line]
    told += [f"The {M.input_name(simulation, key, made['items'])} you have on isn't counted: put it away first."
             for key in short if key in made["items"] and M.has_on(simulation, key)]
    where = f" {' '.join(dict.fromkeys(told))}" if told else ""
    return f"To {to} {made['name']} you need {needs_told(simulation, made)}; you lack {lacks}.{where}"


def station_for(simulation: Mapping[str, Any], station: str) -> tuple[dict[str, Any], bool]:
    """(who keeps a station here, whether it is the hero's own); {} for none."""
    from app.apps.rpg.rules.economy.crafting import station_here
    from app.apps.rpg.rules.economy.property import own_stations

    if station in own_stations(simulation):  # the hero's workshop or house (world-economy.md, 19)
        return {"provider_name": "your own", "own": True}, True
    return station_here(simulation, station), False


def rent_of(simulation: Mapping[str, Any], minutes: int, own: bool) -> int:
    """What a station costs for a while: ``STATION_RENT_K`` of the market's hourly wage; nothing for one's own."""
    if own:
        return 0
    market = market_trade.market_here(simulation)
    if not market:
        return max(1, F.half_up(minutes, T.HOUR))
    return max(1, F.half_up(hourly_k(simulation, market) * minutes * F.STATION_RENT_K, F.K * F.K * T.HOUR))


def station_word(station: str) -> str:
    from app.apps.rpg.rules.economy.crafting import STATION_NAMES

    return STATION_NAMES[station]


def station_problem(simulation: Mapping[str, Any], name: str, station: str, minutes: int, *, does: str = "is made"
                    ) -> tuple[str, dict[str, Any], bool, int]:
    """(why the hero can't work so long at a station here, who keeps it, whether it is their own, its rent)."""
    from app.apps.rpg.rules.economy.trade import coins, purse

    keeper, own = station_for(simulation, station)
    word = station_word(station)
    if not keeper:
        return (f"There is no {word.split(' ', 1)[1]} here to rent; {name} {does} at {word}.", {}, False, 0)
    rent = rent_of(simulation, minutes, own)
    if late := T.too_long(simulation, minutes):
        return late, keeper, own, rent
    if purse(simulation) < rent:
        return (f"Renting {word} for {T.hours_told(minutes)} hours costs {coins(rent, simulation)}; you have "
                f"{coins(purse(simulation), simulation)}.", keeper, own, rent)
    return "", keeper, own, rent


def considered(simulation: Mapping[str, Any], definition_id: str, number: int = 0, things: tuple[str, ...] = ()
               ) -> dict[str, Any]:
    """A piece as it stands before a try: its recipe with ``why`` it can't be begun now ("" when it can), who keeps
    the station, its ``rent``, the ``minutes`` and the ``odds``. ``things``: what the hero puts in by name (5.3). The
    page shows it, ``craft`` plays it."""
    made = R.recipe(simulation, definition_id, number=number)
    if made.get("refused"):
        return {**made, "why": _s(made["refused"])}
    made = special.put_in(simulation, made, things)
    minutes = made["hours"] * T.HOUR
    target, terms = difficulty(simulation, made["rarity"]), terms_of(simulation, made["trade"])
    out = {**made, "minutes": minutes, "target": target, "terms": terms, "odds": odds(rolls.total(terms), target),
           "keeper": {}, "at_own": False, "rent": 0, "short": short_of(simulation, made)}
    if why := may_make(simulation, made):
        return {**out, "why": why}
    if made.get("stopped"):
        return {**out, "why": made["stopped"]}
    if out["short"]:
        return {**out, "why": short_line(simulation, made, out["short"])}
    why, keeper, own, rent = station_problem(simulation, made["name"], made["station"], minutes)
    return {**out, "why": why, "keeper": keeper, "at_own": own, "rent": rent}


def plan_key(made: Mapping[str, Any]) -> str:
    mark = _s(_d(made.get("special")).get("definition_id"))
    return f"plan:{made['id']}:{made['number']}" + (f":{mark}" if mark else "")


def plan_told(simulation: Mapping[str, Any], plan: Mapping[str, Any], asked_number: int = 0) -> str:
    """The plan of a piece in words: where, how long, for what coin, out of what, and how it may come out."""
    from app.apps.rpg.rules.economy.trade import coins

    hours = "an hour" if plan["minutes"] == T.HOUR else f"{T.hours_told(plan['minutes'])} hours"
    word = station_word(plan["station"]).split(" ", 1)[1]
    where = (f"at your own {word}" if plan["at_own"] else
             f"at {_s(plan['keeper'].get('provider_name'))}'s {word}, for {coins(plan['rent'], simulation)}")
    name = amount_told(plan)
    chances = plan["odds"]
    finer = "done with less" if plan["shots"] else "finer"
    told = (f"{name}: {hours} {where}. It takes {needs_told(simulation, plan)}. In a hundred tries {chances['rougher']} "
            f"come out rougher, {chances['as_meant']} as meant, {chances['finer']} {finer}.")
    if mark := _d(plan.get("special")):
        told += f" With {mark['name']} in it, {mark['told']}."
    if going := _parts_told(M.parts_used(simulation, plan["units"], plan["items"])):
        told += f" Of what your kills left, {going} go{'es' if going.startswith('1 ×') and ',' not in going else ''} into it."
    if plan["shots"] and asked_number and asked_number != plan["number"]:
        told += (f" You named {asked_number} bundle{'s' if asked_number != 1 else ''}: that many don't pay for what they "
                 f"are made of, so it is {plan['number']}.")
    return told + (f" {plan['note']}" if plan["note"] else "")


def _parts_told(used: parts.Used) -> str:
    return ", ".join(f"{some} × {_s(row.get('name'))}" for row, some in used.rows)


def parts_asked(simulation: Mapping[str, Any], asks: Questions, used: parts.Used, items: Iterable[str] = ()) -> None:
    """Asks about creatures' parts that go into a piece, where a good deal of their worth is lost, and about each of
    them, and of the exact ``items``, that a quest or an upgrade offered here takes (5.2)."""
    from app.apps.rpg.rules.crafts.apart import quest_things

    if used.lost > parts.LOST_MOST:
        asks.ask("rounding", f"{_parts_told(used)}: {used.lost} parts in a hundred of what they are worth would be lost.")
    going = {M.definition_of(row): _s(row.get("name")) for row, _ in used.rows}
    going |= {one: M.input_name(simulation, one, {one: 1}) for one in items}
    quests, offers = (quest_things(simulation), parts.wanted_here(simulation)) if going else (set(), set())
    for one, name in going.items():
        if one in quests or one in offers:
            why = "a quest of yours asks for it" if one in quests else "work on gear offered here takes it"
            asks.ask(f"part:{one}", f"{name} would go into it, and {why}.")


def amount_told(made: Mapping[str, Any]) -> str:
    if made["bundles"]:
        return f"{made['bundles']} bundle{'s' if made['bundles'] != 1 else ''} of {made['name']}"
    return made["name"] if made["count"] == 1 else f"{made['count']} × {made['name']}"


def last_asked(simulation: Mapping[str, Any], asks: Questions, removed: Mapping[str, int], trade: str,
               seen: knowing.Seen | None = None) -> None:
    """Asks about a thing that is the last the hero knows of, where a master's piece would need it (3.2)."""
    if not removed or all(f"last:{one}" in asks.agreed for one in removed):
        return
    for one in knowing.last_of_its_kind(simulation, seen or knowing.known(simulation), removed, trade):
        name = M.input_name(simulation, one, removed)
        asks.ask(f"last:{one}", f"There is no other {name} that you know of. A master's piece would need it.")


def _goes_up(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> tuple[str, bool]:
    """(the rarity a brilliant piece has, whether it gets its first improvement with it): never finer than the thing
    itself by a pattern from before the trades (10.1)."""
    from app.apps.rpg.rules.interactions import gear

    rarity = made["rarity"]
    at = gear.RARITIES.index(rarity) if rarity in gear.RARITIES else 0
    better = gear.RARITIES[min(len(gear.RARITIES) - 1, at + 1)]
    level = T.level(simulation, made["trade"]) if made["trade"] in T.held(simulation) else ""
    before = made["pattern"] and _s(_d(T.patterns(simulation).get(made["id"])).get("how")) == "before"
    opened = better != rarity and not before and (rarity == "common" or T.opens(level, better))
    return (better, rarity == "uncommon") if opened else (rarity, True)


def _come_out(simulation: Mapping[str, Any], made: Mapping[str, Any], step: int) -> tuple[Any, str, dict[str, int]]:
    """(the change that adds the piece, how it came out in words, the units its maker did without)."""
    from app.apps.rpg.foundation.state.changes import ItemAdded
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import hero_level, instance_row
    from app.apps.rpg.rules.interactions.improving import one_tier

    used_up = made["shots"] or made["family"] == gear.USED_UP
    rarity, tier, spared, told = made["rarity"], False, {}, ""
    if step > 0:
        better, tier = (rarity, True) if made["shots"] else _goes_up(simulation, made)
        if used_up and better == rarity:
            spared = _spared(made["units"])
            told = "; it goes so well that you have a unit to spare" if spared else "; it goes well"
        elif better != rarity:
            told = f"; it comes out finer than you meant ({better})"
        rarity = better
    elif step < 0 and not made["shots"] and rarity in gear.RARITIES:
        worse = gear.RARITIES[max(0, gear.RARITIES.index(rarity) - 1)]
        told = f"; it comes out rougher than you meant ({worse})" if worse != rarity else ""
        rarity = worse
    row = {**made["row"], "gear": {**_d(made["row"].get("gear")), "rarity": rarity}}
    stack = instance_row(simulation, row, level=hero_level(simulation), quantity=made["count"])
    if tier and not used_up and (better_piece := one_tier(simulation, _d(stack.get("gear")))):
        stack = with_gear(stack, better_piece)
        told += " and better worked than such a thing need be" if told else (
            "; it is better worked than you meant, as good as one improved")
    extra = {key: value for key, value in stack.items()
             if key not in {"item_id", "name", "qty", "category", "definition_id", "gear"}}
    return ItemAdded(item_id=stack["item_id"], name=stack["name"], quantity=stack["qty"], category=stack["category"],
                     fields=extra, definition_id=stack["definition_id"], gear=stack["gear"], made=True), told, spared


def with_gear(stack: Mapping[str, Any], piece: Mapping[str, Any]) -> dict[str, Any]:
    """A made row with another snapshot: its id goes by what the snapshot holds (gear-and-items.md, 3)."""
    from app.apps.rpg.rules.interactions import gear

    return {**stack, "gear": dict(piece), "item_id": gear.instance_id(piece)}


def _spared(units: Mapping[str, int]) -> dict[str, int]:
    if sum(units.values()) < 2:
        return {}
    most = max(units.values())
    return {next(group for group in sorted(units) if units[group] == most): 1}


def masterpiece(simulation: Mapping[str, Any], made: Mapping[str, Any], step: int, seen: knowing.Seen | None = None) -> str:
    """The definition a piece is written down by when it is the hero's masterpiece (3.2); "" when it isn't one."""
    held = _d(T.held(simulation).get(made["trade"]))
    if (step < 0 or not held or held.get("level") != C.ABLE or made["trade"] == T.MASONRY or held.get("masterpiece")
            or made["rarity"] == "common" or _i(held.get("practice")) < T.MASTER_AT):
        return ""
    return made["id"] if knowing.masterpiece_rarity(simulation, made["trade"], seen) == made["rarity"] else ""


def practice_of(simulation: Mapping[str, Any], made: Mapping[str, Any], step: int) -> tuple[list[Any], list[str]]:
    """What making a thing does for the hero's trade: (changes, lines)."""
    from app.apps.rpg.foundation.state.changes import PieceMade

    trade = made["trade"]
    if not trade or not (trade in T.held(simulation) or T.free(simulation, trade)):
        return [PieceMade(definition_id=made["id"], counted=False)], []
    finer = made["rarity"] == "common" and T.level(simulation, trade) in (C.ABLE, C.MASTER) and not \
        T.repeated_today(simulation, trade) and knowing.nothing_finer(simulation, trade, knowing.known(simulation))
    points, repeat = T.piece_points(simulation, trade, made["id"], made["rarity"], nothing_finer=finer)
    best = masterpiece(simulation, made, step)
    after = T.practised(simulation, trade, points, repeat=repeat, masterpiece=best)
    lines = [f"It is your masterpiece in {T.word(simulation, trade)}."] if best else []
    return ([*([after.change] if after.change else []), PieceMade(definition_id=made["id"], counted=after.points > 0)],
            [*lines, *after.lines])


def craft(simulation: Mapping[str, Any], definition_id: str, *, turn_key: str, number: int = 0,
          agreed: Iterable[str] = (), things: tuple[str, ...] = ()) -> Outcome:
    """A thing made at a station here from what the hero carries (section 14 of world-economy.md)."""
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.crafts.orders import bound
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.economy.trade import _paid_to, coins

    plan = considered(simulation, definition_id, number, things)
    if plan["why"]:
        return Outcome(lines=[plan["why"]], refused=True)
    asks = Questions(agreed)
    asks.ask(plan_key(plan), plan_told(simulation, plan, number))
    parts_asked(simulation, asks, M.parts_used(simulation, plan["units"], plan["items"]), plan["items"])
    last_asked(simulation, asks, plan["items"], plan["trade"])
    amount, mark = amount_told(plan), _d(plan.get("special"))
    using = f" with {mark['name']}" if mark else ""
    if asked := asks.put(f"Make {amount}{using}", f"I make {amount}{using}.", {
            "craft": "make", "target": definition_id, "quantity": plan["number"] if plan["shots"] else 0,
            **({"with": mark["item_id"]} if mark else {})}):
        return asked
    natural = rolls.d20(f"craft.{plan['id']}|{turn_key}").natural
    bonus, target = rolls.total(plan["terms"]), plan["target"]
    total = natural + bonus
    step = step_of(natural, total, target)
    added, how, spared = _come_out(simulation, plan, step)
    units = {group: count - spared.get(group, 0) for group, count in plan["units"].items()}
    changes: list[Any] = M.taken(simulation, units, plan["items"])
    word = station_word(plan["station"])
    if plan["rent"]:
        changes.append(PurseChanged(delta_copper=-plan["rent"], reason=f"rented {word}",
                                    counterparty=_paid_to(simulation, plan["keeper"])))
    practice, learned = practice_of(simulation, plan, step)
    changes += [*bound(simulation, added), T.spent(simulation, plan["minutes"]), *practice]
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    hours, bare = plan["hours"], word.split(" ", 1)[1]
    told = f"{hours} hour{'s' if hours != 1 else ''}"
    at = (f"You work {told} at your own {bare}" if plan["at_own"] else
          f"You rent {_s(plan['keeper'].get('provider_name'))}'s {bare} for {told} ({coins(plan['rent'], simulation)})")
    return Outcome(changes, [f"{at} and make {amount}{using} ({roll}){how}.",
                              *([f"The mark of {mark['name']} is on it: {mark['told']}."] if mark else []),
                              *([plan["note"]] if plan["note"] else []), *learned], minutes=plan["minutes"],
                   rolls=(die("Craft", natural, bonus=bonus, against=target,
                              result="success" if step >= 0 else "failure", chosen=True, terms=plan["terms"]),))


__all__ = ["amount_told", "considered", "craft", "difficulty", "last_asked", "may_make", "needs_told", "odds",
           "parts_asked", "plan_key", "plan_told", "rent_of", "short_line", "short_of", "station_for", "station_problem", "station_word", "step_of", "terms_of",
           "with_gear"]

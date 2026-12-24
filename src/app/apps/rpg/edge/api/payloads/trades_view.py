"""The page of the hero's trades (docs/rpg/design/professions.md, section 10.3). Pure.

Everything on it is worked out by the rules' own functions from what the hero knows of (``rules.crafts.knowing``), and
nothing else: a teacher they haven't met, a room they haven't seen and a thing they never heard of are in none of its
parts, nor does it say that there is more. What can be done from it is a card, made here and sent back unchanged.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.crafts import (
    acts, apart, knowing, making, materials as M, patterns as P, special, stands, teachers, trades as T,
)
from app.apps.rpg.rules.crafts.knowing import Seen
from app.apps.rpg.rules.economy import crafting

FAMILY = "craft"


def trades_view(document: Mapping[str, Any]) -> dict[str, Any]:
    """The page as the campaign stands now."""
    simulation = _d(_sections.simulation_state_of(document))
    seen, turn = knowing.known(simulation), _sections.turn_count_of(document)
    names = knowing.names(simulation, seen)
    page = {
        "hours_left": T.minutes_left(simulation) / T.HOUR,
        "trades": [_trade(simulation, trade, row, seen, turn) for trade, row in T.held(simulation).items()],
        "makes": _makes(simulation, names, seen, turn),
        "known_of": _known_of(simulation, names, seen),
        "lessons": _lessons(simulation, turn),
        "ground": _ground(simulation, turn),
    }
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        _shut(page)
    return page


def _shut(part: Any) -> None:
    """None of the page's actions can be done in a fight, and each says so."""
    if isinstance(part, dict):
        if "card" in part and "why_not" in part:
            part["why_not"] = "Not in the middle of a fight."
        for one in part.values():
            _shut(one)
    elif isinstance(part, list):
        for one in part:
            _shut(one)


def _ground(simulation: Mapping[str, Any], turn: int) -> list[dict[str, Any]]:
    """What the ground gives where the hero stands (section 8): how much of each good, what they have room for, and
    the go."""
    here, now = routines.hero_location(simulation), routines.clock(simulation)
    rows = []
    for group, units in stands.stands(simulation, here).items():
        name = M.good_for(simulation, group)[1]
        rows.append({"good": group, "name": name, "units": units, "room": stands.room(simulation, group), "take": _action(
            "Gather", f"I gather {name.casefold()} here.",
            turn_card(turn, "", family="provision", provision="gather", good=group),
            stands.refusal(simulation, here, group, now)[1])})
    return rows


def turn_card(turn: int, target: str, *, second: str = "", agreed: tuple[str, ...] = (), family: str = FAMILY,
              **slots: Any) -> dict[str, Any]:
    """The reading a row plays when its button is pressed, marked with the turn of this answer."""
    return {"family": family, **({"target_id": target} if target else {}),
            **({"second_target_id": second} if second else {}),
            "slots": {key: value for key, value in slots.items() if value}, "agreed": list(agreed), "offered_turn": turn}


def _action(label: str, command: str, card: Mapping[str, Any], why: str = "") -> dict[str, Any]:
    return {"label": label, "command": command, "card": dict(card), "why_not": why}


# --- the trades the hero has -------------------------------------------------------------------------------------

def _trade(simulation: Mapping[str, Any], trade: str, row: Mapping[str, Any], seen: Seen, turn: int) -> dict[str, Any]:
    from app.apps.rpg.rules.interactions.gear_items import definition

    level, word, piece = _s(row.get("level")), T.word(simulation, trade), _s(row.get("masterpiece"))
    on_the_way = level == C.ABLE and trade != T.MASONRY
    ways = _ways(simulation, trade, seen, turn) if level != C.MASTER and trade != T.MASONRY and not row.get("master_met") else []
    return {
        "trade": trade, "word": word, "level": level, "level_word": T.LEVEL_WORDS.get(level, level),
        "practice": _i(row.get("practice")), "next_step": T.next_step(simulation, trade), "ways": ways,
        "last_learned": bool(row.get("master_met")),
        "masterpiece": (_s(definition(simulation, piece).get("name")) or piece) if piece else "",
        "closed": (knowing.closed_line(simulation, trade, seen) if on_the_way and not piece else "")
        or ("You know nobody who could teach you more of it." if level == C.LEARNING and not _taught_by(simulation, trade, seen)
            else ""),
        "leave": _action("Give it up", f"I give up {word}.", turn_card(turn, "", craft=acts.LEAVE, trade=trade)),
    }


def _taught_by(simulation: Mapping[str, Any], trade: str, seen: Seen) -> list[dict[str, Any]]:
    return [row for row in teachers.teachers_known(simulation, seen.people) if row["trade"] == trade]


def _ways(simulation: Mapping[str, Any], trade: str, seen: Seen, turn: int) -> list[dict[str, Any]]:
    """By which of the three ways the hero knows the last of a trade can be learned (3.2): a master they know, a named
    work they know of, their own work."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    found: list[dict[str, Any]] = []
    for row in _taught_by(simulation, trade, seen):
        if row["level"] == C.MASTER:
            who = teachers.name(simulation, row["npc_id"])
            found.append({"text": f"{who} is a master of it." if row["willing"] else
                          f"{who} is a master of it, but wouldn't teach you as things stand.", "action": None})
    carried = {M.definition_of(item): item for item in M.pack(simulation) if acts.named_work(simulation, item) == trade}
    for one, item in sorted(carried.items()):
        name = _s(item.get("name")) or one
        found.append({"text": f"The {name} is a master's work.", "action": _action(
            f"Study the {name}", f"I study the {name}.", turn_card(turn, M.item_id(item), craft=acts.STUDY),
            acts.why_no_study(simulation, item))})
    for one in sorted(set(seen.elsewhere) - set(carried)):
        if acts.named_work(simulation, definition(simulation, one)) == trade:
            found.append({"text": f"The {_s(definition(simulation, one).get('name')) or one} is a master's work.",
                          "action": None})
    if (points := T.practice(simulation, trade)) < T.ALONE_AT:
        found.append({"text": f"Your own work alone: {T.ALONE_AT - points} more practice.", "action": None})
    return found


# --- what can be made, and what is known of ------------------------------------------------------------------------

def _makes(simulation: Mapping[str, Any], names: list[str], seen: Seen, turn: int) -> list[dict[str, Any]]:
    """What the hero can make: what they know the pattern of, and the plain things they know of."""
    held, stations, marks = T.patterns(simulation), _stations(simulation, seen), special.carried(simulation)
    rows: list[dict[str, Any]] = []
    for one in names:
        made = seen.made_of(one)
        if not made or made["pattern"] and one not in held:
            continue
        plan = making.considered(simulation, one)
        if plan.get("refused"):
            continue
        units, items = _d(plan.get("units")), _d(plan.get("items"))
        have = M.have(simulation, units, items)
        name, station = _s(plan["name"]), _s(plan["station"])
        rows.append({
            "definition_id": one, "name": name, "amount": making.amount_told(plan), "trade": _s(plan["trade"]),
            "trade_word": T.word(simulation, plan["trade"]), "rarity": _s(plan["rarity"]),
            "station": making.station_word(station).split(" ", 1)[1], "stations": stations.get(station, []),
            "hours": _i(plan["hours"]), "rent": _told(simulation, _i(plan.get("rent"))) if plan.get("keeper") else None,
            "at_own": bool(plan.get("at_own")), "note": _s(plan.get("note")), "odds": plan.get("odds"),
            "shots": bool(plan["shots"]),
            "inputs": [{"name": M.input_name(simulation, key, items), "need": need, "have": have.get(key, 0)}
                       for key, need in {**units, **items}.items()],
            "specials": _specials(simulation, plan, marks, turn),
            "make": _action("Make it", f"I make {name}.", turn_card(turn, one, agreed=(making.plan_key(plan),),
                                                                   craft=acts.MAKE), _s(plan["why"])),
        })
    return sorted(rows, key=lambda row: (bool(row["make"]["why_not"]), T.TRADES.index(row["trade"]) if row["trade"] in T.TRADES
                                         else len(T.TRADES), T.rank(row["rarity"]), row["name"], row["definition_id"]))


def _specials(simulation: Mapping[str, Any], plan: Mapping[str, Any], marks: Mapping[str, Mapping[str, Any]], turn: int
              ) -> list[dict[str, Any]]:
    """The special materials carried that this piece takes, each with what it would give and the card that puts it in."""
    rows, definition_id = [], _s(plan["id"])
    for of, row in marks.items():
        free = M.carried_of(simulation, of)  # none of it is what the hero has on or has hired
        if not free or not special.fits(row, _s(plan["kind"])):
            continue
        plan_with = making.considered(simulation, definition_id, things=(of,))
        mark = _d(plan_with.get("special"))
        name = _s(mark.get("name")) or M.input_name(simulation, of, {of: 1})
        rows.append({"name": name, "gives": special.mark_told(_s(row.get("gives"))), "use": _action(
            f"With {name}", f"I make {_s(plan['name'])} with {name}.",
            turn_card(turn, definition_id, agreed=(making.plan_key(plan_with),), craft=acts.MAKE,
                      **{"with": _s(mark.get("item_id")) or M.item_id(free[0])}),
            _s(plan_with["why"]))})
    return rows


def _stations(simulation: Mapping[str, Any], seen: Seen) -> dict[str, list[str]]:
    """Where the hero has seen each kind of station: the places they were in where somebody rents it, by name."""
    from app.apps.rpg.rules.crafts.recipes import STATIONS

    world = _d(_sections.world_model_of(simulation))
    places, found = _d(world.get("locations")), {station: [] for station in STATIONS}
    for provider in map(_d, _d(world.get("providers")).values()):
        at = _s(provider.get("location_id"))
        if at not in seen.places:
            continue
        where = _s(_d(places.get(at)).get("name")) or _s(provider.get("provider_name"))
        for station in STATIONS:
            if where and where not in found[station] and crafting.rents(simulation, provider, station):
                found[station].append(where)
    return {station: sorted(where) for station, where in found.items()}


def _known_of(simulation: Mapping[str, Any], names: list[str], seen: Seen) -> list[dict[str, Any]]:
    """Things of a trade the hero knows of and has no pattern for, with where they know it could come from."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    held, carried = T.patterns(simulation), {M.definition_of(item): item for item in M.pack(simulation)}
    rows = []
    for one in names:
        made = seen.made_of(one)
        if not made or not made["pattern"] or one in held:
            continue
        sources = [f"{teachers.name(simulation, npc_id)} teaches it" for npc_id in seen.taught.get(one, ()) if npc_id]
        sources += [f"it is written in {_s(definition(simulation, held_in).get('name')) or held_in}"
                    for held_in in seen.written.get(one, ()) if seen.pack.get(held_in, 0) > 0]
        if one in carried and not apart.kept_whole(simulation, carried[one]):
            sources.append("the one you carry could be taken apart")
        rows.append({"definition_id": one, "name": made["name"], "trade": made["trade"],
                     "trade_word": T.word(simulation, made["trade"]), "rarity": made["rarity"], "level": made["level"],
                     "level_word": T.LEVEL_WORDS.get(made["level"], made["level"]), "sources": sources})
    return sorted(rows, key=lambda row: (not row["sources"], T.rank(row["rarity"]), row["name"], row["definition_id"]))


# --- who teaches here ------------------------------------------------------------------------------------------------

def _lessons(simulation: Mapping[str, Any], turn: int) -> list[dict[str, Any]]:
    """Who is here and would teach what, for how much and how long."""
    rows = []
    for npc_id in teachers.here(simulation):
        if not teachers.would_teach(simulation, npc_id):
            continue
        who = teachers.name(simulation, npc_id)
        for trade in teachers.trades_taught(simulation, npc_id):
            if teachers.teaches_something(simulation, npc_id, trade):
                continue
            cost, word = teachers.price(simulation, npc_id), T.word(simulation, trade)
            why = ("" if T.free(simulation, trade) else T.three_already(simulation, trade)) or (
                "You have had a lesson today already." if teachers.had_lesson_today(simulation) else "") or T.too_long(
                    simulation, teachers.LESSON_MINUTES) or _too_dear(simulation, cost)
            rows.append({"npc_id": npc_id, "who": who, "kind": "lesson", "what": f"A lesson in {word}", "trade": trade,
                         "price": _told(simulation, cost), "hours": teachers.LESSON_MINUTES // T.HOUR, "take": _action(
                             "Take a lesson", f"I take a lesson in {word} from {who}.",
                             turn_card(turn, npc_id, craft=acts.LESSON, trade=trade), why)})
        free = P.favour(simulation, npc_id)[0]
        for row in P.teaches(simulation, npc_id):
            if P.knows(simulation, row["definition_id"]):
                continue
            cost = 0 if free else _i(row["price"])
            why = P.too_early(simulation, row) or T.too_long(simulation, _i(row["hours"]) * T.HOUR) or _too_dear(simulation, cost)
            rows.append({"npc_id": npc_id, "who": who, "kind": "pattern", "what": f"How {row['name']} is made",
                         "trade": row["trade"], "price": _told(simulation, cost), "hours": _i(row["hours"]), "take": _action(
                             "Learn it", f"I have {who} teach me to make {row['name']}.",
                             turn_card(turn, row["definition_id"], second=npc_id, craft=acts.PATTERN), why)})
    return rows


def _told(simulation: Mapping[str, Any], cost: int) -> str:
    """A price in the world's own money; "" for nothing."""
    from app.apps.rpg.rules.economy.trade import coins

    return coins(cost, simulation) if cost else ""


def _too_dear(simulation: Mapping[str, Any], cost: int) -> str:
    from app.apps.rpg.rules.economy.trade import coins, purse

    held = purse(simulation)
    return f"It costs {coins(cost, simulation)}, and you have {coins(held, simulation)}." if held < cost else ""


# --- what can be done to a carried thing --------------------------------------------------------------------------

def pack_cards(item: Mapping[str, Any], offered: Collection[str], turn: int) -> dict[str, dict[str, Any]]:
    """The cards of a thing in the pack, by the kind of action (10.3), for those of its actions (``pack_actions``) that
    are an act of a trade."""
    name = _s(item.get("name")) or "that"
    return {kind: {"command": command, "card": turn_card(turn, M.item_id(item), craft=act)}
            for kind, act, command in (("improve", acts.IMPROVE, f"I improve the {name}."),
                                       ("take_apart", acts.TAKE_APART, f"I take the {name} apart."))
            if kind in offered}


__all__ = ["pack_cards", "trades_view", "turn_card"]

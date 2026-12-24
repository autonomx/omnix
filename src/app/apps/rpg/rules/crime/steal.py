"""Stealing: a pocket or a stall (docs/rpg/design/crime-and-law.md, sections 5, 6 and 7). Pure.

``steal`` reads the state before the act (the target, its owner, the law here, who is present and awake, the
companions with the hero, each person's temperament and trust), rolls the action check when anyone is present for
the roll (always on a pocket), rolls each notice, decides for each noticer, and returns one ``ActCommitted`` with the
decisions stored, beside what the act moved: the coin or the marked instance, the stall's count. A guard's ``arrest``
and a ``call`` identify the offence at once (``record.reported``); a reaction that is a fight or an arrest is returned
for the resolver to open (``Stolen.arrest``, ``Stolen.attacker``), on the state the act leaves.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    HushAsked,
    ItemAdded,
    MarketGoodsMoved,
    PocketTried,
    PurseChanged,
    StateChange,
    StockTaken,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import record as R

MINUTES = 5
DIFFICULTY = 13  # moderate (section 7)
MOST_WITNESSES = 4  # +1 for each witness beyond the first, at most +4
NIGHT = -2
ASLEEP = -4
POCKET_MEALS = (1, 3)  # what a purse holds, in meals, rolled per pocket
CROWD = -2  # a gathering on a creed's day or a festival's fair hides a hand (belief-and-culture.md, 8): one modifier
CROWD_PURSE = (3, 2)  # and a purse brought to it holds more: the take times 3/2
HUSH_SHARE = 5  # a keep-quiet ask is a fifth of the fine


@dataclass(frozen=True)
class Stolen:
    """What a try came to: its changes and lines, and the reactions for the resolver to open on the state it leaves
    (an arrest by these guards of this law; a fight the victim starts)."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = MINUTES
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    act_id: str = ""
    arrest: dict[str, Any] = field(default_factory=dict)  # {"law_id", "npc_ids"}
    attacker: str = ""


def _refused(line: str) -> Stolen:
    return Stolen(lines=[line], refused=True, minutes=0)


def act_id_for(turn_key: str, n: int = 0) -> str:
    """An act's id: the turn's key and its index in the turn (section 16)."""
    return f"act:{turn_key}:{n}"


def stolen_id(item_id: str, act_id: str) -> str:
    """A stolen instance's id carries its act, so it never merges with another stack (section 6)."""
    return f"{item_id}!{act_id}"


def marked(added: ItemAdded, *, act_id: str, place_id: str, owner_id: str) -> ItemAdded:
    """An instance made by a theft: its id carries the act, its row the marks (section 6)."""
    return added.model_copy(update={"item_id": stolen_id(added.item_id, act_id), "fields": {
        **added.fields, "stolen_from": place_id, "stolen_owner": owner_id, "act_id": act_id}})


def difficulty(simulation: Mapping[str, Any], who: N.Present, *, pocket: bool, covered: bool = True) -> int:
    """Moderate; +1 per witness beyond the first (at most +4); for a pocket, + the victim's caution - 3, or -4 asleep;
    less by the cover, -2 at night (section 7; weather-and-seasons.md, 2.5), unless the check counts the cover
    itself (``covered`` False: a ``sneak`` check's own cover term, ``rolls.cover_terms``). A helping tool's bonus is
    the check's own (``checks._gear_help``)."""
    level = DIFFICULTY + min(MOST_WITNESSES, max(0, len(who.witnesses) - 1))
    if pocket and who.victim:
        level += ASLEEP if who.victim_asleep else N._trait(simulation, who.victim, "caution") - 3
    if crowd(simulation):
        level += CROWD
    return level + (NIGHT * N.cover(simulation) // 2 if covered else 0)


def crowd(simulation: Mapping[str, Any]) -> str:
    """The gathering where the hero stands now, by its day's name, else "" (``rules/belief/days.crowd``)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.belief.days import crowd as gathering

    return gathering(simulation, routines.hero_location(simulation), L.now(simulation))


def _name(world: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(world.get("npcs")).get(npc_id)).get("name")) or "them"


def _check(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, level: int, named: str = ""
           ) -> tuple[str, list, list, tuple]:
    from app.apps.rpg.rules.checks import check

    rolled = check(simulation, "steal", target_id, turn_key=turn_key, difficulty=level, named=named,
                   second_chance=True)
    return rolled.band, list(rolled.changes), list(rolled.lines), tuple(rolled.rolls)


def pocket(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str, n: int = 0) -> Stolen:
    """A try at a person's purse: coin only, one try a day (Q-256)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.asks import gone
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    world = L.world_of(simulation)
    person = _d(_d(world.get("npcs")).get(npc_id))
    name = _name(world, npc_id)
    if not person or gone(simulation, npc_id):
        return _refused("There is no one by that name here.")
    if npc_id in routines.companions(simulation):
        return _refused(f"{name} travels with you; you won't rob your own.")
    if npc_id not in routines.present_now(simulation)[1]:
        return _refused(f"{name} isn't here.")
    if person.get("stranger"):
        return _refused(f"{name} keeps a hand on their purse.")
    today = L.today(simulation)
    if _d(L.state(simulation).get(LB.POCKETS)).get(npc_id) == today:
        return _refused(f"{name} has a hand on their purse now.")
    here = routines.hero_location(simulation)
    law_id = L.law_at(simulation, here)
    who = N.present(simulation, npc_id)
    band, checked, check_lines, rolls = _check(simulation, npc_id, turn_key=turn_key,
                                               level=difficulty(simulation, who, pocket=True))
    act_id = act_id_for(turn_key, n)
    changes: list[StateChange] = [*checked, PocketTried(npc_id=npc_id, day=today)]
    lines = list(check_lines)
    taken: list[dict[str, Any]] = []
    value = 0
    if band != "failure":
        meal = L.meal(simulation)
        low, high = POCKET_MEALS
        value = deterministic_roll(f"crime:pocket:{turn_key}:{npc_id}", low * meal, high * meal)
        if crowd(simulation):
            value = value * CROWD_PURSE[0] // CROWD_PURSE[1]
        if band == "cost":
            value = max(1, value // 2)
        account = market_trade.household_of_person(simulation, npc_id, "") if market_trade.active(simulation) else ""
        if account:
            from app.apps.rpg.foundation.state.coin_book import cash_of

            value = min(value, cash_of(market_trade.book_of(simulation), account))
        if value > 0:
            changes.append(PurseChanged(delta_copper=value, reason=f"stolen from {name}",
                                        counterparty=account or "mint:pocket"))
            taken.append({"item_id": "coin", "quantity": value, "source": "pocket", "target": npc_id,
                          "place_id": here})
            lines.append(f"Your fingers find {name}'s purse: {_coins(simulation, value)}.")
        else:
            lines.append(f"{name}'s purse is empty.")
    else:
        lines.append(f"{name} catches your hand at their purse.")
    return _committed(simulation, who, kind="pickpocket", act_id=act_id, law_id=law_id, place_id=here,
                      victim_id=npc_id, taken=taken, value=value, band=band, turn_key=turn_key,
                      changes=changes, lines=lines, rolls=rolls)


def _coins(simulation: Mapping[str, Any], amount: int) -> str:
    from app.apps.rpg.rules.economy.trade import coins

    return coins(amount, simulation)


def _stall_match(simulation: Mapping[str, Any], target_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    from app.apps.rpg.rules.economy.trade import _offers, _providers_here

    for provider in _providers_here(simulation):
        for offer in _offers(simulation, provider):
            items = {_s(_d(item).get("item_id")) for item in _l(_d(offer.get("effects")).get("items_added"))}
            if target_id and (_s(offer.get("offer_id")) == target_id or target_id in items) and items - {""}:
                return provider, offer
    return None


def stall(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, n: int = 0) -> Stolen:
    """A thing taken from a stall: one unit of a seller's goods, a marked instance made as buying makes one."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy import market_trade, quotes
    from app.apps.rpg.rules.economy.trade import bought_items, copper, price_of, stock_left
    from app.apps.rpg.rules.nature.sold import sells_animal

    match = _stall_match(simulation, target_id)
    if match is None:
        return _refused("Nothing like that is on offer here to take.")
    provider, offer = match
    world = L.world_of(simulation)
    holder = _s(provider.get("provider_id"))
    label = _s(offer.get("label")) or "it"
    kind = _s(offer.get("service_kind"))
    if sells_animal(offer) or (kind not in {"", "shop_goods", "goods", "staples"}
                               and not market_trade.is_market_offer(offer)):
        return _refused(f"{label} isn't a thing you can pocket.")
    goods = market_trade.active(simulation) and market_trade.is_market_offer(offer)
    definition = _s(offer.get("market_good"))
    market = market_trade.market_here(simulation)
    if goods:
        if market_trade.holder_count(simulation, holder, definition) <= 0:
            return _refused(f"There is no {label} left to take.")
        value = quotes.best_bid(market_trade.model_of(simulation), market_trade.book_of(simulation), market, definition)
    else:
        left = stock_left(simulation, offer)
        if left is not None and left <= 0:
            return _refused(f"{label} is all gone.")
        value = price_of(simulation, provider, offer)[0]
    if definition:
        from app.apps.rpg.rules.economy import carrying

        good = {"definition_id": definition, "name": label}
        if not carrying.fits(simulation, good, 1):  # asked before the roll (professions.md, 8.4)
            return _refused(carrying.no_room(simulation, good))
    here = routines.hero_location(simulation)
    law_id = L.law_at(simulation, here)
    owner = holder if holder in _d(world.get("npcs")) else ""
    who = N.present(simulation, owner if owner in routines.present_now(simulation)[1] else "")
    act_id = act_id_for(turn_key, n)
    changes: list[StateChange] = []
    lines: list[str] = []
    rolls: tuple[dict[str, Any], ...] = ()
    if who.awake:  # anyone present for the roll: the action check (section 7)
        band, checked, lines, rolls = _check(simulation, _s(offer.get("offer_id")), turn_key=turn_key,
                                             level=difficulty(simulation, who, pocket=False), named=label)
        changes += checked
    else:
        band = "strong"  # an unattended stall: taken, unseen
    taken: list[dict[str, Any]] = []
    if band != "failure":
        made: list[StateChange] = []
        for item in _l(_d(offer.get("effects")).get("items_added")):
            made += bought_items(simulation, _d(item), label=label, count=1, offer_copper=value or copper(
                _d(offer.get("price"))))
        for added in made:
            if isinstance(added, ItemAdded):
                stamped = marked(added, act_id=act_id, place_id=here, owner_id=holder)
                changes.append(stamped)
                taken.append({"item_id": stamped.item_id, "quantity": stamped.quantity,
                              "source": "stall" if goods else "offer",
                              "target": holder if goods else _s(offer.get("offer_id")), "market": market if goods else "",
                              "definition_id": definition, "place_id": here})
        if goods:
            changes.append(MarketGoodsMoved(moves=[{"holder": holder, "market": market, "definition": definition,
                                                    "delta": -1}]))
        else:
            left = stock_left(simulation, offer)
            if left is not None:
                changes.append(StockTaken(offer_id=_s(offer.get("offer_id")), remaining=left - 1,
                                          day=L.today(simulation), stolen=True))
        lines.append(f"You lift {label} from the {_s(provider.get('provider_name')).casefold() or 'stall'}"
                     + (" and nobody is watching." if not who.awake else "."))
    else:
        lines.append(f"Your hand closes on {label}, and you are seen.")
    return _committed(simulation, who, kind="theft", act_id=act_id, law_id=law_id, place_id=here,
                      victim_id=owner or holder, taken=taken, value=value if taken else 0, band=band,
                      turn_key=turn_key, changes=changes, lines=lines, rolls=rolls)


def _committed(simulation: Mapping[str, Any], who: N.Present, *, kind: str, act_id: str, law_id: str, place_id: str,
               victim_id: str, taken: list[dict[str, Any]], value: int, band: str, turn_key: str,
               changes: list[StateChange], lines: list[str], rolls: tuple[dict[str, Any], ...],
               doer: str = "", noticed: str = "") -> Stolen:
    """The act, its notices and decisions, and what they set going now: the offence identified by a guard's arrest
    or a call, a hush asked, the arrest or the fight to open. ``doer``: the companion who did it, else the hero.
    ``noticed``: the band those there notice it at, where that isn't how it went (a power done in the open)."""
    world = L.world_of(simulation)
    victim = victim_id if victim_id in _d(world.get("npcs")) else ""
    from app.apps.rpg.rules.intrigue import hiding

    # From hiding, those there but the victim notice it at the better of the two bands (stealth-and-intrigue.md, 10).
    hidden = None if doer else hiding.concealed(simulation)
    saw = N.seen(simulation, who, band=noticed or band, kind=kind, turn_key=turn_key, law_id=law_id, took=bool(taken),
                 others=hiding.better(noticed or band, hidden.band) if hidden else "")
    act = ActCommitted(act_id=act_id, law_id=law_id, kind=kind, place_id=place_id, victim_id=victim_id,
                       taken=taken, value=max(0, value), present=list(who.awake) + list(who.sleepers),
                       companions=list(saw.companions), decisions=[dict(row) for row in saw.decisions],
                       band=band, outcome="failed" if band == "failure" else "done",  # type: ignore[arg-type]
                       day=L.today(simulation), minute=L.now(simulation), doer=doer)
    from app.apps.rpg.rules.intrigue.marks import marked as as_seen

    act = act if doer else as_seen(simulation, act)
    out = [*changes, act, *(hiding.found(simulation, saw.noticed) if hidden and saw.noticed else [])]
    reacted = react(simulation, act, list(act.decisions), victim=victim)
    out += reacted.changes
    return Stolen(changes=out, lines=[*lines, *reacted.lines], minutes=MINUTES, rolls=rolls, act_id=act_id,
                  arrest=reacted.arrest, attacker=reacted.attacker)


@dataclass(frozen=True)
class Reaction:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    arrest: dict[str, Any] = field(default_factory=dict)
    attacker: str = ""


def react(simulation: Mapping[str, Any], act: ActCommitted, decisions: tuple[dict[str, Any], ...] | list,
          *, victim: str, in_a_fight: bool = False) -> Reaction:
    """What the decisions set going in this resolution (section 7): a guard's ``arrest`` and a ``call`` identify the
    offence (once); an arrest opens when a guard of the law noticed, or a call found guards on duty; a hot victim's
    ``attack`` opens their fight; a greedy onlooker asks a hush. Everything else waits for the law's tick.
    ``in_a_fight``: the act opened a fight, so the watch steps in only once it is over."""
    from app.apps.rpg.rules.crime.reach import alert

    world, what = L.world_of(simulation), "the attack" if in_a_fight else "it"
    changes: list[StateChange] = []
    lines: list[str] = []
    guards = [_s(row.get("npc_id")) for row in decisions if row.get("decision") == "arrest"]
    called = [_s(row.get("npc_id")) for row in decisions if row.get("decision") == "call"]
    attacker = next((_s(row.get("npc_id")) for row in decisions if row.get("decision") == "attack"), "")
    arrest: dict[str, Any] = {}
    if act.law_id and (guards or called):
        changes += R.reported(simulation, act.model_dump(), how="witness")
        band = list(guards)
        if called and not band:  # a call: guards of the law here arrest now, else an alert brings them (section 9)
            alerted, _, band = alert(simulation, act.law_id, R.incident_of(act.act_id),
                                     turn_key=act.act_id.removeprefix("act:"), leave_out=[victim])
            changes += alerted
            lines.append(f"{N.named(world, called)} shouts for the watch" + (
                ", and the watch steps in." if band and not in_a_fight
                else ", and someone runs for them." if alerted and not band else "."))
        if band:
            arrest = {"law_id": act.law_id, "npc_ids": band}
            if guards:
                lines.append(f"{N.named(world, guards)} {'saw the attack' if in_a_fight else 'saw it, and steps in'}.")
    if attacker and not arrest:
        lines.append(f"{_name(world, attacker)} goes for you.")
    else:
        attacker = ""
    for row in decisions:
        if row.get("decision") != "hush" or not act.law_id:
            continue
        assessed, _ = R.fine_of(simulation, act.law_id, act.kind, act.value,
                                sacred=R.sacred(simulation, {"kind": act.kind, "place_id": act.place_id}))
        price = max(1, assessed // HUSH_SHARE)
        npc = _s(row.get("npc_id"))
        changes.append(HushAsked(act_id=act.act_id, npc_id=npc, coins=price, due_day=act.day))
        lines.append(f"{_name(world, npc)} saw {what}, and catches your eye: {_coins(simulation, price)} would keep "
                     "them quiet, by the end of the day.")
    quiet_seen = [_s(row.get("npc_id")) for row in decisions
                  if row.get("decision") in {"report_later", "quiet", "ask_back", "let_go"}]
    if quiet_seen:
        lines.append(f"{N.named(world, quiet_seen)} saw {what}.")
    return Reaction(changes=changes, lines=lines, arrest=arrest, attacker=attacker)


def _attended(simulation: Mapping[str, Any], target_id: str, owner: str, *, turn_key: str, named: str
              ) -> tuple[N.Present, str, list[StateChange], list[str], tuple[dict[str, Any], ...]]:
    """Who is there for a theft of a place's things, and the action check's band: rolled when anyone is awake there,
    else a clean take."""
    from app.apps.rpg.rules import routines

    who = N.present(simulation, owner if owner in routines.present_now(simulation)[1] else "")
    if not who.awake:
        return who, "strong", [], [], ()
    band, checked, lines, rolls = _check(simulation, target_id, turn_key=turn_key,
                                         level=difficulty(simulation, who, pocket=False), named=named)
    return who, band, checked, lines, rolls


def strongbox(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, n: int = 0) -> Stolen:
    """Everything in a strongbox where the hero stands, once its lock is open (section 6)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.crime.strongbox import take

    here = routines.hero_location(simulation)
    world = L.world_of(simulation)
    if P.strongbox_place(target_id) != here or not P.has_strongbox_at(simulation, here):
        return _refused("There is no strongbox here.")
    if P.locked(simulation, target_id):
        return _refused("The strongbox is locked. You would have to pick its lock first.")
    owner = P.box_owner(simulation, here)
    who, band, changes, lines, rolls = _attended(simulation, target_id, owner, turn_key=turn_key, named="the strongbox")
    act_id = act_id_for(turn_key, n)
    taken: list[dict[str, Any]] = []
    value = 0
    if band != "failure":
        moved, taken, value, said = take(simulation, here, act_id=act_id, name=_name(world, owner))
        changes, lines = [*changes, *moved], [*lines, *said]
    else:
        lines.append("You are seen at the strongbox.")
    return _committed(simulation, who, kind="theft", act_id=act_id, law_id=L.law_at(simulation, here),
                      place_id=here, victim_id=owner, taken=taken, value=value, band=band, turn_key=turn_key,
                      changes=changes, lines=lines, rolls=rolls)


def owned_floor_thing(simulation: Mapping[str, Any], item_id: str) -> dict[str, Any]:
    """A thing lying on the floor of an owned place, or in somebody's spot (deep-quests.md, 2): the owner's, not one
    the hero put down; or {}."""
    return _owned_thing(simulation, item_id)[1]


def _owned_thing(simulation: Mapping[str, Any], item_id: str) -> tuple[str, dict[str, Any], str]:
    """The place whose ground holds it, its row, and whose it is."""
    from app.apps.rpg.rules.quest import spots

    for place, row in spots.within_reach(simulation) if item_id else ():
        if _s(row.get("item_id") or row.get("id") or row.get("name")) == item_id:
            owner = spots.owner_of_thing(simulation, place, row)
            if owner:
                return place, row, owner
    return "", {}, ""


def floor(simulation: Mapping[str, Any], item_id: str, *, turn_key: str, n: int = 0) -> Stolen:
    """A thing taken from an owned place's floor: moved into the pack under its own marked id (section 6)."""
    from app.apps.rpg.foundation.state.changes import ItemPickedUp
    from app.apps.rpg.rules import routines

    kept, row, owner = _owned_thing(simulation, item_id)
    if not row:
        return _refused("Nothing like that lies here to take.")
    from app.apps.rpg.rules.economy import carrying

    there = int(row.get("qty", row.get("quantity", 1)) or 1)
    count = carrying.fits(simulation, row, there)  # trade goods take room (professions.md, 8.4)
    if not count:
        return _refused(carrying.no_room(simulation, row))
    here = routines.hero_location(simulation)
    who, band, changes, lines, rolls = _attended(simulation, item_id, owner, turn_key=turn_key,
                                                    named=_s(row.get("name")))
    act_id = act_id_for(turn_key, n)
    name = _s(row.get("name")) or item_id
    taken: list[dict[str, Any]] = []
    value = 0
    if band != "failure":
        new_id = stolen_id(item_id, act_id)
        marks = {"stolen_from": here, "stolen_owner": owner, "act_id": act_id}
        changes.append(ItemPickedUp(item_id=item_id, quantity=count, location_id=kept, new_item_id=new_id,
                                    marks=marks))
        from app.apps.rpg.rules.interactions import ammunition
        from app.apps.rpg.rules.interactions.gear_items import definition_id_of

        shots = ammunition.type_of(simulation, row)
        good = carrying.good_of(simulation, definition_id_of(row))  # a trade good is worth its base price
        value = (ammunition.worth(simulation, shots, count) if shots is not None else good["base"] * count if good else
                 max(0, int(_d(row.get("gear")).get("value") or row.get("value") or 0)) * count)
        taken.append({"item_id": new_id, "quantity": count, "source": "floor", "target": here, "place_id": here,
                      "name": name})
        lines.append((f"You take the {name}" if count == there else f"You take {count} × {name}, all you have room for") + (" while nobody is looking." if not who.awake else "."))
    else:
        lines.append(f"Your hand is on the {name} when you are seen.")
    return _committed(simulation, who, kind="theft", act_id=act_id, law_id=L.law_at(simulation, here),
                      place_id=here, victim_id=owner, taken=taken, value=value, band=band, turn_key=turn_key,
                      changes=changes, lines=lines, rolls=rolls)


def steal(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, n: int = 0) -> Stolen:
    """A ``steal`` aimed at a person (their pocket), a strongbox, a thing on an owned floor, or a thing on offer here
    (a stall)."""
    from app.apps.rpg.rules import routines

    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return _refused("Not in the middle of a fight.")
    if not target_id:
        return _refused("What do you want to take, or from whom?")
    if routines.with_hero(simulation) and target_id in routines.companions(simulation):
        return _refused("They travel with you; you won't rob your own.")
    if target_id in _d(L.world_of(simulation).get("npcs")):
        return pocket(simulation, target_id, turn_key=turn_key, n=n)
    if target_id.startswith("strongbox:"):
        return strongbox(simulation, target_id, turn_key=turn_key, n=n)
    if owned_floor_thing(simulation, target_id):
        return floor(simulation, target_id, turn_key=turn_key, n=n)
    return stall(simulation, target_id, turn_key=turn_key, n=n)


__all__ = ["CROWD", "CROWD_PURSE", "DIFFICULTY", "MINUTES", "Reaction", "Stolen", "act_id_for", "crowd", "difficulty",
           "floor", "marked", "owned_floor_thing", "pocket", "react", "stall", "steal", "stolen_id", "strongbox"]

"""Hauling contracts (docs/rpg/design/world-economy.md, section 13): a load carried for a market's seller to a
market one road away that is short of it. Pure.

- **Offered** (a consequence step, after the pressures' offers): where the hero stands in a market with a trader,
  merchant or clerk present, for a good the market holds above ``SURPLUS_K`` of its target that a neighbour along an
  open, unembargoed road holds below ``SHORT_K`` of its own, at most once a week a market and group, one haul open at
  a time. The load is the least of the surplus, the shortfall, what its seller holds, what the hero can carry and what
  their purse can stand surety for.
- **Taken** (accepting the quest): the hero puts up the load's worth at the curve's ceiling bid as a deposit
  (``surety``: no market can pay more for it, so keeping it never pays), kept by the contract (an account of the
  book, ``contracts``), and the seller's goods go into the pack.
- **Delivered** (the quest's step done: at the destination, holding the load): the goods go to the destination's
  retail holder of the group, which pays the seller for them at its bid and the hero a fee, ``HAUL_FEE_K`` of the
  load's worth there for each day of road and at least a day's wage (section 13) a day; the deposit comes back. A buyer short of cash pays what it holds.
- **Forfeit** (the quest failed, ran out of time or was given up): the deposit goes to the seller; the hero keeps the
  goods. An offer no one takes lapses after a day.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import figures as F, quotes
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.markets import HOLDER_PREFIX, good_name

SOURCE = "haul"
_GIVERS = re.compile(r"\b(merchant|trader|factor|clerk|quartermaster|shopkeep|chandler|broker|steward|warehouse)",
                     re.I)
_OPEN = {"available", "active", "inactive"}
_ENDED = {"failed", "abandoned", "expired"}


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import access as _sections

    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]


def _place_name(simulation: Mapping[str, Any], market: str) -> str:
    from app.apps.rpg.foundation.state import access as _sections

    anchor = _s(_d(_d(market_trade.model_of(simulation).get("settlements")).get(market)).get("anchor"))
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(anchor)).get("name")) or market


def _stored(book: Mapping[str, Any], market: str, definition: str) -> int:
    """Every holder's count of ``definition`` in ``market`` (caravans.stored, read from the book)."""
    return sum(quotes.count_of(book, holder, market, definition) for holder in sorted(_d(book.get(_book.HOLDERS))))


def surety(model: Mapping[str, Any], definition: str, units: int) -> int:
    """The deposit for a load: its worth at the curve's ceiling bid (the wholesale share at the highest supply factor),
    which no market can outbid, so keeping the load and selling it never pays (section 13)."""
    return -(-quotes.base(model, definition) * F.WHOLESALE_K * F.FACTOR_WIDEST_K * units // (F.K * F.K))


def _load(simulation: Mapping[str, Any], market: str, day: int | None = None) -> dict[str, Any]:
    """The haul ``market`` would offer on ``day`` (today by default): its destination, good, seller, units and days;
    {} when none."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy import carrying, laws as _laws, routes
    from app.apps.rpg.rules.economy.routes import other_end
    from app.apps.rpg.rules.economy.trade import purse

    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    places = _d(model.get("settlements"))
    day = market_trade.today(simulation) if day is None else day
    conditions = routes.conditions(simulation, _d(_sections.world_model_of(simulation)), model)
    room, money = carrying.room(simulation, day), purse(simulation)
    recent = _recent(simulation)
    best: dict[str, Any] = {}
    for route_id, route in sorted(_d(model.get("routes")).items()):
        route = _d(route)
        if market not in (_s(route.get("a")), _s(route.get("b"))) or _d(conditions.get(route_id)).get("open") is False:
            continue
        destination = other_end(route, market)
        if destination not in places or _laws.embargoed(model, market, destination):
            continue
        days = max(1, _int(route.get("days")))
        for group, keys in sorted(_d(_d(places[destination]).get("accept")).items()):
            owner = f"{HOLDER_PREFIX}{market}:{group}"
            if not _book.part_of(book, owner) or (market, group) in recent and (
                    day - recent[(market, group)] < F.HAUL_COOLDOWN_DAYS):
                continue
            for definition in sorted(_s(key) for key in _l(keys)):
                target_here = quotes.target(model, market, definition)
                have = _stored(book, market, definition)
                target_there = quotes.target(model, destination, definition)
                there = quotes.held(model, book, destination, definition)
                if have * F.K <= target_here * F.SURPLUS_K or there * F.K >= target_there * F.SHORT_K:
                    continue
                bulk = carrying.bulk_of(simulation, definition)
                units = min(have - target_here, target_there - there,
                            quotes.count_of(book, owner, market, definition), room // bulk if bulk else room)
                while units > 0 and surety(model, definition, units) > money:
                    units -= 1
                if units <= 0:
                    continue
                worth = quotes.hero_sells(model, book, destination, definition, units)
                if worth > _int(best.get("worth")):
                    best = {"destination": destination, "group": group, "definition": definition, "owner": owner,
                            "units": units, "days": days, "worth": worth,
                            "deposit": surety(model, definition, units),
                            "name": good_name(_d(_sections.world_model_of(simulation)), model, definition)}
    return best


def _recent(simulation: Mapping[str, Any]) -> dict[tuple[str, str], int]:
    """The day each market and group last offered a haul, by quest row or a broker's opportunity."""
    from app.apps.rpg.rules.brokers import state as brokers_state

    recent = {(_s(_d(q.get(SOURCE)).get("market")), _s(_d(q.get(SOURCE)).get("group"))): _int(_d(q.get(SOURCE)).get("day"))
              for q in _quests(simulation) if _d(q.get(SOURCE))}
    for row in brokers_state.opportunities(simulation).values():
        facts = _d(row.get("facts"))
        if row.get("source") == SOURCE and row.get("state") in {"open", "claimed"}:
            key = (_s(facts.get("market")), _s(facts.get("group")))
            recent[key] = max(recent.get(key, 0), _int(facts.get("day")))
    return recent


def forfeited(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[Any]:
    """A haul's deposit forfeit to its seller: only while its contract is open, so it never forfeits twice. Whether
    the quest has ended is its caller's to know (guilds-and-fixers.md, 8)."""
    from app.apps.rpg.foundation.state.changes import ContractSettled

    contract = _s(_d(quest.get(SOURCE)).get("contract"))
    contracts = _d(market_trade.book_of(simulation).get(_book.CONTRACTS))
    if contract and _s(_d(contracts.get(contract)).get("state")) == "open":
        return [ContractSettled(contract_id=contract, outcome="forfeit")]
    return []


def haul_open(simulation: Mapping[str, Any]) -> bool:
    """Whether a haul is open: one at a time, a quest row or a broker's opportunity, each counted once."""
    from app.apps.rpg.rules.brokers import opportunities

    return bool(opportunities.live_of(simulation, SOURCE)) or any(
        _s(row.get("status")) in _OPEN for row in opportunities.open_rows_of(simulation, SOURCE))


def open_haul(simulation: Mapping[str, Any], market: str, day: int) -> dict[str, Any]:
    """The haul ``market`` offers on ``day``, without the hero there (guilds-and-fixers.md, 7): one a broker already
    listed, else a new one while no haul is open; with its fee. {} when none."""
    from app.apps.rpg.rules.brokers import state as brokers_state
    from app.apps.rpg.rules.economy.livelihood import hourly_k

    if not market_trade.active(simulation):
        return {}
    for row in brokers_state.opportunities(simulation).values():
        facts = _d(row.get("facts"))
        if row.get("source") == SOURCE and row.get("state") == "open" and _s(facts.get("market")) == market:
            return {**facts, "opportunity_id": _s(row.get("id"))}
    if haul_open(simulation):
        return {}
    load = _load(simulation, market, day)
    if not load:
        return {}
    days = load["days"]
    # The carrying pays a share of the load's worth there a day of road, and at least a day's wage here a day.
    fee = max(F.half_up(hourly_k(simulation, market) * F.WORK_DAY_HOURS * days, F.K),
              F.share(load["worth"], F.HAUL_FEE_K) * days)
    return {**load, "market": market, "fee": fee, "day": day,
            "opportunity_id": f"haul:{market}:{load['destination']}:{load['group']}:{day}"}


def haul_quest(simulation: Mapping[str, Any], load: Mapping[str, Any], giver: str, quest_id: str) -> dict[str, Any]:
    """A haul's quest row under ``quest_id`` (the trader's ``quest:haul:…``, or a broker's own); its contract is
    derived from the id, so each is unique."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    market, destination, units, days, fee = (load["market"], load["destination"], load["units"], load["days"],
                                             load["fee"])
    where = _place_name(simulation, destination)
    anchor = _s(_d(_d(market_trade.model_of(simulation).get("settlements")).get(destination)).get("anchor"))
    summary = f"Carry {units} × {load['name']} to {where}"
    giver_name = _s(_d(people.get(giver)).get("name")) or giver
    region = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(destination)).get("name"))
    whither = f"{where}, in {region}," if region and region != where else where
    # which way it goes and by when: told only that a place was short, a trader sent the load the wrong way
    hook = (f"{giver_name} has more {load['name']} than {_place_name(simulation, market)} can use, and {whither} is short: "
            f"the load goes from here to there within {days * 24 + F.HAUL_SPARE_HOURS} hours. "
            f"You stand surety for the load ({coins(load['deposit'], simulation)}, returned when it is delivered) "
            f"and are paid {coins(fee, simulation)} for the carrying.")
    return {"id": quest_id, "quest_id": quest_id, "title": f"A load for {where}", "status": "available",
            "tier": "side", "objective": summary, "hook": hook, "rewards": [], "locations": [],
            "visited_locations": [], "giver_id": giver, "offered_at_minute": routines.clock(simulation), "source": SOURCE,
            "deadline_hours": days * 24 + F.HAUL_SPARE_HOURS,
            "steps": [{"id": "deliver", "summary": summary,
                       "all_of": [{"reach": anchor}, {"hold": load["definition"], "count": units}]}],
            SOURCE: {"market": market, "destination": destination, "group": load["group"],
                     "definition": load["definition"], "units": units, "owner": load["owner"],
                     "deposit": load["deposit"], "fee": fee, "days": days, "day": load["day"],
                     "contract": f"contract:{quest_id.removeprefix('quest:')}"},
            **({"opportunity_id": load["opportunity_id"]} if load.get("opportunity_id") else {})}


def offers(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """A haul offered here, a lapsed offer ended and a failed one's deposit forfeit (the turn's consequences). The
    offer is its opportunity's trader door (Q-323)."""
    from app.apps.rpg.foundation.state.changes import OpportunityRegistered, QuestOffered, QuestStatusChanged
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins

    if not market_trade.active(simulation):
        return [], []
    quests = _quests(simulation)
    changes: list[Any] = []
    for quest in quests:  # a haul that ended without delivery forfeits its deposit
        if _s(quest.get("status")) in _ENDED:
            changes += forfeited(simulation, quest)
    now, day = routines.clock(simulation), market_trade.today(simulation)
    for quest in quests:  # an offer no one took lapses after a day
        if _s(quest.get("source")) == SOURCE and _s(quest.get("status")) == "available" and (
                day - _int(_d(quest.get(SOURCE)).get("day")) >= 1):
            changes.append(QuestStatusChanged(quest_id=_s(quest.get("quest_id") or quest.get("id")), status="expired"))
    if changes or haul_open(simulation) and not _listed_here(simulation, market_trade.market_here(simulation)):
        return changes, []
    market = market_trade.market_here(simulation)
    if not market:
        return [], []
    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    location = routines.hero_location(simulation)
    present = sorted(set(routines.present_at(simulation, location, now)) - set(routines.companions(simulation)))
    from app.apps.rpg.rules.occupation import role_of

    givers = [npc for npc in present if npc in people and _GIVERS.search(role_of(simulation, npc))]
    load = open_haul(simulation, market, day) if givers else {}
    if not load:
        return [], []
    giver = givers[0]
    quest_id = f"quest:haul:{market}:{load['destination']}:{load['group']}:{day}"
    if any(_s(quest.get("quest_id") or quest.get("id")) == quest_id for quest in quests):
        return [], []  # offered already today
    quest = haul_quest(simulation, load, giver, quest_id)
    registered = OpportunityRegistered(opportunity={
        "id": load["opportunity_id"], "source": SOURCE, "subject": f"{SOURCE}:{market}:{load['group']}",
        "number": day, "level": 1, "settlement": market, "day": day, "lapses": day + 1,
        "facts": {key: value for key, value in load.items() if key != "opportunity_id"},
        "offered_quest_id": quest_id})
    giver_name = _s(_d(people.get(giver)).get("name")) or giver
    return [registered, QuestOffered(quest_id=quest_id, npc_id=giver, quest=quest)], [
        f'{giver_name} has a load to carry: "{quest["objective"]}", for {coins(load["fee"], simulation)} once it is '
        f"there (you stand surety for {coins(load['deposit'], simulation)}, returned on delivery)."]


def _listed_here(simulation: Mapping[str, Any], market: str) -> bool:
    """A haul a broker lists that loads here, still open: the trader may offer it in person too (two doors)."""
    from app.apps.rpg.rules.brokers import state as brokers_state

    return bool(market) and any(row.get("source") == SOURCE and row.get("state") == "open"
                                and _s(_d(row.get("facts")).get("market")) == market
                                and not row.get("offered_quest_id")
                                for row in brokers_state.opportunities(simulation).values())


def taken(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[Any], str]:
    """Taking a haul: the deposit to the contract and the load into the pack; ([], why) when it can't be taken."""
    from app.apps.rpg.foundation.state.changes import ContractTaken, MarketGoodsMoved, PurseChanged
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.economy.markets import derived_good
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.interactions.gear_items import make

    haul = _d(quest.get(SOURCE))
    contract, owner, definition = _s(haul.get("contract")), _s(haul.get("owner")), _s(haul.get("definition"))
    units, deposit, market = _int(haul.get("units")), _int(haul.get("deposit")), _s(haul.get("market"))
    book = market_trade.book_of(simulation)
    if not market_trade.active(simulation) or not contract or units <= 0 or _book.part_of(book, contract):
        return [], "That load is no longer to be had."
    if market_trade.market_here(simulation) != market:
        return [], f"The load is in {_place_name(simulation, market)}; take it up there."
    if quotes.count_of(book, owner, market, definition) < units:
        return [], "The seller no longer has the load to give you."
    bulk = carrying.bulk_of(simulation, definition)
    if bulk and carrying.room(simulation, market_trade.today(simulation)) < units * bulk:
        return [], (f"You can't carry the load: it is {units * bulk} bulk and you have room for "
                    f"{carrying.room(simulation, market_trade.today(simulation))}.")
    if purse(simulation) < deposit:
        return [], (f"You can't stand surety for the load: it is {coins(deposit, simulation)} and you have "
                    f"{coins(purse(simulation), simulation)}.")
    group = _s(haul.get("group"))
    added = make(simulation, definition, quantity=units, fallback={**derived_good(group), "type": "goods"})
    changes: list[Any] = [
        ContractTaken(contract_id=contract, record={"owner": owner, "quest": _s(quest.get("quest_id") or quest.get("id")),
                                                    "deposit": deposit, "day": market_trade.today(simulation)}),
        *([PurseChanged(delta_copper=-deposit, reason="surety for a load", counterparty=contract)] if deposit else []),
        MarketGoodsMoved(moves=[{"holder": owner, "market": market, "definition": definition, "delta": -units}]),
        *([added] if added is not None else [])]
    return changes, f"You stand surety for the load ({coins(deposit, simulation)}) and take it up."


def delivered(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[Any], str]:
    """A haul delivered: the load to the destination's buyer, its price to the seller, the fee and the deposit to the
    hero, the contract settled."""
    from app.apps.rpg.foundation.state.changes import ContractSettled, ItemRemoved, MarketGoodsMoved, PurseChanged
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    haul = _d(quest.get(SOURCE))
    contract, owner, definition = _s(haul.get("contract")), _s(haul.get("owner")), _s(haul.get("definition"))
    units, destination = _int(haul.get("units")), _s(haul.get("destination"))
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    record = _d(_d(book.get(_book.CONTRACTS)).get(contract))
    if _s(record.get("state")) != "open":
        return [], ""
    changes: list[Any] = []
    left = units
    for row in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items")):
        row = _d(row)
        if left <= 0:
            break
        if definition_id_of(row) == definition:
            taken = min(left, max(1, _int(row.get("qty") or row.get("quantity"))))
            changes.append(ItemRemoved(item_id=_s(row.get("item_id") or row.get("id")), quantity=taken,
                                       definition_id=definition))
            left -= taken
    buyers = quotes.retail_holders(model, destination, definition)
    buyer = max(buyers, key=lambda holder: (_book.cash_of(book, holder), holder)) if buyers else owner
    cash = _book.cash_of(book, buyer)
    price = min(cash, quotes.hero_sells(model, book, destination, definition, units)) if buyer != owner else 0
    fee = min(max(0, cash - price), _int(haul.get("fee")))
    changes.append(MarketGoodsMoved(
        moves=[{"holder": buyer, "market": destination, "definition": definition, "delta": units}],
        transfers=[{"from": buyer, "to": owner, "amount": price, "why": "a load delivered"}] if price > 0 else []))
    deposit = _int(record.get(_book.CASH))
    changes += [*([PurseChanged(delta_copper=deposit, reason="surety returned", counterparty=contract)] if deposit else []),
                *([PurseChanged(delta_copper=fee, reason="paid for carrying a load", counterparty=buyer,
                                quest_id=_s(quest.get("quest_id") or quest.get("id")))] if fee else []),
                ContractSettled(contract_id=contract, outcome="delivered")]
    short = _int(haul.get("fee")) - fee
    return changes, (f"You hand over the load; your surety ({coins(deposit, simulation)}) comes back with "
                     f"{coins(fee, simulation)} for the carrying"
                     + (f", {coins(short, simulation)} short of what was agreed: the buyer has no more" if short else "")
                     + ".")


__all__ = ["SOURCE", "delivered", "forfeited", "haul_open", "haul_quest", "offers", "open_haul", "surety", "taken"]

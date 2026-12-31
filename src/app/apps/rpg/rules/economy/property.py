"""Property, business and shares (docs/rpg/design/world-economy.md, section 19). Pure.

- **Renting:** a room by the week where someone here lets rooms (paid to them), a house by the month (paid to the
  settlement's households). A rented place is somewhere to sleep (``rules/rest.py``) and to keep things (``store``
  and ``fetch``: they stay there, as on a floor of its own). Rent runs out at its paid day unless paid again.
- **Buying:** a house, a stall or a workshop, from the settlement's households, at so many days of the market's wage
  (``PRICE_DAYS``). A bought place has upkeep each week (``UPKEEP_WEEK_K`` of its price), paid to the settlement's
  treasury from the hero's purse; four weeks unpaid and the council takes it. A house is somewhere to sleep, keep
  things and cook (a hearth); a workshop is a forge, workbench and table of the hero's own (``crafting``), rent-free.
- **A business** (a stall bought) is a retail holder the hero owns (``business:<settlement>:<n>``): the hero stocks it
  with trade goods carried and sets its margin (0 to 40%). It sells in the day's demand step at its ask, competing
  with the market's other holders, and pays a hand's day wage to the households (while it has stock) and its upkeep
  to the treasury each day from its takings (``world.py``). The hero draws its takings, told what it sold since the last draw (Q-234).
- **Shares:** a stake in a seller here: coin put into its account for a share of its worth (its cash and stock at
  the market's price). Each day the seller's worth above its best so far (a high-water mark, less what its owner
  drew) pays the stake's share of the gain as dividends into a stake account (a contract, ``world.py``), from the
  cash it holds over its working coin and the stakes' capital; cashing the stake pays the dividends and the
  principal as its share of the seller's worth stands, at most what was put in, as far as the seller's cash goes: a
  loss comes out of the stake. A stake is not seized for a debt.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    ContractSettled, ContractTaken, HolderOpened, HoldingChanged, ItemDropped, ItemPickedUp, ItemRemoved,
    MarketGoodsMoved, PurseChanged,
)
from app.apps.rpg.rules.currency import read
from app.apps.rpg.rules.economy import carrying, market_trade, quotes
from app.apps.rpg.rules import economy_figures as F, routines
from app.apps.rpg.rules.economy.crafting import FORGE, HEARTH, TABLE, WORKBENCH
from app.apps.rpg.rules.economy.livelihood import Outcome
from app.apps.rpg.rules.economy.markets import derived_good, good_name
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.interactions.gear_items import definition_id_of, make
from app.apps.rpg.rules.spots import shown_ground
from app.apps.rpg.rules.wording import listed, sentence
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.place_condition import building_of, out_of_use, place_name

HELD, ENDED, SOLD, SEIZED = "held", "ended", "sold", "seized"
RENT, OWN = "rent", "own"
ROOM, HOUSE, STALL, WORKSHOP, STAKE = "room", "house", "stall", "workshop", "stake"
ACTIONS = ("rent_room", "rent_house", "buy_house", "buy_stall", "buy_workshop", "stock", "margin", "draw", "sell",
           "sell_room", "sell_house", "sell_stall", "sell_workshop", "store", "fetch", "stake", "cash_stake")
BUSINESS_PREFIX = "business:"
NAMES = {ROOM: "a room", HOUSE: "a house", STALL: "a stall", WORKSHOP: "a workshop", STAKE: "a stake"}


def holdings(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in _d(market_trade.book_of(simulation).get(_book.HOLDINGS)).items()}


def holding_at(simulation: Mapping[str, Any], place_id: str) -> tuple[str, dict[str, Any]]:
    """The holding by which the hero owns a building (building-and-places.md, section 9): one held there and not
    rented; ``("", {})`` for none."""
    return next(((key, row) for key, row in sorted(holdings(simulation).items())
                 if place_id and _s(row.get("place_id")) == place_id and _s(row.get("state")) == HELD
                 and _s(row.get("kind")) not in {ROOM, STAKE} and _s(row.get("tenure")) != RENT), ("", {}))


def title(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """A holding as the hero hears it: "your house in Valecourt", or the name its building has."""
    kind = _s(row.get("kind"))
    if row.get("place_id"):
        name = place_name(simulation, _s(row.get("place_id")))
        if name:
            return f"{name}, your {kind} in {market_trade.market_name(simulation, _s(row.get('settlement')))}"
    if kind == STAKE:
        return f"your stake in {_s(row.get('seller_name')) or 'a seller'}"
    return f"your {kind} in {market_trade.market_name(simulation, _s(row.get('settlement')))}"


def day_wage(simulation: Mapping[str, Any], market: str) -> int:
    """A day's wage at ``market``, in coin."""
    place = _d(_d(market_trade.model_of(simulation).get("settlements")).get(market))
    return max(1, _int(place.get("wage_k")) // F.K)


def price_of(simulation: Mapping[str, Any], kind: str, market: str, *, rent: bool = False) -> int:
    """What a holding costs here, in days of the market's wage: its rent a period, or its price."""
    return day_wage(simulation, market) * (F.RENT_DAYS if rent else F.PRICE_DAYS)[kind]


def room_rent(simulation: Mapping[str, Any], market: str, provider_id: str) -> int:
    """What a week in a room costs of the one who lets it: the market's rent, and no less than ``ROOM_NIGHTS`` of the
    nights they sell; but at most a ``HOUSE_ROOMS``th of a house's month there, or one night where that is dearer
    (Q-1139). Hollowmere's innkeeper let a week for half of what one night cost, then for a house's whole month."""
    from app.apps.rpg.rules.economy.wares import price_of as asked

    world = _world(simulation)
    provider = {"provider_id": provider_id, **_d(_d(world.get("providers")).get(provider_id))}
    nights = [asked(simulation, provider, _d(offer))[0] for offer in _l(_d(world.get("offers")).get(provider_id))
              if _s(_d(offer).get("service_kind")) == "lodging"]
    night = min(nights, default=0)
    week = max(price_of(simulation, ROOM, market, rent=True), F.ROOM_NIGHTS * night)
    return min(week, max(night, price_of(simulation, HOUSE, market, rent=True) // F.HOUSE_ROOMS))


def week_let_by(simulation: Mapping[str, Any], provider_id: str) -> str:
    """What someone who sells beds here asks for a week in a room, as they would say it; "" for anyone else."""
    kinds = _l(_d(_d(_world(simulation).get("providers")).get(provider_id)).get("service_kinds"))
    market = market_trade.market_here(simulation) if "lodging" in kinds and market_trade.active(simulation) else ""
    return f"a room for {coins(room_rent(simulation, market, provider_id), simulation)} a week" if market else ""


def _held(simulation: Mapping[str, Any], kind: str, market: str, *, tenure: str = "") -> tuple[str, dict[str, Any]]:
    for key, row in sorted(holdings(simulation).items()):
        if (_s(row.get("kind")) == kind and _s(row.get("settlement")) == market and _s(row.get("state")) == HELD
                and (not tenure or _s(row.get("tenure")) == tenure)):
            return key, row
    return "", {}


def owns(simulation: Mapping[str, Any], kind: str, market: str) -> bool:
    """Whether the hero has a building of ``kind`` of their own there: one of a kind in a settlement."""
    return bool(_held(simulation, kind, market, tenure=OWN)[0])


def usable(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether a holding can be lived and worked in: one at a place that is shut or ruined can't
    (building-and-places.md, 3.1); a holding with no place of its own always can."""
    return not out_of_use(simulation, _s(row.get("place_id")))


def within(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the hero is where a holding can be used: in the building it is, or a room of it; anywhere in its
    settlement for one that is no building on the map (building-and-places.md, 8.3)."""
    place = _s(row.get("place_id"))
    here = routines.hero_location(simulation) if place else ""
    return not place or place in (here, building_of(simulation, here))


def _usable(simulation: Mapping[str, Any], kind: str, market: str) -> tuple[str, dict[str, Any]]:
    """The first holding of ``kind`` that can be used where the hero stands."""
    return next(((key, row) for key, row in sorted(holdings(simulation).items())
                 if _s(row.get("kind")) == kind and _s(row.get("settlement")) == market
                 and _s(row.get("state")) == HELD and usable(simulation, row) and within(simulation, row)), ("", {}))


def _free_id(simulation: Mapping[str, Any], base: str) -> str:
    """``base``, or ``base:<n>`` when a holding or contract by it is already in the book (one bought, sold and bought
    again the same day)."""
    book = market_trade.book_of(simulation)
    taken = {*holdings(simulation), *_d(book.get(_book.CONTRACTS))}
    key, serial = base, 1
    while key in taken:
        serial += 1
        key = f"{base}:{serial}"
    return key


def home_here(simulation: Mapping[str, Any]) -> str:
    """The hero's own place to sleep in the settlement they stand in, as said ("your room in Valecourt"); ""."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    for kind in (HOUSE, ROOM):
        key, row = _usable(simulation, kind, market) if market else ("", {})
        if key:
            return title(simulation, row)
    return ""


def home_market(simulation: Mapping[str, Any]) -> str:
    """The settlement of the hero's own place to sleep, wherever they stand: a house's, else a room's; ""."""
    return next((_s(row.get("settlement")) for kind in (HOUSE, ROOM) for _, row in sorted(holdings(simulation).items())
                 if _s(row.get("kind")) == kind and _s(row.get("state")) == HELD), "")


def home_place(simulation: Mapping[str, Any]) -> str:
    """The place of the holding ``home_here`` names, "" for one with none."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    found = ((_usable(simulation, kind, market) if market else ("", {})) for kind in (HOUSE, ROOM))
    return next((_s(row.get("place_id")) for key, row in found if key), "")


def home_near(simulation: Mapping[str, Any]) -> tuple[str, str]:
    """The hero's own place to sleep in this settlement when it is a building they aren't in: its place, and as said."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    rows = [row for _, row in sorted(holdings(simulation).items()) if market and _s(row.get("settlement")) == market
            and _s(row.get("state")) == HELD and usable(simulation, row) and not within(simulation, row)]
    return next(((_s(row.get("place_id")), title(simulation, row)) for kind in (HOUSE, ROOM) for row in rows
                 if _s(row.get("kind")) == kind), ("", ""))


def keeps_here(simulation: Mapping[str, Any]) -> str:
    """The holding here where the hero can put things (a house, else a room; never one that is shut or ruined, whose
    things can only be taken away): its id, ""."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    for kind in (HOUSE, ROOM):
        key, _ = _usable(simulation, kind, market) if market else ("", {})
        if key:
            return key
    return ""


def own_stations(simulation: Mapping[str, Any]) -> set[str]:
    """The crafting stations the hero owns where they stand: a workshop's forge, workbench and table, a house's
    hearth (``crafting.station_here``)."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return set()
    out: set[str] = set()
    if _usable(simulation, WORKSHOP, market)[0]:
        out |= {FORGE, WORKBENCH, TABLE}
    if _usable(simulation, HOUSE, market)[0]:
        out.add(HEARTH)
    from app.apps.rpg.rules.places.rooms import stations_here

    return out | stations_here(simulation, market)


def _only_knows(simulation: Mapping[str, Any], seller: str) -> str:
    """Why the person who keeps ``seller`` (a counter, a holder's account or themself), when they are here, won't let or
    sell it: they take the hero for somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.economy.credit import _present
    from app.apps.rpg.rules.intrigue.gate import only_knows

    keeper = _s(_d(_d(_world(simulation).get("providers")).get(seller)).get("npc_id")) or seller
    return only_knows(simulation, keeper) if keeper in _present(simulation) else ""


def _lodging_here(simulation: Mapping[str, Any], wanted: str = "") -> tuple[str, str]:
    """Someone here who lets rooms: (their provider id, name); the one ``wanted`` (them, or a bed they offer) first."""
    world = _world(simulation)
    location = routines.hero_location(simulation)
    if out_of_use(simulation, location):
        return "", ""
    offers = _d(world.get("offers"))

    def asked(provider_id: str) -> bool:
        return bool(wanted) and (provider_id == wanted or any(_s(_d(offer).get("offer_id")) == wanted
                                                              for offer in _l(offers.get(provider_id))))

    for provider_id, provider in sorted(_d(world.get("providers")).items(), key=lambda row: (not asked(row[0]), row[0])):
        provider = _d(provider)
        if _s(provider.get("location_id")) == location and "lodging" in _l(provider.get("service_kinds")):
            return provider_id, _s(provider.get("provider_name")) or provider_id
    return "", ""


def act(simulation: Mapping[str, Any], action: str, *, target_id: str = "", money: str = "",
        quantity: int | None = None, everything: bool = False, lots: Any = ()) -> Outcome:
    """The ``own`` mechanic. ``lots``: where in town a building bought can stand (``places/plots.Lots``)."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return Outcome(lines=["There is no property or trade to buy into here."], refused=True)
    if action in ("stake", "cash_stake"):
        return _stake(simulation, target_id, money) if action == "stake" else _cash_stake(simulation, target_id)
    if action in ("rent_room", "rent_house"):
        return _rent(simulation, market, ROOM if action == "rent_room" else HOUSE, target_id, weeks=quantity or 1)
    if action.startswith("buy_"):
        return _buy(simulation, market, action.removeprefix("buy_"), lots, sure=everything)
    if action in ("stock", "margin", "draw"):
        key, row = _held(simulation, STALL, market)
        if not key:
            return Outcome(lines=["You keep no stall here."], refused=True)
        if action == "stock":
            return _stock(simulation, market, key, row, target_id, quantity, everything)
        if action == "margin":
            return _margin(simulation, key, row, quantity)
        return _draw(simulation, key, row)
    if action in ("store", "fetch"):
        return _keep(simulation, action, target_id, quantity, everything)
    if action == "sell" or action.startswith("sell_"):  # a holding sold, or a rented one given up, by its kind
        return _sell(simulation, market, target_id, action.removeprefix("sell").removeprefix("_"), sure=everything)
    return Outcome(lines=["What would you do with property here?"], refused=True)


def _rent(simulation: Mapping[str, Any], market: str, kind: str, wanted: str = "", *, weeks: int = 1) -> Outcome:
    """``weeks``: how many of a room are paid at once, as far as the purse goes."""
    from app.apps.rpg.rules.economy.trade import purse

    if _held(simulation, kind, market, tenure=OWN)[0]:
        return Outcome(lines=[f"You own {NAMES[kind]} here already."], refused=True)
    landlord, landlord_name, rent = "", "the town", price_of(simulation, kind, market, rent=True)
    if kind == ROOM:
        provider_id, landlord_name = _lodging_here(simulation, wanted)
        if not provider_id:
            return Outcome(lines=["No one here lets rooms."], refused=True)
        if stranger := _only_knows(simulation, provider_id):
            return Outcome(lines=[stranger], refused=True)
        landlord = market_trade.payee(simulation, provider_id, _book.households_of(market))
        rent = room_rent(simulation, market, provider_id)
    else:
        landlord = _book.households_of(market)
    if purse(simulation) < rent:
        return Outcome(lines=[f"{NAMES[kind].capitalize()} here is {coins(rent, simulation)} a "
                              f"{'week' if kind == ROOM else 'month'}; you have {coins(purse(simulation), simulation)}."],
                       refused=True)
    period = market_trade.week(simulation) if kind == ROOM else F.MONTH_DAYS
    times = max(1, min(weeks, purse(simulation) // rent)) if kind == ROOM and rent > 0 else 1
    today = market_trade.today(simulation)
    key, row = _held(simulation, kind, market, tenure=RENT)
    holding_id = key or _free_id(simulation, f"holding:{kind}:{market}")
    paid_to = max(_int(row.get("paid_to")), today) + period * times
    record = {**row, "kind": kind, "tenure": RENT, "settlement": market, "state": HELD, "landlord": landlord,
              "rent": rent, "period": period, "paid_to": paid_to, "since": _int(row.get("since")) or today}
    return Outcome([PurseChanged(delta_copper=-rent * times, reason=f"rent: {NAMES[kind]}", counterparty=landlord),
                    HoldingChanged(holding_id=holding_id, record=record)],
                   [f"You {'pay another' if key else 'rent ' + NAMES[kind] + (' for' if times > 1 else ' for a')} "
                    f"{f'{times} weeks' if times > 1 else 'week' if kind == ROOM else 'month'} ({coins(rent * times, simulation)}"
                    + (f", to {landlord_name}" if kind == ROOM else "") + f"); it is yours until day {paid_to + 1}."
                    + (" That is as many weeks as you can afford." if kind == ROOM and times < weeks else "")])


def rent_again(simulation: Mapping[str, Any], holding_id: str) -> Outcome:
    """Another week or month of what the hero rents, paid where they stand, or why it can't be from here."""
    row = _d(holdings(simulation).get(holding_id))
    market = _s(row.get("settlement"))
    if not market_trade.active(simulation) or market_trade.market_here(simulation) != market:
        return Outcome(lines=[f"The rent on {title(simulation, row)} is paid there, not here."], refused=True)
    return _rent(simulation, market, _s(row.get("kind")))


def _business_id(simulation: Mapping[str, Any], market: str) -> str:
    taken = {_s(row.get("business")) for row in holdings(simulation).values()}
    number = 1
    while f"{BUSINESS_PREFIX}{market}:{number}" in taken:
        number += 1
    return f"{BUSINESS_PREFIX}{market}:{number}"


def opened(simulation: Mapping[str, Any], kind: str, market: str, price: int, *, today: int, place_id: str = "",
           rooms: Any = ()) -> list[Any]:
    """A house, stall or workshop that becomes the hero's own, bought or built: its holding, and for a stall its
    business (a retail holder the hero owns, Q-234). ``place_id``: the building it is, when it has one, and the
    ``rooms`` it has (``places/rooms.py``)."""
    holding_id = _free_id(simulation, f"holding:{kind}:{market}:{today}")
    record: dict[str, Any] = {"kind": kind, "tenure": OWN, "settlement": market, "state": HELD, "price": price,
                              "upkeep": max(1, F.share(price, F.UPKEEP_WEEK_K)), "upkeep_to": today, "arrears": 0,
                              "since": today, **({"place_id": place_id} if place_id else {}),
                              **({"rooms": list(rooms)} if rooms else {})}
    if kind != STALL:
        return [HoldingChanged(holding_id=holding_id, record=record)]
    business = _business_id(simulation, market)
    profile = business_profile(simulation, market, holding_id, [], F.MARGIN_K)
    return [HolderOpened(holder_id=business, holder={"profile": profile, _book.COUNTS: {}}),
            HoldingChanged(holding_id=holding_id, record={**record, "business": business, "drawn_sold": {}})]


def _buy(simulation: Mapping[str, Any], market: str, kind: str, lots: Any = (), *, sure: bool = False) -> Outcome:
    """A house, stall or workshop bought: an empty building of that kind here before a new one, less what it takes to
    mend it, which the hero is told of first (building-and-places.md, 9.2)."""
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.places import bought
    from app.apps.rpg.rules.places.plots import being_built

    if kind not in (HOUSE, STALL, WORKSHOP):
        return Outcome(lines=["What would you buy: a house, a stall or a workshop?"], refused=True)
    if _held(simulation, kind, market, tenure=OWN)[0]:
        return Outcome(lines=[f"You own {NAMES[kind]} here already."], refused=True)
    if being_built(simulation, kind, market):
        return Outcome(lines=[f"You are having {NAMES[kind]} built here already."], refused=True)
    full = price_of(simulation, kind, market)
    place, rooms, before, after = bought.place_for(simulation, kind, market, lots)
    price = max(1, full - bought.repair_cost(simulation, place)) if place and not before else full
    if purse(simulation) < price:
        return Outcome(lines=[f"{NAMES[kind].capitalize()} here costs {coins(price, simulation)}; you have "
                              f"{coins(purse(simulation), simulation)}."], refused=True)
    asked, cards = ("", ()) if sure or before else bought.asked_to_buy(simulation, kind, place, price)
    if asked:
        return Outcome(lines=[asked], refused=True, cards=cards)
    changes = [PurseChanged(delta_copper=-price, reason=f"bought {NAMES[kind]}",
                            counterparty=_book.households_of(market)), *before,
               *opened(simulation, kind, market, full, today=market_trade.today(simulation), place_id=place, rooms=rooms),
               *after]
    upkeep = next(_int(change.record.get("upkeep")) for change in changes if isinstance(change, HoldingChanged))
    said = {HOUSE: "a place to sleep, cook and keep your things", STALL: "stock it with trade goods and it sells",
            WORKSHOP: "a forge, workbench and table of your own"}[kind]
    return Outcome(changes, [f"You buy {NAMES[kind]} in {market_trade.market_name(simulation, market)} for "
                             f"{coins(price, simulation)}: {said}. Its upkeep is {coins(upkeep, simulation)} "
                             f"a week."])


def business_profile(simulation: Mapping[str, Any], market: str, holding_id: str, deals: list[str],
                     margin_k: int) -> dict[str, Any]:
    """A business's holder profile: a retail holder of the hero's (owner ``hero``: no owner draws from it) that keeps
    no share to restock (only the hero stocks it), and pays a hand's wage and its upkeep a day."""
    upkeep_week = max(1, F.share(price_of(simulation, STALL, market), F.UPKEEP_WEEK_K))
    return {"kind": "retail", "settlement": market, "owner": _book.HERO, "business": holding_id,
            "deals": sorted(set(deals)), "share": {}, "margin_k": margin_k, "working": 0,
            "wage": day_wage(simulation, market), "upkeep_day": max(1, upkeep_week // market_trade.week(simulation))}


def own_profile(simulation: Mapping[str, Any], business: str) -> dict[str, Any]:
    """A business's profile as its book keeps it, its place shut or not (building-and-places.md, 3.3)."""
    book = market_trade.book_of(simulation)
    return (_d(_book.record(book, business).get("profile"))
            or quotes.profile(market_trade.model_of(simulation), book, business))


def closed_profile(simulation: Mapping[str, Any], row: Mapping[str, Any], *, owner: str = "") -> dict[str, Any] | None:
    """A business's profile once its stall is no longer the hero's: no wage or upkeep; what stock it has left it sells
    off for ``owner`` (its draws go to them), or, with no owner, it sells nothing more. ``None`` for a holding that is
    not a business."""
    business = _s(row.get("business"))
    if not business:
        return None
    return {**own_profile(simulation, business), "owner": owner, "wage": 0, "upkeep_day": 0, "closed": True,
            **({} if owner else {"deals": []})}


def ended(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], state: str, *, owner: str = "",
          spent: dict[str, int] | None = None) -> list[Any]:
    """The one way a holding of the hero's ends, whoever ends it: sold, given up, taken for what is owed on it
    (``owner`` has it and its business from then on), or its building taken down (building-and-places.md, 9.2). The works
    on its building end or pass on with it; ``spent`` is what the book's holders paid already in the same go."""
    from app.apps.rpg.rules.places.bought import on_ended

    return [HoldingChanged(holding_id=key, record={**row, "state": state, **({"seized_by": owner} if owner else {})},
                           profile=closed_profile(simulation, row, owner=owner)), *on_ended(simulation, row, spent)]


def _stock(simulation: Mapping[str, Any], market: str, key: str, row: dict[str, Any], target_id: str,
           quantity: int | None, everything: bool) -> Outcome:
    goods = _d(market_trade.model_of(simulation).get("goods"))
    items = [_d(item) for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
                                     .get("items"))]
    item = next((item for item in items if target_id in (_s(item.get("item_id")), _s(item.get("id")),
                                                          definition_id_of(item))), None)
    if item is None or definition_id_of(item) not in goods:
        return Outcome(lines=["Stock it with what? Trade goods you carry can be sold there."], refused=True)
    definition = definition_id_of(item)
    have = max(1, _int(item.get("qty") or item.get("quantity")))
    units = have if everything or not quantity else min(quantity, have)
    business = _s(row.get("business"))
    profile = own_profile(simulation, business)
    deals = [*_l(profile.get("deals")), definition]
    name = _s(item.get("name")) or definition
    return Outcome([ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=units,
                                definition_id=definition),
                    MarketGoodsMoved(moves=[{"holder": business, "market": market, "definition": definition,
                                             "delta": units}]),
                    HoldingChanged(holding_id=key, record=row,
                                   profile={**profile, "deals": sorted({_s(deal) for deal in deals})})],
                   [f"You stock your stall with {units} × {name}; it sells at the market's price and "
                    f"{_int(profile.get('margin_k')) // 10}% over."])


def _margin(simulation: Mapping[str, Any], key: str, row: dict[str, Any], quantity: int | None) -> Outcome:
    if quantity is None:
        return Outcome(lines=["What margin would you sell at, from 0 to 40%?"], refused=True)
    margin = max(0, min(F.MARGIN_MOST_K, quantity * 10))
    profile = own_profile(simulation, _s(row.get("business")))
    return Outcome([HoldingChanged(holding_id=key, record=row, profile={**profile, "margin_k": margin})],
                   [f"Your stall now sells at {margin // 10}% over the market's price."])


def sold_since(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, int]:
    """What a business sold since its last draw (Q-234): the holder's running tally less the last draw's."""
    record = _book.record(market_trade.book_of(simulation), _s(row.get("business")))
    drawn = _d(row.get("drawn_sold"))
    return {key: _int(count) - _int(drawn.get(key)) for key, count in sorted(_d(record.get("sold")).items())
            if _int(count) > _int(drawn.get(key))}


def business_owes(book: Mapping[str, Any], business: str) -> int:
    """What a business owes for its hand's wage and its upkeep that its coin did not cover (``world.business_costs``):
    its owner answers for it."""
    record = _book.record(book, business)
    return _int(record.get("wage_owed")) + _int(record.get("upkeep_owed"))


def _seize_business(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], spent: dict[str, int]) -> list[Any]:
    """A business the council takes for its upkeep: its coin pays what it owes (its hand's wage to the households,
    then the upkeep to the treasury), and the treasury owns it from then on, its stock sold off and drawn to it."""
    book = market_trade.book_of(simulation)
    business, settlement = _s(row.get("business")), _s(row.get("settlement"))
    treasury = _book.treasury_of(settlement)
    payee = treasury if _book.part_of(book, treasury) else _book.households_of(settlement)
    record = _book.record(book, business)
    cash, settled = _book.cash_of(book, business), []
    for field, to in (("wage_owed", _book.households_of(settlement)), ("upkeep_owed", payee)):
        paid = min(cash, _int(record.get(field)))
        if paid > 0:
            settled.append({"from": business, "to": to, "amount": paid,
                            "why": f"a stall's {field.removesuffix('_owed')} owed"})
            cash -= paid
    return ([MarketGoodsMoved(transfers=settled)] if settled else []) + [
        *ended(simulation, key, row, SEIZED, owner=payee, spent=spent)]


def _draw(simulation: Mapping[str, Any], key: str, row: dict[str, Any]) -> Outcome:
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    business = _s(row.get("business"))
    cash = max(0, _book.cash_of(book, business) - business_owes(book, business))  # what it owes stays to pay it
    sold = sold_since(simulation, row)
    told = ", ".join(f"{count} × {good_name(_world(simulation), model, definition)}" for definition, count in sold.items())
    stock = sum(_int(count) for count in _d(_d(_book.record(book, business).get(_book.COUNTS))
                                            .get(_s(row.get("settlement")))).values())
    report = (f"Since you last drew, it sold {told}" if told else "It has sold nothing since you last drew") + (
        f"; {stock} units are left on it." if stock else "; it stands empty.")
    if cash <= 0:
        return Outcome([HoldingChanged(holding_id=key, record={**row, "drawn_sold": dict(_d(_book.record(
            book, business).get("sold")))})] if sold else [], [f"Your stall holds no takings. {report}"])
    return Outcome([PurseChanged(delta_copper=cash, reason="a stall's takings drawn", counterparty=business),
                    HoldingChanged(holding_id=key, record={**row, "drawn_sold": dict(_d(_book.record(
                        book, business).get("sold")))})],
                   [f"You draw {coins(cash, simulation)} from your stall. {report}"])


def _keep(simulation: Mapping[str, Any], action: str, target_id: str, quantity: int | None,
          everything: bool) -> Outcome:
    """Things kept at a room or house here (``ItemDropped`` and ``ItemPickedUp`` at the holding: a floor of its own)."""
    place = keeps_here(simulation)
    if action == "store":
        if not place:
            return Outcome(lines=["You have no room or house here to keep things in."], refused=True)
        items = [_d(item) for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
                                         .get("items"))]
        item = next((item for item in items if target_id in (_s(item.get("item_id")), _s(item.get("id")))), None)
        if item is None:
            return Outcome(lines=["Keep what? Name something you carry."], refused=True)
        have = max(1, _int(item.get("qty") or item.get("quantity")))
        units = have if everything or not quantity else min(quantity, have)
        return Outcome([ItemDropped(item_id=_s(item.get("item_id") or item.get("id")), quantity=units,
                                    location_id=place)],
                       [f"You leave {units} × {_s(item.get('name'))} at {title(simulation, holdings(simulation)[place])}."])
    # things left at a room or house here are fetched whatever became of it since (a room let out, a house sold)
    market = market_trade.market_here(simulation)

    floors = shown_ground(simulation)  # nothing that lies in a part of the place the hero hasn't been through
    places = [key for key, row in sorted(holdings(simulation).items())
              if _s(row.get("settlement")) == market and _s(row.get("kind")) in (HOUSE, ROOM) and _l(floors.get(key))]
    if place in places:
        places.remove(place)
        places.insert(0, place)
    if not places:
        return Outcome(lines=["You keep nothing there." if place else "You have no room or house here to keep things in."],
                       refused=True)

    changes: list[Any] = []
    taken: list[str] = []
    stays: list[str] = []  # what there is no room for (professions.md, 8.4), each row asked after the ones before it
    bulk = 0
    for key in places:
        for item in (_d(item) for item in _l(floors.get(key))):
            if target_id and target_id not in (_s(item.get("item_id")), _s(item.get("id"))):
                continue
            there = max(1, _int(item.get("qty") or item.get("quantity")))
            units = carrying.fits(simulation, item, there, taken=bulk)
            if units < there:
                stays.append(f"{there - units} × {_s(item.get('name'))}")
            if not units:
                continue
            bulk += units * carrying.item_bulk(simulation, item)
            changes.append(ItemPickedUp(item_id=_s(item.get("item_id") or item.get("id")), quantity=units,
                                        location_id=key))
            taken.append(_s(item.get("name")) if units == there else f"{units} × {_s(item.get('name'))}")
        left = f"You have no room for {', '.join(stays)}, which stays where it is." if stays else ""
        if changes:
            return Outcome(changes, [f"You take {', '.join(taken)} from {title(simulation, holdings(simulation)[key])}.",
                                     *([left] if left else [])])
    if stays:  # none of the houses here has a thing there is room for
        return Outcome(lines=[left], refused=True)
    return Outcome(lines=["You keep nothing there by that name."], refused=True)


def settled(simulation: Mapping[str, Any], row: Mapping[str, Any], spent: dict[str, int]) -> tuple[list[Any], int, int]:
    """What a holding's business has when the hero ends it, by a sale or with its building (building-and-places.md, 9.4):
    what it owes is paid from its takings, the rest of them comes to the hero, and its stock goes to the market's sellers
    at its bid. The changes, the coin that comes, and what the hero pays of its debts past its takings. ``spent`` is what
    the book's holders, and the hero, paid already in the same go; what they pay here is added to it."""
    from app.apps.rpg.rules.economy.trade import purse

    model, book, market = market_trade.model_of(simulation), market_trade.book_of(simulation), _s(row.get("settlement"))
    changes: list[Any] = []
    takings = 0
    still_owed: list[tuple[str, int, str]] = []  # what the stall owes past its takings: the owner pays it
    business = _s(row.get("business"))
    if business:
        takings = _book.cash_of(book, business)
        record = _book.record(book, business)
        debts = []  # its hand's wage and its upkeep still owed, paid from its takings first
        for field, payee in (("wage_owed", _book.households_of(market)), ("upkeep_owed", _book.treasury_of(market))):
            payee = payee if _book.part_of(book, payee) else _book.households_of(market)
            owed = _int(record.get(field))
            paid = min(takings, owed)
            if paid > 0:
                debts.append({"from": business, "to": payee, "amount": paid,
                              "why": f"a stall's {field.removesuffix('_owed')} owed"})
                takings -= paid
            if owed > paid:
                still_owed.append((payee, owed - paid, field.removesuffix("_owed")))
        if debts:
            changes.append(MarketGoodsMoved(transfers=debts))
        if takings:
            changes.append(PurseChanged(delta_copper=takings, reason="a stall's takings drawn", counterparty=business))
        for definition, count in sorted(_d(_d(_book.record(book, business).get(_book.COUNTS)).get(market)).items()):
            units = _int(count)
            if units <= 0:
                continue
            buyers = [holder for holder in quotes.retail_holders(model, market, definition) if holder != business]
            buyer = max(buyers, key=lambda holder: (_book.cash_of(book, holder) - spent.get(holder, 0), holder),
                        default="")
            cash = _book.cash_of(book, buyer) - spent.get(buyer, 0) if buyer else 0
            # the stall's stock is in the market's supply already: its own units are priced as they join a buyer's
            own = -units if business in quotes.sellers(model, book, market, definition) else 0
            sold = quotes.most_within(lambda n: quotes.hero_sells(model, book, market, definition, n, own), units, cash)
            worth = quotes.hero_sells(model, book, market, definition, sold, own) if sold else 0
            moves = [{"holder": business, "market": market, "definition": definition, "delta": -units}]
            if sold:
                moves.append({"holder": buyer, "market": market, "definition": definition, "delta": sold})
            changes.append(MarketGoodsMoved(moves=moves))
            if worth > 0:
                spent[buyer] = spent.get(buyer, 0) + worth
                changes.append(PurseChanged(delta_copper=worth, reason="a stall's stock sold", counterparty=buyer))
                takings += worth
            if units > sold:  # what no one here can pay for comes back to the pack
                group = _s(_d(_d(model.get("goods")).get(definition)).get("group"))
                back = make(simulation, definition, quantity=units - sold,
                            fallback={**(derived_good(group) if group else {}), "type": "goods",
                                      "name": good_name(_world(simulation), model, definition)})
                if back is not None:
                    changes.append(back)
    left = purse(simulation) - spent.get(_book.HERO, 0) + takings  # the purse once this is in
    owed_paid = 0
    for payee, owed, what in still_owed:
        paid = min(left, owed)
        if paid > 0:
            changes.append(PurseChanged(delta_copper=-paid, reason=f"a stall's {what} owed", counterparty=payee))
            left -= paid
            owed_paid += paid
    spent[_book.HERO] = spent.get(_book.HERO, 0) + owed_paid - takings
    return changes, takings, owed_paid


def _sell(simulation: Mapping[str, Any], market: str, target_id: str, kind: str = "", *, sure: bool = False) -> Outcome:
    """A holding here given up (a rented one, no refund) or sold back to the households (``SELL_BACK_K`` of its price less
    what it takes to mend it, as far as they can pay); a stall's stock goes to the market's sellers at its bid and its
    takings to the hero."""
    held = [(key, row) for key, row in sorted(holdings(simulation).items())
            if _s(row.get("state")) == HELD and _s(row.get("settlement")) == market and _s(row.get("kind")) != STAKE
            and (not kind or _s(row.get("kind")) == kind)]
    # a target names the holding only when it is one (its key or kind); "sell my stall to Bren" aims at a person
    if target_id in {ROOM, HOUSE, STALL, WORKSHOP, *holdings(simulation)}:
        held = [(key, row) for key, row in held if target_id in (key, _s(row.get("kind")))]
    if not held:
        return Outcome(lines=[f"You hold no {kind} here." if kind else "You hold nothing here to sell."], refused=True)
    if len(held) > 1:  # never the first by id: a house is not sold for a stall
        return Outcome(lines=[f"Which: {', '.join(title(simulation, row) for _, row in held)}?"], refused=True)
    key, row = held[0]
    if _s(row.get("tenure")) == RENT:
        return Outcome(ended(simulation, key, row, ENDED),
                       [f"You give up {title(simulation, row)}."])
    from app.apps.rpg.rules.places import bought

    asked, cards = bought.asked_to_sell(simulation, key, row, sure)
    if asked:
        return Outcome(lines=[asked], refused=True, cards=cards)
    book, households = market_trade.book_of(simulation), _book.households_of(market)
    value = min(max(0, F.share(_int(row.get("price")), F.SELL_BACK_K)
                    - bought.repair_cost(simulation, _s(row.get("place_id")))), _book.cash_of(book, households))
    spent: dict[str, int] = {households: value, _book.HERO: -value}  # what each has paid already in this sale
    changes: list[Any] = []
    if value > 0:
        changes.append(PurseChanged(delta_copper=value, reason=f"sold {title(simulation, row)}", counterparty=households))
    settling, takings, owed_paid = settled(simulation, row, spent)
    changes += settling
    closing = ended(simulation, key, row, SOLD, spent=spent)
    changes += closing
    return Outcome(changes, [f"You sell {title(simulation, row)} for {coins(value, simulation)}"
                             + (f", and take {coins(takings, simulation)} from its takings and stock" if takings else "")
                             + (f"; you pay the {coins(owed_paid, simulation)} it owed for its hand and upkeep"
                                if owed_paid else "") + ".", *bought.told(closing, simulation)])


def worth_of(simulation: Mapping[str, Any], holder: str) -> int:
    """A seller's worth: its cash and its stock at its market's reference price (as the world tick counts it,
    ``world.worth``), less what it owes the hero."""
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    market = _s(quotes.profile(model, book, holder).get("settlement"))
    accepted = {_s(definition) for definitions in _d(_d(_d(model.get("settlements")).get(market)).get("accept")).values()
                for definition in _l(definitions)}  # what the market prices; the rest counts nothing, as there
    stock = sum(_int(count) * quotes.reference(model, market, _s(definition),
                                               quotes.held(model, book, market, _s(definition))) // F.K
                for definition, count in sorted(_d(_d(_book.record(book, holder).get(_book.COUNTS)).get(market)).items())
                if _int(count) > 0 and _s(definition) in accepted)
    owes = sum(_int(_d(row).get("owed")) for row in _d(book.get(_book.LOANS)).values()
               if _s(_d(row).get("state")) == "open" and _s(_d(row).get("lender")) == _book.HERO
               and _s(_d(row).get("borrower")) == holder)  # the hero's loan to it is not its worth
    return _book.cash_of(book, holder) + stock - owes


def _seller_here(simulation: Mapping[str, Any], target_id: str) -> tuple[str, str]:
    """A seller here the line names (a person present, or a provider whose keeper is present or, keeperless, which
    stands where the hero does): (its account, its name)."""
    from app.apps.rpg.rules.economy.credit import _present

    world = _world(simulation)
    providers = _d(world.get("providers"))
    book = market_trade.book_of(simulation)
    here = set(_present(simulation))
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    for provider_id, provider in sorted(providers.items()):
        provider = _d(provider)
        keeper = _s(provider.get("npc_id"))
        if target_id in (provider_id, keeper):
            if not (keeper in here if keeper else _s(provider.get("location_id")) == location):
                continue
            account = market_trade.payee(simulation, provider_id, "")
            if account and _book.part_of(book, account) == _book.HOLDERS:
                return account, _s(provider.get("provider_name")) or provider_id
    if target_id in here and _book.part_of(book, target_id) == _book.HOLDERS:
        return target_id, _s(_d(_d(world.get("npcs")).get(target_id)).get("name")) or target_id
    return "", ""


def _stake(simulation: Mapping[str, Any], target_id: str, money: str) -> Outcome:
    from app.apps.rpg.rules.economy.trade import purse

    holder, name = _seller_here(simulation, target_id)
    if not holder or holder.startswith(BUSINESS_PREFIX):
        return Outcome(lines=["Take a stake in whom? Name a seller here."], refused=True)
    if stranger := _only_knows(simulation, target_id):
        return Outcome(lines=[stranger], refused=True)
    amount = sum(read(_world(simulation), money)) if money else 0
    if amount <= 0:
        return Outcome(lines=[f"How much would you put into {name}?"], refused=True)
    if amount > purse(simulation):
        return Outcome(lines=[f"You don't have {coins(amount, simulation)}."], refused=True)
    share_m = amount * F.K * F.K // max(1, worth_of(simulation, holder) + amount)  # millionths of its worth
    today = market_trade.today(simulation)
    holding_id = _free_id(simulation, f"holding:stake:{holder}:{today}")
    contract = _free_id(simulation, f"contract:stake:{holder}:{today}")
    settlement = _s(quotes.profile(market_trade.model_of(simulation), market_trade.book_of(simulation), holder)
                    .get("settlement"))
    record = {"kind": STAKE, "tenure": OWN, "settlement": settlement, "state": HELD, "seller": holder,
              "seller_name": name, "stake": amount, "share_m": share_m, "contract": contract, "since": today}
    return Outcome([PurseChanged(delta_copper=-amount, reason=f"a stake in {name}", counterparty=holder),
                    ContractTaken(contract_id=contract, record={"kind": STAKE, "owner": holder, "holding": holding_id,
                                                                "capital": amount, "share_m": share_m, "day": today}),
                    HoldingChanged(holding_id=holding_id, record=record)],
                   [f"You put {coins(amount, simulation)} into {name}'s trade, a share of {share_m / 10_000:.1f}% of "
                    f"it: each day it pays you that share of what it makes over its working coin, and a loss comes "
                    f"out of your stake."])


def stake_value(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[int, int]:
    """A stake's (dividends waiting, principal as it stands): its share of the seller's worth, at most what was put
    in (the profit came as dividends)."""
    book = market_trade.book_of(simulation)
    share = worth_of(simulation, _s(row.get("seller"))) * _int(row.get("share_m")) // (F.K * F.K)
    return _book.cash_of(book, _s(row.get("contract"))), min(_int(row.get("stake")), share)


def _cash_stake(simulation: Mapping[str, Any], target_id: str) -> Outcome:
    # the stake the line names, by its seller wherever they are (a stake is cashed through the seller's books): any
    # account the name stands for (a keeper of stalls in two towns is both)
    named = {target_id} if target_id else set()
    for provider_id, provider in sorted(_d(_world(simulation).get("providers")).items()):
        if target_id and target_id in (provider_id, _s(_d(provider).get("npc_id"))):
            named.add(market_trade.payee(simulation, provider_id, ""))
    stakes = [(key, row) for key, row in sorted(holdings(simulation).items())
              if _s(row.get("kind")) == STAKE and _s(row.get("state")) == HELD
              and (not named or named & {_s(row.get("seller")), key})]
    if not stakes:
        return Outcome(lines=["You hold no stake in that seller." if target_id else "You hold no stake to cash."],
                       refused=True)
    if not target_id and len({_s(row.get("seller")) for _, row in stakes}) > 1:  # the one whose seller is here
        from app.apps.rpg.rules.economy.credit import _present

        here = {_seller_here(simulation, who)[0] for who in
                [*_present(simulation), *sorted(_d(_world(simulation).get("providers")))]} - {""}
        stakes = [(key, row) for key, row in stakes if _s(row.get("seller")) in here] or stakes
    if len({_s(row.get("seller")) for _, row in stakes}) > 1:  # never the first by id
        return Outcome(lines=[f"Cash which: {', '.join(title(simulation, row) for _, row in stakes)}? Name its "
                              "seller, or ask where they are."], refused=True)
    key, row = stakes[0]
    seller, contract = _s(row.get("seller")), _s(row.get("contract"))
    if stranger := _only_knows(simulation, target_id or seller):
        return Outcome(lines=[stranger], refused=True)
    dividends, principal = stake_value(simulation, row)
    principal = min(principal, _book.cash_of(market_trade.book_of(simulation), seller))
    changes: list[Any] = []
    if dividends:
        changes.append(PurseChanged(delta_copper=dividends, reason="a stake's dividends", counterparty=contract))
    if principal:
        changes.append(PurseChanged(delta_copper=principal, reason="a stake cashed", counterparty=seller))
    changes += [ContractSettled(contract_id=contract, outcome="delivered"),
                HoldingChanged(holding_id=key, record={**row, "state": SOLD, "cashed": dividends + principal})]
    gain = dividends + principal - _int(row.get("stake"))
    return Outcome(changes, [f"You cash {title(simulation, row)} for {coins(dividends + principal, simulation)} ("
                             + (f"{coins(gain, simulation)} more than you put in" if gain > 0 else
                                f"{coins(-gain, simulation)} less than you put in" if gain < 0 else "what you put in")
                             + ")."])


# -- the turn's consequences ------------------------------------------------------------------------------------------
def rent_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """What another week or month of a rented holding costs."""
    kind = _s(row.get("kind"))
    return _int(row.get("rent")) if kind == ROOM else price_of(simulation, kind, _s(row.get("settlement")), rent=True)


def holdings_due(simulation: Mapping[str, Any], *, today: int, until: int) -> int:
    """What the hero's holdings will ask of the purse by ``until``, in copper: a rent that runs out, a stall's costs its
    own coin doesn't cover (what it may yet take in isn't counted), and upkeep, as ``property_turn`` takes them."""
    if not market_trade.active(simulation):
        return 0
    book, week = market_trade.book_of(simulation), market_trade.week(simulation)
    due = 0
    for row in holdings(simulation).values():
        if _s(row.get("state")) != HELD or _s(row.get("kind")) == STAKE:
            continue
        if _s(row.get("tenure")) == RENT:
            if _int(row.get("paid_to")) <= until:
                due += rent_of(simulation, row)
        elif business := _s(row.get("business")):
            costs = own_profile(simulation, business)
            a_day = _int(costs.get("wage")) + _int(costs.get("upkeep_day"))
            due += max(0, business_owes(book, business) + a_day * max(0, until - today) - _book.cash_of(book, business))
        elif not (_s(row.get("place_id")) and out_of_use(simulation, _s(row.get("place_id")))):
            weeks = (until - _int(row.get("upkeep_to"))) // week
            due += weeks * _int(row.get("upkeep")) + _int(row.get("arrears")) if weeks > 0 else 0
    return due


def property_turn(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """Rent run out, upkeep paid or owed, and a place taken for four weeks' unpaid upkeep (the turn's consequences)."""
    from app.apps.rpg.rules.economy.trade import purse

    if not market_trade.active(simulation):
        return [], []
    from app.apps.rpg.rules.places.bought import told

    today = market_trade.today(simulation)
    book = market_trade.book_of(simulation)
    money = purse(simulation)
    spent: dict[str, int] = {}
    changes: list[Any] = []
    lines: list[str] = []
    for key, row in sorted(holdings(simulation).items()):
        if _s(row.get("state")) != HELD or _s(row.get("kind")) == STAKE:
            continue
        if _s(row.get("tenure")) == RENT:
            if today >= _int(row.get("paid_to")):
                changes += ended(simulation, key, row, ENDED)
                lines.append(f"The rent on {title(simulation, row)} has run out; it is no longer yours."
                             + left_there(simulation, key))
            continue
        business = _s(row.get("business"))
        if business:  # a business pays its own costs each day (world.py); what it can't, its owner covers
            cash = _book.cash_of(book, business)
            short = business_owes(book, business) - cash
            if short <= 0:
                continue
            pay = min(short, money)
            # its coin goes to its hand's wage first (world.business_costs): the upkeep is what is left uncovered,
            # and only upkeep unpaid four weeks loses it (a wage owed is settled when it is sold)
            record = _book.record(book, business)
            upkeep_left = _int(record.get("upkeep_owed")) - max(0, cash + pay - _int(record.get("wage_owed")))
            upkeep_day = _int(own_profile(simulation, business).get("upkeep_day"))
            if upkeep_left >= F.ARREARS_WEEKS * market_trade.week(simulation) * max(1, upkeep_day):
                taken = _seize_business(simulation, key, row, spent)
                changes += taken
                lines += [f"The council takes {title(simulation, row)}, with its stock and takings: its upkeep is "
                          f"{F.ARREARS_WEEKS} weeks unpaid.", *told(taken, simulation)]
                continue
            money -= pay
            if pay:
                changes.append(PurseChanged(delta_copper=-pay, reason=f"covering {title(simulation, row)}'s costs",
                                            counterparty=business))
                lines.append(f"You put {coins(pay, simulation)} into {title(simulation, row)} for its hand and upkeep.")
            continue
        weeks = (today - _int(row.get("upkeep_to"))) // market_trade.week(simulation)
        if weeks <= 0:
            continue
        paid_to = _int(row.get("upkeep_to")) + weeks * market_trade.week(simulation)
        if _s(row.get("place_id")) and out_of_use(simulation, _s(row.get("place_id"))):  # nothing to keep up meanwhile
            changes.append(HoldingChanged(holding_id=key, record={**row, "upkeep_to": paid_to}))
            continue
        due = weeks * _int(row.get("upkeep")) + _int(row.get("arrears"))
        pay = min(due, money)
        money -= pay
        settlement = _s(row.get("settlement"))
        treasury = _book.treasury_of(settlement)
        payee = treasury if _book.part_of(book, treasury) else _book.households_of(settlement)
        if pay:
            changes.append(PurseChanged(delta_copper=-pay, reason=f"upkeep: {title(simulation, row)}",
                                        counterparty=payee))
        arrears = due - pay
        record = {**row, "upkeep_to": paid_to, "arrears": arrears}
        if arrears >= F.ARREARS_WEEKS * _int(row.get("upkeep")):  # (not a business: it pays its own upkeep)
            taken = ended(simulation, key, record, SEIZED, owner=payee, spent=spent)
            changes += taken
            lines += [f"The council takes {title(simulation, row)}: its upkeep is {F.ARREARS_WEEKS} weeks unpaid.",
                      *told(taken, simulation)]
            continue
        if arrears:
            lines.append(f"You owe {coins(arrears, simulation)} in upkeep on {title(simulation, row)}.")
        changes.append(HoldingChanged(holding_id=key, record=record))
    return changes, lines


def for_sale_here(simulation: Mapping[str, Any]) -> list[str]:
    """What a house, a stall and a workshop would cost where the hero stands, with their upkeep, and the rent of a room
    or a house. No seller lists them (they are the settlement's), so they were bought without a price ever told."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return ["There is no property to be had here: it is bought in a settlement with a market."]
    use = {HOUSE: "to sleep, cook and keep things in", STALL: "to stock with trade goods, which it sells for you",
           WORKSHOP: "with a forge, a workbench and a table"}
    rows = []
    for kind in (STALL, HOUSE, WORKSHOP):
        price = price_of(simulation, kind, market)
        upkeep = max(1, F.share(price, F.UPKEEP_WEEK_K))
        rows.append(f"{NAMES[kind]} {use[kind]}, {coins(price, simulation)} and {coins(upkeep, simulation)} a week in upkeep"
                    + (" (you own one)" if _held(simulation, kind, market, tenure=OWN)[0] else ""))
    where = market_trade.market_name(simulation, market)
    rent = [f"a house for {coins(price_of(simulation, HOUSE, market, rent=True), simulation)} a month"]
    if keeper := _lodging_here(simulation)[0]:
        rent.insert(0, f"a room for {coins(room_rent(simulation, market, keeper), simulation)} a week")
    return [f"To buy in {where}: {'; '.join(rows)}. To rent: {'; '.join(rent)}."]


def _goods_name(simulation: Mapping[str, Any], definition: str) -> str:
    row = _d(_d(market_trade.model_of(simulation).get("goods")).get(definition))
    return _s(row.get("name")) or definition.rpartition(":")[2].replace("_", " ").replace("-", " ")


def _kept_going(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What a place owned costs, and for a stall what is on it and in its till."""
    said = f"upkeep {coins(_int(row.get('upkeep')), simulation)} a week"
    if owed := _int(row.get("arrears")):
        said += f", {coins(owed, simulation)} of it owed"
    business = _s(row.get("business"))
    if not business:
        return said
    book = market_trade.book_of(simulation)
    counts = _d(_d(_book.record(book, business).get(_book.COUNTS)).get(_s(row.get("settlement"))))
    stock = ", ".join(f"{_int(count)} {_goods_name(simulation, key)}" for key, count in sorted(counts.items())
                      if _int(count) > 0)
    sold = ", ".join(f"{count} {_goods_name(simulation, key)}" for key, count in sold_since(simulation, row).items())
    margin = _int(quotes.profile(market_trade.model_of(simulation), book, business).get("margin_k")) // 10
    return (f"{said} and a hand's wage while it has stock, both from its takings; stocked with {stock or 'nothing'}, sold "
            f"at {margin}% over the market's price; it has sold {sold or 'nothing'} since you last drew; "
            f"{coins(_book.cash_of(book, business), simulation)} in its till")


def left_there(simulation: Mapping[str, Any], key: str) -> str:
    """What the hero left in a place whose rent has run out, and how they come by it: "" for nothing."""
    names = [_s(row.get("name")) for row in _kept(simulation, key) if _s(row.get("name"))]
    return f" {sentence(listed(names))} {'is' if len(names) == 1 else 'are'} still there for you to fetch." if names else ""


def _kept(simulation: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_d(simulation.get("world_items")).get("by_location")).get(key))]


def holdings_told(simulation: Mapping[str, Any]) -> list[str]:
    """The hero's holdings, as the status card tells them, with what is kept in them."""
    out = []
    for key, row in holdings(simulation).items():
        if _s(row.get("state")) == ENDED and _s(row.get("tenure")) == RENT and _kept(simulation, key):
            out.append(f"The rent on {title(simulation, row)} ran out on day {_int(row.get('paid_to')) + 1}."
                       + left_there(simulation, key))
        if _s(row.get("state")) != HELD:
            continue
        if _s(row.get("kind")) == STAKE:
            out.append(f"{sentence(title(simulation, row))}: worth {coins(sum(stake_value(simulation, row)), simulation)} "
                       f"(you put in {coins(_int(row.get('stake')), simulation)}).")
        elif _s(row.get("tenure")) == RENT:
            out.append(f"{sentence(title(simulation, row))}, rented until day {_int(row.get('paid_to')) + 1}.")
        else:
            out.append(f"{sentence(title(simulation, row))}, owned: {_kept_going(simulation, row)}.")
    return out


__all__ = ["ACTIONS", "BUSINESS_PREFIX", "ENDED", "HELD", "HOUSE", "OWN", "RENT", "ROOM", "SEIZED", "SOLD", "STAKE",
           "STALL", "WORKSHOP", "act", "business_profile", "closed_profile", "day_wage",
           "ended", "for_sale_here", "holdings", "holdings_due", "holdings_told", "holding_at", "home_here", "home_place",
           "keeps_here", "opened", "own_profile", "own_stations", "owns", "price_of", "property_turn", "rent_again", "rent_of",
           "settled", "sold_since", "stake_value", "title", "usable", "within", "worth_of"]

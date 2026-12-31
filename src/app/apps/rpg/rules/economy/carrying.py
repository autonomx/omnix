"""Carrying trade goods (docs/rpg/design/world-economy.md, section 20; Q-229).

Trade goods have bulk; everything else the hero carries stays without limit (Q-216). The hero carries 10 bulk by
hand, and more with a pack animal (40) or a cart (150), bought or hired from a village's, a town's or a city's animal
seller (``animals:<settlement>``). Both slow a journey by a share and cost upkeep each day, paid to the market's food
holder where the hero spends the night in a settlement, else to the sink as upkeep on the road. A hired one goes back
when its day is over.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    ItemRemoved, PurseChanged, RideFuelAdded, RideHireExtended, RideMarked, RideMoved, StateChange,
)
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.assignment import named_row
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.markets import HIRED, copper_in, economy_of
from app.apps.rpg.rules.economy.staples import settlements
from app.apps.rpg.rules.economy_figures import HOLDER_PREFIX
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import land_of
from app.apps.rpg.rules.interactions.gear_items import definition as definition_row, definition_id_of
from app.apps.rpg.rules.rides import LEGACY, STOLEN, WITH_PARTY, place_of, rides_with_party, travel_of
HIRED_UNTIL = "hired_until"  # the campaign day a hired carrier is kept through
UPKEEP_ON_THE_ROAD = f"{_book.SINK}upkeep_on_the_road"


def _night(key: Any) -> int:
    """A night ledger key's day (-1 for one that is not a day)."""
    text = _s(key)
    return int(text) if text.isdigit() else -1


def _items(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    player = _d(_sections.player_state_of(simulation))
    return [_d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))]


def _definition(row: Mapping[str, Any]) -> str:
    return definition_id_of(row)


def carrier_of(row: Mapping[str, Any], simulation: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The carrier figures of a pack row (a ride, hired or owned; travel-modes.md, section 3): ``carries`` its cargo,
    ``upkeep`` its feed a day, ``slows_k`` how much it slows a walking party, and its resolved ride; {} for anything
    else. Without the campaign, the legacy carriers' figures."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    ride_id = ride_id_of(row)
    ride = definition_of(simulation, ride_id) if simulation is not None else dict(LEGACY.get(ride_id) or {})
    if not ride:
        return {}
    return {"carries": int(ride.get("cargo") or 0), "upkeep": int(ride.get("feed") or 0),
            "slows_k": max(0, int(ride.get("pace") or F.K) - F.K) if _s(ride.get("role")) in ("pack", "wagon") else 0,
            "ride": ride}


def is_hired(row: Mapping[str, Any]) -> bool:
    return _definition(row).endswith(HIRED)


def good_of(simulation: Mapping[str, Any], definition: str) -> dict[str, Any]:
    """A trade good's ``group``, ``base`` and ``bulk``: the economy's row, else its definition's, for a good of the
    ground that no market of the world trades (professions.md, 8.1); {} for what is not a trade good."""
    good = _d(_d(economy_of(_d(_sections.world_model_of(simulation))).get("goods")).get(definition))
    if good:
        return {"group": _s(good.get("group")), "base": _int(good.get("base")), "bulk": _int(good.get("bulk"))}

    row = definition_row(simulation, definition)
    if _s(_d(row.get("gear")).get("kind")) != "goods":
        return {}
    group = _s(row.get("goods_group"))
    return {"group": group, "base": max(1, copper_in(row.get("price")) or F.BASE.get(group, 1)),
            "bulk": _int(row.get("bulk")) if isinstance(row.get("bulk"), int) else F.BULK.get(group, 1)}


def bulk_of(simulation: Mapping[str, Any], definition: str) -> int:
    """A trade good's bulk per unit: the world's figure, else its group's; 0 for what is not a trade good."""
    return _int(good_of(simulation, definition).get("bulk"))


def _count(row: Mapping[str, Any]) -> int:
    return max(1, _int(row.get("qty") or row.get("quantity")))


def load(simulation: Mapping[str, Any]) -> int:
    """The bulk of the trade goods the hero carries, by their definitions (an old row's snapshot may not say)."""
    return sum(bulk_of(simulation, _definition(row)) * _count(row) for row in _items(simulation))


def goods_carried(simulation: Mapping[str, Any], *, traded: bool = False) -> list[tuple[str, str, int, int]]:
    """The trade goods the hero carries, as (item id, definition, count, worth at base): not quest items; ``traded``:
    only those that a market of the world deals in, for a sale to one."""
    goods = _d(economy_of(_d(_sections.world_model_of(simulation))).get("goods"))
    out = []
    for row in _items(simulation):
        definition = _definition(row)
        if row.get("quest_item") or (traded and definition not in goods):
            continue
        good = good_of(simulation, definition)
        if good:
            out.append((_s(row.get("item_id") or row.get("id")), definition, _count(row), good["base"] * _count(row)))
    return out


def worth(simulation: Mapping[str, Any]) -> int:
    """What the trade goods the hero carries are worth at their base prices (a loaded hero is a target, section 20)."""
    return sum(_int(good_of(simulation, _definition(row)).get("base")) * _count(row) for row in _items(simulation))


def capacity(simulation: Mapping[str, Any], day: int) -> int:
    """How much bulk the hero can carry: by hand, and with each ride with the party (a hired one through its last
    day; travel-modes.md, section 9: a parked ride carries nothing)."""
    return F.HAND_BULK + sum(carrier_of(row, simulation).get("carries", 0)
                             for row in rides_with_party(simulation, day=day))


def room(simulation: Mapping[str, Any], day: int) -> int:
    return max(0, capacity(simulation, day) - load(simulation))


def fits(simulation: Mapping[str, Any], row: Mapping[str, Any], quantity: int, *, taken: int = 0) -> int:
    """How many of ``quantity`` units of a thing the hero has room for (professions.md, 8.4): all of what is no trade
    good, and of a good what the room allows, less the bulk ``taken`` already in the same act."""
    from app.apps.rpg.rules.routines import clock

    bulk = bulk_of(simulation, _definition(row))
    if bulk <= 0:
        return quantity
    return max(0, min(quantity, (room(simulation, clock(simulation) // 1440) - taken) // bulk))


def item_bulk(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """The bulk of one of an item row: 0 for what is no trade good."""
    return bulk_of(simulation, _definition(row))


def no_room(simulation: Mapping[str, Any], row: Mapping[str, Any], *, taken: int = 0) -> str:
    """Why not one unit of a good can be taken up: its bulk and the room there is, less the bulk ``taken`` already."""
    from app.apps.rpg.rules.routines import clock

    left = max(0, room(simulation, clock(simulation) // 1440) - taken)
    return (f"You have no room for the {_s(row.get('name')) or 'goods'}: one is {bulk_of(simulation, _definition(row))} "
            f"bulk, and you can carry {left} more. A pack animal or a cart would carry more.")


def shortage(simulation: Mapping[str, Any], day: int) -> int:
    """How much more bulk the goods carried need than the party can carry (0 when they fit)."""
    return max(0, load(simulation) - capacity(simulation, day))


def pace_k(simulation: Mapping[str, Any]) -> int:
    """The party's walking pace in thousandths with what slows it: the slowest carrier with the party (×1 with
    none)."""
    return F.K + max((carrier_of(row, simulation).get("slows_k", 0) for row in rides_with_party(simulation)),
                     default=0)


def slowed(simulation: Mapping[str, Any], minutes: int) -> int:
    """A journey's minutes with what slows it: the slowest carrier held."""
    share = pace_k(simulation) - F.K
    return minutes if not share or minutes <= 0 else F.half_up(minutes * (F.K + share), F.K)


STORAGE_OWED, UNFED_DAYS, NIGHTS = "storage_owed", "unfed_days", "nights"
ROAD = "road"  # a night spent out of any settlement: on the road, at a site, aboard
NEVER_SHORT = 10**9  # a purse that covers whatever is asked: what a day would take, were it all paid
OWED_BEFORE = "storage owed for your rides"
UNFED_LIMIT = 2  # an owned animal's second unfed day in a row lets it go (travel-modes.md, section 9; Q-328)


def food_holder(simulation: Mapping[str, Any], settlement: str) -> str:
    """The account a night's feed or keep in ``settlement`` is paid to: its market's food holder, else the road's
    sink."""
    holder = f"{HOLDER_PREFIX}{settlement}:food"
    book = _d(_sections.world_economy_of(simulation))
    return holder if settlement and _book.part_of(book, holder) else UPKEEP_ON_THE_ROAD


def _settlement_at(simulation: Mapping[str, Any], place: str) -> str:
    world = _d(_sections.world_model_of(simulation))
    return _s(land_of(_d(_d(world.get("locations")).get(place))).get("settlement"))


def night_place(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> str:
    """Where a ride spent the night of ``day`` (section 9's ledger): its entry, else its place now (with the party,
    where the hero is), as a settlement id or ``road``."""
    noted = _s(_d(row.get(NIGHTS)).get(str(day)))
    if noted:
        return noted
    kind, place = place_of(row)
    where = _s(_d(_sections.player_state_of(simulation)).get("location_id")) if kind == WITH_PARTY else place
    return _settlement_at(simulation, where) or ROAD


def _storage_fee(simulation: Mapping[str, Any], ride: Mapping[str, Any]) -> int:
    kind = _s(ride.get("storage"))
    return 0 if kind in ("", "none") else _int(_d(travel_of(simulation).get("storage_fees")).get(kind))


def keep_due(simulation: Mapping[str, Any], *, today: int, until: int) -> int:
    """What ``daily`` will take for the days after ``today`` to ``until``, in copper, the rides where they are now and
    the purse never short."""
    due = 0
    for day in range(today + 1, until + 1):  # a day at a time: a hired ride asks for its nights until it goes back
        changes, _said = daily(simulation, from_day=day, to_day=day, purse=NEVER_SHORT)
        due -= sum(change.delta_copper for change in changes if isinstance(change, PurseChanged)
                   and (change.reason != OWED_BEFORE or day == today + 1))  # what is owed is paid once
    return due


def daily(simulation: Mapping[str, Any], *, from_day: int, to_day: int, purse: int | None = None
          ) -> tuple[list[StateChange], list[str]]:
    """Each day's feed and keep of the hero's rides, for the days ``from_day`` to ``to_day`` (travel-modes.md,
    section 9), after the hirelings' wages; and the hired ones gone back once their day is over.

    Each day, ride by ride in row-id order: an owned animal's **feed**, paid to the food holder of the settlement it
    spent the night in (the night ledger, else its place now), or to the road's sink; then each ride's **storage** for
    a night in a settlement, by its kind, to the same holder, a debt it owes there paid first. Each is paid in full or
    not at all: unpaid feed is an unfed day (the second in a row lets the animal go); unpaid storage is owed there and
    never lets a ride go. Then **theft** (phase 3, Q-340): an owned ride left away from the party, its night's storage
    not paid, may be stolen (``stolen``). A stolen ride is fed and kept by whoever took it. The ledger's charged days
    are cleared."""
    from app.apps.rpg.rules.economy.trade import coins, purse as purse_of
    from app.apps.rpg.rules.places.rooms import stables
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows

    own_stables = stables(simulation)  # the hero's: their animals and one vehicle a night, for nothing
    changes: list[StateChange] = []
    lines: list[str] = []
    if to_day < from_day:
        return changes, lines
    purse = purse_of(simulation) if purse is None else purse
    paid: dict[tuple[str, str], int] = {}
    rows = ride_rows(simulation)
    camp = _s(_d(_sections.player_state_of(simulation)).get("location_id"))  # where the party sleeps
    tally: dict[str, dict[str, Any]] = {_s(row.get("item_id")): {UNFED_DAYS: _int(row.get(UNFED_DAYS)),
                                       STORAGE_OWED: {_s(key): _int(value)
                                                      for key, value in _d(row.get(STORAGE_OWED)).items()}}
             for row in rows}
    gone: set[str] = set()
    stolen: dict[str, str] = {}  # a ride taken in the night: where it went
    for row in rows:  # a hired ride goes back once its day is over, its debts lapsing
        if is_hired(row) and _int(row.get(HIRED_UNTIL)) < to_day:
            item = _s(row.get("item_id"))
            changes.append(ItemRemoved(item_id=item, quantity=1, definition_id=_definition(row)))
            # A bike left across the city "ticks as it cools against a lamp post" beside the hero: where it was is said.
            where, place = place_of(row)
            places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
            left = "" if where == WITH_PARTY else _s(_d(places.get(place)).get("name"))
            name = _s(row.get("name")).casefold() or "ride"
            lines.append(f"The {name if name.startswith('hired') else f'hired {name}'} goes back to its owner"
                         + (f" from {left}, where you left it." if left else "."))
            gone.add(item)
    for day in range(from_day, to_day + 1):
        for row in rows:  # feed first
            item = _s(row.get("item_id"))
            ride = definition_of(simulation, ride_id_of(row))
            if (item in gone or item in stolen or row.get(STOLEN) is True or is_hired(row)
                    or _s(ride.get("upkeep")) != "feed" or not _int(ride.get("feed"))):
                continue
            fee = _int(ride.get("feed"))
            where = night_place(simulation, row, day)
            if purse >= fee:
                purse -= fee
                key = (food_holder(simulation, "" if where == ROAD else where), "feed for your animals")
                paid[key] = paid.get(key, 0) + fee
                tally[item][UNFED_DAYS] = 0
                continue
            tally[item][UNFED_DAYS] += 1
            if tally[item][UNFED_DAYS] >= UNFED_LIMIT:
                changes.append(ItemRemoved(item_id=item, quantity=1, definition_id=_definition(row)))
                lines.append(f"Your {_s(row.get('name')).casefold() or 'animal'}, unfed two days, is gone.")
                gone.add(item)
        housed: set[str] = set()  # the stables a vehicle stands in tonight
        for row in rows:  # then storage, in the same order
            item = _s(row.get("item_id"))
            if (item in gone or item in stolen or row.get(STOLEN) is True
                    or (is_hired(row) and _int(row.get(HIRED_UNTIL)) < day)):
                continue
            where = night_place(simulation, row, day)
            kept = (place_of(row)[0] != WITH_PARTY and not is_hired(row)  # left away from the party: theft's;
                    and str(day) not in _d(row.get(NIGHTS))  # a night it is noted for, it was out with the party;
                    and not (where == ROAD and place_of(row)[1] == camp))  # nor from the party's own camp (Q-341)
            if where == ROAD:
                if kept:
                    stolen.update(_stolen(simulation, row, day, THEFT_ON_THE_ROAD))
                continue
            owed = tally[item][STORAGE_OWED]
            if owed.get(where) and purse >= owed[where]:  # a debt here first, in full or not at all
                purse -= owed[where]
                key = (food_holder(simulation, where), OWED_BEFORE)
                paid[key] = paid.get(key, 0) + owed.pop(where)
            ride = definition_of(simulation, ride_id_of(row))
            animal = _s(ride.get("upkeep")) == "feed"
            if where in own_stables and (animal or where not in housed):
                housed |= set() if animal else {where}
                continue
            fee = _storage_fee(simulation, ride)
            if fee and purse >= fee:
                purse -= fee
                key = (food_holder(simulation, where), "storage for your rides")
                paid[key] = paid.get(key, 0) + fee
                continue
            if fee:
                owed[where] = owed.get(where, 0) + fee
            if kept:  # storage unpaid, or none: a night in a settlement's open
                stolen.update(_stolen(simulation, row, day, THEFT_IN_A_SETTLEMENT))
    for (account, reason), amount in sorted(paid.items()):
        changes.insert(0, PurseChanged(delta_copper=-amount, reason=reason, counterparty=account))
    for reason in sorted({reason for _, reason in paid}):  # coins gone are said (the Hollowmere playtest: "-3 copper")
        spent = sum(amount for (_, why), amount in paid.items() if why == reason)
        lines.append(f"{reason.capitalize()}: {coins(spent, simulation)}.")
    cleared = [str(day) for day in range(from_day, to_day + 1)]
    for row in rows:
        item = _s(row.get("item_id"))
        if item in gone:
            continue
        if item in stolen:  # moved to the settlement it was taken to, marked; the hero is told which way it went

            changes += [RideMoved(item_id=item, place="parked", place_id=stolen[item]),
                        RideMarked(item_id=item, marks={STOLEN: True})]
            lines.append(_stolen_line(simulation, row, stolen[item]))
        marks = {UNFED_DAYS: tally[item][UNFED_DAYS], STORAGE_OWED: dict(sorted(tally[item][STORAGE_OWED].items()))}
        was = {UNFED_DAYS: _int(row.get(UNFED_DAYS)),
               STORAGE_OWED: {_s(key): _int(value) for key, value in _d(row.get(STORAGE_OWED)).items()}}
        noted = _d(row.get(NIGHTS))  # the nights charged now, and any before them (a journey's first night, begun
        charged = [day for day in sorted(noted, key=_night)  # on a day already charged, is reckoned where it stood)
                   if day in cleared or _night(day) < from_day]
        if marks != was or charged:
            changes.append(RideMarked(item_id=item, marks=marks, cleared=charged))
    return changes, lines


THEFT_ON_THE_ROAD = 50  # per mille a night: a ride left on the road (a wayside spot, a site)
THEFT_IN_A_SETTLEMENT = 10  # in a settlement, its storage unpaid or none


def _stolen(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int, chance: int) -> dict[str, str]:
    """``{row: place}`` when the ride is stolen the night of ``day`` (roll ``ride_theft|<item>|<day>``): taken to a
    settlement of its region, else of the world, other than the one it was left in when there is another, picked by a
    second roll; {} when it is not, or there is nowhere."""
    from app.apps.rpg.rules.fight_core import deterministic_roll

    item = _s(row.get("item_id"))
    if deterministic_roll(f"ride_theft|{item}|{day}", 1, 1000) > chance:
        return {}
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    place = place_of(row)[1]
    spot = wayside_spot(place)
    ends = spot.ends if spot is not None else (place,)
    regions = {_s(_d(locations.get(end)).get("region_id")) for end in ends} - {""}
    towns = settlements(world)
    near = sorted(anchor for town, anchor in towns.items() if _s(_d(locations.get(town) or locations.get(anchor))
                                                                     .get("region_id")) in regions)
    left_in = _settlement_at(simulation, place)
    choices = near or sorted(towns.values())
    choices = [anchor for anchor in choices if anchor != towns.get(left_in)] or choices
    if not choices:
        return {}
    return {item: choices[deterministic_roll(f"ride_theft|{item}|{day}|where", 0, len(choices) - 1)]}


def _stolen_line(simulation: Mapping[str, Any], row: Mapping[str, Any], to: str) -> str:
    locations = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    name = _s(row.get("name")).casefold() or "ride"
    there = _s(_d(locations.get(to)).get("name")) or to
    left = place_of(row)[1]
    at = _s(_d(locations.get(left)).get("name"))
    return (f"Your {name}{f' left at {at}' if at else ''} is stolen in the night; the tracks lead toward {there}.")


def storage_paid(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str
                 ) -> tuple[list[StateChange], list[str], int]:
    """What a ride owes in ``settlement`` paid before it is taken back there (section 9): (changes, lines, the amount
    the purse cannot cover, 0 when paid or nothing owed)."""
    from app.apps.rpg.rules.economy.trade import coins, purse as purse_of

    owed = _int(_d(row.get(STORAGE_OWED)).get(settlement)) if settlement else 0
    if not owed:
        return [], [], 0
    if purse_of(simulation) < owed:
        return [], [], owed
    rest = {_s(key): _int(value) for key, value in _d(row.get(STORAGE_OWED)).items() if _s(key) != settlement}
    return ([PurseChanged(delta_copper=-owed, reason="storage owed for your ride",
                          counterparty=food_holder(simulation, settlement)),
             RideMarked(item_id=_s(row.get("item_id")), marks={STORAGE_OWED: rest})],
            [f"You pay {coins(owed, simulation)} owed for its keep."], 0)


def extend(simulation: Mapping[str, Any], ride_id: str, *, days: int, now: int) -> Any:
    """A hired ride kept ``days`` more days (section 9): its hire for each, paid to its seller's account."""
    from app.apps.rpg.rules.economy.trade import coins, purse as purse_of
    from app.apps.rpg.rules.ride_acts import Done
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows

    hired = [row for row in ride_rows(simulation) if is_hired(row)]
    row = named_row(hired, ride_id) if ride_id else (hired[0] if hired else {})
    if not row:
        return Done(lines=["You have no hired ride to keep longer."], refused=True, minutes=0)
    price = _int(definition_of(simulation, ride_id_of(row)).get("hire")) * days
    if purse_of(simulation) < price:
        return Done(lines=[f"Keeping it {days} more day{'s' if days > 1 else ''} costs {coins(price, simulation)}; "
                           "you cannot pay it."], refused=True, minutes=0)
    seller = market_trade.payee(simulation, _s(row.get("seller")), f"{_book.SINK}trade")
    until = max(_int(row.get(HIRED_UNTIL)), now // 1440) + days
    return Done([*([PurseChanged(delta_copper=-price, reason="a hire kept longer", counterparty=seller)]
                   if price else []),
                 RideHireExtended(item_id=_s(row.get("item_id")), hired_until=until)],
                [f"You keep the {_s(row.get('name')).casefold() or 'ride'} {days} more day{'s' if days > 1 else ''}"
                 f" for {coins(price, simulation)}."], minutes=0)


def handed_back(simulation: Mapping[str, Any], item: Mapping[str, Any], to: str = "") -> tuple[list[StateChange], str, bool] | None:
    """A hired ride given away (section 9): (the changes, the line, whether it is refused), None for what is no hired
    ride. It is its hirer's, so it goes back to them where they are, before its day is over and for no coin back;
    given to anyone else, or anywhere else, it stays the hero's to use and the hirer's to own."""
    if not is_hired(item):
        return None
    from app.apps.rpg.rules.economy.wares import providers_here

    called = _s(item.get("name")).casefold() or "ride"
    called = called if called.startswith("hired") else f"hired {called}"
    seller = _s(item.get("seller"))
    provider = _d(_d(_d(_sections.world_model_of(simulation)).get("providers")).get(seller))
    who = _s(provider.get("provider_name")) or "its owner"
    who = f"the {who[0].lower()}{who[1:]}" if provider.get("stands") is True else who  # a stall, not somebody's name
    here = any(_s(row.get("provider_id")) == seller for row in providers_here(simulation))
    if place_of(item)[0] != WITH_PARTY:
        return [], f"The {called} is not here with you.", True
    if here and to in {"", seller}:
        return ([ItemRemoved(item_id=_s(item.get("item_id")), quantity=1, definition_id=_definition(item))],
                f"You give the {called} back to {who}.", False)
    left = _int(item.get(HIRED_UNTIL)) - market_trade.today(simulation)
    ends = "at the end of today" if left <= 0 else "at the end of tomorrow" if left == 1 else f"in {left} days"
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    where = "" if here else _s(_d(places.get(_s(provider.get("location_id")))).get("name"))
    return [], (f"The {called} is hired, not yours to give. It goes back to {who}{f' at {where}' if where else ''}, "
                f"or by itself when its hire is over, {ends}."), True


TANK_FUEL = "tank_fuel"  # tank fuel in cans, an item of the pack (section 8)


def cans(simulation: Mapping[str, Any]) -> int:
    return sum(max(1, _int(row.get("qty") or row.get("quantity"))) for row in _items(simulation)
               if _definition(row) == TANK_FUEL)


def _filled_at_a_stall(simulation: Mapping[str, Any], item_id: str) -> Any:
    """The tank filled from the stall that sells its fuel here (None where none does)."""
    from app.apps.rpg.rules.economy.trade import fill_tank, offers_of, price_of, sellers_here
    from app.apps.rpg.rules.ride_acts import Done

    for provider in sellers_here(simulation):
        for offer in offers_of(simulation, provider):
            if _s(offer.get("service_kind")) == "tank_fuel":
                bought = fill_tank(simulation, provider, offer, price_of(simulation, provider, offer)[0],
                                   ride_id=item_id)
                return Done(bought.changes, bought.lines, refused=bought.refused)
    return None


def fill(simulation: Mapping[str, Any], ride_id: str) -> Any:
    """Cans poured into a powered ride's tank (section 8), one with the party or kept where the hero stands (never
    a stolen one): the cans go, the tank fills by the same units. With no cans, it is filled where fuel is sold."""
    from app.apps.rpg.rules.ride_acts import Done
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows

    here = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    powered = [row for row in ride_rows(simulation)  # poured where it stands: with the party or kept here
               if _s(definition_of(simulation, ride_id_of(row)).get("upkeep")) == "fuel" and row.get(STOLEN) is not True
               and (place_of(row)[0] == WITH_PARTY or place_of(row)[1] == here)]
    row = named_row(powered, ride_id) if ride_id else (powered[0] if powered else {})
    if not row:
        return Done(lines=["You have nothing with a tank to fill."], refused=True, minutes=0)
    room_left = _int(definition_of(simulation, ride_id_of(row)).get("tank")) - _int(row.get("fuel_units"))
    have = cans(simulation)
    units = min(have, room_left)
    if not have and room_left > 0 and (bought := _filled_at_a_stall(simulation, _s(row.get("item_id")))):
        return bought
    if units <= 0:
        return Done(lines=["Its tank is full." if have else "You have no fuel to pour in."], refused=True, minutes=0)
    can = next(row for row in _items(simulation) if _definition(row) == TANK_FUEL)
    return Done([ItemRemoved(item_id=_s(can.get("item_id")), quantity=units, definition_id=TANK_FUEL),
                 RideFuelAdded(item_id=_s(row.get("item_id")), units=units)],
                [f"You pour {units} unit{'s' if units > 1 else ''} into the {_s(row.get('name')).casefold()}."])


__all__ = ["goods_carried", "HIRED", "HIRED_UNTIL", "NIGHTS", "ROAD", "STORAGE_OWED", "TANK_FUEL", "UNFED_DAYS",
           "UPKEEP_ON_THE_ROAD", "bulk_of", "cans", "capacity", "carrier_of", "daily", "extend", "fill", "fits", "food_holder",
           "good_of", "handed_back", "is_hired", "keep_due", "load", "night_place", "no_room", "room", "shortage", "slowed", "storage_paid", "worth"]

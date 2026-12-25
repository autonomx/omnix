"""Caravans: goods carried between markets along their routes (docs/rpg/design/world-economy.md, section 10).

Two steps of the day (``world._Day``), over its working copy of the book:

- **losses, then arrivals** (step 2): a caravan whose scheduled loss day is today is lost with its load and travel
  purse (sunk); one arriving sells its load to the destination's retail holders at the wholesale price, up to their
  cash and their share of the target, and keeps the rest in its owner's stock there, sold like any holder's. Its
  guards are paid to its origin's households and what is left of the purse returns to the owner. A caravan whose
  route has closed waits up to ``WAIT_DAYS``, then turns back, and a returning one brings its load home.
- **departures** (step 8, after local demand; the routes in id order, starting one further each day, so no road
  always fills a shortage first): an owner (the origin's retail holder of the good's group) sends a
  caravan when a good is stored at the origin above 1.5 times its target and is short at the destination (below half
  of its target), the route is open, the owner has the cash and the will (no loss on the route too lately), and it
  has journeys left this week. The load is the least of the origin's surplus, the destination's shortfall, what the
  owner's cash buys and the caravan's capacity; the owner buys it from the origin's makers at the wholesale price and
  takes its own stock above its share.

The laws (section 12, ``laws.py``): no caravan runs between markets an embargo parts; none carries a good to a market
where another holder has its monopoly; the customs of each region the route enters, other than the origin's, are paid
at departure from the owner's cash, on the load's worth at base prices, to the faction's treasury (what the owner
can't cover after its guards is waved through until smuggling comes). Where the route needs guards, the origin's
treasury pays them when what it holds over its reserve covers them, else the owner does.

The loss day is rolled at departure for each day of the journey, seeded by the caravan's id and its stage, so it is a
scheduled date and n days at once equal n single days (section 21). A caravan is an account (its travel purse), kept
in the book's ``caravans`` part while it travels and ``KEPT_DAYS`` after it ends.
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import quotes
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import laws as _laws
from app.apps.rpg.rules.economy.markets import MAKER
from app.apps.rpg.rules.economy_figures import HOLDER_PREFIX
from app.apps.rpg.rules.economy.routes import other_end
from app.apps.rpg.foundation.safe_values import whole as _int

if TYPE_CHECKING:
    from app.apps.rpg.rules.economy.world import _Day

TRAVELLING, WAITING, RETURNING, ARRIVED, LOST = "travelling", "waiting", "returning", "arrived", "lost"
UNDER_WAY = (TRAVELLING, WAITING, RETURNING)
LOST_SINK = f"{_book.SINK}caravan_lost"
ROUTINE = ("caravan_departed", "caravan_arrived")  # counted in the ledger, not kept as notable moves
TRIPS = _book.LEDGER_TRIPS  # the ledger's count of caravans departed, arrived, come home and lost, and departures by route


def roll(seed: str) -> int:
    """A seeded roll of 1 to 10,000 (the economy's, by purpose: never the turn's)."""
    return 1 + int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16], 16) % 10_000


def loss_day(caravan_id: str, stage: str, first: int, days: int, danger: int, guarded: bool) -> int | None:
    """The day a caravan is lost on a stretch of ``days`` days from ``first``, or ``None``: each day's chance is
    ``danger / 100 x 3%`` (halved with guards), rolled for every day at once."""
    chance = danger * F.LOSS_PER_DANGER // (2 if guarded else 1)
    for step in range(days):
        if chance and roll(f"economy:caravan:{caravan_id}:{stage}:{step}") <= chance:
            return first + step
    return None


def _group(run: "_Day", definition: str) -> str:
    return _s(_d(run.goods.get(definition)).get("group"))


def _target(run: "_Day", market: str, definition: str) -> int:
    return quotes.target(run.model, market, definition)


def stored(run: "_Day", market: str, definition: str) -> int:
    """Storage held of ``definition`` in ``market``: every holder's count there, makers' kept stock included."""
    holders = [*run.by_market.get(market, []), *run.abroad.get(market, [])]
    return sum(_int(run.counts(holder, market).get(definition)) for holder in holders)


# -- losses and arrivals --------------------------------------------------------------------------------------------
def settle(run: "_Day", day: int, notable: list[dict[str, Any]]) -> None:
    caravans = run.accounts(_book.CARAVANS)
    for caravan_id in sorted(caravans):
        row = caravans[caravan_id]
        state = _s(row.get("state"))
        if state not in UNDER_WAY:
            if day - _int(row.get("ended")) >= F.CARAVAN_KEPT_DAYS:
                caravans.pop(caravan_id)
            continue
        stands = _d(run.conditions.get(_s(row.get("route"))))
        if state == WAITING:  # a waiting caravan meets only the waiting's dangers; its road's loss day moves on
            if row.get("wait_loss") == day:
                _lose(run, caravan_id, row, day, notable)
                continue
            waited = day - _int(row.get("wait_from"))
            if stands.get("open") is False:
                if waited >= F.WAIT_DAYS:
                    back = max(1, _int(row.get("wait_from")) - _int(row.get("departed")))
                    row.update(state=RETURNING, arrives=day + back, wait_loss=None,
                               loss_day=loss_day(caravan_id, "return", day + 1, back, _int(stands.get("danger")),
                                                 _int(row.get("guards")) > 0))
                continue
            row.update(state=TRAVELLING, arrives=_int(row.get("arrives")) + waited, wait_loss=None,
                       loss_day=None if row.get("loss_day") is None else _int(row.get("loss_day")) + waited)
            state = TRAVELLING  # on the road again today: it may arrive today
        if row.get("loss_day") == day:
            _lose(run, caravan_id, row, day, notable)
            continue
        if state == TRAVELLING and stands and stands.get("open") is False:
            row.update(state=WAITING, wait_from=day,
                       wait_loss=loss_day(caravan_id, "wait", day + 1, F.WAIT_DAYS, _int(stands.get("danger")),
                                          _int(row.get("guards")) > 0))
            continue
        if _int(row.get("arrives")) <= day:
            home = state == RETURNING
            if home and _s(row.get("origin")) in _l(stands.get("shut")):  # its own gates shut: a day at a time
                row["arrives"] = day + 1
                continue
            _arrive(run, caravan_id, row, _s(row.get("origin")) if home else _s(row.get("destination")), day, home,
                    notable)


def _lose(run: "_Day", caravan_id: str, row: dict[str, Any], day: int, notable: list[dict[str, Any]]) -> None:
    run.sink(caravan_id, _int(row.get(_book.CASH)), LOST_SINK)
    row.update(state=LOST, ended=day, loss_day=day, wait_loss=None)
    notable.append({"day": day, "kind": "caravan_lost", "caravan": caravan_id, "route": _s(row.get("route")),
                    "market": _s(row.get("destination")), "owner": _s(row.get("owner"))})
    will = run.book.setdefault(_book.COUNTERS, {}).setdefault("losses", {})
    key = f"{_s(row.get('owner'))}|{_s(row.get('route'))}"
    will[key] = [*[_int(when) for when in _l(will.get(key)) if day - _int(when) < F.WILL_MEMORY_DAYS], day]


def _arrive(run: "_Day", caravan_id: str, row: dict[str, Any], market: str, day: int, home: bool,
            notable: list[dict[str, Any]]) -> None:
    owner = _s(row.get("owner"))
    load = {key: _int(value) for key, value in sorted(_d(row.get("load")).items()) if _int(value) > 0}
    accepted = {key for keys in _d(_d(run.places.get(market)).get("accept")).values() for key in _l(keys)}
    sold = 0
    for definition, units in load.items():
        if not home and definition in accepted:
            for buyer in run.local_retail(market, definition):
                if units <= 0:
                    break
                if buyer == owner:
                    continue
                room = _int(_d(run.profiles[buyer].get("share")).get(definition)) - _int(run.counts(buyer, market).get(definition))
                cash = run.cash(buyer)
                # A load is priced unit by unit as it fills the market (section 9), not all at its shortage price.
                most = quotes.most_within(lambda n: _landed(run, market, definition, n), min(units, room), cash)
                if most <= 0:
                    continue
                run.pay(buyer, owner, _landed(run, market, definition, most))
                theirs = run.counts(buyer, market)
                theirs[definition] = _int(theirs.get(definition)) + most
                units -= most
                sold += most
        if units > 0:
            mine = run.counts(owner, market)
            mine[definition] = _int(mine.get(definition)) + units
            run.keep_abroad(owner, market, definition)
    guards = min(_int(row.get("guards")), _int(row.get(_book.CASH)))
    run.pay(caravan_id, _book.households_of(_s(row.get("origin"))), guards)
    run.pay(caravan_id, owner, _int(row.get(_book.CASH)))
    row.update(state=ARRIVED, ended=day, at=market, sold=sold, loss_day=None)
    if not home and _d(row.get("news")):  # the word of the origin's prices, left where the caravan arrives (17)
        _heard(run, market, _s(row.get("origin")), _d(row.get("news")), _int(row.get("departed")), owner, day)
    notable.append({"day": day, "kind": "caravan_home" if home else "caravan_arrived", "caravan": caravan_id,
                    "route": _s(row.get("route")), "market": market, "owner": owner})


def _word(run: "_Day", origin: str, refs: Mapping[str, int]) -> dict[str, Any]:
    """What a caravan tells of its origin's prices (section 17): the goods furthest from their base, cheap or dear,
    with their price then in copper and their level in thousandths of the base."""
    levels = {definition: reference // max(1, quotes.base(run.model, definition))
              for definition, reference in refs.items()}
    told = sorted((definition for definition, level in levels.items()
                   if level <= F.NEWS_CHEAP_K or level >= F.NEWS_DEAR_K),
                  key=lambda definition: (-abs(levels[definition] - F.K), definition))[:F.NEWS_MOST]
    if not told:
        return {}
    return {"news": {"prices": {definition: max(1, F.half_up(refs[definition], F.K)) for definition in sorted(told)},
                     "levels": {definition: levels[definition] for definition in sorted(told)}}}


def _heard(run: "_Day", market: str, origin: str, news: Mapping[str, Any], seen: int, owner: str, day: int) -> None:
    """The word a caravan brought, kept at ``market`` (the freshest from each market), the forgotten dropped."""
    from app.apps.rpg.rules.economy.story import NEWS

    word = run.book.setdefault(_book.COUNTERS, {}).setdefault(NEWS, {})
    here = {key: row for key, row in _d(word.get(market)).items() if day - _int(_d(row).get("day")) <= F.NEWS_KEPT_DAYS}
    if seen >= _int(_d(here.get(origin)).get("day")):
        here[origin] = {"day": seen, "teller": _teller(owner), **{key: dict(news[key]) for key in ("prices", "levels")}}
    word[market] = dict(sorted(here.items()))


def _teller(owner: str) -> str:
    """Who tells a caravan's word: its owner, as a stranger would know them."""
    from app.apps.rpg.rules.economy.markets import STALL_NAMES
    from app.apps.rpg.rules.economy_figures import HOLDER_PREFIX

    if owner.startswith(HOLDER_PREFIX):
        group = owner.rsplit(":", 1)[-1]
        return f"a carter for the {STALL_NAMES.get(group, 'market').casefold()}"
    return "a travelling trader"


def _landed(run: "_Day", market: str, definition: str, units: int) -> int:
    """What ``units`` of a load fetch at the wholesale share, each priced with the ones before it already held."""
    held = run.held(market, definition)
    paid = sum(run.reference(market, definition, held + unit) * F.WHOLESALE_K for unit in range(1, units + 1))
    return F.half_up(paid, F.K * F.K)


# -- departures -----------------------------------------------------------------------------------------------------
def willing(book: Mapping[str, Any], owner: str, route: str, day: int) -> bool:
    """Whether ``owner`` will send on ``route`` on ``day``: nothing for 7 days per loss there in the last 60 days."""
    losses = [_int(when) for when in _l(_d(_d(book.get(_book.COUNTERS)).get("losses")).get(f"{owner}|{route}"))
              if day - _int(when) < F.WILL_MEMORY_DAYS]
    return not losses or day - max(losses) >= F.WILL_DAYS_PER_LOSS * len(losses)


def _journeys(run: "_Day", owner: str, route: str, day: int) -> int:
    days = F.week(run.model)
    week = F.week_of(day, days)
    return sum(1 for row in run.accounts(_book.CARAVANS).values()
               if _s(row.get("owner")) == owner and _s(row.get("route")) == route
               and F.week_of(_int(row.get("departed")), days) == week)


def _caravan_id(run: "_Day", owner: str, origin: str, destination: str, day: int) -> str:
    base = f"caravan:{owner}:{origin}:{destination}:{day}"
    caravans = run.accounts(_book.CARAVANS)
    if base not in caravans:
        return base
    serial = 2
    while f"{base}:{serial}" in caravans:
        serial += 1
    return f"{base}:{serial}"


def _shut(run: "_Day", route: Mapping[str, Any], day: int) -> bool:
    """A route a law or a trade war closes to caravans: an embargo between its ends' factions, or a trade war in a
    region one end is in and the other not (section 11)."""
    from app.apps.rpg.rules.economy import events as _events

    a, b = _s(route.get("a")), _s(route.get("b"))
    if _laws.embargoed(run.model, a, b):
        return True
    closed = _events.closed_regions(_d(run.book.get(_book.EVENTS)), day)
    regions = {_s(_d(run.places.get(end)).get("region")) for end in (a, b)}
    return bool(closed) and len(regions) > 1 and bool(regions & closed)


def depart(run: "_Day", day: int, notable: list[dict[str, Any]]) -> None:
    routes = _d(run.model.get("routes"))
    order = sorted(routes)
    turn = day % len(order) if order else 0
    for route_id in order[turn:] + order[:turn]:  # the first pick of a shortage goes round the routes by day
        route = _d(routes[route_id])
        stands = _d(run.conditions.get(route_id))
        if stands.get("open") is False or _shut(run, route, day):
            continue
        for origin in (_s(route.get("a")), _s(route.get("b"))):
            destination = other_end(route, origin)
            _send(run, route_id, route, stands, origin, destination, day, notable)
    market_days(run, day, notable)


def market_days(run: "_Day", day: int, notable: list[dict[str, Any]]) -> None:
    """The eve of a town's market day (section 11): each village or hamlet a day's road from it sends what its
    holders keep above its targets of what the town takes, up to what the town lacks of its own, to arrive in the
    morning, without waiting for a shortage there; with a caravan's life, capacity and losses."""
    routes = _d(run.model.get("routes"))
    for route_id in sorted(routes):
        route = _d(routes[route_id])
        stands = _d(run.conditions.get(route_id))
        if _int(route.get("days")) != 1 or stands.get("open") is False or _shut(run, route, day):
            continue
        for town in (_s(route.get("a")), _s(route.get("b"))):
            place, village = _d(run.places.get(town)), other_end(route, town)
            market_day = place.get("market_day")
            if (not isinstance(market_day, int) or (day + 1) % F.week(run.model) != market_day
                    or _s(_d(run.places.get(village)).get("size")) in F.TOWNS):
                continue
            _send(run, route_id, route, stands, village, town, day, notable, wanted=_surplus(run, village, town),
                  kind="market_day")


def _coming(run: "_Day", destination: str, definition: str) -> int:
    """The units of ``definition`` on the road to ``destination`` (another village's market-day load among them)."""
    return sum(_int(_d(_d(row).get("load")).get(definition)) for row in run.accounts(_book.CARAVANS).values()
               if _s(_d(row).get("state")) == TRAVELLING and _s(_d(row).get("destination")) == destination)


def _surplus(run: "_Day", origin: str, destination: str) -> dict[str, list[tuple[str, int]]]:
    """Per owner, what ``origin`` holds above its target of the goods ``destination`` takes and ``origin`` makes (not
    what comes to it by caravan), up to what the town lacks of its own target less what is on the road to it (a
    market day's load); only what is worth more in the town than at home."""
    accept = _d(_d(run.places.get(destination)).get("accept"))
    received = set(_l(_d(run.places.get(origin)).get("received")))  # what it buys in itself is not its to bring
    out: dict[str, list[tuple[str, int]]] = {}
    for group in sorted(accept):
        owner = f"{HOLDER_PREFIX}{origin}:{group}"
        if owner not in run.profiles or group in received:
            continue
        for definition in sorted(_s(key) for key in _l(accept[group])):
            if _laws.monopolist(run.model, destination, group, definition) not in ("", owner):
                continue
            if _laws.carried_off(run.model, origin, destination, group, definition):
                continue  # banned where it goes, or barred from leaving where it is (politics.md, section 8)
            if (run.reference(destination, definition, run.held(destination, definition))
                    <= run.reference(origin, definition, run.held(origin, definition))):
                continue  # worth no more in the town than at home: no seller carries it at a loss
            # its surplus, up to what the town lacks of its target: below target, not only short (section 10's)
            units = min(stored(run, origin, definition) - _target(run, origin, definition),
                        _target(run, destination, definition) - stored(run, destination, definition)
                        - _coming(run, destination, definition))
            if units > 0:
                out.setdefault(owner, []).append((definition, units))
    return out


def _wanted(run: "_Day", origin: str, destination: str) -> dict[str, list[tuple[str, int]]]:
    """Per owner, the goods it would carry from ``origin`` to ``destination`` and how many: each the least of the
    origin's surplus over its target and the destination's shortfall up to its target."""
    accept = _d(_d(run.places.get(destination)).get("accept"))
    out: dict[str, list[tuple[str, int]]] = {}
    for group in sorted(accept):
        owner = f"{HOLDER_PREFIX}{origin}:{group}"
        if owner not in run.profiles:
            continue
        for definition in sorted(_s(key) for key in _l(accept[group])):
            if _laws.monopolist(run.model, destination, group, definition) not in ("", owner):
                continue  # sold there by one holder only
            if _laws.carried_off(run.model, origin, destination, group, definition):
                continue  # banned where it goes, or barred from leaving where it is (politics.md, section 8)
            surplus_at = _target(run, origin, definition)
            have = stored(run, origin, definition)
            if have * F.K <= surplus_at * F.SURPLUS_K:
                continue
            short_at = _target(run, destination, definition)
            there = run.held(destination, definition)
            if there * F.K >= short_at * F.SHORT_K:
                continue
            units = min(have - surplus_at, short_at - there)
            if units > 0:
                out.setdefault(owner, []).append((definition, units))
    return out


def _send(run: "_Day", route_id: str, route: Mapping[str, Any], stands: Mapping[str, Any], origin: str,
          destination: str, day: int, notable: list[dict[str, Any]], *,
          wanted: Mapping[str, list[tuple[str, int]]] | None = None, kind: str = "") -> None:
    journeys = _int(_d(stands.get("journeys")).get(origin)) or F.JOURNEYS_AT_NORMAL
    journeys = max(1, journeys * run.activity_k // 100)  # the Economy activity setting (section 22)
    danger = _int(stands.get("danger"))
    days = max(1, _int(route.get("days")))
    for owner, wanted in sorted((_wanted(run, origin, destination) if wanted is None else wanted).items()):
        if not willing(run.book, owner, route_id, day) or _journeys(run, owner, route_id, day) >= journeys:
            continue
        guards = F.GUARD_PER_DAY * days if danger >= F.GUARD_FROM_DANGER else 0
        room = F.CARAVAN_BULK
        refs = run.references(origin)
        load: dict[str, int] = {}
        basis = 0
        for definition, units in wanted:
            bulk = _int(_d(run.goods.get(definition)).get("bulk"))
            units = min(units, room // bulk) if bulk else units
            if units <= 0 or definition not in refs:
                continue
            got, paid = _buy_load(run, owner, origin, definition, units, refs[definition], reserve=guards)
            if got:
                load[definition] = got
                basis += paid
                room -= got * bulk
        if not load:
            continue
        treasury = _book.treasury_of(origin)
        escort = treasury if guards and run.cash(treasury) - run.reserve(origin) >= guards else owner
        if run.cash(escort) < guards:
            guards = 0
        caravan_id = _caravan_id(run, owner, origin, destination, day)
        guarded = guards > 0
        customs = _customs(run, owner, route, origin, load, reserve=guards if escort == owner else 0)
        run.accounts(_book.CARAVANS)[caravan_id] = {
            _book.CASH: 0, "owner": owner, "route": route_id, "origin": origin, "destination": destination,
            "departed": day, "arrives": day + days, "load": dict(sorted(load.items())), "basis": basis,
            "guards": guards, "state": TRAVELLING, **({"customs": customs} if customs else {}),
            **({"kind": kind} if kind else {}), **_word(run, origin, refs),
            "loss_day": loss_day(caravan_id, "go", day + 1, days, danger, guarded)}
        run.pay(escort, caravan_id, guards)
        notable.append({"day": day, "kind": "caravan_departed", "caravan": caravan_id, "route": route_id,
                        "market": origin, "owner": owner})


def _customs(run: "_Day", owner: str, route: Mapping[str, Any], origin: str, load: Mapping[str, int], *,
             reserve: int) -> int:
    """The owner pays the customs of each region the route enters, other than the origin's (section 12), on the
    load's worth at base prices, with its cash above ``reserve`` (the guards it pays). What it paid."""
    home = _s(_d(run.places.get(origin)).get("region"))
    worth = sum(quotes.base(run.model, definition) * units for definition, units in sorted(load.items()))
    paid = 0
    for row in _laws.customs_on(run.model, [_s(region) for region in _l(route.get("regions"))], home):
        due = min(max(0, run.cash(owner) - reserve), F.share(worth, _int(row.get("rate_k"))))
        treasury = _laws.treasury_of_faction(_s(row.get("faction")))
        if due > 0 and _book.part_of(run.book, treasury):
            run.pay(owner, treasury, due)
            paid += due
    return paid


def _buy_load(run: "_Day", owner: str, origin: str, definition: str, units: int, reference_k: int, *, reserve: int
              ) -> tuple[int, int]:
    """The owner takes ``units`` from the origin's surplus: its own stock above its share first (no coin moves), then
    its makers' kept stock at the wholesale price, with its cash above ``reserve``. (units taken, worth paid)."""
    taken = paid = 0
    mine = run.counts(owner, origin)
    spare = _int(mine.get(definition)) - _int(_d(run.profiles[owner].get("share")).get(definition))
    if spare > 0:
        own = min(spare, units)
        mine[definition] = _int(mine.get(definition)) - own
        taken += own
        paid += quotes.bid(reference_k, own)
    for maker in run.by_market.get(origin, []):
        if taken >= units:
            break
        if _s(run.profiles[maker].get("kind")) != MAKER or _s(run.profiles[maker].get("makes")) != definition:
            continue
        theirs = run.counts(maker, origin)
        cash = max(0, run.cash(owner) - reserve)
        most = min(units - taken, _int(theirs.get(definition)), cash * F.K * F.K // max(1, reference_k * F.WHOLESALE_K) + 1)
        while most > 0 and quotes.bid(reference_k, most) > cash:
            most -= 1
        if most <= 0:
            continue
        price = quotes.bid(reference_k, most)
        run.pay(owner, maker, price)
        theirs[definition] = _int(theirs.get(definition)) - most
        taken += most
        paid += price
    return taken, paid


def on_the_road(simulation: Mapping[str, Any], region: str) -> tuple[str, dict[str, Any]]:
    """A caravan under way on a route through ``region`` (the first by id), and its record; ("", {}) when none: the
    one a hero on that road may come upon, set upon (encounters.md's "caravan set upon", section 10)."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.markets import economy_of

    routes = _d(economy_of(_d(_sections.world_model_of(simulation))).get("routes"))
    for caravan_id, row in under_way(_d(_sections.world_economy_of(simulation))).items():
        if region and region in _l(_d(routes.get(_s(row.get("route")))).get("regions")) \
                and _s(row.get("state")) == TRAVELLING and row.get("spared") is not True:  # saved once is saved
            return caravan_id, row
    return "", {}


def rescued(simulation: Mapping[str, Any], caravan_id: str) -> tuple[list[Any], list[str]]:
    """A caravan the hero saved: its loss no longer falls, and its owner pays a tenth of its load's cost from what it
    holds (section 10's "helping it ... earns ... a reward from their account")."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.changes import CaravanSpared, PurseChanged
    from app.apps.rpg.rules.economy.trade import coins

    book = _d(_sections.world_economy_of(simulation))
    row = _d(_d(book.get(_book.CARAVANS)).get(caravan_id))
    if _s(row.get("state")) not in UNDER_WAY or row.get("spared") is True:
        return [], []
    owner = _s(row.get("owner"))
    reward = min(_book.cash_of(book, owner), _int(row.get("basis")) * F.RESCUE_REWARD_K // F.K)
    changes: list[Any] = [CaravanSpared(caravan_id=caravan_id)]
    lines = ["The caravan's goods go on their way."]
    if reward > 0:
        changes.append(PurseChanged(delta_copper=reward, reason="saved a caravan", counterparty=owner))
        lines.append(f"Its owner pays you {coins(reward, simulation)} for saving the load.")
    return changes, lines


def under_way(book: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The caravans still on the road (travelling, waiting or coming back), by id."""
    return {key: _d(row) for key, row in sorted(_d(book.get(_book.CARAVANS)).items())
            if _s(_d(row).get("state")) in UNDER_WAY}


__all__ = ["ARRIVED", "LOST", "LOST_SINK", "RETURNING", "ROUTINE", "TRAVELLING", "TRIPS", "UNDER_WAY", "WAITING", "depart", "loss_day", "on_the_road", "rescued",
           "roll", "settle", "stored", "under_way", "willing"]

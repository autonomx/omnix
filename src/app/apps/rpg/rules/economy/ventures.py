"""A person's stall: a venture once it opens (docs/rpg/design/undertakings.md, section 5). Pure.

The market's day already runs retail sellers: it stocks them, buys from them, taxes them and pays their earnings to
the households. A person's stall is one more of those. Its holder and its provider both have the keeper's own id, as
every person who sells today, so it is open when they stand there, its prices follow their trust and a theft from it
wrongs them. Its owner, to whom its cash above its working sum is paid, is the settlement's households: that is the
keeper's wage.

- **Trade**: one group of goods the settlement's own people buy, not held there by a monopoly, and not already a
  person's stall's there.
- **Sum**: ``VENTURE_SUM_DAYS`` of the market's wage, raised into the undertaking's pot; the pitch is rented.
- **Stock**: its share is a third of one day's local demand, so it sells out each day and leaves the rest to the market
  stall; its margin ``VENTURE_MARGIN_K`` against the market's 150, so the market buys from it first.
- **Living**: it pays its pitch to the treasury each day and hires nobody.
- **Closing**: looked at every ``VENTURE_LOOK_DAYS``: closed when it owes ``VENTURE_OWED_DAYS`` of pitch, or its cash
  and stock are worth less than half of what it began with; at once when its keeper is dead or gone. A close stops its
  share and pitch and sells off what it has (``VentureClosed``), the keeper's old day back (``WorkChanged``); once the
  stock is gone, a second close removes the provider, its offers and the account, its last coin to the households.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    PurseChanged,
    StateChange,
    VentureClosed,
    VentureOpened,
    WorkChanged,
)
from app.apps.rpg.rules.economy import figures as EF
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.undertakings import figures as F

RETAIL = "retail"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _place(simulation: Mapping[str, Any], settlement: str) -> dict[str, Any]:
    return _d(_d(market_trade.model_of(simulation).get("settlements")).get(settlement))


def stalls(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Every person's stall, open or selling off, by its keeper's id: its profile."""
    book = market_trade.book_of(simulation)
    return {_s(holder): _d(_d(row).get("profile")) for holder, row in sorted(_d(book.get(_book.HOLDERS)).items())
            if _s(_d(_d(row).get("profile")).get("venture"))}


def day_wage(simulation: Mapping[str, Any], settlement: str) -> int:
    return max(1, _int(_place(simulation, settlement).get("wage_k")) // EF.K)


def sum_for(simulation: Mapping[str, Any], settlement: str) -> int:
    """What a stall needs to open: ten days of the market's wage."""
    return F.VENTURE_SUM_DAYS * day_wage(simulation, settlement)


def pitch_day(simulation: Mapping[str, Any], settlement: str) -> int:
    """A pitch's rent a day: a stall's upkeep, as a hero's stall pays it; a third less under a market hall's roof."""
    from app.apps.rpg.rules.economy.property import STALL, price_of
    from app.apps.rpg.rules.places import standing

    week = max(1, market_trade.week(simulation))
    rent = max(1, EF.share(price_of(simulation, STALL, settlement), EF.UPKEEP_WEEK_K) // week)
    return max(1, EF.share(rent, standing.PITCH_K)) if standing.stands(simulation, settlement, standing.MARKET_HALL) \
        else rent


def taken(simulation: Mapping[str, Any], settlement: str, *, exclude: str = "") -> set[str]:
    """The trades a person's stall has here, open or on its way (but the undertaking ``exclude``)."""
    from app.apps.rpg.rules.undertakings.steps import live

    found = {_s(row.get("trade")) for row in stalls(simulation).values()
             if _s(row.get("settlement")) == settlement and not row.get("closed")}
    for row in live(simulation).values():
        aim = _d(row.get("aim"))
        if _s(row.get("kind")) == "venture" and _s(aim.get("market")) == settlement and _s(row.get("id")) != exclude:
            found.add(_s(aim.get("trade")))
    return found


def trades(simulation: Mapping[str, Any], settlement: str) -> list[tuple[str, list[str]]]:
    """The groups a new stall could take up here, by name: what its households buy, held by no monopoly, and no
    person's stall's yet."""
    from app.apps.rpg.rules.economy import laws as _laws

    model = market_trade.model_of(simulation)
    place = _place(simulation, settlement)
    demand = _d(place.get("demand_k"))
    out = []
    for group, keys in sorted(_d(place.get("accept")).items()):
        keys = [_s(key) for key in _l(keys) if not _laws.monopolist(model, settlement, group, _s(key))]
        if keys and _int(demand.get(group)) > 0 and group not in taken(simulation, settlement):
            out.append((_s(group), keys))
    return out


def sells(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether someone already sells: a provider with their id, a shop they trade from, a stall of their own."""
    from app.apps.rpg.rules.occupation import jobs_of, trades_from

    world = _world(simulation)
    return (npc_id in _d(world.get("providers")) or bool(trades_from(world, npc_id))
            or _s(_d(jobs_of(simulation).get(npc_id)).get("what")) == "stall" or npc_id in stalls(simulation))


def own_stall(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether someone keeps a stall of their own making: a venture's, or a stall they took on as work."""
    from app.apps.rpg.rules.occupation import jobs_of

    return _s(_d(jobs_of(simulation).get(npc_id)).get("what")) == "stall" or npc_id in stalls(simulation)


def profile(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], keeper: str, amount: int, day: int
            ) -> dict[str, Any]:
    from app.apps.rpg.rules.undertakings.kinds.venture import stake_of

    aim = _d(undertaking.get("aim"))
    settlement = _s(aim.get("market"))
    shares = _d(_place(simulation, settlement).get("shares_k"))
    deals = sorted(_s(key) for key in _l(aim.get("deals")))
    share = {key: max(1, _int(shares.get(key)) // (F.VENTURE_SHARE_PARTS * EF.K)) for key in deals}
    return {"kind": RETAIL, "settlement": settlement, "owner": _book.households_of(settlement), "deals": deals,
            "share": share, "margin_k": F.VENTURE_MARGIN_K, "positions": 0, "working": amount,
            "upkeep_day": pitch_day(simulation, settlement), "venture": _s(undertaking.get("id")), "keeper": keeper,
            "trade": _s(aim.get("trade")), "opened": day,
            **({"stake": stake_of(undertaking)} if stake_of(undertaking) else {})}


def _keeper_name(simulation: Mapping[str, Any], keeper: str) -> str:
    person = _d(_d(_world(simulation).get("npcs")).get(keeper))
    return _s(person.get("name")) or "A stall"


def job_row(simulation: Mapping[str, Any], keeper: str, place: str, day: int, undertaking_id: str) -> dict[str, Any]:
    """The keeper's work from the day it opens: the stall's hours, for themselves, what they left kept."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import guessed_step, jobs_of, marked, work_of

    before = work_of(simulation, keeper)
    held = _d(jobs_of(simulation).get(keeper))
    left = [_d(row) for row in _l(held.get("left"))]
    if before is not None and not before.guessed and before.place:
        left = [*left, {"where": before.place, "for": before.for_, "day": day, "how": "well"}][-3:]
    schedule = routines.written_days(_world(simulation)).get(keeper) or []
    replaces = [] if marked(schedule) else list(guessed_step(schedule) or ())
    start, end = F.VENTURE_HOURS
    return {"what": "stall", "where": place, "for": keeper, "hours": [start, end], "since": day,
            "undertaking": undertaking_id, "replaces": replaces, "left": left}


def opened(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], day: int) -> list[StateChange]:
    """A venture with everything there opens: its pot the stall's cash, its keeper standing there from now on."""
    from app.apps.rpg.rules.economy.markets import MARKET_KIND, market_offer

    aim = _d(undertaking.get("aim"))
    keeper = next((_s(_d(row).get("npc_id")) for row in _l(undertaking.get("members"))
                   if _s(_d(row).get("role")) == "leader"), "")
    pot = _s(undertaking.get("pot"))
    amount = _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0
    settlement, place = _s(aim.get("market")), _s(aim.get("place"))
    model = market_trade.model_of(simulation)
    world = _world(simulation)
    row = profile(simulation, undertaking, keeper, amount, day)
    provider = {"provider_id": keeper, "provider_name": f"{_keeper_name(simulation, keeper)}'s stall",
                "location_id": place, "settlement": settlement, "service_kinds": [MARKET_KIND]}
    offers = [market_offer(world, keeper, key, model) for key in row["deals"]]
    return [VentureOpened(undertaking_id=_s(undertaking.get("id")), holder_id=keeper, profile=row, provider=provider,
                          offers=offers, amount=amount),
            WorkChanged(npc_id=keeper, row=job_row(simulation, keeper, place, day, _s(undertaking.get("id"))))]


def _worth(simulation: Mapping[str, Any], holder: str, settlement: str) -> int:
    """Its cash and its stock at the wholesale price."""
    book = market_trade.book_of(simulation)
    goods = _d(market_trade.model_of(simulation).get("goods"))
    counts = _d(_d(_d(_book.record(book, holder).get(_book.COUNTS))).get(settlement))
    stock = sum(_int(count) * _int(_d(goods.get(key)).get("base")) * EF.WHOLESALE_K // EF.K
                for key, count in counts.items())
    return _book.cash_of(book, holder) + stock


def _stock_left(simulation: Mapping[str, Any], holder: str) -> bool:
    record = _book.record(market_trade.book_of(simulation), holder)
    return any(_int(count) > 0 for held in _d(record.get(_book.COUNTS)).values() for count in _d(held).values())


def _gone(simulation: Mapping[str, Any], keeper: str) -> bool:
    person = _d(_d(_world(simulation).get("npcs")).get(keeper))
    return not person or person.get("dead") is True


def look(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each person's stall's look today: every 30 days, whether it can go on; at once, a keeper dead or gone; and a
    closed one whose stock is gone taken down."""
    out: list[StateChange] = []
    book = market_trade.book_of(simulation)
    for holder, row in stalls(simulation).items():
        settlement = _s(row.get("settlement"))
        if row.get("closed"):
            if not _stock_left(simulation, holder):
                stake = min(_int(row.get("stake")), _book.cash_of(book, holder))
                if stake:  # the hero's stake, as far as what is left of it holds (undertakings.md, section 6)
                    out.append(PurseChanged(delta_copper=stake, reason="a stake paid back", counterparty=holder))
                out.append(VentureClosed(holder_id=holder, final=True))
            continue
        opened_day = _int(row.get("opened"))
        owed = _int(_book.record(book, holder).get("upkeep_owed"))
        looked = day > opened_day and (day - opened_day) % F.VENTURE_LOOK_DAYS == 0
        failing = looked and (owed >= F.VENTURE_OWED_DAYS * max(1, _int(row.get("upkeep_day")))
                              or _worth(simulation, holder, settlement) * 2 < _int(row.get("working")))
        if failing or _gone(simulation, holder):
            closing = {**row, "share": {}, "upkeep_day": 0, "closed": True, "closed_day": day,
                       "working": 0}
            out.append(VentureClosed(holder_id=holder, profile=closing))
            if not _gone(simulation, holder):
                out.append(WorkChanged(npc_id=holder, row=None))
    return out


__all__ = ["day_wage", "job_row", "look", "opened", "own_stall", "pitch_day", "profile", "sells", "stalls", "sum_for", "taken",
           "trades"]

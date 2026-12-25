"""The hero's trade with the world's markets (docs/rpg/design/world-economy.md, sections 4, 5, 9 and 20).

- **Buying trade goods** takes a holder's stock and pays its account, priced unit by unit at the margin, after the
  hero's discounts and never below 1.05 times the best bid here; unnamed, the lowest ask here sells. What the hero can
  carry limits it (``carrying.py``).
- **Selling trade goods** goes to a holder here that deals in them, at the bid, within its cash; a good nobody here
  deals in has no buyer here.
- **The provisions stall** sells the hero its staples at Q-82's price times the market's supply factor (at most
  twice), and draws what it sold from the market's holders at their asks, or imports it at the base price; a loss is
  covered by its cash, then its treasury's, then the stall's guarantee (a named source). It never refuses.
- **The laws** (section 12): the hero pays the market's tax on top of a holder's ask (the holder passes it to the
  treasury), and where the market asks for a licence, buys it from its clerk with the first trade of its goods there.
- **Every coin the hero pays or is paid** names the other side (``payee``): the seller's or buyer's account where the
  economy keeps one, else a named sink.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import MarketGoodsMoved
from app.apps.rpg.foundation.state.reads import quest_rows as _quests
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy import quotes
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy.markets import economy_of
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import land_of

STALL_GUARANTEE = f"{_book.MINT}stall_guarantee"


def book_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_economy_of(simulation))


def week(simulation: Mapping[str, Any]) -> int:
    """The world's week in days (``figures.week``), as its economy keeps it."""
    return F.week(economy_of(_d(_sections.world_model_of(simulation))))


def model_of(simulation: Mapping[str, Any], day: int | None = None) -> dict[str, Any]:
    """The economy's model as it holds today: the profile, the Trade margins setting, and today's laws over it
    (politics.md, section 8: ``effective_model``; the profile itself where no politics overlays it). ``day``: the day
    whose public works count, the clock's by default."""
    from app.apps.rpg.rules.politics.effective import effective_model

    model = with_margins(simulation, economy_of(_d(_sections.world_model_of(simulation))))
    return effective_model(simulation, model, day)


def market_name(simulation: Mapping[str, Any], market: str) -> str:
    """A market as said in a sentence: a town by its own name, a district (a region whose venues trade as one) by
    the region's, never by the venue its stalls stand at."""
    anchor = _s(_d(_d(model_of(simulation).get("settlements")).get(market)).get("anchor")) or market
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(anchor))
    region = _s(row.get("region_name")) if anchor != market and _s(row.get("region_id")) == market else ""
    if region:
        return "the " + region[4:] if region.startswith("The ") else region
    return _s(row.get("name")) or market


def way_into(simulation: Mapping[str, Any], market: str) -> str:
    """The place of a settlement the hero comes to first by the open ways ("I go to the Sump Levels", a district of
    several venues); "" when they are in it, or no way leads there."""
    from app.apps.rpg.rules.crime.law import route_minutes

    world, here = _d(_sections.world_model_of(simulation)), market_here(simulation)
    start = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    if not market or here == market:
        return ""
    ways = {place: minutes for place, row in open_places(world).items()
            if _s(_d(_d(row).get("land")).get("settlement")) == market and not _s(_d(row).get("site_id"))
            and (minutes := route_minutes(world, start, str(place))) is not None}
    return min(ways, key=lambda place: (ways[place], place)) if ways else ""


def with_margins(simulation: Mapping[str, Any], model: dict[str, Any]) -> dict[str, Any]:
    """The economy's model with the Trade margins setting's curve bounds (section 22): unchanged at normal."""
    from app.apps.rpg.rules.settings import amount

    bounds = F.MARGIN_BOUNDS_K.get(amount(simulation, "trade_margins"))
    if not model or not bounds or bounds == (F.FACTOR_MIN_K, F.FACTOR_MAX_K):
        return model
    return {**model, "margins": list(bounds)}


def class_of_person(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A person's wealth class (section 16): their settlement's (where they live, else where they are), else
    ``common``."""
    world = _d(_sections.world_model_of(simulation))
    npc = _d(_d(world.get("npcs")).get(npc_id))
    places = _d(model_of(simulation).get("settlements"))
    for place in (_s(npc.get("home_location_id")), _s(npc.get("location_id"))):
        settlement = _s(land_of(_d(_d(world.get("locations")).get(place))).get("settlement"))
        wealth = _s(_d(places.get(settlement)).get("class"))
        if wealth:
            return wealth
    return F.DEFAULT_CLASS


def active(simulation: Mapping[str, Any]) -> bool:
    """Whether the campaign keeps a world economy (every campaign does from its upgrade; a bare test document not)."""
    return bool(book_of(simulation)) and bool(model_of(simulation))


def today(simulation: Mapping[str, Any]) -> int:
    return routines.clock(simulation) // routines.MINUTES_PER_DAY


def market_here(simulation: Mapping[str, Any]) -> str:
    """The settlement the hero stands in; "" on a road or at a site."""
    world = _d(_sections.world_model_of(simulation))
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    return _s(land_of(_d(_d(world.get("locations")).get(location))).get("settlement"))


def payee(simulation: Mapping[str, Any], account: str, fallback: str) -> str:
    """``account`` where the economy keeps it, else ``fallback``: a named sink for coin paid to no one in the world
    (``sink:<name>``), a named source for coin from no one (``mint:<source>``)."""
    return account if account and _book.part_of(book_of(simulation), account) else fallback


def household_of_person(simulation: Mapping[str, Any], npc_id: str, fallback: str) -> str:
    """Who is paid what a person is paid (section 4): the person's own account when they are a holder, else their
    market's households (where they live, else where they work, else where the hero meets them), else the sink."""
    if npc_id and _book.part_of(book_of(simulation), npc_id):
        return npc_id
    from app.apps.rpg.rules.homes import moved_to

    if moved_to(simulation, npc_id):  # who moved is paid in their new town (lives-that-change.md, Q-728)
        return payee(simulation, _book.households_of(moved_to(simulation, npc_id)), fallback)

    world = _d(_sections.world_model_of(simulation))
    npc = _d(_d(world.get("npcs")).get(npc_id))
    locations = _d(world.get("locations"))
    for place in (_s(npc.get("home_location_id")), _s(npc.get("location_id")), _s(npc.get("workplace_location_id"))):
        settlement = _s(land_of(_d(locations.get(place))).get("settlement"))
        if settlement:
            return payee(simulation, _book.households_of(settlement), fallback)
    here = market_here(simulation)
    return payee(simulation, _book.households_of(here), fallback) if here else fallback


def reward_paid(simulation: Mapping[str, Any], quest: Mapping[str, Any], amount: int,
                spent: dict[str, int] | None = None) -> list[tuple[str, int]]:
    """Who pays a quest's coin reward, and how much each (section 4, Q-243): a bounty from its ``payer`` (a treasury,
    section 13) within its cash; a game-written quest (a director's, a story's, an act's) from its giver's account, a
    holder within its cash, a person through their household at most 5% of its cash; the rest, and an authored
    quest's whole reward, minted. A bounty pays only what its treasury holds: no one else pays a faction's bounty.
    ``spent`` keeps what this step's earlier rewards took from each account (several quests ending at once), and
    grows by what this one takes."""
    if amount <= 0:
        return []
    giver = _s(quest.get("giver_id"))
    book = book_of(simulation)
    spent = {} if spent is None else spent

    def cash(account: str) -> int:
        return max(0, _book.cash_of(book, account) - spent.get(account, 0))

    paid: list[tuple[str, int]] = []
    payer = _s(quest.get("payer"))  # a bounty: its treasury, within its cash (section 13)
    if payer and active(simulation) and _book.part_of(book, payer):
        share = min(amount, cash(payer))
        spent[payer] = spent.get(payer, 0) + share
        return [(payer, share)] if share > 0 else []
    elif quest.get("story") is True and giver and active(simulation):
        if _book.part_of(book, giver) == _book.HOLDERS:
            account, most = giver, cash(giver)
        else:
            account = household_of_person(simulation, giver, "")
            most = cash(account) * F.REWARD_HOUSEHOLD_K // F.K if account else 0
        share = min(amount, most)
        if share > 0:
            spent[account] = spent.get(account, 0) + share
            paid.append((account, share))
    rest = amount - sum(part for _, part in paid)
    return [*paid, *([(f"{_book.MINT}quest_reward", rest)] if rest else [])]


def is_market_offer(offer: Mapping[str, Any]) -> bool:
    return bool(_s(offer.get("market_good")))


def holder_count(simulation: Mapping[str, Any], holder: str, definition: str) -> int:
    return quotes.count_of(book_of(simulation), holder, market_here(simulation), definition)


def asking_at(simulation: Mapping[str, Any], holder: str, market: str, definition: str, quantity: int) -> int:
    """What ``holder`` asks in its own ``market`` for ``quantity`` units at its full price, no tax: the worth a person
    of the world is paid for goods a stall takes in (undertakings.md, Q-720)."""
    return quotes.hero_buys(model_of(simulation), book_of(simulation), market, definition, holder, quantity, F.K)


def ask_split(simulation: Mapping[str, Any], holder: str, definition: str, quantity: int, discount_k: int
              ) -> tuple[int, int]:
    """What the hero pays ``holder`` for ``quantity`` units here: (its price, the market's tax on it)."""
    from app.apps.rpg.rules.economy import events, laws

    model, market, book = model_of(simulation), market_here(simulation), book_of(simulation)
    price = quotes.hero_buys(model, book, market, definition, holder, quantity, discount_k)
    tax_k = _int(_d(_d(model.get("settlements")).get(market)).get("tax_k")) + events.tax_add_k(
        model, _d(book.get(_book.EVENTS)), market, today(simulation))  # a levy's share on top (section 11)
    return price, laws.tax_on(price, tax_k)


def ask_for(simulation: Mapping[str, Any], holder: str, definition: str, quantity: int, discount_k: int) -> int:
    """The hero's gross for ``quantity`` units: the holder's price and the market's tax."""
    return sum(ask_split(simulation, holder, definition, quantity, discount_k))


def taxed(simulation: Mapping[str, Any], holder: str, tax: int) -> MarketGoodsMoved | None:
    """The tax the hero paid ``holder`` with a sale, passed on to the market's treasury (section 9's third step)."""
    treasury = _book.treasury_of(market_here(simulation))
    if tax <= 0 or not _book.part_of(book_of(simulation), treasury):
        return None
    return MarketGoodsMoved(transfers=[{"from": holder, "to": treasury, "amount": tax, "why": _book.MARKET_TAX}])


def licence_due(simulation: Mapping[str, Any]) -> int:
    """The licence the hero must buy to trade market goods here, or 0 (none asked, or one held)."""
    from app.apps.rpg.rules.economy import laws

    market = market_here(simulation)
    if not market or not active(simulation) or market in _l(book_of(simulation).get(_book.LICENCES)):
        return 0
    return laws.licence_price(model_of(simulation), market)


def licence_bought(simulation: Mapping[str, Any], fee: int) -> list[Any]:
    """The licence bought from the market's clerk: its fee to the treasury, and the licence kept."""
    from app.apps.rpg.foundation.state.changes import LicenceBought, PurseChanged

    market = market_here(simulation)
    return [PurseChanged(delta_copper=-fee, reason="the market's licence", counterparty=_book.treasury_of(market)),
            LicenceBought(settlement_id=market)]


def stall_price(simulation: Mapping[str, Any], stall: str, key: str, price: int) -> int:
    """A staple's price at the stall (section 5): Q-82's (``price``) times the market's supply factor of the definition
    the stall would draw first, at most twice; the cap when the market holds none of the group."""
    drawn = F.STALL_DRAWS_K.get(key)
    if drawn is None or not active(simulation):
        return price
    model, book = model_of(simulation), book_of(simulation)
    market = _s(quotes.profile(model, book, stall).get("settlement"))
    definitions = [_s(key) for key in _l(_d(_d(_d(model.get("settlements")).get(market)).get("accept")).get(drawn[0]))]
    pick = quotes.cheapest(model, book, market, definitions)
    level = (min(F.STALL_FACTOR_CAP_K, quotes.factor(model, market, pick[0], quotes.held(model, book, market, pick[0])))
             if pick else F.STALL_FACTOR_CAP_K)
    if not price:
        return 0
    dear = max(1, F.half_up(price * level, F.K))
    return min(dear, _coarse_most(model, market, level)) if key == "coarse_ration" else dear


def least_at_stalls(simulation: Mapping[str, Any], definition_id: str) -> int | None:
    """The least any stall asks today for ``definition_id`` (``None`` where none sells it): below its written price
    where food is plentiful or a coarse ration is capped, and nothing may be sold on for more than a share of it."""
    from app.apps.rpg.rules.interactions.gear_items import copper_of

    prices = [stall_price(simulation, _s(stall), _s(_d(offer).get("offer_key")), copper_of(_d(offer).get("price")))
              for stall, offers in _d(_d(_sections.world_model_of(simulation)).get("offers")).items()
              for offer in _l(offers) if _d(offer).get("staple") is True
              and any(_d(row).get("item_id") == definition_id for row in _l(_d(_d(offer).get("effects")).get("items_added")))]
    return min(prices, default=None)


def _coarse_most(model: Mapping[str, Any], market: str, level: int) -> int:
    """The most a coarse ration costs in ``market``: a share of what a day's work pays there, since a world whose meals
    are dear would price it out of the reach of the hands it is for (improvements-after-vesper-9.md, 3)."""
    day = int(_d(_d(model.get("settlements")).get(market)).get("wage_k") or 0) * F.WORK_HOURS_A_DAY // F.WORK_DAY_HOURS
    share = min(F.COARSE_DEAREST_K, F.COARSE_DAY_K * max(level, F.K) // F.K)
    return max(1, day * share // F.K ** 2)


def service_level(simulation: Mapping[str, Any], provider: Mapping[str, Any]) -> int:
    """The price level of a settlement's lodging and meals by its wealth class (section 16), in thousandths."""
    model = model_of(simulation)
    settlement = _s(provider.get("settlement")) or market_here(simulation)
    wealth = _s(_d(_d(model.get("settlements")).get(settlement)).get("class"))
    return F.SERVICE_LEVEL_K.get(wealth, F.K)


def stall_draw(simulation: Mapping[str, Any], stall: str, key: str, count: int, paid: int) -> MarketGoodsMoved | None:
    """What the provisions stall draws from its market for ``count`` of staple ``key`` the hero just paid ``paid``
    for (section 5): whole units from the cheapest asks here, else imported at the base price, its remainder kept in
    thousandths, and any loss covered by its cash, its treasury's, then the stall's guarantee."""
    drawn = F.STALL_DRAWS_K.get(key)
    book = book_of(simulation)
    if drawn is None or not active(simulation) or _book.part_of(book, stall) != _book.HOLDERS:
        return None
    model = model_of(simulation)
    group, per = drawn
    profile = quotes.profile(model, book, stall)
    market = _s(profile.get("settlement"))
    keeps = _d(_book.record(book, stall).get(_book.KEEPS))
    kept = int(keeps.get(group) or 0)
    need = per * count
    units = 0 if kept >= need else -(-(need - kept) // F.K)
    left_over = kept + units * F.K - need
    definitions = [_s(row) for row in _l(_d(_d(_d(model.get("settlements")).get(market)).get("accept")).get(group))]
    work = dict(book)
    payments: list[tuple[str, int]] = []
    moves: list[dict[str, Any]] = []
    wanted = units
    while wanted > 0:
        pick = quotes.cheapest(model, work, market, definitions, exclude=stall)
        if pick is None:
            break
        definition, holder, reference_k = pick
        have = quotes.count_of(work, holder, market, definition)
        taken = min(wanted, have)
        payments.append((holder, quotes.ask(reference_k, quotes.margin(model, work, holder), taken)))
        moves.append({"holder": holder, "market": market, "definition": definition, "delta": -taken})
        work = _book.move_goods(work, holder, market, definition, -taken)
        wanted -= taken
    imported = wanted * quotes.base(model, definitions[0]) if wanted and definitions else wanted * F.BASE[group]
    cost = sum(amount for _, amount in payments) + imported
    funds = _book.cash_of(book, stall) + paid
    short = max(0, cost - funds)
    treasury = _s(profile.get("owner"))
    from_treasury = min(short, _book.cash_of(book, treasury)) if treasury and _book.part_of(book, treasury) else 0
    transfers: list[dict[str, Any]] = []
    if from_treasury:
        transfers.append({"from": treasury, "to": stall, "amount": from_treasury, "why": "the stall's loss"})
    if short - from_treasury:
        transfers.append({"from": STALL_GUARANTEE, "to": stall, "amount": short - from_treasury,
                          "why": "the stall's guarantee"})
    transfers += [{"from": stall, "to": holder, "amount": amount, "why": "drawn for the stall"}
                  for holder, amount in payments if amount]
    if imported:
        transfers.append({"from": stall, "to": _book.OUTSIDE, "amount": imported, "why": "imported for the stall"})
    return MarketGoodsMoved(moves=moves, transfers=transfers, keeps={stall: {**{k: int(v) for k, v in keeps.items()},
                                                                              group: left_over}})


def last_offered(simulation: Mapping[str, Any], source: str) -> dict[tuple[str, str], int]:
    """The day each market and group last offered work of the kind ``source`` (a haul, a shortage), by quest row or a
    broker's opportunity (guilds-and-fixers.md, 7)."""
    from app.apps.rpg.foundation.state import broker_record as brokers_state

    recent = {(_s(_d(q.get(source)).get("market")), _s(_d(q.get(source)).get("group"))): _int(_d(q.get(source)).get("day"))
              for q in _quests(simulation) if _d(q.get(source))}
    for row in brokers_state.opportunities(simulation).values():
        facts = _d(row.get("facts"))
        if row.get("source") == source and row.get("state") in {"open", "claimed"}:
            key = (_s(facts.get("market")), _s(facts.get("group")))
            recent[key] = max(recent.get(key, 0), _int(facts.get("day")))
    return recent


def person_account(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int]:
    """Who pays a person's hire and what it can pay: their own holder account within its cash, else their
    household within 5% of its cash (section 7)."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade

    if not market_trade.active(simulation):
        return "", 0
    book = market_trade.book_of(simulation)
    if _book.part_of(book, npc_id) == _book.HOLDERS:
        return npc_id, _book.cash_of(book, npc_id)
    account = market_trade.household_of_person(simulation, npc_id, "")
    if not account or not _book.part_of(book, account):
        return "", 0
    return account, _book.cash_of(book, account) * 5 // 100


__all__ = ["STALL_GUARANTEE", "active", "ask_for", "ask_split", "asking_at", "book_of", "class_of_person",
           "holder_count", "household_of_person", "is_market_offer", "last_offered", "least_at_stalls",
           "licence_bought", "licence_due", "market_here", "market_name", "model_of", "payee", "person_account",
           "reward_paid", "service_level", "stall_draw", "stall_price", "taxed", "today", "with_margins"]

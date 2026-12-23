"""Trade (RQ-2.3; docs/rpg/design/economy.md): buying from and selling to the people who trade where the hero stands.

The world's economy section says who sells what, at what price and stock, and what each buys back (RQ-2.0). The
rule reads it with the campaign's stock and the hero's purse and pack, and says what happens as changes: coin paid
or earned, goods taken or handed over, a need eased, a room reserved, the stock left, and the trade remembered.
A world without an economy section (the starter town until RQ-2.8) has no trade here; ``trade`` returns ``None``.

What is bought or sold, from or to whom, and how many is the reading's (evolution roadmap EV-9): an offer or a thing,
by id, and a seller or buyer, by id. No word of the line is read here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ItemAdded,
    ItemRemoved,
    PurseChanged,
    ServiceReserved,
    StateChange,
    StockTaken,
    TradeRemembered,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy import currency, market_trade
from app.apps.rpg.rules.economy import figures as _figures
from app.apps.rpg.rules.economy import markets as _markets
from app.apps.rpg.rules.consequences import closed_providers, price_factor, waived
from app.apps.rpg.rules.interactions import ammunition
from app.apps.rpg.rules.interactions.gear_cards import told as item_facts
from app.apps.rpg.rules.routines import MINUTES_PER_DAY
from app.apps.rpg.rules.survival import WATERSKIN
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.foundation.state.sections import COIN_WORTH

COPPER = COIN_WORTH
# What moves a price (economy.md): an offer nearly gone, a region whose trade the roads choke, a seller who trusts the
# hero, and a haggle won with them today.
SCARCE_SHARE, SCARCE_MARKUP = 0.2, 1.25
CHOKED_TRADE, CHOKED_MARKUP = 40.0, 1.20
TRUSTED, TRUSTED_DISCOUNT = 50, 0.90
HAGGLE_DISCOUNT = 0.90
MOST_AT_ONCE = 10  # goods bought in one go (the playtest: "two Healing Potions" bought one)
DEALINGS_TOLD = 3  # the most of the hero's past trades with someone that their line's writer is told


def copper(price: Mapping[str, Any]) -> int:
    return sum(int(price.get(coin) or 0) * value for coin, value in COPPER.items())


def coins(total: int, simulation: Any = None) -> str:
    """A sum as the play screen says it, in the campaign's world's money: "1 gold, 2 silver", "150 credits"."""
    return currency.say(_sections.world_model_of(simulation) if isinstance(simulation, Mapping) else None, total)


def dealings_with(simulation: Mapping[str, Any], provider_id: str, *, met: bool = False) -> tuple[str, ...]:
    """The hero's last trades with ``provider_id`` from the campaign's ledger (``TradeRemembered``), oldest first, as
    their line's writer is told them: "the hero bought 2 × Healing Potion from them for 6 silver". ``met``: those with the one they take the hero for now
    (stealth-and-intrigue.md, 18), not all the hero knows of."""
    from app.apps.rpg.rules.intrigue.rows import same_one

    rows = [_d(row) for row in _l(_d(simulation.get("trade")).get("ledger"))
            if _s(_d(row).get("provider_id")) == provider_id and _s(_d(row).get("what"))
            and (not met or same_one(simulation, provider_id, _d(row)))]
    told: list[str] = []
    for row in rows[-DEALINGS_TOLD:]:
        what, paid = _s(row.get("what")), int(row.get("copper") or 0)
        price = f"for {coins(paid, simulation)}" if paid else "for nothing"
        told.append(f"the hero sold them {what} {price}" if _s(row.get("deal")) == "sold"
                    else f"the hero bought {what} from them {price}")
    return tuple(told)


@dataclass(frozen=True)
class TradeOutcome:
    """What the player's trade did: its changes, how to say it, and whether it was refused."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    kind: str = ""  # bought, sold, listed, refused


def _providers_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The sellers where the hero stands: those here and present, a market's stalls at its market place (they stand
    there with no one to be present), and a settlement's provisions stall anywhere in it (``rules/economy/staples.py``,
    needs.md)."""
    from app.apps.rpg.rules.homes import living, moved_to
    from app.apps.rpg.rules.intrigue import captives
    from app.apps.rpg.rules.occupation import handed
    from app.apps.rpg.rules.survival import land_of
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    closed = closed_providers(simulation)  # a seller the world's facts closed (rules/consequences.py)
    settlement = _s(land_of(_d(_d(world.get("locations")).get(location))).get("settlement"))
    not_free = captives.held(simulation)
    moved = set(living(simulation))  # who moved (lives-that-change.md, section 3)

    def here(provider_id: str, provider: Mapping[str, Any]) -> bool:
        kept = kinship.kept_stall(simulation, provider_id)  # a dead seller's stall run for their child (family.md, 5):
        if kept is not None:  # it stands where it stood while someone runs it, their day kept whole
            return bool(kept["runner"]) and _s(provider.get("location_id")) == location
        if provider_id in not_free:  # nobody trades while held (stealth-and-intrigue.md, 15)
            return False
        if provider.get("always_present") is True:
            return bool(settlement) and _s(provider.get("settlement")) == settlement
        if provider_id in moved and moved_to(simulation, provider_id) != settlement_of(
                world, _s(provider.get("location_id"))):  # a counter whose keeper moved away: their heir keeps it
            heir = handed(simulation, provider_id)
            return bool(heir) and _s(provider.get("location_id")) == location and (not present or heir in present)
        if provider.get("stands") is True:
            return _s(provider.get("location_id")) == location
        return _s(provider.get("location_id")) == location and (not present or provider_id in present)

    from app.apps.rpg.rules.belief.days import stall_shut

    people, today = _d(world.get("npcs")), _today(simulation)
    # A believer's stall is shut on a no-work day of their creed (belief-and-culture.md, 8, Q-526); others trade.
    return [_d(provider) for provider_id, provider in _d(world.get("providers")).items()
            if here(provider_id, _d(provider)) and provider_id not in closed
            and not (provider_id in people and stall_shut(simulation, handed(simulation, provider_id) or provider_id,
                                                          today))]  # the heir's creed, for a counter handed on


def sellers_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The people here who sell something."""
    return [provider for provider in _providers_here(simulation) if _offers(simulation, provider)]


def _offers(simulation: Mapping[str, Any], provider: Mapping[str, Any]) -> list[dict[str, Any]]:
    provider_id = _s(provider.get("provider_id"))
    offers = [_d(offer) for offer in _l(_d(_d(_sections.world_model_of(simulation)).get("offers")).get(provider_id))]
    if provider_id.startswith(_markets.PERMITS_PREFIX):  # the licences of the laws in force (powers.md, section 9)
        from app.apps.rpg.rules.crime import licences

        offers += [_markets.permit_offer(provider_id, row)
                   for row in licences.for_sale(simulation, provider_id.removeprefix(_markets.PERMITS_PREFIX))]
    if provider_id.startswith("stall:"):  # a power whose every teacher and writing is lost (powers.md, section 9)
        from app.apps.rpg.rules.powers import learning

        offers += learning.for_sale(simulation, provider_id)
    return offers


offers_of = _offers  # a seller's offers, for the journey's stocking up (session/turn/travel.py)


def _today(simulation: Mapping[str, Any]) -> int:
    return routines.clock(simulation) // MINUTES_PER_DAY


def stock_left(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> int | None:
    """How many of ``offer`` its seller has left; ``None`` when the world does not count it.

    What a sale left grows back by the offer's ``restock_per_day`` for each day since, up to its stock; an offer the
    world gives no rate is stocked afresh each day (an inn's rooms, the day's meals: economy.md)."""
    if offer.get("stock") is None or offer.get("staple") is True:
        return None  # unlimited: a staple never sells out (needs.md)
    full = int(offer.get("stock") or 0)
    kept = _d(_d(simulation.get("trade")).get("stock")).get(_s(offer.get("offer_id")))
    if kept is None:
        return full
    sale = _d(kept) if isinstance(kept, Mapping) else {"remaining": kept, "day": 0}  # an older campaign's count
    rate = full if offer.get("restock_per_day") is None else int(offer.get("restock_per_day") or 0)
    days = max(0, _today(simulation) - int(sale.get("day") or 0))
    return min(full, int(sale.get("remaining") or 0) + rate * days)


def _trade_access(simulation: Mapping[str, Any], location_id: str) -> float | None:
    """The causal runtime's trade access of the region a place is in; ``None`` where it keeps none."""
    region = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id)).get("region_id"))
    cell = _d(_d(_d(_d(simulation.get("causal_world_runtime")).get("state")).get("cells")).get(region))
    value = _d(cell.get("values")).get("trade_access")
    return float(value) if isinstance(value, (int, float)) else None


def haggled(simulation: Mapping[str, Any], provider_id: str) -> bool:
    """Whether a haggle with this seller was won today."""
    today = _today(simulation)
    return any(_s(_d(row).get("kind")) == "haggle" and _s(_d(row).get("target_id")) == provider_id
               and _s(_d(row).get("band")) != "failure" and int(_d(row).get("minute") or -1) // MINUTES_PER_DAY == today
               for row in _l(_d(simulation.get("checks")).get("history")))


def price_of(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any]) -> tuple[int, list[str]]:
    """What ``offer`` costs now, in copper, and why it differs from its price (economy.md), and the world's facts
    (``rules/consequences.py``: a seller's or region's prices moved, an offer given free once)."""
    provider_id = _s(provider.get("provider_id"))
    free = waived(simulation, provider_id, _s(offer.get("offer_key")) or _s(offer.get("offer_id")).rsplit(":", 1)[-1])
    if free:
        return 0, [free]
    economy = market_trade.active(simulation)
    if economy and market_trade.is_market_offer(offer):  # a trade good: its market's ask (world-economy.md, 9)
        discount, why = discount_of(simulation, provider)
        return market_trade.ask_for(simulation, provider_id, _s(offer.get("market_good")), 1, discount), why
    price = copper(_d(offer.get("price")))
    if economy and offer.get("staple") is True:  # the stall's staples follow the market's supply (world-economy.md, 5)
        price = market_trade.stall_price(simulation, provider_id, _s(offer.get("offer_key")), price)
    elif economy and _s(offer.get("service_kind")) in {"lodging", "meal"}:  # by the settlement's class (16)
        price = _figures.half_up(price * market_trade.service_level(simulation, provider), _figures.K)
    from app.apps.rpg.rules.dialogue.disposition import trust_met

    factor, why = price_factor(simulation, provider_id, _s(provider.get("location_id")))
    left, full = stock_left(simulation, offer), int(offer.get("stock") or 0)
    if left is not None and full and left <= full * SCARCE_SHARE:
        factor, why = factor * SCARCE_MARKUP, [*why, "it is nearly gone"]
    access = _trade_access(simulation, _s(provider.get("location_id")))
    if access is not None and access < CHOKED_TRADE:
        factor, why = factor * CHOKED_MARKUP, [*why, "the roads choke trade"]
    if trust_met(simulation, provider_id) >= TRUSTED:
        factor, why = factor * TRUSTED_DISCOUNT, [*why, "you are trusted"]
    if haggled(simulation, provider_id):
        factor, why = factor * HAGGLE_DISCOUNT, [*why, "you haggled"]
    from app.apps.rpg.rules.brokers.perks import discount

    percent, broker = discount(simulation, provider_id)  # a broker's members' price here (guilds-and-fixers.md, 12)
    if percent:
        factor, why = factor * (100 - percent) / 100, [*why, f"{broker}'s members pay less"]
    from app.apps.rpg.rules.settings import amount

    if (percent := amount(simulation, "prices")) != 100:  # the campaign's prices (settings.md): no reason told
        factor *= percent / 100
    return (price if factor == 1.0 else max(1, round(price * factor))), why


def discount_of(simulation: Mapping[str, Any], provider: Mapping[str, Any]) -> tuple[int, list[str]]:
    """What moves the hero's ask for a market good, in thousandths, and why (world-economy.md, section 9): the world's
    facts, trust, a haggle won and the Prices setting; never the scarcity or the choked roads, which the stock shows."""
    provider_id = _s(provider.get("provider_id"))
    from app.apps.rpg.rules.dialogue.disposition import trust_met

    factor, why = price_factor(simulation, provider_id, _s(provider.get("location_id")))
    if trust_met(simulation, provider_id) >= TRUSTED:
        factor, why = factor * TRUSTED_DISCOUNT, [*why, "you are trusted"]
    if haggled(simulation, provider_id):
        factor, why = factor * HAGGLE_DISCOUNT, [*why, "you haggled"]
    from app.apps.rpg.rules.brokers.perks import discount

    member_percent, broker = discount(simulation, provider_id)  # a broker's members' price (guilds-and-fixers.md, 12)
    if member_percent:
        factor, why = factor * (100 - member_percent) / 100, [*why, f"{broker}'s members pay less"]
    from app.apps.rpg.rules.settings import amount

    if (percent := amount(simulation, "prices")) != 100:
        factor *= percent / 100
    return max(0, round(factor * _figures.K)), why


def _paid_to(simulation: Mapping[str, Any], provider: Mapping[str, Any], fallback: str = "sink:trade") -> str:
    """The account a seller's or buyer's coin moves to or from (world-economy.md, section 4): the provider's holder,
    else ``fallback`` (a sink for what is paid, a source for what is earned). A stall kept for a dead seller's child
    pays the child's account (family.md, section 5), where the estate opened one."""
    provider_id = _s(provider.get("provider_id"))
    from app.apps.rpg.rules.occupation import handed

    kept = kinship.kept_stall(simulation, provider_id)
    own = market_trade.payee(simulation, provider_id, fallback)
    if kept:
        return market_trade.payee(simulation, kept["heir"], own)
    heir = handed(simulation, provider_id)  # a counter handed on pays who keeps it now, or their household
    return market_trade.household_of_person(simulation, heir, own) if heir else own


def _purse(simulation: Mapping[str, Any]) -> int:
    player = _d(_sections.player_state_of(simulation))
    return copper(_d(_d(_sections.inventory_state_of(player)).get("currency") or player.get("currency")))


purse = _purse  # the hero's coin in copper, for stocking up for the road (session/turn/travel.py)


def _listing(simulation: Mapping[str, Any], provider: Mapping[str, Any], offers: list[dict[str, Any]], *,
             unnamed: bool) -> str:
    listed = ", ".join(f"{_s(offer.get('label'))} ({'; '.join((coins(price_of(simulation, provider, offer)[0], simulation), *_seen(simulation, offer)))})"
                       for offer in offers)
    return f"{_s(provider.get('provider_name'))} offers: {listed}." + (" Nothing is sold until you name one." if unnamed else "")


def _word_here(simulation: Mapping[str, Any]) -> list[str]:
    """The word of prices elsewhere a market's listing tells, as the past with its age (world-economy.md, 17)."""
    from app.apps.rpg.rules.economy.story import news_line

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    line = news_line(simulation, market) if market else ""
    return [line] if line else []


def _seen(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> tuple[str, ...]:
    """What a listing says of an offer's piece of gear as it would be made now (gear-and-items.md section 9): its
    rarity and what it gives, and every gain and loss against what the hero wears in its place."""
    from app.apps.rpg.rules.interactions.gear_cards import compare
    from app.apps.rpg.rules.interactions.equipment_runtime import gear_of

    items = [_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))]
    if len(items) != 1 or not _s(items[0].get("item_id")):
        return ()
    item = items[0]
    kind = ammunition.types_of(simulation).get(ammunition.offered_type(simulation, item))
    if kind is not None:  # shots: how many the hero has of them already (ammunition.md, 9)
        from app.apps.rpg.rules.combat.shots import counted

        return (f"you have {ammunition.count(simulation, kind.id)}" if counted(simulation) else "shots aren't counted here",)
    snap = gear_of(simulation, {"item_id": _s(item.get("item_id")), "name": _s(item.get("name")),
                                "type": _s(item.get("type")),
                                **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})})
    return tuple(part for part in (item_facts(snap), _s(compare(simulation, snap).get("text"))) if part)


def buy(simulation: Mapping[str, Any], target_id: str = "", seller_id: str = "",
        quantity: int | None = None, item_id: str = "", *, bundles: bool = False) -> TradeOutcome | None:
    """Buying what the reading names (an offer, or a thing on offer, by id) from someone here who sells it (the
    seller it names, else any here); a seller's offers when it names none of them. A ``quantity`` of shots is made up to
    whole bundles, unless it counts ``bundles``."""
    if not _d(_d(_sections.world_model_of(simulation)).get("offers")):
        return None
    sellers = [provider for provider in _providers_here(simulation) if _offers(simulation, provider)]
    candidates = [provider for provider in sellers if _s(provider.get("provider_id")) == seller_id] if seller_id else sellers
    if seller_id and not candidates:
        return TradeOutcome(lines=["No one here by that name sells anything."], refused=True, kind="refused")
    matches = [(provider, offer) for provider in candidates for offer in _offers(simulation, provider)
               if target_id and (_s(offer.get("offer_id")) == target_id or target_id in {
                   _s(_d(item).get("item_id")) for item in _l(_d(offer.get("effects")).get("items_added"))})]
    if not matches and target_id in _carried(simulation):  # gear named: the one here who improves it (EV-5)
        matches = [(provider, offer) for provider in candidates for offer in _offers(simulation, provider)
                   if _s(offer.get("service_kind")) == "upgrade"
                   and _slot(simulation, _carried(simulation)[target_id]) in _l(_d(offer.get("recipe")).get("slots"))]
        item_id = target_id
    if matches and market_trade.active(simulation):
        goods = [(provider, offer) for provider, offer in matches if market_trade.is_market_offer(offer)]
        if goods:
            return _buy_goods(simulation, goods, quantity)
    if not matches:
        if len(candidates) == 1 or (candidates and not target_id):  # nothing named: what each here sells
            return TradeOutcome(lines=[*(_listing(simulation, provider, _offers(simulation, provider), unnamed=True)
                                         for provider in candidates), *_word_here(simulation)],
                                kind="listed")
        return TradeOutcome(lines=["No one here sells that."], refused=True, kind="refused")
    # Several here sell it (a town's made stallholders, population.md; the provisions stall): the author's own seller
    # first, then a made one, the stall last; the reading names a seller when the hero speaks to one.
    # One who takes the hero for somebody else comes after the rest (stealth-and-intrigue.md, 7).
    from app.apps.rpg.rules.intrigue.gate import fooled

    provider, offer = min(matches, key=lambda pair: (fooled(simulation, _s(pair[0].get("provider_id"))),
                                                     _s(pair[0].get("provider_id")).startswith("stall:"),
                                                     _s(pair[0].get("provider_id")).startswith("pop:")))
    name, label = _s(provider.get("provider_name")), _s(offer.get("label"))
    price, why = price_of(simulation, provider, offer)
    left = stock_left(simulation, offer)
    if left is not None and left <= 0:
        return TradeOutcome(lines=[f"{label} is sold out."], refused=True, kind="refused")
    kind = _s(offer.get("service_kind"))
    if kind == "upgrade":  # a carried piece of gear improved by a tier (EV-5)
        return improve(simulation, provider, offer, item_id=item_id)
    if kind == "hire":  # a pack animal or a cart for a day (world-economy.md, 20)
        return _hire(simulation, provider, offer, price, why)
    if kind == "tank_fuel":  # tank fuel into a ride's tank (travel-modes.md, section 8)
        return fill_tank(simulation, provider, offer, price, quantity=quantity, ride_id=item_id)
    told: tuple[list[StateChange], list[str]] = ([], [])
    if kind == "paid_information":  # what is going about here, for a price (EV-4; heard as ``paid``, news-and-reputation.md, 6)
        from app.apps.rpg.rules.rumours import news_here, tell

        told = tell(simulation, news_here(simulation, routines.hero_location(simulation)), source="paid")
        if not told[1]:
            return TradeOutcome(lines=[f"{name} has nothing new to tell you."], refused=True, kind="refused")
    purse = _purse(simulation)
    if purse < price:
        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(price, simulation)} and you have {coins(purse, simulation)}."],
                            refused=True, kind="refused")
    effects = _d(offer.get("effects"))
    # Goods by the count asked, as many as are left and the purse covers; a room, a meal or a drink is one.
    from app.apps.rpg.rules.economy.ammunition_trade import bundles_asked

    quantity = bundles_asked(simulation, offer, quantity, bundles=bundles)
    asked = max(1, min(MOST_AT_ONCE, quantity or 1)) if kind in {"shop_goods", "staples"} else 1
    count = min(asked, left if left is not None else asked, purse // price if price else asked)
    what = label if count == 1 else f"{count} × {label}"
    changes: list[StateChange] = ([PurseChanged(delta_copper=-price * count, reason=f"bought {what} from {name}",
                                                counterparty=_paid_to(simulation, provider))] if price else [])
    lines = ([f"You pay {coins(price * count, simulation)} to {name} for {what}" + (f" ({', '.join(why)})" if why else "")
              + ". The transaction is complete."] if price else
             [f"{name} gives you {in_sentence(what)} for nothing" + (f" ({', '.join(why)})" if why else "") + "."])
    if count < asked:
        lines.append(f"That is all {'there is' if left is not None and left < asked else 'you can afford'} of {label}.")
    for item in _l(effects.get("items_added")):
        item = _d(item)
        made = bought_items(simulation, item, label=label, count=count, offer_copper=copper(_d(offer.get("price"))))
        changes += made
        lines += [f"The {added.name} ({facts})." for added in made  # its rarity and what it gives (gear-and-items.md 9)
                  if isinstance(added, ItemAdded) and (facts := item_facts(added.gear))]
    if any(_s(_d(item).get("item_id")) == WATERSKIN for item in _l(effects.get("items_added"))):
        changes += full_skins(simulation, count)  # a waterskin is sold full (needs.md)
    if kind in {"meal", "drink"}:  # eaten at the counter, by its size and quality (needs.md)
        from app.apps.rpg.rules import survival
        from app.apps.rpg.rules.economy.pricing import meal_quality

        world = _d(_sections.world_model_of(simulation))
        quality = _s(offer.get("quality")) or (meal_quality(world, copper(_d(offer.get("price")))) if kind == "meal"
                                               else "plain")
        fed = survival.nourishment(simulation, {"category": kind, "quality": quality, "kcal": offer.get("kcal"),
                                                "ml": offer.get("ml")})
        now = routines.clock(simulation)
        eased, said = survival.eaten(simulation, fed, now=now, roll_key=f"{_s(offer.get('offer_id'))}:{now}",
                                     by="counter")  # a meal eaten at the counter is chosen (belief-and-culture.md, 6)
        changes += eased
        lines.append(" ".join(part for part in (f"It eases your {fed['need']}.", said) if part))
    if told[1]:
        changes += told[0]
        lines += [f"{name} tells you: {line}" for line in told[1]]
    if kind == "lodging":
        changes.append(ServiceReserved(offer_id=_s(offer.get("offer_id")), service_kind=kind,
                                       provider_id=_s(provider.get("provider_id")), provider_name=name, label=label,
                                       duration=_s(effects.get("duration")) or "one_night"))
    if left is not None:
        changes.append(StockTaken(offer_id=_s(offer.get("offer_id")), remaining=left - count, day=_today(simulation)))
    if offer.get("staple") is True and (drawn := market_trade.stall_draw(
            simulation, _s(provider.get("provider_id")), _s(offer.get("offer_key")), count, price * count)):
        changes.append(drawn)  # what the stall sold, drawn from its market (world-economy.md, 5)
    changes.append(TradeRemembered(provider_id=_s(provider.get("provider_id")), provider_name=name, deal="bought",
                                   what=what, copper=price * count))
    return TradeOutcome(changes=changes, lines=lines, kind="bought")


def _buy_goods(simulation: Mapping[str, Any], matches: list[tuple[dict[str, Any], dict[str, Any]]],
               quantity: int | None) -> TradeOutcome:
    """Trade goods bought from a market's holder (world-economy.md, sections 5, 9 and 20): the seller named, else the
    lowest ask here (equal asks to the lower holder id); as many as asked, as it has, as the hero can carry and pay
    for, each unit priced at the margin."""
    from app.apps.rpg.foundation.state.changes import MarketGoodsMoved
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.intrigue.gate import fooled

    market = market_trade.market_here(simulation)
    priced = []
    for provider, offer in matches:
        holder, definition = _s(provider.get("provider_id")), _s(offer.get("market_good"))
        if market_trade.holder_count(simulation, holder, definition) > 0:
            free = waived(simulation, holder, _s(offer.get("offer_key")))
            discount, why = (0, [free]) if free else discount_of(simulation, provider)
            priced.append((0 if free else market_trade.ask_for(simulation, holder, definition, 1, discount), holder,
                           provider, offer, discount, why, bool(free)))
    if not priced:
        label = _s(matches[0][1].get("label"))
        return TradeOutcome(lines=[f"No one here has any {label} left."], refused=True, kind="refused")
    fee = market_trade.licence_due(simulation)
    if fee and _purse(simulation) < fee:
        return _unlicensed(simulation, fee)
    _, holder, provider, offer, discount, why, free = min(
        priced, key=lambda row: (fooled(simulation, row[1]), row[0], row[1]))
    definition, name, label = _s(offer.get("market_good")), _s(provider.get("provider_name")), _s(offer.get("label"))
    asked = 1 if free else max(1, min(_figures.MOST_GOODS_AT_ONCE, quantity or 1))  # a gift is given once

    def cost(units: int) -> int:  # a gift (a waiver) costs nothing: no floor, no tax
        return 0 if free else market_trade.ask_for(simulation, holder, definition, units, discount)

    bulk = carrying.bulk_of(simulation, definition)
    room = carrying.room(simulation, market_trade.today(simulation))
    if bulk and room < bulk:
        return TradeOutcome(lines=[f"You can carry no more trade goods: you have {carrying.load(simulation)} of "
                                   f"{carrying.capacity(simulation, market_trade.today(simulation))} bulk. A pack "
                                   "animal or a cart would carry more."], refused=True, kind="refused")
    count = min(asked, market_trade.holder_count(simulation, holder, definition), room // bulk if bulk else asked)
    purse = _purse(simulation) - fee
    total = cost(count)
    while count > 0 and total > purse:
        count -= 1
        total = cost(count)
    if count <= 0:
        one = cost(1)
        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(one, simulation)} and you have "
                                   f"{coins(purse, simulation)}" + (" after the market's licence" if fee else "") + "."],
                            refused=True, kind="refused")
    what = label if count == 1 else f"{count} × {label}"
    _, tax = (0, 0) if free else market_trade.ask_split(simulation, holder, definition, count, discount)
    changes: list[StateChange] = market_trade.licence_bought(simulation, fee) if fee else []
    changes += ([PurseChanged(delta_copper=-total, reason=f"bought {what} from {name}",
                              counterparty=_paid_to(simulation, provider))] if total else [])
    passed = market_trade.taxed(simulation, holder, tax)  # the holder passes the market's tax to its treasury
    changes.append(MarketGoodsMoved(moves=[{"holder": holder, "market": market, "definition": definition,
                                            "delta": -count}], transfers=passed.transfers if passed else []))
    if tax:
        why = [*why, f"{coins(tax, simulation)} of it the market's tax"]
    for item in _l(_d(offer.get("effects")).get("items_added")):
        changes += bought_items(simulation, _d(item), label=label, count=count, offer_copper=total // count)
    changes.append(TradeRemembered(provider_id=holder, provider_name=name, deal="bought", what=what, copper=total))
    lines = ([f"You buy the market's licence from its clerk for {coins(fee, simulation)}."] if fee else [])
    lines += [f"You pay {coins(total, simulation)} to the {name.casefold()} for {what}"
             + (f" ({', '.join(why)})" if why else "") + "." if total else
             f"The {name.casefold()} gives you {in_sentence(what)} for nothing" + (f" ({', '.join(why)})" if why else "") + "."]
    if count < asked:
        reason = ("you can carry" if bulk and count == room // bulk else
                  "they have" if count == market_trade.holder_count(simulation, holder, definition) else "you can afford")
        lines.append(f"That is all {reason} of {label}.")
    return TradeOutcome(changes=changes, lines=lines, kind="bought")


def _hire(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any], price: int,
          why: list[str]) -> TradeOutcome:
    """A pack animal or a cart hired for a day (world-economy.md, section 20): kept through tomorrow, then it goes
    back; one of each kind at a time."""
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of, make

    name, label = _s(provider.get("provider_name")), _s(offer.get("label"))
    added = next((_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))), {})
    definition = _s(added.get("item_id"))
    if any(definition_id_of(row) == definition for row in _carried(simulation).values()):
        return TradeOutcome(lines=[f"You already have a {_s(added.get('name')).casefold() or label} hired."],
                            refused=True, kind="refused")
    if _purse(simulation) < price:
        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(price, simulation)}."], refused=True,
                            kind="refused")
    until = market_trade.today(simulation) + 1
    changes: list[StateChange] = ([PurseChanged(delta_copper=-price, reason=f"hired {label} from {name}",
                                                counterparty=_paid_to(simulation, provider))] if price else [])
    if _is_ride(simulation, definition):  # a row of its own, kept by the seller's place (travel-modes.md, 9)
        changes += ride_rows_made(simulation, definition, count=1, name=_s(added.get("name")),
                                  fields={carrying.HIRED_UNTIL: until, "seller": _s(provider.get("provider_id"))})
    else:
        item = make(simulation, definition, quantity=1, paid=0,
                    fallback={"name": _s(added.get("name")), "type": "mount"}, fields={carrying.HIRED_UNTIL: until})
        changes += [item] if item is not None else []
    changes.append(TradeRemembered(provider_id=_s(provider.get("provider_id")), provider_name=name, deal="bought",
                                   what=label, copper=price))
    return TradeOutcome(changes=changes, kind="bought", lines=[
        f"You pay {coins(price, simulation)} to {name} for {in_sentence(label)}" + (f" ({', '.join(why)})" if why else "")
        + ". It goes back at the end of tomorrow."])


def bought_items(simulation: Mapping[str, Any], item: Mapping[str, Any], *, label: str, count: int,
                 offer_copper: int) -> list[StateChange]:
    """An offer's item made for the buyer (gear-and-items.md section 3): an instance of its definition at the hero's
    level, worth the offer's own price before any modifier, so selling it back never pays more than it cost."""
    from app.apps.rpg.rules.interactions.gear_items import make

    each = max(1, int(item.get("quantity") or 1))
    if _is_ride(simulation, _s(item.get("item_id"))):  # one row per ride (travel-modes.md, section 9)
        return ride_rows_made(simulation, _s(item.get("item_id")), count=each * count, paid=offer_copper // each,
                              name=_s(item.get("name")) or label)
    added = make(simulation, _s(item.get("item_id")), quantity=each * count, paid=offer_copper // each,
                 fallback={"name": _s(item.get("name")) or label, "type": _s(item.get("type")),
                           **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})},
                 # its description, and food's and drink's size and quality (needs.md)
                 fields={**({"description": _s(item.get("description"))} if item.get("description") else {}),
                         **{key: item[key] for key in ("kcal", "ml", "quality", "permit", "teaches_powers", "device_uses",
                                                    "covers", "passes_for", "disguise_kit")
                            if item.get(key)}})
    return [added] if added is not None else []


def fill_tank(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any], price: int, *,
              quantity: int | None = None, ride_id: str = "") -> TradeOutcome:
    """Tank fuel bought into a ride's tank (travel-modes.md, section 8): the ride named, else the first with the
    party with room; up to its room, the offer's stock and the purse. Never in the pack."""
    from app.apps.rpg.foundation.state.changes import RideFuelAdded
    from app.apps.rpg.rules.assignment import named_row
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, rides_with_party

    def room_of(row: Mapping[str, Any]) -> int:
        return (int(definition_of(simulation, ride_id_of(row)).get("tank") or 0)
                - int(row.get("fuel_units") or 0))

    powered = [row for row in rides_with_party(simulation)
               if _s(definition_of(simulation, ride_id_of(row)).get("upkeep")) == "fuel"]
    row = named_row(powered, ride_id) if ride_id else next((row for row in powered if room_of(row) > 0), {})
    if not row:
        return TradeOutcome(lines=["You have nothing with a tank here to fill."], refused=True, kind="refused")
    left = stock_left(simulation, offer)
    units = min(room_of(row), quantity or room_of(row), left if left is not None else room_of(row),
                _purse(simulation) // max(1, price))
    if units <= 0:
        reason = ("Its tank is full." if room_of(row) <= 0 else
                  f"You cannot afford {_s(offer.get('label'))}: it costs {coins(price, simulation)} a unit.")
        return TradeOutcome(lines=[reason], refused=True, kind="refused")
    total = units * price
    name = _s(row.get("name")).casefold() or "ride"
    changes: list[StateChange] = [
        PurseChanged(delta_copper=-total, reason=f"fuel for your {name}", counterparty=_paid_to(simulation, provider)),
        RideFuelAdded(item_id=_s(row.get("item_id")), units=units)]
    if left is not None:
        changes.append(StockTaken(offer_id=_s(offer.get("offer_id")), remaining=left - units, day=_today(simulation)))
    return TradeOutcome(changes=changes, kind="bought", lines=[
        f"You fill the {name}'s tank with {units} unit{'s' if units > 1 else ''} for {coins(total, simulation)}."])


def _is_ride(simulation: Mapping[str, Any], definition_id: str) -> bool:
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    ride = ride_id_of({"definition_id": definition_id})
    return bool(ride) and bool(definition_of(simulation, ride))


def ride_rows_made(simulation: Mapping[str, Any], definition_id: str, *, count: int, paid: int = 0, name: str = "",
                   fields: Mapping[str, Any] | None = None) -> list[StateChange]:
    """``count`` rides of ``definition_id`` made for the hero, a row each (travel-modes.md, section 9), numbered from
    the campaign's counter (``passage.next_ride_number``, which only rises): ``carry:<ride>:<n>``, with the party."""
    from app.apps.rpg.foundation.state.changes import RideAdded
    from app.apps.rpg.rules.interactions.gear_items import make
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    ride_id = ride_id_of({"definition_id": definition_id})
    figures = definition_of(simulation, ride_id)
    number = max(1, int(_d(_sections.passage_of(simulation)).get("next_ride_number") or 1))
    made = make(simulation, definition_id, quantity=1, paid=paid, fallback={"name": name or ride_id, "type": "mount"})
    changes: list[StateChange] = []
    for index in range(max(0, count)):
        marks = {"ride": ride_id, "place": "with_party", **dict(fields or {})}
        if _s(figures.get("upkeep")) == "fuel":
            marks.update({"fuel_units": 0, "fuel_minutes_used": 0})
        changes.append(RideAdded(item_id=f"{definition_id}:{number + index}", name=made.name if made else name,
                                 definition_id=definition_id, number=number + index, category="mount",
                                 fields={**({key: value for key, value in made.fields.items()} if made else {}),
                                         **marks},
                                 gear=dict(made.gear) if made else {}))
    return changes


def full_skins(simulation: Mapping[str, Any], bought: int) -> list[StateChange]:
    """The water carried once ``bought`` full waterskins join the pack's."""
    from app.apps.rpg.foundation.state.changes import WaterskinChanged
    from app.apps.rpg.rules.survival import WATERSKIN_DRAUGHTS, body_of, waterskins

    skin = body_of(simulation)["waterskin"]
    kept = min(skin["draughts"], WATERSKIN_DRAUGHTS * waterskins(simulation))  # never more than the skins held
    held = kept + WATERSKIN_DRAUGHTS * bought
    return [WaterskinChanged(draughts=held, quality=skin["quality"] if kept else "clean")]


def _deals_in(simulation: Mapping[str, Any], shop: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.economy.ammunition_trade import deals_in

    shots, name = ammunition.type_of(simulation, item), _s(item.get("name")).casefold()
    if shots is not None:
        return bool(deals_in(simulation, _offers(simulation, shop), shots))
    return any(_s(offer.get("label")).casefold() == name for offer in _offers(simulation, shop))


def _buys(simulation: Mapping[str, Any], shop: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """A shop buys back what it sells, and the kinds of things its buy-back names; anything, where it names none. Shots
    go to whoever buys weapons, or sells shots of that type (ammunition.md, 5)."""
    kinds = {_s(kind).casefold() for kind in _l(_d(shop.get("buys")).get("item_types")) if _s(kind)}
    if ammunition.type_of(simulation, item) is not None:
        return not kinds or bool(kinds & {"weapon", ammunition.KIND}) or _deals_in(simulation, shop, item)
    return (not kinds or _deals_in(simulation, shop, item)
            or _s(item.get("category") or item.get("type")).casefold() in kinds)


def _carried(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    player = _d(_sections.player_state_of(simulation))
    return {_s(_d(row).get("item_id")): _d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))
            if _s(_d(row).get("item_id"))}


carried = _carried  # what the hero carries, by item id (the ask card's favour, real-people.md)


def _gear(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """A carried piece's snapshot (``equipment_runtime.gear_of``)."""
    from app.apps.rpg.rules.interactions.equipment_runtime import gear_of

    return gear_of(simulation, item)


def _slot(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    return _s(_gear(simulation, item).get("slot"))


def improve(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any], *,
            item_id: str = "") -> TradeOutcome:
    """A seller improves a piece of gear the hero carries by one tier (EV-5): the one named, else the first worn or
    carried that the recipe covers; for its materials and the offer's price, by the tier; up to the recipe's last
    tier. One piece of a stack is made again, a tier better (``gear.improved``: its place in its band up by an
    eighth, gear-and-items.md section 4), and it stays worn if it was; it never passes its band."""
    from app.apps.rpg.foundation.state.changes import ItemImproved, ItemRemoved
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import band_of, definition_id_of, hero_level

    name, label = _s(provider.get("provider_name")), _s(offer.get("label"))
    recipe = _d(offer.get("recipe"))
    carried = _carried(simulation)
    covered = [item for item in carried.values() if _slot(simulation, item) in _l(recipe.get("slots"))]
    worn = set(_d(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("equipment")).values())
    last = min(gear.MAX_TIERS, int(recipe.get("max_tier") or 3))

    def tier_of(row: Mapping[str, Any]) -> int:
        return int(_gear(simulation, row).get("tiers") or 0)

    # Unnamed: a piece that can still be improved before one at its last tier, and what is worn before what is carried.
    item = carried.get(item_id) if item_id else next(iter(sorted(
        covered, key=lambda row: (tier_of(row) >= last, row.get("item_id") not in worn))), None)
    if item is None or _slot(simulation, item) not in _l(recipe.get("slots")):
        return TradeOutcome(lines=[f"{name} has nothing of yours to improve that way."], refused=True, kind="refused")
    item_name = _s(item.get("name")) or _s(item.get("item_id"))
    tier = tier_of(item)
    if tier >= last:
        return TradeOutcome(lines=[f"The {item_name} can be improved no further."], refused=True, kind="refused")
    level = hero_level(simulation)
    before = _gear(simulation, item)
    after = gear.improved(before, band_of(simulation), wearer_level=level)
    # A tier is an eighth of the band, so in a narrow band one eighth may change no number: the work goes on to the
    # next place where one changes, as one tier (gear-and-items.md section 4). Nothing changes anywhere (the top of
    # its band, or numbers a running campaign's piece kept above it): refused, and nothing is paid.
    def read(piece: Mapping[str, Any]) -> list[tuple[dict[str, int], dict[str, int]]]:
        """What the hero reads of a piece now and as they grow to its own level: rows below them are past."""
        return [(gear.row_for(piece, wearer), gear.bonuses_for(piece, wearer))
                for wearer in range(level, max(level, int(piece.get("level") or 1)) + 1)]

    while read(after) == read(before) and after.get("position") is not None and float(after["position"]) < 1.0:
        after = gear.improved(after, band_of(simulation), wearer_level=level)
    if read(after) == read(before):
        return TradeOutcome(lines=[f"The {item_name} is as good as that work can make it."],
                            refused=True, kind="refused")
    if int(after.get("tiers") or 0) != tier + 1:
        after = {**{key: value for key, value in after.items() if key != "fingerprint"}, "tiers": tier + 1}
        after["fingerprint"] = gear.fingerprint(after)
    # what the hero reads now: the row's numbers and its properties' strengths (a ring's grow by steps)
    old_row = {**gear.row_for(before, level), **gear.bonuses_for(before, level)}
    new_row = {**gear.row_for(after, level), **gear.bonuses_for(after, level)}
    needed = [_d(row) for row in _l(recipe.get("materials"))]
    by_definition = {definition_id_of(row): row_id for row_id, row in carried.items()}
    needed = [{**row, "item_id": by_definition.get(_s(row.get("item_id")), _s(row.get("item_id")))} for row in needed]
    for row in needed:
        stack = _d(carried.get(_s(row.get("item_id"))))
        held = int(stack.get("qty") or stack.get("quantity") or 0)
        if held < int(row.get("quantity") or 1):
            material = _s(_d(carried.get(_s(row.get("item_id")))).get("name")) or _s(row.get("item_id"))
            return TradeOutcome(lines=[f"{name} needs {int(row.get('quantity') or 1)} × {material} for that."],
                                refused=True, kind="refused")
    price = price_of(simulation, provider, offer)[0] * (tier + 1)
    if _purse(simulation) < price:
        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(price, simulation)}."], refused=True, kind="refused")
    changes: list[StateChange] = ([PurseChanged(delta_copper=-price, reason=f"{label} from {name}",
                                                counterparty=_paid_to(simulation, provider))] if price else [])
    changes += [ItemRemoved(item_id=_s(row.get("item_id")), quantity=int(row.get("quantity") or 1)) for row in needed]
    changes.append(ItemImproved(item_id=_s(item.get("item_id")), tier=tier + 1, new_item_id=gear.instance_id(after),
                                gear=after))
    changes.append(TradeRemembered(provider_id=_s(provider.get("provider_id")), provider_name=name, deal="bought",
                                   what=f"{label}: {item_name}", copper=price))
    gains = ", ".join(f"{key.replace('_', ' ')} {old_row.get(key, 0)} to {value}" for key, value in new_row.items()
                      if value != old_row.get(key)) or "the gain shows as you grow into it"
    return TradeOutcome(changes=changes, kind="bought", lines=[
        f"{name} works on your {item_name} for {coins(price, simulation)}: it is tier {tier + 1} now ({gains})."])


def paid_by(simulation: Mapping[str, Any], shop: Mapping[str, Any]) -> str:
    """The account a buyer's coin comes from."""
    return _paid_to(simulation, shop, "mint:sale")


def in_hand(simulation: Mapping[str, Any], account: str, wanted: int) -> int:
    """What a buyer can pay of ``wanted``: sellers buy with their cash, where the world has an economy (Q-231)."""
    if not market_trade.active(simulation) or account.startswith("mint:"):
        return wanted
    from app.apps.rpg.foundation.state.coin_book import cash_of

    return min(wanted, cash_of(market_trade.book_of(simulation), account))


def sell(simulation: Mapping[str, Any], item_id: str = "", buyer_id: str = "", quantity: int | None = None, *,
         bundles: bool = False) -> TradeOutcome | None:
    """Selling one of something the hero carries (by id) to a shopkeeper here (the buyer the reading names, else the
    one here who deals in it): half the price of goods they sell themselves, a token for other goods, and nothing
    for what a quest gave. Shots go by the bundle (``ammunition_trade.sold``)."""
    world = _d(_sections.world_model_of(simulation))
    if not _d(world.get("providers")):
        return None
    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    item = next((_d(row) for row in _l(store.get("items"))
                 if item_id and _s(_d(row).get("item_id") or _d(row).get("id")) == item_id), None)
    if item is None:
        return TradeOutcome(lines=["You carry nothing by that name to sell."], refused=True, kind="refused")
    name = _s(item.get("name"))
    from app.apps.rpg.rules.rides import WITH_PARTY, is_ride_row, place_of

    ride = is_ride_row(simulation, item)
    if ride and place_of(item)[0] != WITH_PARTY:  # a ride is sold only where it is (travel-modes.md, section 9)
        return TradeOutcome(lines=[f"Your {name.casefold()} is not here with you."], refused=True, kind="refused")
    from app.apps.rpg.rules.economy.carrying import is_hired

    if ride and is_hired(item):
        return TradeOutcome(lines=[f"The {name.casefold()} is hired, not yours to sell."], refused=True,
                            kind="refused")
    from app.apps.rpg.rules.crime import goods

    owned = goods.offered_to_owner(simulation, item, buyer_id)  # their own, stolen (crime-and-law.md, 14)
    if owned is not None:
        return TradeOutcome(changes=owned[0], lines=owned[1], kind="refused")
    if market_trade.active(simulation):  # a fence, or a stolen item refused (world-economy.md, 15)
        from app.apps.rpg.rules.economy.crime import fence_sale

        fenced = fence_sale(simulation, item, buyer_id, quantity)
        if fenced is not None:
            return fenced
    if market_trade.active(simulation) and (goods := _sell_goods(simulation, item, buyer_id, quantity)) is not None:
        return goods
    shops = [provider for provider in _providers_here(simulation) if "shop_goods" in _l(provider.get("service_kinds"))]
    named = [shop for shop in shops if buyer_id and _s(shop.get("provider_id")) == buyer_id]
    if buyer_id and not named:
        # Someone here it is sold to who keeps no shop that buys ("sell the bread to Orik"): theirs to refuse, not
        # another's to buy (the review: the sale went to Brindle).
        present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
        other = _s(_d(_d(world.get("npcs")).get(buyer_id)).get("name")) if buyer_id in present else ""
        if other:
            return TradeOutcome(lines=[f"{other} does not buy the {name}."], refused=True, kind="refused")
    if len(named) == 1 and not _buys(simulation, named[0], item):
        return TradeOutcome(lines=[f"{_s(named[0].get('provider_name'))} does not buy the {name}."], refused=True,
                            kind="refused")
    shops = [shop for shop in shops if _buys(simulation, shop, item)]
    # Unnamed, the one shop here that deals in it (Brindle buys back his shards; the guard captain does not).
    dealing = [shop for shop in shops if _deals_in(simulation, shop, item)]
    shops = named or (dealing if len(dealing) == 1 else shops)
    if len(shops) > 1:
        buyers = " or ".join(_s(shop.get("provider_name")) for shop in shops)
        return TradeOutcome(lines=[f"To whom do you sell the {name}: {buyers}?"], refused=True, kind="refused")
    if not shops:
        return TradeOutcome(lines=[f"No one here trades in goods to buy the {name}."], refused=True, kind="refused")
    shop = shops[0]
    buyer = _s(shop.get("provider_name"))
    known = _known_stolen(simulation, item, _s(shop.get("provider_id")))  # the one who would buy it knows it for stolen (crime-and-law.md, 14)
    if known is not None:
        return known
    from app.apps.rpg.rules.interactions.gear_items import cheapest_offer, definition_id_of, value_of

    rewards = {_s(reward) for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
               for reward in _l(_d(quest).get("rewards"))}
    item_id, definition_id = _s(item.get("item_id") or item.get("id")), definition_id_of(item)
    if item_id in rewards or definition_id in rewards:  # a reward made at the quest's level is still its reward
        return TradeOutcome(lines=[f"{buyer} will not buy the {name}: it was earned, not bought."], refused=True,
                            kind="refused")
    shots = ammunition.type_of(simulation, item)
    if shots is not None:
        from app.apps.rpg.rules.economy.ammunition_trade import sold

        return sold(simulation, item, shots, shop, quantity=quantity, bundles=bundles)
    # A share of the shop's own price for it, else of what it is worth (economy.md, gear-and-items.md section 4); never
    # more than that share of the cheapest any seller of the world asks, so no trade loop pays.
    own = next((offer for offer in _offers(simulation, shop) if _s(offer.get("label")).casefold() == name.casefold()), {})
    fraction = float(_d(shop.get("buys")).get("price_fraction") or 0.5)
    paid = max(1, int((copper(_d(own.get("price"))) if own else value_of(simulation, item)) * fraction))
    # Trade goods (kind ``goods``, world-economy.md) are priced by their market, not by this cap.
    cheapest = None if _s(_d(item.get("gear")).get("kind")) == "goods" else cheapest_offer(simulation, definition_id)
    if cheapest is not None:
        paid = max(1, min(paid, int(cheapest * fraction)))
    account = paid_by(simulation, shop)
    paid = in_hand(simulation, account, paid)
    if paid <= 0:
        return TradeOutcome(lines=[f"{buyer} has no coin to buy the {name} just now."], refused=True, kind="refused")
    from app.apps.rpg.rules.interactions.items import pools_after_leaving

    debt: list[StateChange] = []
    debt_lines: list[str] = []
    if ride:  # what it owes for its keep here is paid first from the proceeds, then the purse (section 9)
        from app.apps.rpg.rules.economy.carrying import STORAGE_OWED, food_holder
        from app.apps.rpg.rules.ride_acts import settlement_of

        here = settlement_of(simulation, routines.hero_location(simulation))
        owed = int(_d(item.get(STORAGE_OWED)).get(here) or 0) if here else 0
        if owed and paid + _purse(simulation) < owed:
            return TradeOutcome(lines=[f"The {name.casefold()} owes {coins(owed, simulation)} for its keep here; "
                                       "the sale and your purse together cannot pay it."], refused=True,
                                kind="refused")
        if owed:
            debt = [PurseChanged(delta_copper=-owed, reason=f"keep owed for the {name.casefold()}",
                                 counterparty=food_holder(simulation, here))]
            debt_lines = [f"Of it, {coins(owed, simulation)} pays what it owed for its keep here."]
    return TradeOutcome(changes=[
        ItemRemoved(item_id=item_id, quantity=1, definition_id=definition_id),
        *pools_after_leaving(simulation, item, 1),  # a worn ring of reserve sold: the pools follow
        PurseChanged(delta_copper=paid, reason=f"sold {name} to {buyer}",
                     counterparty=account),
        *debt,
        TradeRemembered(provider_id=_s(shop.get("provider_id")), provider_name=buyer, deal="sold", what=name, copper=paid),
    ], lines=[f"You sell the {name} to {buyer} for {coins(paid, simulation)}.", *debt_lines], kind="sold")


def _known_stolen(simulation: Mapping[str, Any], item: Mapping[str, Any], seller_id: str = "") -> TradeOutcome | None:
    """An honest buyer here, offered a thing the hero stole whose theft is known here: refused, and reported."""
    if not _s(item.get("act_id")):
        return None
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import goods

    reported = goods.refused_by_seller(simulation, item, routines.hero_location(simulation), seller_id=seller_id)
    return TradeOutcome(changes=reported[0], lines=reported[1], kind="refused") if reported is not None else None


def _sell_goods(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str, quantity: int | None
                ) -> TradeOutcome | None:
    """Trade goods sold to a market's holder here at its bid (world-economy.md, sections 5 and 9), unit by unit at
    the margin, within its cash; None for what is not a market good (sold as today)."""
    from app.apps.rpg.foundation.state.changes import MarketGoodsMoved
    from app.apps.rpg.foundation.state.coin_book import cash_of
    from app.apps.rpg.rules.economy import quotes
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    definition = definition_id_of(item)
    if definition not in _d(model.get("goods")):
        return None
    name, market = _s(item.get("name")), market_trade.market_here(simulation)
    holders = quotes.retail_holders(model, market, definition) if market else []
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    if buyer_id and buyer_id not in holders:
        other = _s(_d(providers.get(buyer_id)).get("provider_name"))
        if other or buyer_id in _d(_d(_sections.world_model_of(simulation)).get("npcs")):
            return TradeOutcome(lines=[f"{other or 'They'} does not deal in {name}."], refused=True, kind="refused")
    if not holders:
        from app.apps.rpg.rules.economy import laws

        group = _s(_d(_d(model.get("goods")).get(definition)).get("group"))
        if market and laws.is_banned(model, market, group, definition):
            return TradeOutcome(lines=[f"{name} is banned here: no one will buy it in the open."], refused=True,
                                kind="refused")
        return TradeOutcome(lines=[f"No one here deals in {name}."], refused=True, kind="refused")
    known = _known_stolen(simulation, item, buyer_id)  # a holder who would buy it knows it for stolen (crime-and-law.md, 14)
    if known is not None:
        return known
    fee = market_trade.licence_due(simulation)
    if fee and _purse(simulation) < fee:
        return _unlicensed(simulation, fee)
    one = quotes.hero_sells(model, book, market, definition, 1)
    able = [holder for holder in ([buyer_id] if buyer_id in holders else holders) if cash_of(book, holder) >= one]
    if not able:
        return TradeOutcome(lines=[f"No one here has the coin to buy {name} just now."], refused=True, kind="refused")
    holder = able[0]
    held = max(1, int(item.get("qty") or item.get("quantity") or 1))
    count = max(1, min(_figures.MOST_GOODS_AT_ONCE, quantity or 1, held))
    paid = quotes.hero_sells(model, book, market, definition, count)
    while count > 1 and paid > cash_of(book, holder):
        count -= 1
        paid = quotes.hero_sells(model, book, market, definition, count)
    buyer = _s(_d(providers.get(holder)).get("provider_name")) or "the market"
    what = name if count == 1 else f"{count} × {name}"
    lines = ([f"You buy the market's licence from its clerk for {coins(fee, simulation)}."] if fee else [])
    lines.append(f"You sell {what} to the {buyer.casefold()} for {coins(paid, simulation)}.")
    if count < (quantity or 1) <= held:
        lines.append("That is all they can pay for just now.")
    return TradeOutcome(changes=[
        *(market_trade.licence_bought(simulation, fee) if fee else []),
        ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=count, definition_id=definition),
        PurseChanged(delta_copper=paid, reason=f"sold {what} to {buyer}", counterparty=holder),
        MarketGoodsMoved(moves=[{"holder": holder, "market": market, "definition": definition, "delta": count}]),
        TradeRemembered(provider_id=holder, provider_name=buyer, deal="sold", what=what, copper=paid),
    ], lines=lines, kind="sold")


def _unlicensed(simulation: Mapping[str, Any], fee: int) -> TradeOutcome:
    """Refused: trading this market's goods needs its licence, which the purse can't buy (world-economy.md, 12)."""
    return TradeOutcome(lines=[f"Trading in this market needs its licence, which its clerk sells for "
                               f"{coins(fee, simulation)}; you have {coins(_purse(simulation), simulation)}."],
                        refused=True, kind="refused")


PAY_MINUTES = 2  # handing over the coin a person asked for


@dataclass(frozen=True)
class Payment:
    """Coin paid for what a person asks (real-people.md, 2), or why it was not."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = PAY_MINUTES


def pay_ask(simulation: Mapping[str, Any], ask_id: str) -> Payment:
    """The hero pays the coin an open ask names, as ``PurseChanged`` with the reason ``ask:<ask_id>`` (the ask step
    records it met). Refused, with nothing recorded, when the ask is met, granted, closed or no longer stands, when
    its person isn't present, or when the purse can't cover it."""
    from app.apps.rpg.rules.dialogue import asks

    row = asks.ask(simulation, ask_id)
    name = asks.person_name(simulation, _s(row.get("npc_id"))) or "They"
    if not row:
        return Payment(lines=["No one here asked that of you."], refused=True)
    status = _s(row.get("status"))
    if status == "met" and not asks.why_dead(simulation, row):
        return Payment(lines=[f"{name} already has what they asked of you."], refused=True)
    if status != "open" or asks.why_dead(simulation, row):
        return Payment(lines=[f"{name} asks nothing of you for that now."], refused=True)
    amount = int(_d(row.get("ways")).get("coin") or 0)
    if amount <= 0:
        return Payment(lines=[f"{name} wants no coin for that."], refused=True)
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    if _s(row.get("npc_id")) not in present:
        return Payment(lines=[f"{name} isn't here to pay."], refused=True)
    from app.apps.rpg.rules.intrigue.gate import joins, only_knows

    if joins(simulation, _s(row.get("subject"))) and (stranger := only_knows(simulation, _s(row.get("npc_id")))):
        return Payment(lines=[stranger], refused=True)
    if _purse(simulation) < amount:
        return Payment(lines=[f"You don't have {coins(amount, simulation)} for {name}."], refused=True)
    return Payment([PurseChanged(delta_copper=-amount, reason=f"{asks.PAY_REASON}{ask_id}",
                                 counterparty=market_trade.household_of_person(simulation, _s(row.get("npc_id")), "sink:ask"))],
                   [f"You pay {name} {coins(amount, simulation)}."])


__all__ = ["DEALINGS_TOLD", "MOST_AT_ONCE", "PAY_MINUTES", "Payment", "TradeOutcome", "buy", "carried", "coins", "copper",
           "dealings_with", "discount_of", "full_skins", "haggled", "offers_of", "pay_ask", "price_of", "purse", "sell",
           "sellers_here", "stock_left"]

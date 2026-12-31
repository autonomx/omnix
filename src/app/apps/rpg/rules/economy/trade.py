"""Trade (RQ-2.3; docs/rpg/design/economy.md): buying from and selling to the people who trade where the hero stands.

The world's economy section says who sells what, at what price and stock, and what each buys back (RQ-2.0). The
rule reads it with the campaign's stock and the hero's purse and pack, and says what happens as changes: coin paid
or earned, goods taken or handed over, a need eased, a room reserved, the stock left, and the trade remembered.
A world without an economy section (the starter town until RQ-2.8) has no trade here; ``trade`` returns ``None``.

What is bought or sold, from or to whom, and how many is the reading's (evolution roadmap EV-9): an offer or a thing,
by id, and a seller or buyer, by id. No word of the line is read here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ItemAdded, ItemRemoved, MarketGoodsMoved, MemberNeedsChanged, PurseChanged, RideAdded, RideFuelAdded,
    ServiceReserved, StateChange, StockTaken, TradeRemembered, WaterskinChanged,
)
from app.apps.rpg.foundation.state.coin_book import cash_of
from app.apps.rpg.foundation.state.trial import Trial
from app.apps.rpg.rules import routines, survival
from app.apps.rpg.rules.assignment import named_row
from app.apps.rpg.rules.economy import carrying, early, laws, market_trade, quotes
from app.apps.rpg.rules import economy_figures as _figures
from app.apps.rpg.rules.consequences import closed_providers, waived
from app.apps.rpg.rules.economy.carrying import STORAGE_OWED, food_holder, is_hired
from app.apps.rpg.rules.interactions import ammunition, gear
from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
from app.apps.rpg.rules.interactions.gear_cards import told as item_facts
from app.apps.rpg.rules.interactions.gear_items import cheapest_offer, definition_id_of, make, value_of
from app.apps.rpg.rules.intrigue.gate import fooled
from app.apps.rpg.rules.nature import sold
from app.apps.rpg.rules.pricing import meal_quality
from app.apps.rpg.rules.rides import BROKEN, WITH_PARTY, is_ride_row, place_of, rides_with_party
from app.apps.rpg.rules.rumours import news_here, tell
from app.apps.rpg.rules.survival import WATERSKIN, WATERSKIN_DRAUGHTS, body_of, waterskins
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.rules.economy.wares import (
    CHOKED_MARKUP as CHOKED_MARKUP, COPPER as COPPER, HAGGLE_DISCOUNT as HAGGLE_DISCOUNT,
    SCARCE_MARKUP as SCARCE_MARKUP, SCARCE_SHARE as SCARCE_SHARE, SELLERS_ONE_BY_ONE as SELLERS_ONE_BY_ONE,
    TRUSTED as TRUSTED, TRUSTED_DISCOUNT as TRUSTED_DISCOUNT, _NONE_SOLD as _NONE_SOLD, _SOLD_AS as _SOLD_AS,
    _WHERE_SOLD as _WHERE_SOLD, _by_day as _by_day, _in_line, _listing, offers_of, providers_here,
    _purse, _seen as _seen, _sold_as, _today, _word_here, asked_for, coins, copper, discount_of,
    haggled as haggled, offers_told as offers_told, price_of, sellers_here, sold_kinds as sold_kinds, stock_left,
    wares_here as wares_here, where_sold as where_sold,
)
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.foundation.state.settlements import settlement_at as settlement_of
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.reads import reward_item_id

MOST_AT_ONCE = 10  # goods bought in one go (the playtest: "two Healing Potions" bought one)


@dataclass(frozen=True)
class TradeOutcome(RuleOutcome):
    """What the player's trade did: its changes, how to say it, and whether it was refused."""

    kind: str = ""  # bought, sold, listed, refused, absent


def paid_to(simulation: Mapping[str, Any], provider: Mapping[str, Any], fallback: str = "sink:trade") -> str:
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


purse = _purse  # the hero's coin in copper, for stocking up for the road (session/turn/travel.py)


ABSENT = "absent"  # a refusal for want of anyone here to trade with: nothing was tried, and no time passes


def _sold_by_another(simulation: Mapping[str, Any], sellers: list[dict[str, Any]], target_id: str,
                     seller_id: str) -> str:
    """What the hero asked one seller for that only another here sells: who has it, and for how much."""
    if not target_id or not seller_id:
        return ""
    asked = next((_s(row.get("provider_name")) for row in sellers if _s(row.get("provider_id")) == seller_id), "")
    for provider in sellers:
        for offer in offers_of(simulation, provider):
            if _s(offer.get("offer_id")) == target_id:
                return (f"{asked} doesn't sell {_in_line(_s(offer.get('label')))}. {_s(provider.get('provider_name'))}, "
                        f"here too, sells it for {asked_for(simulation, provider, offer)}.")
    return ""


def _shut_today(simulation: Mapping[str, Any], provider_id: str, name: str) -> str:
    """Why a counter stays shut today though its keeper may be standing by it: their creed's day of rest, or their
    illness. (On a holy day a trader the hero was looking at was told as "not here now".)"""
    from app.apps.rpg.rules.belief.days import rest_named
    from app.apps.rpg.rules.health.sick import off_work
    from app.apps.rpg.rules.occupation import handed
    from app.apps.rpg.rules.routines import MINUTES_PER_DAY, clock

    keeper, today = handed(simulation, provider_id) or provider_id, clock(simulation) // MINUTES_PER_DAY
    if keeper not in _d(_d(_sections.world_model_of(simulation)).get("npcs")):
        return ""
    if rest := rest_named(simulation, keeper, today):
        return f"{name} keeps {rest} today and sells nothing until it is over."
    return f"{name} is ill and sells nothing today." if keeper in off_work(simulation, today) else ""


def _away(simulation: Mapping[str, Any], target_id: str, seller_id: str) -> str:
    """The one who sells what a line names keeps a counter in this place and is not at it now, or has shut it early: who,
    and when their day brings them back to it."""
    from app.apps.rpg.rules.routines import clock, person_day

    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    here = {_s(provider.get("provider_id")) for provider in providers_here(simulation)}
    closed, world = closed_providers(simulation), _d(_sections.world_model_of(simulation))
    for provider_id, provider in _d(world.get("providers")).items():
        if provider_id in here or provider_id in closed or _s(_d(provider).get("location_id")) != location:
            continue
        if seller_id != provider_id and all(_s(_d(offer).get("offer_id")) != target_id
                                            for offer in _l(_d(world.get("offers")).get(provider_id))):
            continue
        if shut := early.told(simulation, provider_id, location):
            return shut
        if shut := _shut_today(simulation, provider_id, _s(_d(provider).get("provider_name"))):
            return shut
        hour = clock(simulation) % (24 * 60) / 60
        starts = [int(_d(step).get("from_hour") or 0) for step in person_day(simulation, provider_id)
                  if _s(_d(step).get("location_id")) == location]
        back = None if early.kept_from_it(simulation, provider_id) else min(
            starts, key=lambda start: (start - hour) % 24, default=None)
        name = _s(_d(provider).get("provider_name"))
        return f"{name} is not here now." if back is None else \
            f"{name} is not here now: their day here begins at {back:02d}:00."
    return ""


def _elsewhere(simulation: Mapping[str, Any], target_id: str, party_id: str) -> str:
    """Whom a line would trade with, when they are nowhere here: the one it names, else the one who sells what it names.
    Where they keep their counter is told of a place the hero knows. (Asked of a dealer two streets away, "no one
    here buys it" was told as his stall turning the hero down.)"""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    world, known = _d(_sections.world_model_of(simulation)), known_entries(simulation)
    providers = _d(world.get("providers"))
    who = party_id or next((key for key, offers in _d(world.get("offers")).items()
                            if key in known and any(_s(_d(offer).get("offer_id")) == target_id for offer in _l(offers))), "")
    present = {*_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")),
               *(_s(provider.get("provider_id")) for provider in providers_here(simulation))}
    name = _s(_d(_d(world.get("npcs")).get(who)).get("name"))
    if not name or who in present:
        return ""
    place = _s(_d(providers.get(who)).get("location_id"))
    named = _s(_d(_d(world.get("locations")).get(place)).get("name")) if place in known else ""
    here = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    return f"{name} is not here{f': they trade at {in_sentence(named)}' if named and place != here else ''}."


def _bought_for(simulation: Mapping[str, Any], sellers: list[dict[str, Any]], target_id: str, named: str) -> str:
    """The companion a meal or a drink on offer is bought for, when the one the line names is with the hero and is not
    who sells it."""
    if not named or all(_s(row.get("npc_id")) != named for row in active_members(simulation)):
        return ""
    selling = [_s(provider.get("provider_id")) for provider in sellers for offer in offers_of(simulation, provider)
               if _s(offer.get("offer_id")) == target_id and _s(offer.get("service_kind")) in {"meal", "drink"}]
    return named if selling and named not in selling else ""


def _shared_with(simulation: Mapping[str, Any], sellers: list[dict[str, Any]], target_id: str, named: str) -> bool:
    """Whether the one a purchase names is a companion it is bought for too, and no seller ("a bed for both of us"):
    someone else here sells it."""
    if not named or all(_s(row.get("npc_id")) != named for row in active_members(simulation)):
        return False
    selling = {_s(provider.get("provider_id")) for provider in sellers for offer in offers_of(simulation, provider)
               if _s(offer.get("offer_id")) == target_id}
    return bool(selling) and named not in selling


_FOR_LATER = re.compile(r"\bfor (?:the |my |our )?(?:road|way|journey|trip|walk|later|tomorrow|tonight)\b|\bto (?:go|carry|pack|keep)\b|"
                        r"\bto take (?:with|along|away|on)\b|"
                        r"\b(?:for|last(?:s|ing)?)(?: \w+){0,3} "
                        r"(?:(?:two|three|four|five|six|seven|ten|[2-9]|\d\d) (?:\w+ )?days?|weeks?)\b", re.IGNORECASE)


def at_the_counter(simulation: Mapping[str, Any], target_id: str) -> str:
    """The name of a meal or a drink sold here and had at its counter; "" for anything else."""
    return next((_s(offer.get("label")) for seller in sellers_here(simulation) for offer in offers_of(simulation, seller)
                 if _s(offer.get("offer_id")) == target_id and _s(offer.get("service_kind")) in {"meal", "drink"}), "")


def eaten_here(simulation: Mapping[str, Any], target_id: str, text: str) -> str:
    """Why a meal served at a counter isn't sold to a line that wants it for later ("I buy bread for the road"), and
    what here can be carried: bought all the same, it was paid for and eaten on the spot."""
    if not _FOR_LATER.search(text):
        return ""
    label = at_the_counter(simulation, target_id)
    if not label:
        return ""
    here = [(seller, offer) for seller in sellers_here(simulation) for offer in offers_of(simulation, seller)]
    keeps = [f"{_s(offer.get('label'))} ({asked_for(simulation, seller, offer)} from {_s(seller.get('provider_name'))})"
             for seller, offer in here if _s(offer.get("service_kind")) not in {"meal", "drink"}
             and _sold_as(offer) == "food" and stock_left(simulation, offer) != 0]
    return (f"{label} is served to be eaten here, not to carry off. "
            + (f"To take with you: {', '.join(keeps[:4])}." if keeps else "No one here sells food that keeps."))


def _table(simulation: Mapping[str, Any], kind: str, eater: str, quantity: int,
           named: Sequence[str] = ()) -> list[tuple[str, str]]:
    """Who eats (or drinks) what is bought at a counter, by id and name, the hero's id left empty (needs.md): the one
    it is bought for, or the hero; of more than one, those the line names (``eater`` and ``named``), the hero after
    a single one named ("one for Ines and one for me"), then whoever of them all wants it most."""
    need = "hunger" if kind == "meal" else "thirst"
    wanting = {npc_id: needs[need] for npc_id, _name, needs in survival.member_bodies(simulation)}
    everyone = [("", "", int(survival.body_of(simulation).get(need) or 0)),
                *((_s(row.get("npc_id")), _s(row.get("name")) or _s(row.get("npc_id")),
                   wanting.get(_s(row.get("npc_id")), 0)) for row in active_members(simulation))]
    if quantity <= 1:
        return [(npc_id, name) for npc_id, name, _wants in everyone if npc_id == eater]
    first = [*dict.fromkeys(npc_id for npc_id in (eater, *named) if npc_id)]
    if len(first) == 1:
        first.append("")
    everyone.sort(key=lambda row: (first.index(row[0]) if row[0] in first else len(first), -row[2]))
    return [(npc_id, name) for npc_id, name, _wants in everyone[:quantity]]


def buy(simulation: Mapping[str, Any], target_id: str = "", seller_id: str = "",
        quantity: int | None = None, item_id: str = "", *, bundles: bool = False,
        eaters: Sequence[str] = ()) -> TradeOutcome | None:
    """Buying what the reading names (an offer, or a thing on offer, by id) from someone here who sells it (the
    seller it names, else any here); a seller's offers when it names none of them. A ``quantity`` of shots is made up to
    whole bundles, unless it counts ``bundles``; a meal is for ``eaters`` first, where a line names several."""
    if not _d(_d(_sections.world_model_of(simulation)).get("offers")):
        return None
    sellers = [provider for provider in providers_here(simulation) if offers_of(simulation, provider)]
    eater = _bought_for(simulation, sellers, target_id, seller_id)
    candidates = [provider for provider in sellers if _s(provider.get("provider_id")) == seller_id] if seller_id else sellers
    if eater:
        candidates = sellers
    elif _shared_with(simulation, sellers, target_id, seller_id):  # a bed for the hero and the one with them
        candidates, seller_id = sellers, ""
    if seller_id and not candidates:
        gone = _away(simulation, target_id, seller_id) or _elsewhere(simulation, target_id, seller_id)
        name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(seller_id)).get("name"))
        return TradeOutcome(lines=[gone or (f"{name} has nothing to sell." if name else "No one here by that name sells anything.")], refused=True, kind=ABSENT)
    matches = [(provider, offer) for provider in candidates for offer in offers_of(simulation, provider)
               if target_id and (_s(offer.get("offer_id")) == target_id or target_id in {
                   _s(_d(item).get("item_id")) for item in _l(_d(offer.get("effects")).get("items_added"))})]
    if not matches and target_id in _carried(simulation):  # gear named: the one here who improves it (EV-5)
        matches = [(provider, offer) for provider in candidates for offer in offers_of(simulation, provider)
                   if _s(offer.get("service_kind")) == "upgrade"
                   and _slot(simulation, _carried(simulation)[target_id]) in _l(_d(offer.get("recipe")).get("slots"))]
        item_id = target_id
    if matches and market_trade.active(simulation):
        goods = [(provider, offer) for provider, offer in matches if market_trade.is_market_offer(offer)]
        if goods:
            return _buy_goods(simulation, goods, quantity)
    if not matches and (another := _sold_by_another(simulation, sellers, target_id, seller_id)):
        return TradeOutcome(lines=[another], refused=True, kind="refused")
    if not matches and target_id and (gone := _away(simulation, target_id, "")):
        return TradeOutcome(lines=[gone], refused=True, kind=ABSENT)
    if not matches:
        if len(candidates) == 1 or (candidates and not target_id):  # nothing named: what each here sells
            return TradeOutcome(lines=[*(_listing(simulation, provider, offers_of(simulation, provider), unnamed=True)
                                         for provider in candidates), *_word_here(simulation)],
                                kind="listed")
        return TradeOutcome(lines=[_elsewhere(simulation, target_id, "") or "No one here sells that."], refused=True,
                            kind=ABSENT)
    # Several here sell it (a town's made stallholders, population.md; the provisions stall): the author's own seller
    # first, then a made one, the stall last; the reading names a seller when the hero speaks to one.
    # One who takes the hero for somebody else comes after the rest (stealth-and-intrigue.md, 7).
    from app.apps.rpg.rules.intrigue.gate import fooled

    provider, offer = min(matches, key=lambda pair: (fooled(simulation, _s(pair[0].get("provider_id"))),
                                                     _s(pair[0].get("provider_id")).startswith("stall:"),
                                                     _s(pair[0].get("provider_id")).startswith("pop:")))
    name, label = _s(provider.get("provider_name")), _in_line(_s(offer.get("label")))
    price, why = price_of(simulation, provider, offer)
    left = stock_left(simulation, offer)
    if left is not None and left <= 0:
        return TradeOutcome(lines=[f"{_s(offer.get('label'))} is sold out."], refused=True, kind="refused")
    if full := sold.refused(simulation, offer):
        return TradeOutcome(lines=[full], refused=True, kind="refused")
    kind = _s(offer.get("service_kind"))
    if kind == "upgrade":  # a carried piece of gear improved by a tier (EV-5)
        return improve(simulation, provider, offer, item_id=item_id)
    if kind == "hire":  # a pack animal or a cart for a day (world-economy.md, 20)
        return _hire(simulation, provider, offer, price, why, days=quantity or 1)
    if kind == "tank_fuel":  # tank fuel into a ride's tank (travel-modes.md, section 8)
        return fill_tank(simulation, provider, offer, price, quantity=quantity, ride_id=item_id)
    if kind == "repair":  # what is mended is a broken ride (travel-modes.md, Q-339); gear does not wear out
        from app.apps.rpg.rules.ride_acts import repair
        from app.apps.rpg.rules.rides import ride_rows

        if not any(row.get(BROKEN) is True for row in ride_rows(simulation)):
            return TradeOutcome(lines=["You have nothing that needs mending: your gear is sound, and none of your "
                                       "rides is broken."], refused=True, kind="refused")
        mended = repair(simulation, item_id)
        return TradeOutcome(changes=mended.changes, lines=mended.lines, refused=mended.refused,
                            kind="refused" if mended.refused else "bought", minutes=mended.minutes)
    told: tuple[list[StateChange], list[str]] = ([], [])
    if kind == "paid_information":  # what is going about here, for a price (EV-4; heard as ``paid``, news-and-reputation.md, 6)

        told = tell(simulation, news_here(simulation, routines.hero_location(simulation)), source="paid")
        if not told[1]:
            return TradeOutcome(lines=[f"{name} has nothing new to tell you."], refused=True, kind="refused")
    purse = _purse(simulation)
    if purse < price:
        from app.apps.rpg.rules.economy.thrift import pointed_to

        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(price, simulation)} and you have {coins(purse, simulation)}.",
                                   *pointed_to(simulation, offer)],
                            refused=True, kind="refused")
    effects = _d(offer.get("effects"))
    # Goods by the count asked, as many as are left and the purse covers; a meal or a drink is one for each who eats
    # it here, the hero and then the companions with them (needs.md); a room is one.
    from app.apps.rpg.rules.economy.ammunition_trade import bundles_asked

    quantity = bundles_asked(simulation, offer, quantity, bundles=bundles)
    table = _table(simulation, kind, eater, quantity or 1, eaters) if kind in {"meal", "drink"} else []
    asked = max(1, min(MOST_AT_ONCE, quantity or 1)) if kind in {"shop_goods", "staples"} else (
        max(1, len(table)))
    count = min(asked, left if left is not None else asked, purse // price if price else asked)
    what = label if count == 1 else f"{count} × {label}"
    changes: list[StateChange] = ([PurseChanged(delta_copper=-price * count, reason=f"bought {what} from {name}",
                                                counterparty=paid_to(simulation, provider))] if price else [])
    to = f"the {name}" if provider.get("always_present") or provider.get("stands") else name  # a stall, no person
    lines = ([f"You pay {coins(price * count, simulation)} to {to} for {what}" + (f" ({', '.join(why)})" if why else "")
              + "."] if price else
             [f"{name} gives you {in_sentence(what)} for nothing" + (f" ({', '.join(why)})" if why else "") + "."])
    if count < asked:
        lines.append(f"That is all {'there is' if left is not None and left < asked else 'you can afford'} of {label}.")
    elif kind in {"shop_goods", "staples"} and (quantity or 1) > count:  # "thirty rations" paid for ten, unsaid
        lines.append(f"No more than {MOST_AT_ONCE} are sold at one time: that is {count} of the {quantity} you asked for.")
    for item in _l(effects.get("items_added")):
        item = _d(item)
        made = bought_items(simulation, item, label=label, count=count, offer_copper=copper(_d(offer.get("price"))))
        changes += made
        lines += [f"The {added.name} ({facts})." for added in made  # its rarity and what it gives (gear-and-items.md 9)
                  if isinstance(added, ItemAdded) and (facts := item_facts(added.gear))] + sold.told(made)
    if any(_s(_d(item).get("item_id")) == WATERSKIN for item in _l(effects.get("items_added"))):
        changes += full_skins(simulation, count)  # a waterskin is sold full (needs.md)
    if kind in {"meal", "drink"}:  # eaten at the counter, by its size and quality (needs.md)

        world = _d(_sections.world_model_of(simulation))
        quality = _s(offer.get("quality")) or (meal_quality(world, copper(_d(offer.get("price")))) if kind == "meal"
                                               else "plain")
        fed = survival.nourishment(simulation, {"category": kind, "quality": quality, "kcal": offer.get("kcal"),
                                                "ml": offer.get("ml")})
        now = routines.clock(simulation)
        eating = [(npc_id, member) for npc_id, member in table[:count] if npc_id]
        if len(eating) < count:  # the hero is one of those eating
            eased, said = survival.eaten(simulation, fed, now=now, roll_key=f"{_s(offer.get('offer_id'))}:{now}",
                                         by="counter",  # eaten at the counter, it is chosen (belief-and-culture.md, 6)
                                         what=(_s(offer.get("offer_id")), label))
            changes += eased
            had = f"You {'eat' if kind == 'meal' else 'drink'} {'it' if count == 1 else 'yours'} there."  # or it is told as carried off
            lines.append(" ".join(part for part in (had, f"It eases your {fed['need']}.", said) if part))
        changes += [MemberNeedsChanged.model_validate({"npc_id": npc_id, fed["need"]: -int(fed["points"])})
                    for npc_id, _member in eating]
        if eating:
            names = [member for _id, member in eating]
            verb = {"meal": ("eats", "eat"), "drink": ("drinks", "drink")}[kind][len(names) > 1]
            lines.append(f"{', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]} {verb} "
                         f"{'one with you' if len(eating) < count else 'it' if count == 1 else 'one each'}.")
        if (quantity or 1) > asked:
            lines.append(f"{'A meal' if kind == 'meal' else 'A drink'} here is one for you and one for each who travels with you, "
                         f"so {asked} {'is' if asked == 1 else 'are'} served and paid for, not {quantity}.")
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
    market = market_trade.market_here(simulation)
    priced = []
    for provider, offer in matches:
        holder, definition = _s(provider.get("provider_id")), _s(offer.get("market_good"))
        if market_trade.holder_count(simulation, holder, definition) > 0:
            gift = waived(simulation, holder, _s(offer.get("offer_key")))
            discount, why = (0, [gift]) if gift else discount_of(simulation, provider)
            priced.append((0 if gift else market_trade.ask_for(simulation, holder, definition, 1, discount), holder,
                           provider, offer, discount, why, bool(gift)))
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
                              counterparty=paid_to(simulation, provider))] if total else [])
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
          why: list[str], *, days: int = 1) -> TradeOutcome:
    """A pack animal or a cart hired for ``days`` (world-economy.md, section 20), paid for each: hired for one it is
    kept through tomorrow, then it goes back; one of each kind at a time."""
    name, label = _s(provider.get("provider_name")), _s(offer.get("label"))
    added = next((_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))), {})
    definition = _s(added.get("item_id"))
    price, for_days = price * max(1, days), f" for {days} days" if days > 1 else ""
    if any(definition_id_of(row) == definition for row in _carried(simulation).values()):
        return TradeOutcome(lines=[f"You already have a {_s(added.get('name')).casefold() or label} hired."],
                            refused=True, kind="refused")
    if _purse(simulation) < price:
        return TradeOutcome(lines=[f"You cannot afford {label}: it costs {coins(price, simulation)}{for_days}."],
                            refused=True, kind="refused")
    until = market_trade.today(simulation) + max(1, days)
    changes: list[StateChange] = ([PurseChanged(delta_copper=-price, reason=f"hired {label} from {name}",
                                                counterparty=paid_to(simulation, provider))] if price else [])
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
        + (f". It is yours{for_days} and then goes back." if for_days else ". It goes back at the end of tomorrow.")])


def bought_items(simulation: Mapping[str, Any], item: Mapping[str, Any], *, label: str, count: int,
                 offer_copper: int) -> list[StateChange]:
    """An offer's item made for the buyer (gear-and-items.md section 3): an instance of its definition at the hero's
    level, worth the offer's own price before any modifier, so selling it back never pays more than it cost."""
    each = max(1, int(item.get("quantity") or 1))
    if sold.is_animal(item):  # it walks off beside the hero (living-nature.md, 5.1)
        return sold.bought(simulation, item)
    if _is_ride(simulation, _s(item.get("item_id"))):  # one row per ride (travel-modes.md, section 9)
        return ride_rows_made(simulation, _s(item.get("item_id")), count=each * count, paid=offer_copper // each,
                              name=_s(item.get("name")) or label)
    added = make(simulation, _s(item.get("item_id")), quantity=each * count, paid=offer_copper // each,
                 fallback={"name": _s(item.get("name")) or label, "type": _s(item.get("type")),
                           **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})},
                 # its description, and food's and drink's size and quality (needs.md)
                 fields={**({"description": _s(item.get("description"))} if item.get("description") else {}),
                         **{key: item[key] for key in ("kcal", "ml", "quality", "food_of", "permit", "teaches_powers", "device_uses",
                                                    "covers", "passes_for", "disguise_kit", "teaches_patterns")
                            if item.get(key)}})
    return [added] if added is not None else []


def fill_tank(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any], price: int, *,
              quantity: int | None = None, ride_id: str = "") -> TradeOutcome:
    """Tank fuel bought into a ride's tank (travel-modes.md, section 8): the ride named, else the first with the
    party with room; up to its room, the offer's stock and the purse. Never in the pack."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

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
        PurseChanged(delta_copper=-total, reason=f"fuel for your {name}", counterparty=paid_to(simulation, provider)),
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
    the campaign's counter (``passage.next_ride_number``, which only rises): ``carry:<ride>:<n>``, with the party. A
    powered one is handed over with its tank full, bought or hired."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    ride_id = ride_id_of({"definition_id": definition_id})
    figures = definition_of(simulation, ride_id)
    number = max(1, int(_d(_sections.passage_of(simulation)).get("next_ride_number") or 1))
    made = make(simulation, definition_id, quantity=1, paid=paid, fallback={"name": name or ride_id, "type": "mount"})
    changes: list[StateChange] = []
    for index in range(max(0, count)):
        marks = {"ride": ride_id, "place": "with_party", **dict(fields or {})}
        if _s(figures.get("upkeep")) == "fuel":
            marks.update({"fuel_units": max(0, int(figures.get("tank") or 0)), "fuel_minutes_used": 0})
        changes.append(RideAdded(item_id=f"{definition_id}:{number + index}", name=made.name if made else name,
                                 definition_id=definition_id, number=number + index, category="mount",
                                 fields={**({key: value for key, value in made.fields.items()} if made else {}),
                                         **marks},
                                 gear=dict(made.gear) if made else {}))
    return changes


def full_skins(simulation: Mapping[str, Any], bought: int) -> list[StateChange]:
    """The water carried once ``bought`` full waterskins join the pack's."""
    skin = body_of(simulation)["waterskin"]
    kept = min(skin["draughts"], WATERSKIN_DRAUGHTS * waterskins(simulation))  # never more than the skins held
    held = kept + WATERSKIN_DRAUGHTS * bought
    return [WaterskinChanged(draughts=held, quality=skin["quality"] if kept else "clean")]


def _deals_in(simulation: Mapping[str, Any], shop: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.economy.ammunition_trade import deals_in

    shots, name = ammunition.type_of(simulation, item), _s(item.get("name")).casefold()
    if shots is not None:
        return bool(deals_in(simulation, offers_of(simulation, shop), shots))
    return any(_s(offer.get("label")).casefold() == name for offer in offers_of(simulation, shop))


def _buys(simulation: Mapping[str, Any], shop: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """A shop buys back what it sells, and the kinds of things its buy-back names; anything, where it names none. Shots
    go to whoever buys weapons, or sells shots of that type (ammunition.md, 5)."""
    kinds = {_s(kind).casefold() for kind in _l(_d(shop.get("buys")).get("item_types")) if _s(kind)}
    if ammunition.type_of(simulation, item) is not None:
        return not kinds or bool(kinds & {"weapon", ammunition.KIND}) or _deals_in(simulation, shop, item)
    return (not kinds or _deals_in(simulation, shop, item)
            or _s(item.get("category") or item.get("type")).casefold() in kinds)


def buys_line(simulation: Mapping[str, Any], provider_id: str) -> str:
    """What a trader buys of the hero, for what share of its price, and where, as they are told it; "" for one who
    buys nothing ("What can I sell you?" was answered with what the trader sells)."""
    world = _d(_sections.world_model_of(simulation))
    shop = _d(_d(world.get("providers")).get(provider_id))
    buys = _d(shop.get("buys"))
    if not buys or "shop_goods" not in _l(shop.get("service_kinds")):
        return ""
    kinds = ", ".join(_s(kind) for kind in _l(buys.get("item_types")) if _s(kind)) or "any goods"
    share = float(buys.get("price_fraction") or 0.5)
    place = _s(_d(_d(world.get("locations")).get(_s(shop.get("location_id")))).get("name"))
    return f"of the hero: {kinds}, for {round(share * 100)}% of its price" + (f", only at {place}" if place else "")


def _not_bought(simulation: Mapping[str, Any], buyer: str, item: Mapping[str, Any], name: str) -> str:
    """A sale the one asked turns down, and who here does buy the like (or that no one here does); a trader met away
    from their counter says where they trade ("does not buy the Shear Bar" was told of a gun dealer out for the day)."""
    world, here = _d(_sections.world_model_of(simulation)), providers_here(simulation)
    counter = next((_d(shop) for shop in _d(world.get("providers")).values() if _s(_d(shop).get("provider_name")) == buyer
                    and _buys(simulation, _d(shop), item)), {})
    if counter and not any(_s(shop.get("provider_name")) == buyer for shop in here):
        place = _s(_d(_d(world.get("locations")).get(_s(counter.get("location_id")))).get("name"))
        if place:
            return f"{buyer} trades at {in_sentence(place)}, not here."
    does = next((_s(shop.get("provider_name")) for shop in here
                 if "shop_goods" in _l(shop.get("service_kinds")) and _s(shop.get("provider_name")) != buyer
                 and _buys(simulation, shop, item)), "")
    return f"{buyer} does not buy the {name}; {f'{does} does' if does else 'no one here does'}."


def _carried(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    player = _d(_sections.player_state_of(simulation))
    return {_s(_d(row).get("item_id")): _d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))
            if _s(_d(row).get("item_id"))}


def who_buys(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[str]:
    """Who here buys the like of ``item``, by name."""
    return [_s(shop.get("provider_name")) for shop in providers_here(simulation)
            if "shop_goods" in _l(shop.get("service_kinds")) and _buys(simulation, shop, item)]


carried = _carried  # what the hero carries, by item id (the ask card's favour, real-people.md)


def _gear(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """A carried piece's snapshot (``equipment_runtime.gear_of``)."""
    return gear_of(simulation, item)


def _slot(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    return _s(_gear(simulation, item).get("slot"))


def improve(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any], *,
            item_id: str = "") -> TradeOutcome:
    """A seller improves a piece of gear the hero carries by one tier (EV-5): the one named, else the first worn or
    carried that the recipe covers; for its materials and the offer's price, by the tier; up to the recipe's last
    tier. One piece of a stack is made again, a tier better (``gear.improved``: its place in its band up by an
    eighth, gear-and-items.md section 4), and it stays worn if it was; it never passes its band."""
    from app.apps.rpg.rules.interactions.improving import made_better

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
    better = made_better(simulation, _s(item.get("item_id")), _gear(simulation, item))
    if better is None:  # no number changes anywhere: refused, and nothing is paid
        return TradeOutcome(lines=[f"The {item_name} is as good as that work can make it."],
                            refused=True, kind="refused")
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
                                                counterparty=paid_to(simulation, provider))] if price else [])
    changes += [ItemRemoved(item_id=_s(row.get("item_id")), quantity=int(row.get("quantity") or 1)) for row in needed]
    changes.append(better.change)
    changes.append(TradeRemembered(provider_id=_s(provider.get("provider_id")), provider_name=name, deal="bought",
                                   what=f"{label}: {item_name}", copper=price))
    return TradeOutcome(changes=changes, kind="bought", lines=[
        f"{name} works on your {item_name} for {coins(price, simulation)}: it is tier {tier + 1} now ({better.gains})."])


def paid_by(simulation: Mapping[str, Any], shop: Mapping[str, Any]) -> str:
    """The account a buyer's coin comes from."""
    return paid_to(simulation, shop, "mint:sale")


def in_hand(simulation: Mapping[str, Any], account: str, wanted: int) -> int:
    """What a buyer can pay of ``wanted``: sellers buy with their cash, where the world has an economy (Q-231)."""
    if not market_trade.active(simulation) or account.startswith("mint:"):
        return wanted

    return min(wanted, cash_of(market_trade.book_of(simulation), account))


def sell(simulation: Mapping[str, Any], item_id: str = "", buyer_id: str = "", quantity: int | None = None, *,
         bundles: bool = False) -> TradeOutcome | None:
    """Selling something the hero carries (by id; one of it, or ``quantity``) to a shopkeeper here (the buyer the reading names, else the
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

    ride = is_ride_row(simulation, item)
    if ride and place_of(item)[0] != WITH_PARTY:  # a ride is sold only where it is (travel-modes.md, section 9)
        return TradeOutcome(lines=[f"Your {name.casefold()} is not here with you."], refused=True, kind="refused")

    if ride and is_hired(item):
        return TradeOutcome(lines=[f"The {name.casefold()} is hired, not yours to sell."], refused=True,
                            kind="refused")
    from app.apps.rpg.rules.crime import goods

    owned = goods.offered_to_owner(simulation, item, buyer_id)  # their own, stolen (crime-and-law.md, 14)
    if owned is not None:
        return TradeOutcome(changes=owned[0], lines=owned[1], kind="refused")

    if shut := early.told(simulation, buyer_id, _s(_d(_sections.player_state_of(simulation)).get("location_id"))):
        return TradeOutcome(lines=[shut], refused=True, kind=ABSENT)  # at their counter, which is shut for the night
    if market_trade.active(simulation):  # a fence, or a stolen item refused (world-economy.md, 15)
        from app.apps.rpg.rules.economy.crime import fence_sale

        fenced = fence_sale(simulation, item, buyer_id, quantity)
        if fenced is not None:
            return fenced
    if market_trade.active(simulation) and (sold := _sell_goods(simulation, item, buyer_id, quantity)) is not None:
        return sold
    shops = [provider for provider in providers_here(simulation) if "shop_goods" in _l(provider.get("service_kinds"))]
    named = [shop for shop in shops if buyer_id and _s(shop.get("provider_id")) == buyer_id]
    if buyer_id and not named:
        # Someone here it is sold to who keeps no shop that buys ("sell the bread to Orik"): theirs to refuse, not
        # another's to buy (the review: the sale went to Brindle).
        present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
        other = _s(_d(_d(world.get("npcs")).get(buyer_id)).get("name")) if buyer_id in present else ""
        if other:
            return TradeOutcome(lines=[_not_bought(simulation, other, item, name)], refused=True, kind="refused")
        if gone := _away(simulation, "", buyer_id) or _elsewhere(simulation, "", buyer_id):
            return TradeOutcome(lines=[gone], refused=True, kind=ABSENT)
    if len(named) == 1 and not _buys(simulation, named[0], item):
        return TradeOutcome(lines=[_not_bought(simulation, _s(named[0].get("provider_name")), item, name)], refused=True,
                            kind="refused")
    shops = [shop for shop in shops if _buys(simulation, shop, item)]
    # Unnamed, the one shop here that deals in it (Brindle buys back his shards; the guard captain does not).
    dealing = [shop for shop in shops if _deals_in(simulation, shop, item)]
    shops = named or (dealing if len(dealing) == 1 else shops)
    if len(shops) > 1:
        buyers = " or ".join(_s(shop.get("provider_name")) for shop in shops)
        return TradeOutcome(lines=[f"To whom do you sell the {name}: {buyers}?"], refused=True, kind="refused")
    if not shops:
        there = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
        shut = next((line for key, row in _d(world.get("providers")).items() if "shop_goods" in _l(_d(row).get("service_kinds"))
                     and (line := early.told(simulation, key, there)) and _buys(simulation, _d(row), item)), "")
        return TradeOutcome(lines=[shut or f"No one here trades in goods to buy the {name}."], refused=True, kind=ABSENT)
    shop = shops[0]
    buyer = _s(shop.get("provider_name"))
    known = _known_stolen(simulation, item, _s(shop.get("provider_id")))  # the one who would buy it knows it for stolen (crime-and-law.md, 14)
    if known is not None:
        return known

    rewards = {reward_item_id(simulation, _s(reward)) or _s(reward)
               for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")) for reward in _l(_d(quest).get("rewards"))}
    item_id, definition_id = _s(item.get("item_id") or item.get("id")), definition_id_of(item)
    if item_id in rewards or definition_id in rewards:  # a reward made at the quest's level is still its reward
        return TradeOutcome(lines=[f"{buyer} will not buy the {name}: it was earned, not bought."], refused=True,
                            kind="refused")
    shots = ammunition.type_of(simulation, item)
    if shots is not None:
        from app.apps.rpg.rules.economy.ammunition_trade import sold as shots_sold

        return shots_sold(simulation, item, shots, shop, quantity=quantity, bundles=bundles)
    # A share of the shop's own price for it, else of what it is worth (economy.md, gear-and-items.md section 4); never
    # more than that share of the cheapest any seller of the world asks, so no trade loop pays.
    own = next((offer for offer in offers_of(simulation, shop) if _s(offer.get("label")).casefold() == name.casefold()), {})
    fraction = float(_d(shop.get("buys")).get("price_fraction") or 0.5)
    paid = max(1, int((copper(_d(own.get("price"))) if own else value_of(simulation, item)) * fraction))
    # Trade goods (kind ``goods``, world-economy.md) are priced by their market, not by this cap.
    cheapest = None if _s(_d(item.get("gear")).get("kind")) == "goods" else cheapest_offer(simulation, definition_id)
    if cheapest is not None:
        cheapest = min(cheapest, market_trade.least_at_stalls(simulation, definition_id) or cheapest)
        paid = max(1, min(paid, int(cheapest * fraction)))
    account = paid_by(simulation, shop)
    each, held = paid, 1 if ride else max(1, int(item.get("qty") or item.get("quantity") or 1))
    count = wanted = max(1, min(_figures.MOST_GOODS_AT_ONCE, quantity or 1, held))
    while count > 1 and in_hand(simulation, account, each * count) < each * count:
        count -= 1
    paid = in_hand(simulation, account, each * count)
    if paid <= 0:
        return TradeOutcome(lines=[f"{buyer} has no coin to buy the {name} just now."], refused=True, kind="refused")
    from app.apps.rpg.rules.interactions.items import pools_after_leaving

    debt: list[StateChange] = []
    debt_lines: list[str] = []
    if ride:  # what it owes for its keep here is paid first from the proceeds, then the purse (section 9)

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
    what = name if count == 1 else f"{count} × {name}"
    short = ["That is all they can pay for just now."] if count < wanted else []
    return TradeOutcome(changes=[
        ItemRemoved(item_id=item_id, quantity=count, definition_id=definition_id),
        *pools_after_leaving(simulation, item, count),  # a worn ring of reserve sold: the pools follow
        PurseChanged(delta_copper=paid, reason=f"sold {what} to {buyer}",
                     counterparty=account),
        *debt,
        TradeRemembered(provider_id=_s(shop.get("provider_id")), provider_name=buyer, deal="sold", what=what, copper=paid),
    ], lines=[f"You sell {'the ' if count == 1 else ''}{what} to {buyer} for {coins(paid, simulation)}.", *short, *debt_lines],
        kind="sold")


def swap(simulation: Mapping[str, Any], given: str, wanted: str, party_id: str = "", given_quantity: int | None = None,
         quantity: int | None = None) -> TradeOutcome | None:
    """One thing carried given for one on offer, in one deal: the sale and then the purchase, each at its own price,
    the difference made up in coin. When either half is refused nothing changes hands, and the refusal says why."""
    sold = sell(simulation, given, party_id, given_quantity)
    if sold is None or sold.kind != "sold":
        return sold
    after = Trial(simulation).fold(sold.changes)
    got = buy(after, wanted, party_id, quantity)
    if got is None or got.kind != "bought":
        got = got or TradeOutcome(lines=["No one here sells that."])
        return TradeOutcome(lines=[*got.lines, f"What you offer would bring {coins(_purse(after) - _purse(simulation), simulation)}"
                                   ", counted in what you have. Nothing changes hands."], refused=True, kind="refused")
    return TradeOutcome(changes=[*sold.changes, *got.changes], lines=[*sold.lines, *got.lines], kind="bought",
                        minutes=max(sold.minutes, got.minutes))


def _known_stolen(simulation: Mapping[str, Any], item: Mapping[str, Any], seller_id: str = "") -> TradeOutcome | None:
    """An honest buyer here, offered a thing the hero stole whose theft is known here: refused, and reported."""
    if not _s(item.get("act_id")):
        return None
    from app.apps.rpg.rules.crime import goods

    reported = goods.refused_by_seller(simulation, item, routines.hero_location(simulation), seller_id=seller_id)
    return TradeOutcome(changes=reported[0], lines=reported[1], kind="refused") if reported is not None else None


def _sell_goods(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str, quantity: int | None
                ) -> TradeOutcome | None:
    """Trade goods sold to a market's holder here at its bid (world-economy.md, sections 5 and 9), unit by unit at
    the margin, within its cash; None for what is not a market good (sold as today)."""
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    definition = definition_id_of(item)
    if definition not in _d(model.get("goods")):  # one that no market knows, out of the ground (professions.md, 8.1)
        from app.apps.rpg.rules.economy.ground_trade import sold

        return sold(simulation, item, buyer_id, quantity)
    name, market = _s(item.get("name")), market_trade.market_here(simulation)
    holders = quotes.retail_holders(model, market, definition) if market else []
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    if buyer_id and buyer_id not in holders:
        if gone := _elsewhere(simulation, "", buyer_id):
            return TradeOutcome(lines=[gone], refused=True, kind=ABSENT)
        other = _s(_d(providers.get(buyer_id)).get("provider_name"))
        if other or buyer_id in _d(_d(_sections.world_model_of(simulation)).get("npcs")):
            return TradeOutcome(lines=[f"{other or 'They'} does not deal in {name}."], refused=True, kind="refused")
    if not holders:
        group = _s(_d(_d(model.get("goods")).get(definition)).get("group"))
        if market and laws.is_banned(model, market, group, definition):
            return TradeOutcome(lines=[f"{name} is banned here: no one will buy it in the open."], refused=True,
                                kind="refused")
        return TradeOutcome(lines=[f"No one here deals in {name}."], refused=True, kind=ABSENT)
    shut = {holder: line for holder in holders if (line := early.told(simulation, holder))}
    holders = [holder for holder in holders if holder not in shut]  # none buys at a counter that has shut early
    if buyer_id in shut or not holders:
        return TradeOutcome(lines=[shut.get(buyer_id) or next(iter(shut.values()))], refused=True, kind=ABSENT)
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


known_stolen, unlicensed = _known_stolen, _unlicensed  # for a good no market knows (ground_trade.py)


__all__ = ["MOST_AT_ONCE", "TradeOutcome", "buy", "buys_line", "carried", "coins", "copper",
           "discount_of", "full_skins", "haggled", "known_stolen", "offers_of", "offers_told", "price_of", "purse", "sell",
           "sellers_here", "stock_left", "unlicensed", "wares_here", "where_sold", "who_buys"]

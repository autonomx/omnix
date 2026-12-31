"""What is for sale here and at what price: the sellers present, their offers and what is left of each, the day's prices and discounts, and the list of wares told to the hero (world-economy.md). Buying and selling are ``rules/economy/trade.py``."""
from __future__ import annotations
import re
from typing import Any, Iterable, Mapping
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.belief.days import stall_shut
from app.apps.rpg.rules.intrigue.esteem import trust_met
from app.apps.rpg.rules.economy.staples import WORN_SLOTS
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.economy.access import choked
from app.apps.rpg.rules import economy_figures as _figures
from app.apps.rpg.rules.economy import markets as _markets
from app.apps.rpg.rules.consequences import closed_providers, price_factor, waived
from app.apps.rpg.rules.health.sick import off_work
from app.apps.rpg.rules.homes import living, moved_to
from app.apps.rpg.rules.interactions import ammunition
from app.apps.rpg.rules.interactions import gear as _gear
from app.apps.rpg.rules.interactions.gear import slot_of
from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
from app.apps.rpg.rules.interactions.gear_cards import compare, told as item_facts
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.routines import MINUTES_PER_DAY
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.foundation.state.sections import COIN_WORTH
from app.apps.rpg.foundation.state.settlements import land_of, settlement_of
from app.apps.rpg.rules.settings import ammunition_counted as counted

COPPER = COIN_WORTH
# What moves a price (economy.md): an offer nearly gone, a region whose trade the roads choke, a seller who trusts the
# hero, and a haggle won with them today.
SCARCE_SHARE, SCARCE_MARKUP = 0.2, 1.25
CHOKED_MARKUP = 1.20  # where trade is choked (access.py)
TRUSTED, TRUSTED_DISCOUNT = 50, 0.90
HAGGLE_DISCOUNT = 0.90


def copper(price: Mapping[str, Any]) -> int:
    return sum(int(price.get(coin) or 0) * value for coin, value in COPPER.items())


def coins(total: int, simulation: Any = None) -> str:
    """A sum as the play screen says it, in the campaign's world's money: "1 gold, 2 silver", "150 credits"."""
    return currency.say(_sections.world_model_of(simulation) if isinstance(simulation, Mapping) else None, total)


def providers_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The sellers where the hero stands: those here and present, a market's stalls at its market place (they stand
    there with no one to be present), and a settlement's provisions stall anywhere in it (``rules/economy/staples.py``,
    needs.md)."""
    from app.apps.rpg.rules.occupation import handed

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

    from app.apps.rpg.rules.economy.early import shut_now

    people, today = _d(world.get("npcs")), _today(simulation)
    ill = off_work(simulation, today)  # a counter whose keeper is ill in bed is shut (disease-and-medicine.md, 7)
    early = shut_now(simulation)  # so is one that shuts early for want of coin, until it opens again, whoever is there
    # A believer's stall is shut on a no-work day of their creed (belief-and-culture.md, 8, Q-526); others trade.
    return [_d(provider) for provider_id, provider in _d(world.get("providers")).items()
            if here(provider_id, _d(provider)) and provider_id not in closed
            and not (provider_id in people and ill and (handed(simulation, provider_id) or provider_id) in ill)
            and not (early and (handed(simulation, provider_id) or provider_id) in early)
            and not (provider_id in people and stall_shut(simulation, handed(simulation, provider_id) or provider_id,
                                                          today))]  # the heir's creed, for a counter handed on


def sellers_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The people here who sell something."""
    return [provider for provider in providers_here(simulation) if offers_of(simulation, provider)]


def offers_of(simulation: Mapping[str, Any], provider: Mapping[str, Any]) -> list[dict[str, Any]]:
    provider_id = _s(provider.get("provider_id"))
    offers = [_d(offer) for offer in _l(_d(_d(_sections.world_model_of(simulation)).get("offers")).get(provider_id))]
    if provider_id.startswith(_figures.PERMITS_PREFIX):  # the licences of the laws in force (powers.md, section 9)
        from app.apps.rpg.rules.crime import licences

        offers += [_markets.permit_offer(provider_id, row)
                   for row in licences.for_sale(simulation, provider_id.removeprefix(_figures.PERMITS_PREFIX))]
    if provider_id.startswith("stall:"):  # a power whose every teacher and writing is lost (powers.md, section 9)
        from app.apps.rpg.rules.powers import learning

        offers += learning.for_sale(simulation, provider_id)
    return offers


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

    factor, why = price_factor(simulation, provider_id, _s(provider.get("location_id")))
    left, full = stock_left(simulation, offer), int(offer.get("stock") or 0)
    if left is not None and full and left <= full * SCARCE_SHARE:
        factor, why = factor * SCARCE_MARKUP, [*why, "it is nearly gone"]
    if choked(simulation, _s(provider.get("location_id"))):
        factor, why = factor * CHOKED_MARKUP, [*why, "the roads choke trade"]
    if trust_met(simulation, provider_id) >= TRUSTED:
        factor, why = factor * TRUSTED_DISCOUNT, [*why, "you are trusted"]
    if haggled(simulation, provider_id):
        factor, why = factor * HAGGLE_DISCOUNT, [*why, "you haggled"]
    from app.apps.rpg.rules.broker_perks import discount as members_discount

    percent, broker = members_discount(simulation, provider_id)  # a broker's members' price here (guilds-and-fixers.md, 12)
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

    factor, why = price_factor(simulation, provider_id, _s(provider.get("location_id")))
    if trust_met(simulation, provider_id) >= TRUSTED:
        factor, why = factor * TRUSTED_DISCOUNT, [*why, "you are trusted"]
    if haggled(simulation, provider_id):
        factor, why = factor * HAGGLE_DISCOUNT, [*why, "you haggled"]
    from app.apps.rpg.rules.broker_perks import discount

    member_percent, broker = discount(simulation, provider_id)  # a broker's members' price (guilds-and-fixers.md, 12)
    if member_percent:
        factor, why = factor * (100 - member_percent) / 100, [*why, f"{broker}'s members pay less"]
    from app.apps.rpg.rules.settings import amount

    if (percent := amount(simulation, "prices")) != 100:
        factor *= percent / 100
    return max(0, round(factor * _figures.K)), why


def _in_line(label: str) -> str:
    """An offer's label inside a sentence: "a plain meal", where a list says "A plain meal"."""
    article, _, rest = label.partition(" ")
    return f"{article.lower()} {rest}" if rest and article in {"A", "An", "The"} else label


def _purse(simulation: Mapping[str, Any]) -> int:
    player = _d(_sections.player_state_of(simulation))
    return copper(_d(_d(_sections.inventory_state_of(player)).get("currency") or player.get("currency")))


def asked_for(simulation: Mapping[str, Any], provider: Mapping[str, Any], offer: Mapping[str, Any]) -> str:
    """What an offer is said to cost: its price as charged now, but a repair's goes by the ride that is mended."""
    if _s(offer.get("service_kind")) == "repair":
        return "a tenth of the ride's price"
    return coins(price_of(simulation, provider, offer)[0], simulation)


def _listing(simulation: Mapping[str, Any], provider: Mapping[str, Any], offers: list[dict[str, Any]], *,
             unnamed: bool) -> str:
    listed = ", ".join(f"{_s(offer.get('label'))} ({'; '.join((asked_for(simulation, provider, offer), *_seen(simulation, offer)))})"
                       for offer in offers)
    return f"{_s(provider.get('provider_name'))} offers: {listed}." + (" Nothing is sold until you name one." if unnamed else "")


SELLERS_ONE_BY_ONE = 6  # a street of more sellers than this is told by what they sell, not each in turn
_SOLD_AS = {"food": "Food and drink", "beds": "Beds for the night", "": "Goods and services"}
_NONE_SOLD = {"food": "No one here has food or drink for sale now.", "beds": "No one here has a bed for the night."}


def _sold_as(offer: Mapping[str, Any]) -> str:
    """What of a street's trade an offer belongs to: something to eat or drink, a bed, or the rest."""
    kind = _s(offer.get("service_kind"))
    added = [_s(_d(item).get("type")) for item in _l(_d(offer.get("effects")).get("items_added"))]
    return "beds" if kind == "lodging" else "food" if kind in {"meal", "drink"} or "food" in added else ""


def sold_kinds(simulation: Mapping[str, Any], offers: Iterable[str]) -> tuple[str, ...]:
    """What a question naming these goods on sale here asks to be told (``STATUS_TOPICS``): "food" or "beds" when they
    are all of that kind, else the wares; empty when none of them is on sale here."""
    wanted = set(offers)
    kinds = {_sold_as(offer) for seller in (sellers_here(simulation) if wanted else ()) for offer in offers_of(simulation, seller)
             if _s(offer.get("offer_id")) in wanted}
    return () if not kinds else ((kinds.pop() or "wares"),) if len(kinds) == 1 else ("wares",)


def wares_here(simulation: Mapping[str, Any], *, only: str = "") -> list[str]:
    """What is on sale where the hero is, with its price now: asked of no one ("what food can I buy here?" was told as
    counters whose shelves could not be made out, beside a stall selling meals). ``only`` "food" or "beds" tells just
    those, cheapest first; a street of many sellers is told by what they sell, each thing with who sells it."""
    selling = [(seller, [offer for offer in offers_of(simulation, seller)
                         if _s(offer.get("label")) and stock_left(simulation, offer) != 0])
               for seller in sellers_here(simulation) if _s(seller.get("provider_name"))]
    selling = [(seller, offers) for seller, offers in selling if offers]
    if not only and len(selling) <= SELLERS_ONE_BY_ONE:
        return ([_listing(simulation, seller, offers[:12], unnamed=False) for seller, offers in selling]
                or ["No one here has anything for sale now."])
    rows: dict[str, list[tuple[int, str]]] = {}
    for seller, offers in selling:
        for offer in offers:
            facts = "; ".join((f"{asked_for(simulation, seller, offer)} from {_s(seller.get('provider_name'))}",
                               *_seen(simulation, offer)))
            rows.setdefault(_sold_as(offer), []).append((price_of(simulation, seller, offer)[0],
                                                         f"{_s(offer.get('label'))} ({facts})"))
    told = [f"{_SOLD_AS[kind]}: {', '.join(text for _, text in sorted(rows[kind], key=lambda row: row[0]))}."
            for kind in ([only] if only else list(_SOLD_AS)) if rows.get(kind)]
    return told or [" ".join(filter(None, (_NONE_SOLD[only], _by_day(simulation, only))))]


def clothes_here(simulation: Mapping[str, Any]) -> list[str]:
    """What is on sale here to put on, cheapest first, and what of the weather each keeps out: "I look for warm
    clothing" was answered with everything the street sells, and whether any of it is warm went unsaid."""
    from app.apps.rpg.rules.weather import protects_of

    rows: list[tuple[int, str]] = []
    kept: set[str] = set()
    for seller in sellers_here(simulation):
        for offer in offers_of(simulation, seller):
            items = [_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))]
            snap = gear_of(simulation, items[0]) if len(items) == 1 and stock_left(simulation, offer) != 0 else {}
            if slot_of(_s(snap.get("kind"))) not in WORN_SLOTS:
                continue
            keeps = protects_of(simulation, {**items[0], "gear": snap}) & {"wet", "cold"}
            kept |= keeps
            facts = "; ".join((f"{asked_for(simulation, seller, offer)} from {_s(seller.get('provider_name'))}",
                               *([f"keeps out the {' and the '.join(sorted(keeps))}"] if keeps else [])))
            rows.append((price_of(simulation, seller, offer)[0], f"{_s(offer.get('label'))} ({facts})"))
    if not rows:
        return ["No one here has clothes for sale now."]
    return [f"To wear: {', '.join(text for _, text in sorted(rows))}.",
            *([] if "cold" in kept else ["None of it keeps out the cold."])]


_WHERE_SOLD = re.compile(r"\b(?:where|who|anyone|anybody|someone|somewhere)\b.*\b(?P<deal>buy|get|find|purchase|hire|rent|"
                         r"sells?|selling|hires|hiring|rents|renting)\b", re.IGNORECASE | re.DOTALL)


_BY_FAMILY = ((re.compile(r"\b(?:weapons?|arms|something to fight with)\b", re.IGNORECASE), {_gear.WEAPON}),
              (re.compile(r"\b(?:armou?r|protection)\b", re.IGNORECASE), {_gear.BODY, _gear.SHIELD, _gear.HELM}))


def _of_that_sort(simulation: Mapping[str, Any], offer: Mapping[str, Any], text: str, said: str, name: str) -> bool:
    """Whether an offer is of the sort of gear the line asks for: any weapon for "a better weapon", the iron dagger for
    "a dagger"."""
    items = [_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))]
    family = _gear.kind_of(_s(gear_of(simulation, items[0]).get("kind"))).family if len(items) == 1 else ""
    if family not in {_gear.WEAPON, _gear.BODY, _gear.SHIELD, _gear.HELM}:
        return False
    head = name.rpartition(" ")[2]
    return f" {head} " in said or f" {head}s " in said or any(
        family in families for words, families in _BY_FAMILY if words.search(text))


def where_sold(simulation: Mapping[str, Any], text: str) -> tuple[str, ...]:
    """The offers on sale here a question of where something is sold or hired names, by offer id ("where can I hire a
    cargo drone?", "who sells weapons here?"); () for any other line, or for a thing no one here sells (whom it is
    asked may know who does)."""
    asked = _WHERE_SOLD.search(text) if text.rstrip(" \"\u201d").endswith("?") else None
    if asked is None:
        return ()
    hires, said = asked["deal"].lower().startswith(("hir", "rent")), f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "
    found = []
    for seller in sellers_here(simulation):
        for offer in offers_of(simulation, seller):
            name = " ".join(re.findall(r"[a-z0-9]+", _s(offer.get("label")).partition("(")[0].lower()))
            name = re.sub(r"^(?:a|an|the) | (?:for|hired for) (?:a|the) (?:day|night)$", "", name)
            if name and (f" {name} " in said or f" {name}s " in said
                         or _of_that_sort(simulation, offer, text, said, name)) and stock_left(simulation, offer) != 0 \
                    and (not hires or _s(offer.get("service_kind")) == _markets.HIRE_KIND):
                found.append(_s(offer.get("offer_id")))
    return tuple(found)


_ASKS_WARES = re.compile(r"\b(?:sells?|selling|sale|stocks?|have|has|got|offers?|buy|prices?|charges?|cost)\b", re.IGNORECASE)


_EATEN_HERE = re.compile(r"^\W*(?:(?:and|so) )?(?:what|where|is there|anything|something)\b[^?]*\b(?P<need>eat|drink)\b[^?]*"
                         r"\b(?:here|nearby|around|close by)\W*$", re.IGNORECASE)


def stall_asked(simulation: Mapping[str, Any], text: str) -> tuple[str, ...]:
    """The offers of a stall here that no one stands at, when a question names it ("What does the Medicine stall
    sell?" was put to the arms dealer beside it, who told his own wares); and what is eaten or drunk here, whoever
    sells it ("What can we eat here?", put to a healer beside the provisions stall, was "nothing I can put in your
    hand"); () for any other line."""
    if hungry := _EATEN_HERE.search(text):
        kinds = {"meal", "drink"} if hungry["need"].lower() == "eat" else {"drink"}
        return tuple(_s(offer.get("offer_id")) for seller in sellers_here(simulation) for offer in offers_of(simulation, seller)
                     if _s(offer.get("service_kind")) in kinds and stock_left(simulation, offer) != 0)
    if not text.rstrip(" \"\u201d").endswith("?") or not _ASKS_WARES.search(text):
        return ()
    seller = stall_named(simulation, text)
    return tuple(_s(offer.get("offer_id")) for offer in offers_of(simulation, seller) if stock_left(simulation, offer) != 0)


def stall_named(simulation: Mapping[str, Any], text: str) -> dict[str, Any]:
    """The stall here that no one stands at and ``text`` names; {} for none."""
    said, people = f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} ", _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    for seller in sellers_here(simulation):
        name = " ".join(re.findall(r"[a-z0-9]+", _s(seller.get("provider_name")).lower()))
        if name and (f" {name} " in said or f" {name} s " in said) and _s(seller.get("provider_id")) not in people:
            return seller
    return {}


def offers_told(simulation: Mapping[str, Any], offers: Iterable[str]) -> list[str]:
    """Who here sells each of ``offers`` and for how much, seller by seller."""
    wanted = set(offers)
    rows = [(seller, [offer for offer in offers_of(simulation, seller) if _s(offer.get("offer_id")) in wanted])
            for seller in sellers_here(simulation)]
    return [_listing(simulation, seller, found, unnamed=False) for seller, found in rows if found]


def _by_day(simulation: Mapping[str, Any], only: str) -> str:
    """Who sells ``only`` at this place at another hour, and from when: a hero who asked for a bed past midnight was
    told no one here had one, on a street of six who let them by day."""
    place, days = _s(_d(_sections.player_state_of(simulation)).get("location_id")), routines.days_of(simulation)
    from app.apps.rpg.rules.economy.early import shut_now

    world, early = _d(_sections.world_model_of(simulation)), shut_now(simulation)
    here = {_s(seller.get("provider_id")) for seller in sellers_here(simulation)}
    found: list[tuple[int, str]] = []
    for seller, offers in sorted(_d(world.get("offers")).items()):
        name = _s(_d(_d(world.get("npcs")).get(seller)).get("name"))
        hours = [int(_d(step).get("from_hour") or 0) for step in days.get(seller) or []
                 if place and _s(_d(step).get("location_id")) == place]
        hours = [early[seller]] if hours and seller in early else hours  # not when they wake there, but when they open
        if name and hours and seller not in here and any(_sold_as(_d(offer)) == only for offer in _l(offers)):
            wait = min((hour * 60 - routines.clock(simulation)) % MINUTES_PER_DAY for hour in hours)
            found.append((wait, f"{name} (from {(routines.clock(simulation) + wait) // 60 % 24:02d}:00)"))
    return f"At other hours: {', '.join(text for _, text in sorted(found)[:3])}." if found else ""


def _word_here(simulation: Mapping[str, Any]) -> list[str]:
    """The word of prices elsewhere a market's listing tells, as the past with its age (world-economy.md, 17)."""
    from app.apps.rpg.rules.economy.story import news_line

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    line = news_line(simulation, market) if market else ""
    return [line] if line else []


def _seen(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> tuple[str, ...]:
    """What a listing says of an offer's piece of gear as it would be made now (gear-and-items.md section 9): its
    rarity and what it gives, and every gain and loss against what the hero wears in its place."""
    items = [_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))]
    if len(items) != 1 or not _s(items[0].get("item_id")) or items[0].get("type") == "animal":
        return ()
    item = items[0]
    kind = ammunition.types_of(simulation).get(ammunition.offered_type(simulation, item))
    if kind is not None:  # shots: how many the hero has of them already (ammunition.md, 9)

        return (f"you have {ammunition.count(simulation, kind.id)}" if counted(simulation) else "shots aren't counted here",)
    snap = gear_of(simulation, {"item_id": _s(item.get("item_id")), "name": _s(item.get("name")),
                                "type": _s(item.get("type")),
                                **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})})
    return tuple(part for part in (item_facts(snap), _s(compare(simulation, snap).get("text"))) if part)


__all__ = ["CHOKED_MARKUP", "COPPER", "HAGGLE_DISCOUNT", "SCARCE_MARKUP", "SCARCE_SHARE", "SELLERS_ONE_BY_ONE", "TRUSTED", "TRUSTED_DISCOUNT", "asked_for", "clothes_here", "coins", "copper", "discount_of", "haggled", "offers_told", "price_of", "sellers_here", "sold_kinds", "stall_asked", "stock_left", "wares_here", "where_sold"]

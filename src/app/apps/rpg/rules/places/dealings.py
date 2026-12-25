"""What the hero does about a building work (docs/rpg/design/building-and-places.md, sections 6.6 and 8.2): working on it,
giving it coin or goods, ordering a repair and giving one up. Pure.

``choices`` are what can be done from where the hero is, for the scene and the cards; ``act`` does one of them. The
hours of work are ``labour``, which the ``work`` mechanic resolves: an hour of labour has one owner.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book, places_book as B
from app.apps.rpg.foundation.state.changes import (
    BuildingGiven,
    BuildingOpened,
    BuildingRevised,
    ItemRemoved,
    PurseChanged,
    StateChange,
    WorkDone,
)
from app.apps.rpg.rules.crafts import trades
from app.apps.rpg.rules.economy import carrying, livelihood, market_trade, quotes, works as W
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.currency import read, say
from app.apps.rpg.rules.places import condition as C, grounds, works
from app.apps.rpg.rules import whose_place
from app.apps.rpg.rules.places.authored import place_row
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import any_hurt, building_of, condition_of, conditions, place_name

PREFIX = "build:"
WORK, GIVE, STOP, MEND = f"{PREFIX}work:", f"{PREFIX}give:", f"{PREFIX}stop:", f"{PREFIX}repair:"
MINUTES = 10
FIRST_SHARE = 3  # a third of the cost is put in when a work is ordered
_NAMES = {W.REPAIR: "the repairs to {}", W.REBUILD: "the rebuilding of {}", W.BUILD: "the building of {}",
          W.EXTEND: "the new room at {}", W.RAISE: "the building of {}", W.CLEAR: "the clearing of {}"}
_HELD_UP = {W.SIEGE: "Nobody builds while the town is under siege.", W.FESTIVAL: "Nobody works today: it is the festival.",
            W.WEATHER: "Nothing can be done in this storm."}


class Card(NamedTuple):
    """An answer to what the rule asked: its label, the line the log keeps, its target and slots."""
    label: str
    command: str
    target: str
    second: str = ""
    slots: tuple[tuple[str, Any], ...] = ()


@dataclass(frozen=True)
class Outcome(RuleOutcome):
    cards: tuple[Card, ...] = ()


def refused_with(line: str, cards: tuple[Card, ...] = ()) -> Outcome:
    return Outcome(lines=[line], refused=True, cards=cards)


# -- what is at hand --------------------------------------------------------------------------------------------------
def _is_at(simulation: Mapping[str, Any], place_id: str) -> bool:
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    return bool(place_id) and bool(here) and place_id in (here, building_of(simulation, here))


def building_here(simulation: Mapping[str, Any]) -> str:
    """The building the hero is in, or in a room of; "" outside."""
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    return (building_of(simulation, here) or (here if whose_place.is_building(simulation, here) else "")) if here else ""


def next_work(simulation: Mapping[str, Any], market: str) -> str:
    """The id of the next work opened in a settlement."""
    return f"{_book.WORK_PREFIX}{market}:{_int(market_trade.book_of(simulation).get(_book.WORKS_OPENED)) + 1}"


def at_hand(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the hero can do anything about a work from where they are: anywhere in its settlement, or at its place;
    only there for a place outside any settlement."""
    if _is_at(simulation, _s(row.get("place_id"))):
        return True
    return not row.get("outside") and bool(row.get("settlement")) and (
        market_trade.market_here(simulation) == _s(row.get("settlement")))


def place_at_hand(simulation: Mapping[str, Any], place_id: str) -> bool:
    if _is_at(simulation, place_id):
        return True
    town = settlement_at(simulation, place_id)
    here = market_trade.market_here(simulation)
    return bool(town and here) and grounds.market_of(market_trade.model_of(simulation), town) == here


def _own(row: Mapping[str, Any]) -> bool:
    return _book.HERO in (_s(row.get("for")), _s(row.get("payer")))


def here(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The open works at hand, the hero's own first."""
    if not market_trade.active(simulation):
        return {}
    found = {key: row for key, row in W.open_rows(market_trade.book_of(simulation)).items() if at_hand(simulation, row)}
    return dict(sorted(found.items(), key=lambda item: (not _own(item[1]), W.order(item[0]))))


def name_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """A work as it is spoken of: "the repairs to The Old Barn"."""
    what = place_name(simulation, _s(row.get("place_id"))) or _s(row.get("what")) or "a building"
    return _NAMES.get(_s(row.get("kind")), "the work on {}").format(what)


def mendable(simulation: Mapping[str, Any]) -> list[str]:
    """The places at hand the hero knows to be hurt and nobody is mending yet, that they can order the repair of."""
    from app.apps.rpg.rules.places.known import known_condition

    if not any_hurt(simulation) or not market_trade.active(simulation):
        return []
    book = market_trade.book_of(simulation)
    return [place for place in conditions(simulation)
            if condition_of(simulation, place) in W.CONDITION_K and known_condition(simulation, place) != B.SOUND
            and not W.open_on(book, place, (*W.MENDS, W.CLEAR))
            and not place_row(simulation, place).get("no_repair") and place_at_hand(simulation, place)]


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero can do about buildings from where they are, as ``(id, what it is called)``."""
    out: list[tuple[str, str]] = []
    for key, row in here(simulation).items():
        name = name_of(simulation, row)
        out += [(f"{WORK}{key}", f"work on {name}"), (f"{GIVE}{key}", f"give coin or goods to {name}")]
        if _s(row.get("payer")) == _book.HERO:
            out.append((f"{STOP}{key}", f"give up {name}"))
    for place in mendable(simulation):
        verb = "rebuild" if condition_of(simulation, place) == B.RUINED else "repair"
        out.append((f"{MEND}{place}", f"pay to {verb} {place_name(simulation, place)}"))
    return out


def _held_up(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why nobody works on it today, "" when they can."""
    return _HELD_UP.get(grounds.held_up(simulation, market_trade.model_of(simulation), _s(row.get("settlement")),
                                        market_trade.today(simulation)), "")


def offers(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any]) -> list[Card]:
    """What a player can press for an open work at hand: work on it where hands are any use today, give to it where
    coin is wanted."""
    name = name_of(simulation, row)
    out = []
    if labour_room(row) > 0 and livelihood.hours_left_today(simulation) > 0 and not _held_up(simulation, row):
        out.append(Card(f"Work on {name}", f"I work on {name}.", f"{WORK}{key}"))
    if W.lacks(row):
        out.append(Card(f"Give to {name}", f"I give coin to {name}.", f"{GIVE}{key}"))
    return out


def to_be_done(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The work at hand, as the player's screen lists it (section 14): what it is and how far, who pays, what is still
    lacking in coin and goods, and what can be pressed; then the hurt places nobody is mending. Never what a council
    holds."""
    from app.apps.rpg.rules.places import works_told

    out = []
    for key, row in here(simulation).items():
        name, lacks = name_of(simulation, row), W.lacks(row)
        out.append({"id": key, "name": f"{name[0].upper()}{name[1:]}", "far": works_told.how_far(row),
                    "pays": works_told.who_pays(simulation, row),
                    **({"waits": waits} if (waits := works_told.waits(row)) else {}),
                    **({"coin": said(simulation, lacks)} if lacks else {}),
                    **({"goods": goods} if (goods := _wanting(row)) else {}),
                    "offers": offers(simulation, key, row)})
    for place in mendable(simulation):
        name = place_name(simulation, place)
        verb = "rebuild" if condition_of(simulation, place) == B.RUINED else "mend"
        out.append({"id": place, "name": name, "far": "nobody is mending it", "pays": "",
                    "offers": [Card(f"Ask what it costs to {verb} it", f"I ask what it would cost to {verb} {name}.",
                                    f"{MEND}{place}")]})
    return out


# -- the acts ---------------------------------------------------------------------------------------------------------
def act(simulation: Mapping[str, Any], target_id: str, *, money: str = "", quantity: int | None = None,
        item_id: str = "", unpaid: bool = False) -> Outcome:
    """The choice ``target_id``, or its refusal. ``build:work:`` is ``labour``'s."""
    if not market_trade.active(simulation):
        return refused_with("Nobody here builds for coin.")
    if target_id.startswith(MEND):
        return _mend(simulation, target_id.removeprefix(MEND), money)
    for prefix in (GIVE, STOP):
        if target_id.startswith(prefix):
            key = target_id.removeprefix(prefix)
            row = W.open_rows(market_trade.book_of(simulation)).get(key)
            if not row:
                return refused_with("There is no such work under way.")
            if not at_hand(simulation, row):
                return refused_with(_too_far(simulation, row))
            if prefix == STOP:
                return _stop(simulation, key, row)
            if item_id:
                return _goods(simulation, key, row, item_id, quantity, unpaid)
            return _coin(simulation, key, row, money)
    return refused_with("There is no such work under way.")


def _too_far(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    place = _s(row.get("place_id"))
    where = place_name(simulation, place) or "the building"
    return f"You would have to be at {where} for that." if row.get("outside") else f"You are too far from {where} for that."


def amount_of(simulation: Mapping[str, Any], money: str) -> int:
    return sum(read(_sections.world_model_of(simulation), money)) if money else 0


def said(simulation: Mapping[str, Any], coin: int) -> str:
    return say(_sections.world_model_of(simulation), coin)


def purse_of(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def paid_in(work_id: str, coin: int) -> list[StateChange]:
    return [BuildingGiven(work_id=work_id, by=_book.HERO, coin=coin),
            PurseChanged(delta_copper=-coin, reason="building", counterparty=work_id)]


def _coin(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], money: str) -> Outcome:
    name, lacks = name_of(simulation, row), W.lacks(row)
    if row.get("bee"):
        return refused_with(f"The neighbours do {name} for nothing and buy nothing: what helps them is another pair of hands, "
                        "or goods.")
    if not lacks:
        return refused_with(f"There is coin enough in {name}.")
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    if amount < 1:
        sums = [coin for coin in dict.fromkeys((lacks, -(-lacks // 4))) if coin <= purse]
        cards = [Card(f"Give {said(simulation, coin)}", f"I give {said(simulation, coin)} to {name}.", f"{GIVE}{key}",
                      slots=(("money", said(simulation, coin)),)) for coin in sums]
        return refused_with(f"{name[0].upper()}{name[1:]} still lacks {said(simulation, lacks)}. How much do you give?",
                        (*cards, *_goods_cards(simulation, key, row)))
    amount = min(amount, lacks)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to give.")
    left = lacks - amount
    return Outcome(paid_in(key, amount), [f"You put {said(simulation, amount)} into {name}. "
                                           + (f"It still lacks {said(simulation, left)}." if left else
                                              "That is all the coin it needs.")], MINUTES)


# -- goods ------------------------------------------------------------------------------------------------------------
def _good(simulation: Mapping[str, Any], row: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[str, str, int]:
    """The good a thing in the pack is, its group and its worth to the work; all empty when no work uses it."""
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    good = definition_id_of(item)
    traded = carrying.good_of(simulation, good)  # what no market of the world trades may still be gathered and built with
    group = _s(traded.get("group"))
    if group not in W.GROUPS:
        return "", "", 0
    price = _int(_d(_d(row.get("base")).get(group)).get(good)) or _int(traded.get("base"))
    return (good, group, price) if price > 0 else ("", "", 0)


def _held(item: Mapping[str, Any]) -> int:
    return max(1, _int(item.get("qty")) or _int(item.get("quantity")) or 1)


def _price(simulation: Mapping[str, Any], row: Mapping[str, Any], good: str, base: int, units: int) -> int:
    """What the work pays for goods: what it would pay a seller here today, and never more than its ceiling."""
    from app.apps.rpg.rules.economy import laws

    model, book, market = market_trade.model_of(simulation), market_trade.book_of(simulation), _s(row.get("settlement"))
    ceiling = W.CEILING_K * base * units // F.K
    holders = quotes.retail_holders(model, market, good)
    if not holders:
        return ceiling
    asked = quotes.ask(quotes.reference(model, market, good, quotes.held(model, book, market, good)),
                       min(quotes.margin(model, book, holder) for holder in holders), units)
    return min(ceiling, asked + laws.tax_on(asked, _int(_d(_d(model.get("settlements")).get(market)).get("tax_k"))))


def _free_cash(row: Mapping[str, Any]) -> int:
    """The coin in a work's account that isn't kept for what its people are fetching."""
    return max(0, _int(row.get(_book.CASH)) - W.CEILING_K * sum(map(_int, _d(row.get("fetching")).values())) // F.K)


def _for_nothing(row: Mapping[str, Any]) -> bool:
    """Whether what the hero does for a work is a gift anyway: it is theirs, or nobody pays for it."""
    return bool(row.get("bee")) or _own(row)


def _wanting(row: Mapping[str, Any]) -> str:
    groups = [group for group in W.GROUPS if W.missing(row, group)]
    return " and ".join([", ".join(groups[:-1]), groups[-1]] if len(groups) > 1 else groups)


def _goods_cards(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any]) -> list[Card]:
    from app.apps.rpg.rules.interactions.items import inventory_items

    out = []
    for item in inventory_items(simulation):
        _, group, _ = _good(simulation, row, item)
        if not group or not W.missing(row, group):
            continue
        name, item_id = _s(item.get("name")), _s(item.get("item_id") or item.get("id"))
        out.append(Card(f"Bring the {name}", f"I bring the {name} to {name_of(simulation, row)}.", f"{GIVE}{key}", item_id))
    return out[:4]


def _goods(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], item_id: str, quantity: int | None,
           unpaid: bool) -> Outcome:
    from app.apps.rpg.rules.crime import goods as stolen
    from app.apps.rpg.rules.interactions.items import inventory_items, pools_after_leaving
    from app.apps.rpg.rules.routines import hero_location

    item = next((one for one in inventory_items(simulation) if _s(one.get("item_id") or one.get("id")) == item_id), None)
    if item is None:
        return refused_with("You carry nothing like that.")
    work, name = name_of(simulation, row), _s(item.get("name")) or "that"
    good, group, base = _good(simulation, row, item)
    lacking = W.missing(row, group) if group else 0
    if not lacking:
        wanting = _wanting(row)
        return refused_with(f"There is no use for the {name} in {work}: "
                        + (f"what it lacks is {wanting}." if wanting else "it has all the goods it needs."))
    if _s(item.get("act_id")):
        reported = stolen.refused_by_seller(simulation, item, hero_location(simulation))
        if reported is not None:
            return Outcome(list(reported[0]), list(reported[1]))
    held = min(_held(item), quantity or _held(item))
    gift = unpaid or _for_nothing(row)
    if gift:
        units = min(held, -(-lacking // base))  # the last one may be worth more than what was lacking
        paid = 0
    else:
        cash = _free_cash(row)
        fits = min(held, lacking // base)
        if not fits:
            return refused_with(f"What {work} still lacks is worth less than one {name}; you could give it for nothing.",
                            (Card(f"Give the {name}", f"I give the {name} to {work} for nothing.", f"{GIVE}{key}", item_id,
                                  (("unpaid", True), ("quantity", 1))),))
        units = quotes.most_within(lambda count: _price(simulation, row, good, base, count), fits, cash)
        if not units:
            return refused_with(f"There isn't the coin in {work} to pay for the {name}; you could give it for nothing.",
                            (Card(f"Give the {name}", f"I give the {name} to {work} for nothing.", f"{GIVE}{key}", item_id,
                                  (("unpaid", True),)),))
        paid = _price(simulation, row, good, base, units)
    worth = units * base
    what = f"{units} × {name}" if units > 1 else f"the {name}"
    changes: list[StateChange] = [
        ItemRemoved(item_id=item_id, quantity=units, definition_id=good, act="gave" if gift else "sold"),
        *pools_after_leaving(simulation, item, units),
        BuildingGiven(work_id=key, by=_book.HERO, goods={group: worth}, stock={good: units}, worth=worth if gift else 0)]
    if paid:
        changes.append(PurseChanged(delta_copper=paid, reason=f"sold {what} to {work}", counterparty=key))
    lines = [f"You give {what} to {work}." if gift else f"You sell {what} to {work} for {said(simulation, paid)}."]
    if units < (quantity or 1):
        lines.append("That is all it has a use for." if units * base >= lacking or gift else "That is all it can pay for now.")
    return Outcome(changes, lines, MINUTES)


# -- a repair ordered, a work given up --------------------------------------------------------------------------------
def _nobody_to_ask(simulation: Mapping[str, Any], place_id: str) -> str:
    """The dead owner of a place, whose word is needed to work on it; "" when somebody can say yes."""
    from app.apps.rpg.rules.crime import wanted
    from app.apps.rpg.rules import whose_place

    world = C.world_of(simulation)
    owner = whose_place.owner_of(world, place_id)
    others = [who for who in whose_place.household(world, place_id) if not wanted.dead(simulation, who)]
    if not owner or others or not wanted.dead(simulation, owner):
        return ""
    return _s(_d(_d(world.get("npcs")).get(owner)).get("name")) or "Its owner"


def _market_for(simulation: Mapping[str, Any], place_id: str) -> tuple[str, bool]:
    """The settlement a place's repair is done from, and whether the place lies outside any."""
    from app.apps.rpg.rules.word.travel import nearest_settlement

    model = market_trade.model_of(simulation)
    town = settlement_at(simulation, place_id)
    own = grounds.market_of(model, town) if town else ""
    if own:
        return own, False
    return grounds.market_of(model, nearest_settlement(simulation, place_id)[0]), True


def _mend(simulation: Mapping[str, Any], place_id: str, money: str) -> Outcome:
    name = place_name(simulation, place_id)
    if not name or not whose_place.is_building(simulation, place_id):
        return refused_with("There is no such building.")
    if not place_at_hand(simulation, place_id):
        return refused_with(f"You are too far from {name} for that.")
    book = market_trade.book_of(simulation)
    if W.open_on(book, place_id, (W.CLEAR,)):
        return refused_with(f"{name} is being taken down.")
    key = W.open_on(book, place_id, W.MENDS)
    if key:
        return _coin(simulation, key, W.open_rows(book)[key], money)
    condition = condition_of(simulation, place_id)
    if condition not in W.CONDITION_K:
        return refused_with(f"{name} needs no mending.")
    if place_row(simulation, place_id).get("no_repair"):
        return refused_with(f"{name} is beyond mending.")
    dead = _nobody_to_ask(simulation, place_id)
    if dead:
        return refused_with(f"{dead} is dead, and nobody else can say yes to it.")
    market, outside = _market_for(simulation, place_id)
    if not market:
        return refused_with(f"There is no town in reach of {name} to send hands and goods.")
    kind, needs, scale_k, crew = works.needs_at(simulation, place_id, condition)
    task = works.task_of(simulation, place_id)
    row = W.new_row(market_trade.model_of(simulation), kind=kind, settlement=market, payer=_book.HERO, needs=needs,
                    day=market_trade.today(simulation), place_id=place_id, scale_k=scale_k, crew=crew, outside=outside,
                    owner=_book.HERO if works.heros_place(simulation, place_id) else "", task=task.payer if task else "")
    cost = W.lacks(row)
    least = -(-cost // FIRST_SHARE)
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    asked = (f"To {'rebuild' if kind == W.REBUILD else 'mend'} {name} would cost {said(simulation, cost)} at the most, "
             f"and at least {said(simulation, least)} of it is wanted before anyone begins.")
    cards = tuple(Card(f"Put in {said(simulation, coin)}", f"I put {said(simulation, coin)} into mending {name}.",
                       f"{MEND}{place_id}", slots=(("money", said(simulation, coin)),))
                  for coin in dict.fromkeys((cost, least)) if coin <= purse)
    if amount < 1:
        return refused_with(asked + ("" if cards else f" You have {said(simulation, purse)}."), cards)
    amount = min(amount, cost)
    if amount < least:
        return refused_with(asked, cards)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to put into it.", cards)
    work_id = next_work(simulation, market)
    left = cost - amount
    rest = f" It will want {said(simulation, left)} more at the most." if left else ""
    return Outcome([BuildingOpened(work_id=work_id, row=row), *paid_in(work_id, amount)],
                   [f"You order {name} {'rebuilt' if kind == W.REBUILD else 'mended'} and put "
                    f"{said(simulation, amount)} into it.{rest}"], MINUTES)


def _stop(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any]) -> Outcome:
    if _s(row.get("payer")) != _book.HERO:
        return refused_with("It isn't yours to give up: somebody else pays for it.")
    day = market_trade.today(simulation)
    if row.get("kind") == W.RAISE:
        council = _book.treasury_of(_s(row.get("settlement")))
        return Outcome([BuildingRevised(work_id=key, row=W.passed_to(row, council, day))],
                       [f"You leave {name_of(simulation, row)} to the council."], MINUTES)
    changes = works.given_up(simulation, key, day)
    back = sum(change.delta_copper for change in changes if isinstance(change, PurseChanged))
    return Outcome(changes, [f"You give up {name_of(simulation, row)}."
                             + (f" {said(simulation, back)} of what you put in comes back to you." if back else "")], MINUTES)


# -- hours of work ----------------------------------------------------------------------------------------------------
def labour_room(row: Mapping[str, Any]) -> int:
    """The hours the hero may put in now: as far as the goods at the site go, and a little ahead of them."""
    return min(W.hours_left(row), W.allowed(row, W.ahead_room(row)))


def labour(simulation: Mapping[str, Any], work_id: str, hours: int | None, *, unpaid: bool = False,
           turn_key: str) -> Outcome:
    """A stretch of work on a building (the ``work`` mechanic with the work it is aimed at)."""
    row = W.open_rows(market_trade.book_of(simulation)).get(work_id)
    if not row or not market_trade.active(simulation):
        return refused_with("There is no such work under way.")
    if not at_hand(simulation, row):
        return refused_with(_too_far(simulation, row))
    name = name_of(simulation, row)
    if held := _held_up(simulation, row):
        return refused_with(held)
    left_today = livelihood.hours_left_today(simulation)
    if left_today <= 0:
        worn = livelihood.worn_out()
        return Outcome(lines=worn.lines, refused=True)
    if not W.hours_left(row):
        return refused_with(f"No more hands are needed for {name}: it waits for {_wanting(row)}.")
    room = labour_room(row)
    if room <= 0:
        return refused_with(f"There is nothing to work with yet: {name} waits for {_wanting(row)}. You could bring some.")
    wage, free = livelihood.within_band(simulation, _int(row.get("wage"))), unpaid or _for_nothing(row)
    most = min(room, left_today)
    if not free:
        most = min(most, _free_cash(row) * F.K // wage)
        if most <= 0:
            return refused_with(f"There isn't the coin in {name} to pay a hand today; you could work for nothing.",
                            (Card("Work for nothing", f"I work on {name} for nothing.", f"{WORK}{work_id}",
                                  slots=(("unpaid", True),)),))
    span = max(1, min(hours or F.OPENING_HOURS, most))
    rate, roll, rolled = livelihood.went(simulation, work_id, turn_key, *trades.builders_term(simulation))
    done = min(room, F.half_up(span * rate, F.K)) if rate > F.K else span
    # never more than the work's own wage for what was done; what is no whole coin, or isn't in the account, waits for
    # the next hours
    earned = min(W.HOURS * wage * span * rate // F.K, done * _int(row.get("wage"))) + _int(row.get("rest"))
    paid = 0 if free else min(_free_cash(row), earned // (W.HOURS * F.K))
    rest = None if free else earned - paid * W.HOURS * F.K
    how = {F.WORK_WELL_K: f"; the work goes well: you do as much as {done} hours of it" if done > span else
           "; the work goes well", F.WORK_POORLY_K: "" if free else "; the work goes badly, and you are paid less"}.get(rate, "")
    lines = [f"You work {span} hour{'s' if span != 1 else ''} on {name} ({roll}){how}."
             + ("" if free else f" You earn {said(simulation, paid)}." if paid else
                " What you earned isn't a whole coin yet; it counts with your next hours.")]
    if span < (hours or 0):
        lines.append("That is all there is to do on it for now." if span == room else
                     "That is all it can pay for today." if not free and span < left_today else
                     "That is all the work you can do today.")
    changes: list[StateChange] = [
        WorkDone(employer_id=work_id, hours=span, day=market_trade.today(simulation)),
        BuildingGiven(work_id=work_id, by=_book.HERO, hours=done,
                      worth=done * _int(row.get("wage")) // (W.HOURS * F.K) if free else 0, rest=rest)]
    if paid:
        changes.append(PurseChanged(delta_copper=paid, reason=f"worked on {name}", counterparty=work_id))
    if (learned := trades.built(simulation, span)).change:
        changes.append(learned.change)
    return Outcome(changes, [*lines, *learned.lines], span * 60, rolls=(rolled,))


__all__ = ["Card", "GIVE", "MEND", "Outcome", "PREFIX", "STOP", "WORK", "act", "amount_of", "at_hand", "building_here",
           "choices", "here", "labour", "labour_room", "mendable", "name_of", "next_work", "offers", "paid_in", "purse_of",
           "refused_with", "said", "to_be_done"]

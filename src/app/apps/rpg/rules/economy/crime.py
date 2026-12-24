"""The crime economy (docs/rpg/design/world-economy.md, section 15). Pure.

- **Contraband** is a trade good a place's law bans (``laws.is_banned``). No honest seller buys it there.
- **Customs** (``at_customs``, on a journey that crosses into a region with a customs law): the hero declares their
  legal goods and pays its share of their worth. Contraband, and goods the purse can't pay customs on, ride hidden:
  a d20 and Dexterity (less heavy armour's stealth penalty) against the post's watch, which the Law setting sets.
  Caught (Q-232), the hidden goods are seized (they go to the treasury, out of the trade), and the catch is one
  ``smuggling`` offence on the record of the faction whose post it is (crime-and-law.md, 0b): half the goods' worth
  paid from the purse at once, and on a second catch the worth again owed. A customs-only law's fines are taken at
  its posts before the declaration, coin only.
- **The watch** (``law_turn``, a consequence step) collects a debt left unpaid to a lender of the settlement where
  the hero stands (section 18: the lender's bounty). Coin first, then trade goods carried at their base worth; what
  is left stays owed. Smuggling fines are the law's (crime-and-law.md, 0b): paid to the watch or at the posts.
- **Fences** are the people present whose role trades outside the law (a fence, a smuggler, a thief, a receiver,
  a black marketeer). They buy contraband and stolen goods (an item with ``stolen_from``) at ``FENCE_K`` of their
  base worth, from their household's coin. Honest sellers refuse a stolen item where its theft is known: in the
  settlement it was taken from, and its region.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import carrying, figures as F, market_trade, quotes

FENCES = re.compile(r"\b(fence|smuggler|thief|thieves|cutpurse|receiver|black.?market|fixer|underworld)", re.I)
SMUGGLING = "smuggling"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    return _d(_sections.world_model_of(simulation))


def faction_name(simulation: Mapping[str, Any], faction: str) -> str:
    return _s(_d(_d(_world(simulation).get("factions")).get(faction)).get("name")) or "the authorities"


def _settlement_of(simulation: Mapping[str, Any], location: str) -> str:
    from app.apps.rpg.rules.survival import land_of

    return _s(land_of(_d(_d(_world(simulation).get("locations")).get(location))).get("settlement"))


def is_contraband(simulation: Mapping[str, Any], market: str, definition: str) -> bool:
    from app.apps.rpg.rules.economy.laws import is_banned

    group = _s(carrying.good_of(simulation, definition).get("group"))
    return bool(market) and is_banned(market_trade.model_of(simulation), market, group, definition)


def _banned_entering(simulation: Mapping[str, Any], market: str, region: str, definition: str) -> bool:
    """Contraband where the hero arrives: banned in its market, or (a place that is none) by a ban on its region."""
    from app.apps.rpg.rules.economy.laws import is_banned

    model, group = market_trade.model_of(simulation), _s(carrying.good_of(simulation, definition).get("group"))
    if market:
        return is_banned(model, market, group, definition)
    return any(_s(_d(row).get("kind")) == "ban" and _s(_d(row).get("region")) == region
               and (_s(_d(row).get("definition")) == definition if _s(_d(row).get("definition"))
                    else _s(_d(row).get("group")) == group) for row in _l(model.get("laws")))


def theft_known(simulation: Mapping[str, Any], item: Mapping[str, Any], market: str) -> bool:
    """Whether word of an item's theft has reached ``market``: for a thing the hero stole (its ``act_id``), as the law
    knows it where the hero stands (crime-and-law.md, 14); else the settlement it was taken from, and its region."""
    if _s(item.get("act_id")):
        from app.apps.rpg.rules import routines
        from app.apps.rpg.rules.crime.goods import known_at

        return known_at(simulation, item, routines.hero_location(simulation))
    taken = _s(item.get("stolen_from"))
    if not taken or not market:
        return False
    places = _d(market_trade.model_of(simulation).get("settlements"))
    origin = taken if taken in places else _settlement_of(simulation, taken)
    if origin == market:
        return True
    region = _s(_d(places.get(origin)).get("region"))
    return bool(region) and region == _s(_d(places.get(market)).get("region"))


def fences_here(simulation: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules import routines

    now = routines.clock(simulation)
    present = set(routines.present_at(simulation, routines.hero_location(simulation), now)) - set(
        routines.companions(simulation))
    from app.apps.rpg.rules.occupation import role_of

    return sorted(npc for npc in present if FENCES.search(role_of(simulation, npc)))  # work outside the law, now


def _worth(simulation: Mapping[str, Any], item: Mapping[str, Any], units: int) -> int:
    """What a fence or the watch counts an item at: a trade good's base price, else its own worth."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of, value_of

    shots = ammunition.type_of(simulation, item)
    if shots is not None:
        return ammunition.worth(simulation, shots, units)
    good = _d(_d(market_trade.model_of(simulation).get("goods")).get(definition_id_of(item)))
    return (_int(good.get("base")) or 1) * units if good else max(1, value_of(simulation, item)) * units


def fence_sale(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str, quantity: int | None) -> Any:
    """Selling to a fence (``TradeOutcome``), or an honest refusal of a stolen item where its theft is known; None
    when neither applies (the sale goes on as an honest one). A fence who keeps a counter buys honest goods over it
    (Vesper-9's fixer, whose shop deals in weapons, wanted only stolen ones)."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy import early
    from app.apps.rpg.rules.economy.trade import TradeOutcome, coins
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    market = market_trade.market_here(simulation)
    definition = definition_id_of(item)
    name = _s(item.get("name")) or definition
    outlawed = is_contraband(simulation, market, definition)
    known = theft_known(simulation, item, market)
    fences = [npc for npc in fences_here(simulation) if not early.told(simulation, npc, routines.hero_location(simulation))]
    fence = buyer_id if buyer_id in fences else (fences[0] if fences and not buyer_id and (outlawed or known) else "")
    if not fence:
        if known and not _s(item.get("act_id")):  # a thing the hero stole: the seller reports it (trade.sell)
            return TradeOutcome(lines=[f"No honest dealer here will touch the {name}: word of its theft has gone "
                                       f"round."], refused=True, kind="refused")
        return None
    npcs = _d(_world(simulation).get("npcs"))
    fence_name = _s(_d(npcs.get(fence)).get("name")) or "the fence"
    if not (outlawed or _s(item.get("stolen_from"))):
        if _d(_d(_d(_world(simulation).get("providers")).get(fence)).get("buys")):
            return None
        return TradeOutcome(lines=[f"{fence_name} wants only what an honest dealer won't buy."], refused=True,
                            kind="refused")
    held = max(1, _int(item.get("qty") or item.get("quantity")))
    units = max(1, min(quantity or held, held))
    account = market_trade.household_of_person(simulation, fence, "")
    cash = _book.cash_of(market_trade.book_of(simulation), account) if account else 0
    worth = _worth(simulation, item, units)
    if not F.share(worth, F.FENCE_K) and _d(item.get("gear")).get("ammunition"):  # a few shots (ammunition.md, 5)
        return TradeOutcome(lines=[f"{fence_name} won't be troubled for so few."], refused=True, kind="refused")
    paid = min(cash, max(1, F.share(worth, F.FENCE_K)))
    if paid <= 0:
        return TradeOutcome(lines=[f"{fence_name} has no coin to buy it just now."], refused=True, kind="refused")
    what = name if units == 1 else f"{units} × {name}"
    return TradeOutcome(changes=[
        ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=units, definition_id=definition),
        PurseChanged(delta_copper=paid, reason=f"sold {what} to {fence_name}", counterparty=account),
    ], lines=[f"{fence_name} takes {what} off your hands for {coins(paid, simulation)}, no questions asked."],
        kind="sold")


# -- customs and smuggling (Q-232) ------------------------------------------------------------------------------------
def at_customs(simulation: Mapping[str, Any], leaving: str, entering: str, *, turn_key: str
               ) -> tuple[list[Any], list[str]]:
    """Crossing into ``entering``'s region from ``leaving``'s: customs paid on the goods declared, and what rides
    hidden (contraband, and goods the purse can't pay customs on) smuggled past the post, or seized."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged
    from app.apps.rpg.rules.economy.laws import customs_on, treasury_of_faction
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.survival import attribute_modifier

    locations = _d(_world(simulation).get("locations"))
    region = _s(_d(locations.get(entering)).get("region_id"))
    if not region or region == _s(_d(locations.get(leaving)).get("region_id")) or not market_trade.active(simulation):
        return [], []
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    posts = [row for row in customs_on(model, [region], "")
             if _book.part_of(book, treasury_of_faction(_s(row.get("faction"))))]
    if not posts:
        return [], []
    market = _settlement_of(simulation, entering)
    collected, collected_said = collected_at_posts(simulation, entering)
    carried = carrying.goods_carried(simulation)
    if not carried:
        return collected, collected_said
    hidden = [row for row in carried if _banned_entering(simulation, market, region, row[1])]
    declared = [row for row in carried if row not in hidden]
    left = purse(simulation) + sum(change.delta_copper for change in collected if isinstance(change, PurseChanged))
    changes: list[Any] = list(collected)
    lines: list[str] = list(collected_said)
    post = posts[0]
    faction = _s(post.get("faction"))
    declared_worth = sum(worth for *_, worth in declared)
    dues = [(row, F.share(declared_worth, _int(row.get("rate_k")))) for row in posts]
    if sum(due for _, due in dues) > left:  # what the purse can't pay every post's customs on rides hidden
        hidden += declared
        declared, dues = [], []
    for row, due in dues:
        if due <= 0:
            continue
        left -= due
        changes.append(PurseChanged(delta_copper=-due, reason="customs", counterparty=treasury_of_faction(
            _s(row.get("faction")))))
        lines.append(f"At the border the customs men count your goods and take {coins(due, simulation)}.")
    if not hidden:
        return changes, lines
    target = F.LAW_WATCH.get(amount(simulation, "law"), F.LAW_WATCH[100])
    natural = roll_d20(f"smuggle.{region}|{turn_key}").natural
    from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats

    bonus = attribute_modifier(simulation, "dexterity") - int(
        project_equipment_stats(simulation)["stats"].get("stealth_penalty") or 0)
    total = natural + bonus
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    worth = sum(row[3] for row in hidden)
    if natural != 1 and (total >= target or natural == 20):
        return changes, [*lines, f"You slip your hidden goods past the customs post ({roll})."]
    seized = [ItemRemoved(item_id=item_id, quantity=count, definition_id=definition)
              for item_id, definition, count, _ in hidden]
    changes += seized
    caught, said = _caught(simulation, faction, worth, left, entering=entering, turn_key=turn_key)
    changes += caught
    return changes, [*lines, f"The customs men search your packs ({roll}) and find what you hid: they seize it"
                     + said]


def _caught(simulation: Mapping[str, Any], faction: str, worth: int, left: int, *, entering: str, turn_key: str
            ) -> tuple[list[Any], str]:
    """One catch, one offence (crime-and-law.md, 0b, Q-266): an act identified at once, with the economy's half of the
    goods' worth paid now as far as the purse goes, and on a second catch under the same law the worth again owed;
    the 200-meal cap on the whole."""
    from app.apps.rpg.foundation.state.changes import ActCommitted, PurseChanged
    from app.apps.rpg.rules.crime import law as crime_law, record
    from app.apps.rpg.rules.economy.laws import treasury_of_faction
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.intrigue import marks, tie

    law_id = f"faction:{faction}"
    second = record.count_of(simulation, law_id, SMUGGLING) >= F.BOUNTY_AFTER_OFFENCES - 1
    half = F.share(worth, F.FINE_K)
    assessed = min(crime_law.CAP_MEALS * crime_law.meal(simulation),
                   half + (max(1, F.share(worth, F.BOUNTY_K)) if second else 0))
    paid = min(left, half, assessed)
    act_id = f"act:{turn_key}:smuggling"
    incident_id = record.incident_of(act_id)
    guise = marks.shown_now(simulation)
    changes: list[Any] = [
        ActCommitted(act_id=act_id, law_id=law_id, kind=SMUGGLING, place_id=entering, value=worth, band="failure",
                     outcome="done", day=crime_law.today(simulation), minute=crime_law.now(simulation), guise=guise),
        record.known(law_id, incident_id, SMUGGLING, act_id=act_id, place_id=entering, value=worth,
                     day=crime_law.today(simulation), simulation=simulation, guise=guise)]
    # they open the coat with the packs: the look is tied there and then (stealth-and-intrigue.md, 8)
    changes += tie.tie(simulation, law_id, guise["look"], how="caught", pending=changes,
                       own={incident_id: (assessed, paid)}) if guise else [
        *record.identify(simulation, law_id=law_id, incident_id=incident_id, kind=SMUGGLING, how="caught",
                         assessed=assessed, paid=paid)]
    if paid:
        changes.insert(0, PurseChanged(delta_copper=-paid, reason="a smuggler's fine",
                                       counterparty=treasury_of_faction(faction)))
    owed = assessed - paid
    said = (f" and fine you {coins(paid, simulation)}." if paid else ".")
    if owed:
        said += (f" {faction_name(simulation, faction)} knows your face from before: " if second else " ") + \
                f"you owe {coins(owed, simulation)} more."
    return changes, said


def collected_at_posts(simulation: Mapping[str, Any], entering: str) -> tuple[list[Any], list[str]]:
    """A customs-only law's fines, taken at its post before the declaration: coin only (a post has no market), what
    the purse can't cover still owed (crime-and-law.md, 0b)."""
    from app.apps.rpg.rules.crime import law as crime_law, record
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.intrigue.tie import unknown_in

    changes: list[Any] = []
    lines: list[str] = []
    left = purse(simulation)  # one purse for every post: each faction takes from what the last one left
    for faction in _post_factions(simulation, entering):
        law_id = f"faction:{faction}"
        if not crime_law.customs_only(simulation, faction) or unknown_in(simulation, law_id):
            continue
        offences = crime_law.open_offences(simulation, law_id)
        if not crime_law.fine_due(offences):
            continue
        taken, paid, _ = record.collect(simulation, law_id, offences, place_id=entering, goods=False,
                                        reason="customs fine", purse_left=left)
        left -= paid
        if paid:
            changes += taken
            rest = crime_law.fine_due(offences) - paid
            lines.append(f"The customs men know you: they take the {coins(paid, simulation)} you owe "
                         f"{faction_name(simulation, faction)}" + (f", and you still owe {coins(rest, simulation)}."
                                                                   if rest else "."))
    return changes, lines


def _post_factions(simulation: Mapping[str, Any], entering: str) -> list[str]:
    from app.apps.rpg.rules.economy.laws import customs_on

    locations = _d(_world(simulation).get("locations"))
    region = _s(_d(locations.get(entering)).get("region_id"))
    if not region:
        return []
    return sorted({_s(row.get("faction")) for row in customs_on(market_trade.model_of(simulation), [region], "")
                   if _s(row.get("faction"))})


# -- the watch --------------------------------------------------------------------------------------------------------
def owed_here(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The loans left unpaid to lenders of this settlement, which the watch here collects, as (loan id, row). The
    law's own fines are the crime rules' (crime-and-law.md, 0b)."""
    from app.apps.rpg.rules.economy import credit

    market = market_trade.market_here(simulation)
    if not market:
        return []
    return [(key, row) for key, row in sorted(credit.loans(simulation).items())
            if _s(row.get("borrower")) == _book.HERO and _s(row.get("state")) == credit.DEFAULTED
            and _s(row.get("market")) == market and _int(row.get("owed")) > 0]


def law_turn(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """The watch collects a loan left unpaid to a lender of this settlement (coin, then goods sold to whoever here can
    pay, the coin to the lender, with interest to today). Smuggling fines are the law's (crime-and-law.md, 0b, phase
    2): paid at an arrest, to the watch on duty, or at a customs-only law's posts."""
    if not market_trade.active(simulation):
        return [], []
    return _loans_collected(simulation)


def _loans_collected(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    from app.apps.rpg.foundation.state.changes import ItemRemoved, LoanChanged, PurseChanged
    from app.apps.rpg.rules.economy import credit
    from app.apps.rpg.rules.economy.markets import good_name
    from app.apps.rpg.rules.economy.trade import coins, purse

    owed = owed_here(simulation)
    if not owed:
        return [], []
    from app.apps.rpg.rules.intrigue import debts

    known, looks = debts.collects(simulation)
    if not known:
        return looks, []
    market = market_trade.market_here(simulation)
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    today = market_trade.today(simulation)
    left = purse(simulation)
    marked = {_s(_d(row).get("item_id")) for row in _hero_items(simulation) if _s(_d(row).get("act_id"))}
    goods = [list(row) for row in carrying.goods_carried(simulation, traded=True) if row[0] not in marked]
    spent: dict[str, int] = {}  # what this turn's sales took from each buyer
    sold: dict[str, int] = {}  # and how many of each good they sold
    changes: list[Any] = []
    taken_coin, taken_goods = 0, []
    for key, row in owed:
        due, remainder, weeks = credit.owed_now(row, today, market_trade.week(simulation))
        interest = {"remainder_k": remainder, "weeks": weeks}
        payee = _s(row.get("lender"))
        pay = min(left, due)
        if pay:
            left -= pay
            taken_coin += pay
            changes.append(PurseChanged(delta_copper=-pay, reason="collected by the watch", counterparty=payee))
        rest = due - pay
        for good in goods:
            if rest <= 0:
                break
            item_id, definition, count = good[0], good[1], good[2]
            if count <= 0:
                continue
            need = quotes.fewest_covering(
                lambda n: quotes.hero_sells(model, book, market, definition, n, sold.get(definition, 0)), count, rest)
            units, worth, moved = credit._sell_to_market(simulation, market, definition, need, payee, spent=spent,
                                                         sold=sold)
            if not units:
                continue
            good[2] = count - units
            changes += [ItemRemoved(item_id=item_id, quantity=units, definition_id=definition), moved]
            taken_goods.append(f"{units} × {good_name(_world(simulation), model, definition)}")
            rest = max(0, rest - worth)
        changes.append(LoanChanged(loan_id=key, record={**row, **interest, "owed": rest,
                                                        "state": credit.REPAID if rest <= 0 else credit.DEFAULTED}))
    if not taken_coin and not taken_goods:
        return looks, []
    took = ", ".join([*([coins(taken_coin, simulation)] if taken_coin else []), *taken_goods])
    cleared = not any(isinstance(change, LoanChanged) and _int(change.record.get("owed")) > 0 for change in changes)
    return [*looks, *debts.named(simulation, looks), *changes], [f"The watch knows you here: they take {took} for what you owe"
                     + ("; your account is settled." if cleared else ", and you still owe more.")]


def _hero_items(simulation: Mapping[str, Any]) -> list[Any]:
    from app.apps.rpg.rules.interactions.items import inventory_items

    return list(inventory_items(simulation))


def law_told(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero owes the law, as the status card tells it: the fines due under each law with a record."""
    from app.apps.rpg.rules.crime import law as crime_law
    from app.apps.rpg.rules.economy.trade import coins

    out = []
    for law_id in crime_law.laws_known(simulation):
        status = crime_law.legal_status(simulation, law_id)
        if status.warrant == "wanted":
            faction = crime_law.group_of(law_id)
            out.append(f"{faction_name(simulation, faction)} wants you" + (
                f", for fines of {coins(status.fine_due, simulation)}." if status.fine_due else "."))
    return out


__all__ = ["FENCES", "SMUGGLING", "at_customs", "collected_at_posts", "faction_name", "fence_sale", "fences_here",
           "is_contraband", "law_told", "law_turn", "owed_here", "theft_known"]

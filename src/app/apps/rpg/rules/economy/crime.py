"""The crime economy (docs/rpg/design/world-economy.md, section 15). Pure.

- **Contraband** is a trade good a place's law bans (``laws.is_banned``). No honest seller buys it there.
- **Customs** (``at_customs``, on a journey that crosses into a region with a customs law): the hero declares their
  legal goods and pays its share of their worth. Contraband, and goods the purse can't pay customs on, ride hidden:
  a d20 and Dexterity (less heavy armour's stealth penalty) against the post's watch, which the Law setting sets.
  Caught (Q-232), the hidden goods are seized (they go to the treasury, out of the trade), a fine of half their worth
  is due from the purse, and the offence is recorded with the faction whose post it is. A second offence known to
  the faction posts a bounty on the hero: the goods' worth again.
- **The watch** (``law_turn``, a consequence step) collects what the hero owes where the hero stands: a bounty the
  settlement's faction posted, and a debt left unpaid to a lender of this settlement (section 18: the lender's
  bounty). Coin first, then trade goods carried at their base worth; what is left stays owed.
- **Fences** are the people present whose role trades outside the law (a fence, a smuggler, a thief, a receiver,
  a black marketeer). They buy contraband and stolen goods (an item with ``stolen_from``) at ``FENCE_K`` of their
  base worth, from their household's coin. Honest sellers refuse a stolen item where its theft is known: in the
  settlement it was taken from, and its region.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import figures as F, market_trade, quotes

FENCES = re.compile(r"\b(fence|smuggler|thief|thieves|cutpurse|receiver|black.?market|fixer|underworld)", re.I)
SMUGGLING = "smuggling"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    return _d(_sections.world_model_of(simulation))


def law_of(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The hero's standing with each law: offences and bounties, by its scope (``faction:<id>``)."""
    return {key: _d(row) for key, row in _d(market_trade.book_of(simulation).get(_book.LAW)).items()}


def faction_name(simulation: Mapping[str, Any], faction: str) -> str:
    return _s(_d(_d(_world(simulation).get("factions")).get(faction)).get("name")) or "the authorities"


def _settlement_of(simulation: Mapping[str, Any], location: str) -> str:
    from app.apps.rpg.rules.survival import land_of

    return _s(land_of(_d(_d(_world(simulation).get("locations")).get(location))).get("settlement"))


def _faction_scope(simulation: Mapping[str, Any], market: str) -> str:
    from app.apps.rpg.rules.economy.laws import faction_of

    anchor = _s(_d(_d(market_trade.model_of(simulation).get("settlements")).get(market)).get("anchor")) or market
    faction = faction_of(_world(simulation), anchor)
    return f"faction:{faction}" if faction else ""


def is_contraband(simulation: Mapping[str, Any], market: str, definition: str) -> bool:
    from app.apps.rpg.rules.economy.laws import is_banned

    model = market_trade.model_of(simulation)
    group = _s(_d(_d(model.get("goods")).get(definition)).get("group"))
    return bool(market) and is_banned(model, market, group, definition)


def _banned_entering(model: Mapping[str, Any], market: str, region: str, definition: str) -> bool:
    """Contraband where the hero arrives: banned in its market, or (a place that is none) by a ban on its region."""
    from app.apps.rpg.rules.economy.laws import is_banned

    group = _s(_d(_d(model.get("goods")).get(definition)).get("group"))
    if market:
        return is_banned(model, market, group, definition)
    return any(_s(_d(row).get("kind")) == "ban" and _s(_d(row).get("region")) == region
               and (_s(_d(row).get("definition")) == definition if _s(_d(row).get("definition"))
                    else _s(_d(row).get("group")) == group) for row in _l(model.get("laws")))


def theft_known(simulation: Mapping[str, Any], item: Mapping[str, Any], market: str) -> bool:
    """Whether word of an item's theft has reached ``market``: the settlement it was taken from, and its region."""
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
    npcs = _d(_world(simulation).get("npcs"))
    return sorted(npc for npc in present if FENCES.search(_s(_d(npcs.get(npc)).get("role"))))


def _worth(simulation: Mapping[str, Any], item: Mapping[str, Any], units: int) -> int:
    """What a fence or the watch counts an item at: a trade good's base price, else its own worth."""
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of, value_of

    good = _d(_d(market_trade.model_of(simulation).get("goods")).get(definition_id_of(item)))
    return (_int(good.get("base")) or 1) * units if good else max(1, value_of(simulation, item)) * units


def fence_sale(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str, quantity: int | None) -> Any:
    """Selling to a fence (``TradeOutcome``), or an honest refusal of a stolen item where its theft is known; None
    when neither applies (the sale goes on as an honest one)."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged
    from app.apps.rpg.rules.economy.trade import TradeOutcome, coins
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    market = market_trade.market_here(simulation)
    definition = definition_id_of(item)
    name = _s(item.get("name")) or definition
    outlawed = is_contraband(simulation, market, definition)
    known = theft_known(simulation, item, market)
    fences = fences_here(simulation)
    fence = buyer_id if buyer_id in fences else (fences[0] if fences and not buyer_id and (outlawed or known) else "")
    if not fence:
        if known:
            return TradeOutcome(lines=[f"No honest dealer here will touch the {name}: word of its theft has gone "
                                       f"round."], refused=True, kind="refused")
        return None
    npcs = _d(_world(simulation).get("npcs"))
    fence_name = _s(_d(npcs.get(fence)).get("name")) or "the fence"
    if not (outlawed or _s(item.get("stolen_from"))):
        return TradeOutcome(lines=[f"{fence_name} wants only what an honest dealer won't buy."], refused=True,
                            kind="refused")
    held = max(1, _int(item.get("qty") or item.get("quantity")))
    units = max(1, min(quantity or held, held))
    account = market_trade.household_of_person(simulation, fence, "")
    cash = _book.cash_of(market_trade.book_of(simulation), account) if account else 0
    paid = min(cash, max(1, F.share(_worth(simulation, item, units), F.FENCE_K)))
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
    from app.apps.rpg.foundation.state.changes import ItemRemoved, LawRecorded, PurseChanged
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.economy import carrying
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
    carried = carrying.goods_carried(simulation)
    if not carried:
        return [], []
    hidden = [row for row in carried if _banned_entering(model, market, region, row[1])]
    declared = [row for row in carried if row not in hidden]
    left = purse(simulation)
    changes: list[Any] = []
    lines: list[str] = []
    post = posts[0]
    faction = _s(post.get("faction"))
    treasury = treasury_of_faction(faction)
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
    natural = deterministic_roll(f"smuggle.{region}|{turn_key}", 1, 20)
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
    fine = min(left, F.share(worth, F.FINE_K))
    changes += seized
    if fine:
        changes.append(PurseChanged(delta_copper=-fine, reason="a smuggler's fine", counterparty=treasury))
    scope = f"faction:{faction}"
    record = law_of(simulation).get(scope, {})
    offences = _int(record.get("offences")) + 1
    record = {**record, "offences": offences, "faction": faction}
    said = [*lines, f"The customs men search your packs ({roll}) and find what you hid: they seize it"
                    + (f" and fine you {coins(fine, simulation)}." if fine else ".")]
    if offences >= F.BOUNTY_AFTER_OFFENCES:
        bounty = max(1, F.share(worth, F.BOUNTY_K))
        bounties = [*_l(record.get("bounties")), {"payee": treasury, "amount": bounty, "why": SMUGGLING,
                                                   "day": market_trade.today(simulation)}]
        record = {**record, "bounties": bounties}
        said.append(f"They know your face from before: {faction_name(simulation, faction)} posts a bounty of "
                    f"{coins(bounty, simulation)} on you.")
    changes.append(LawRecorded(scope=scope, record=record))
    return changes, said


# -- the watch --------------------------------------------------------------------------------------------------------
def owed_here(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """What the watch here collects: the bounties of the settlement's faction, and the loans left unpaid to lenders
    of this settlement, as (key, row): a law scope's bounty or a loan."""
    from app.apps.rpg.rules.economy import credit

    market = market_trade.market_here(simulation)
    if not market:
        return []
    out: list[tuple[str, dict[str, Any]]] = []
    scope = _faction_scope(simulation, market)
    for index, bounty in enumerate(_l(law_of(simulation).get(scope, {}).get("bounties"))):
        if _int(_d(bounty).get("amount")) > 0:
            out.append((f"{scope}#{index}", _d(bounty)))
    for key, row in sorted(credit.loans(simulation).items()):
        if (_s(row.get("borrower")) == _book.HERO and _s(row.get("state")) == credit.DEFAULTED
                and _s(row.get("market")) == market and _int(row.get("owed")) > 0):
            out.append((key, row))
    return out


def law_turn(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """The watch collects what the hero owes here: coin, then trade goods carried, as few as cover it, sold at the
    market's bid to whoever here can pay, the coin to the one owed (the turn's consequences). A loan is collected with
    its interest to today."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, LawRecorded, LoanChanged, PurseChanged
    from app.apps.rpg.rules.economy import carrying, credit
    from app.apps.rpg.rules.economy.markets import good_name
    from app.apps.rpg.rules.economy.trade import coins, purse

    if not market_trade.active(simulation):
        return [], []
    owed = owed_here(simulation)
    if not owed:
        return [], []
    market = market_trade.market_here(simulation)
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    today = market_trade.today(simulation)
    left = purse(simulation)
    goods = [list(row) for row in carrying.goods_carried(simulation)]  # [item, definition, count left, worth]
    spent: dict[str, int] = {}  # what this turn's sales took from each buyer
    sold: dict[str, int] = {}  # and how many of each good they sold
    changes: list[Any] = []
    taken_coin, taken_goods = 0, []
    law = law_of(simulation)
    records: dict[str, dict[str, Any]] = {}
    for key, row in owed:
        interest: dict[str, int] = {}
        if "#" in key:
            due = _int(row.get("amount"))
        else:
            due, remainder, weeks = credit.owed_now(row, today)
            interest = {"remainder_k": remainder, "weeks": weeks}
        payee = _s(row.get("payee") if "#" in key else row.get("lender"))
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
            need = next((units for units in range(1, count + 1)
                         if quotes.hero_sells(model, book, market, definition, units, sold.get(definition, 0)) >= rest),
                        count)
            units, worth, moved = credit._sell_to_market(simulation, market, definition, need, payee, spent=spent,
                                                         sold=sold)
            if not units:
                continue
            good[2] = count - units
            changes += [ItemRemoved(item_id=item_id, quantity=units, definition_id=definition), moved]
            taken_goods.append(f"{units} × {good_name(_world(simulation), model, definition)}")
            rest = max(0, rest - worth)
        if "#" in key:
            scope, index = key.split("#")
            record = records.setdefault(scope, {**law.get(scope, {}),
                                                "bounties": [dict(_d(b)) for b in _l(law.get(scope, {}).get("bounties"))]})
            record["bounties"][int(index)]["amount"] = rest
        else:
            changes.append(LoanChanged(loan_id=key, record={**row, **interest, "owed": rest,
                                                            "state": credit.REPAID if rest <= 0 else credit.DEFAULTED}))
    for scope, record in sorted(records.items()):
        record["bounties"] = [b for b in record["bounties"] if _int(b.get("amount")) > 0]
        changes.append(LawRecorded(scope=scope, record=record))
    if not taken_coin and not taken_goods:
        return [], []
    took = ", ".join([*([coins(taken_coin, simulation)] if taken_coin else []), *taken_goods])
    cleared = all(_int(b.get("amount")) <= 0 for record in records.values() for b in record["bounties"]) and not any(
        isinstance(change, LoanChanged) and _int(change.record.get("owed")) > 0 for change in changes)
    return changes, [f"The watch knows you here: they take {took} for what you owe"
                     + ("; your account is settled." if cleared else ", and you still owe more.")]


def law_told(simulation: Mapping[str, Any]) -> list[str]:
    """The bounties on the hero, as the status card tells them."""
    from app.apps.rpg.rules.economy.trade import coins

    out = []
    for scope, record in sorted(law_of(simulation).items()):
        total = sum(_int(_d(b).get("amount")) for b in _l(record.get("bounties")))
        if total:
            out.append(f"{faction_name(simulation, _s(record.get('faction')))} has a bounty of "
                       f"{coins(total, simulation)} on you.")
    return out


__all__ = ["FENCES", "SMUGGLING", "at_customs", "faction_name", "fence_sale", "fences_here", "is_contraband",
           "law_of", "law_told", "law_turn", "owed_here", "theft_known"]

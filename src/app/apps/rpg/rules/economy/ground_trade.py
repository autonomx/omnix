"""Selling a trade good that no market of the world knows (docs/rpg/design/professions.md, section 8.1, Q-949). Pure.

A ground can bear what no settlement trades. The hero sells it to a shop here that buys back anything, or goods, else
to a stall of the market place, for half its base price, out of the buyer's own coin; the goods leave the world as
everything a shop buys back does. No market opens for it and no price moves.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import market_trade

_BUYS_BACK = frozenset({"goods", "material"})


def _buys(shop: Mapping[str, Any]) -> bool:
    kinds = {_s(kind).casefold() for kind in _l(_d(shop.get("buys")).get("item_types")) if _s(kind)}
    return not kinds or bool(kinds & _BUYS_BACK)


def _buyers(simulation: Mapping[str, Any]) -> list[list[dict[str, Any]]]:
    """Who here would buy it, in the order they are asked: the shops that take goods back, then the market's stalls."""
    from app.apps.rpg.rules.economy.markets import MARKET_KIND
    from app.apps.rpg.rules.economy_figures import PERMITS_PREFIX
    from app.apps.rpg.rules.economy.trade import sellers_here

    here = sellers_here(simulation)
    shops = [row for row in here if "shop_goods" in _l(row.get("service_kinds")) and _buys(row)
             and not _s(row.get("provider_id")).startswith(PERMITS_PREFIX)]
    return [shops, [row for row in here if MARKET_KIND in _l(row.get("service_kinds"))]]


def sold(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str, quantity: int | None) -> Any:
    """The sale of a trade good the world's markets don't know (``TradeOutcome``); None for what is no trade good."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged, TradeRemembered
    from app.apps.rpg.rules.economy import laws, trade
    from app.apps.rpg.rules.economy.carrying import good_of
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    definition = definition_id_of(item)
    good = good_of(simulation, definition)
    if not good:
        return None

    def refused(line: str) -> Any:
        return trade.TradeOutcome(lines=[line], refused=True, kind="refused")

    name, market = _s(item.get("name")), market_trade.market_here(simulation)
    if market and laws.is_banned(market_trade.model_of(simulation), market, good["group"], definition):
        return refused(f"{name} is banned here: no one will buy it in the open.")
    ranks = _buyers(simulation)
    if buyer_id:
        ranks = [[row for row in rank if _s(row.get("provider_id")) == buyer_id] for rank in ranks]
        if not any(ranks):
            world = _d(_sections.world_model_of(simulation))
            other = (_s(_d(_d(world.get("providers")).get(buyer_id)).get("provider_name"))
                     or _s(_d(_d(world.get("npcs")).get(buyer_id)).get("name")) or "They")
            return refused(f"{other} does not deal in {name}.")
    if not any(ranks):
        return refused(f"No one here deals in {name}, and no market does.")
    known = trade.known_stolen(simulation, item, buyer_id)
    if known is not None:
        return known
    fee = market_trade.licence_due(simulation)
    if fee and trade.purse(simulation) < fee:
        return trade.unlicensed(simulation, fee)

    def price(count: int) -> int:  # worked out for the whole sale
        return max(1, count * good["base"] // 2)

    cash = {_s(row.get("provider_id")): trade.in_hand(simulation, trade.paid_by(simulation, row), 1_000_000_000)
            for rank in ranks for row in rank}
    able = [sorted((row for row in rank if cash[_s(row.get("provider_id"))] >= price(1)),
                   key=lambda row: (-cash[_s(row.get("provider_id"))], _s(row.get("provider_id")))) for rank in ranks]
    shop = next((rank[0] for rank in able if rank), None)
    if shop is None:
        return refused(f"No one here has the coin to buy {name} just now.")
    buyer, coin = _s(shop.get("provider_id")), cash[_s(shop.get("provider_id"))]
    held = max(1, int(item.get("qty") or item.get("quantity") or 1))
    count = wanted = max(1, min(F.MOST_GOODS_AT_ONCE, quantity or 1, held))
    while count > 1 and price(count) > coin:
        count -= 1
    paid = price(count)
    called = _s(shop.get("provider_name")) or "the shop"
    what = name if count == 1 else f"{count} × {name}"
    lines = [f"You buy the market's licence from its clerk for {trade.coins(fee, simulation)}."] if fee else []
    lines.append(f"You sell {what} to {called} for {trade.coins(paid, simulation)}. No market here trades it: they pay "
                 "half its price.")
    if count < wanted:
        lines.append("That is all they can pay for just now.")
    return trade.TradeOutcome(changes=[
        *(market_trade.licence_bought(simulation, fee) if fee else []),
        ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=count, definition_id=definition),
        PurseChanged(delta_copper=paid, reason=f"sold {what} to {called}",
                     counterparty=trade.paid_by(simulation, shop)),
        TradeRemembered(provider_id=buyer, provider_name=called, deal="sold", what=what, copper=paid),
    ], lines=lines, kind="sold")


__all__ = ["sold"]

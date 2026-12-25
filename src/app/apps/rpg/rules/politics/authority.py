"""Five authorities over a place (politics.md, section 4). Pure readings.

- **The chain** is region > settlement > location: an authority held over a region is inherited by its settlements,
  a settlement's by its locations, and one held lower overrides it, for that authority only.
- **Each reading has today's baseline.** With no overlay: the sovereign is the polity whose authored ``ground``
  holds the place (else none); the law is the watch row's group (``authorities.watch_group``); the market is the sovereign;
  customs are the customs row's faction; nobody occupies.
- **The watch rows** are read through ``politics_book.watch_rows``: an occupier's overlay row stands in place of the authored row
  for its location, a suppressed location's authored rows are left out, and with no overlay the authored rows come
  back unchanged, in their order.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import region_holding, settlement_of
from app.apps.rpg.foundation.state.authorities import (
    CUSTOMS, LAW, MARKET, SOVEREIGN, law_authority_of, market_authority_of, occupier_of, overlaid, sovereign_of,
)

# Which authority may set each policy (section 4): the market's rates and rules by the market authority, customs by
# the customs authority, the watch's size by the sovereign (the town pays it), strictness and curfew by the law.
POLICY_AUTHORITY = {
    "tax": MARKET, "licence": MARKET, "ban": MARKET, "monopoly": MARKET, "export_ban": MARKET, "embargo": MARKET,
    "customs": CUSTOMS, "guards": SOVEREIGN, "strictness": LAW, "curfew": LAW, "forbidden_power": LAW, "quarantine": LAW,
    "relief": SOVEREIGN, "levy": SOVEREIGN, "dues": SOVEREIGN,
}


def customs_authority_of(simulation: Mapping[str, Any], region: str) -> str:
    """Who levies customs entering ``region``: the overlay, else the first customs row's faction there."""
    found, value = overlaid(simulation, [region], CUSTOMS)
    if found:
        return value
    from app.apps.rpg.rules.economy.markets import economy_of

    rows = [_d(row) for row in _l(economy_of(_world(simulation)).get("laws"))
            if _s(_d(row).get("kind")) == "customs" and _s(_d(row).get("region")) == region]
    return next((_s(row.get("faction")) for row in sorted(rows, key=lambda row: _s(row.get("id")))
                 if _s(row.get("faction"))), "")


def policy_authority_of(simulation: Mapping[str, Any], policy: str, place: str) -> str:
    """The one polity allowed to set ``policy`` at ``place`` (section 4), "" for none or an unknown policy."""
    kind = POLICY_AUTHORITY.get(policy, "")
    if kind == MARKET:
        return market_authority_of(simulation, place)
    if kind == CUSTOMS:
        return customs_authority_of(simulation, region_holding(_world(simulation), place) or place)
    if kind == LAW:
        return law_authority_of(simulation, place)
    if kind == SOVEREIGN:
        return sovereign_of(simulation, place)
    return ""


def may_set(simulation: Mapping[str, Any], polity_id: str, policy: str, place: str) -> bool:
    return bool(polity_id) and policy_authority_of(simulation, policy, place) == polity_id


def treasury_of_polity(polity_id: str) -> str:
    from app.apps.rpg.rules.economy.laws import treasury_of_faction

    return treasury_of_faction(polity_id)


def revenue_recipient(simulation: Mapping[str, Any], kind: str, place: str) -> str:
    """The account a kind of revenue at ``place`` goes to (section 4): market tax and licence fees to the
    settlement's treasury, as today; customs to the customs authority's treasury; fines to the law's treasury (the
    economy sinks them where that account doesn't exist); dues to the sovereign's treasury."""
    from app.apps.rpg.foundation.state.coin_book import treasury_of

    world = _world(simulation)
    if kind in ("market_tax", "licence"):
        return treasury_of(settlement_of(world, place) or place)
    if kind == "customs":
        holder = customs_authority_of(simulation, region_holding(world, place) or place)
    elif kind == "fines":
        holder = law_authority_of(simulation, place)
    elif kind == "dues":
        holder = sovereign_of(simulation, place)
    else:
        return ""
    return treasury_of_polity(holder) if holder else ""


def taken(takes: tuple[str, ...], polity_id: str) -> dict[str, str | None]:
    """The authorities a polity takes with ground it wins (section 4), by its kit's ``takes``: the sovereignty; the
    law, where it takes it; the market back to the sovereign (an explicit market authority cleared), where it takes
    it. An occupation is the war's to end."""
    out: dict[str, str | None] = {SOVEREIGN: polity_id}
    if LAW in takes:
        out[LAW] = polity_id
    if MARKET in takes:
        out[MARKET] = None
    return out


def watch_taken(simulation: Mapping[str, Any], place: str, polity_id: str) -> dict[str, dict[str, Any]]:
    """The overlay rows that put the place's authored watch in the service of a polity that took its law: the same
    people, the same jail, its group the polity's."""
    world = _world(simulation)
    return {_s(_d(row).get("location_id")): {**_d(row), "group_id": polity_id}
            for row in _l(world.get("watch"))
            if _s(_d(row).get("location_id")) and place in (_s(_d(row).get("location_id")),
                                                            settlement_of(world, _s(_d(row).get("location_id"))))}


def won(simulation: Mapping[str, Any], place: str, polity_id: str, takes: tuple[str, ...], day: int) -> list[Any]:
    """Ground won without a war (a sale, a grant, a revocation, a secession, a founding): the authorities taken, and
    the watch where the law is. An occupied place's law and watch stay the occupier's until the war ends."""
    from app.apps.rpg.foundation.state.changes import AuthorityChanged, WarMoved

    takes = tuple(kind for kind in takes if kind != LAW) if occupier_of(simulation, place) else takes
    out: list[Any] = [AuthorityChanged(scope=place, authority=taken(takes, polity_id))]
    watch = watch_taken(simulation, place, polity_id) if LAW in takes else {}
    if watch:
        out.append(WarMoved(polity_id=polity_id, day=day, watch_overlay=watch))
    return out


__all__ = ["CUSTOMS", "LAW", "MARKET", "POLICY_AUTHORITY", "SOVEREIGN", "customs_authority_of",
           "law_authority_of", "market_authority_of", "may_set", "occupier_of", "policy_authority_of",
           "revenue_recipient", "settlement_of", "sovereign_of", "taken", "treasury_of_polity", "watch_taken",
           "won"]

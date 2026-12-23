"""Five authorities over a place (politics.md, section 4). Pure readings.

- **The chain** is region > settlement > location: an authority held over a region is inherited by its settlements,
  a settlement's by its locations, and one held lower overrides it, for that authority only.
- **Each reading has today's baseline.** With no overlay: the sovereign is the polity whose authored ``ground``
  holds the place (else none); the law is the watch row's group (``laws.faction_of``); the market is the sovereign;
  customs are the customs row's faction; nobody occupies.
- **The watch rows** are read through ``watch_rows``: an occupier's overlay row stands in place of the authored row
  for its location, a suppressed location's authored rows are left out, and with no overlay the authored rows come
  back unchanged, in their order.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.politics import state as S

SOVEREIGN = "sovereign"
LAW = "law"
MARKET = "market"
CUSTOMS = "customs"
OCCUPIER = "occupier"
RESISTANCE = "resistance"
AUTHORITIES = (SOVEREIGN, LAW, MARKET, CUSTOMS, OCCUPIER)

# Which authority may set each policy (section 4): the market's rates and rules by the market authority, customs by
# the customs authority, the watch's size by the sovereign (the town pays it), strictness and curfew by the law.
POLICY_AUTHORITY = {
    "tax": MARKET, "licence": MARKET, "ban": MARKET, "monopoly": MARKET, "export_ban": MARKET, "embargo": MARKET,
    "customs": CUSTOMS, "guards": SOVEREIGN, "strictness": LAW, "curfew": LAW, "forbidden_power": LAW, "quarantine": LAW,
    "relief": SOVEREIGN, "levy": SOVEREIGN, "dues": SOVEREIGN,
}


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _location(world: Mapping[str, Any], place: str) -> dict[str, Any]:
    return _d(_d(world.get("locations")).get(place))


def settlement_of(world: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.survival import land_of

    return _s(land_of(_location(world, place)).get("settlement"))


def region_of(world: Mapping[str, Any], place: str) -> str:
    """A place's region: its own ``region_id``, else its settlement's; a region's id is its own."""
    row = _location(world, place)
    if row:
        return _s(row.get("region_id")) or _s(_location(world, settlement_of(world, place)).get("region_id"))
    regions = {_s(_d(item).get("region_id")) for item in _d(world.get("locations")).values()}
    return place if place in regions else ""


def chain(simulation: Mapping[str, Any], place: str) -> list[str]:
    """The scopes an authority over ``place`` resolves through, the nearest first: the place, its settlement, its
    region (each once, none empty)."""
    world = _world(simulation)
    out: list[str] = []
    for scope in (place, settlement_of(world, place), region_of(world, place)):
        if scope and scope not in out:
            out.append(scope)
    return out


def _grounded(simulation: Mapping[str, Any], scope: str) -> str:
    """The polity whose authored ground names ``scope`` (the first by id), else ""."""
    return next((pid for pid, row in sorted(S.polities(simulation).items()) if scope in S.ground_of(_d(row))), "")


def _overlay(simulation: Mapping[str, Any], scopes: list[str], kind: str) -> tuple[bool, str]:
    table = S.authority(simulation)
    for scope in scopes:
        row = _d(table.get(scope))
        if kind in row:
            return True, _s(row.get(kind))
    return False, ""


def sovereign_of(simulation: Mapping[str, Any], place: str) -> str:
    """Whose polity the place lawfully is: the overlay nearest in the chain, else the authored ground's, else ""."""
    scopes = chain(simulation, place)
    found, value = _overlay(simulation, scopes, SOVEREIGN)
    if found:
        return value
    return next((holder for holder in (_grounded(simulation, scope) for scope in scopes) if holder), "")


def law_authority_of(simulation: Mapping[str, Any], place: str) -> str:
    """Whose law holds: the overlay nearest in the chain, else the watch row's group, as ``laws.faction_of``."""
    from app.apps.rpg.rules.economy.laws import faction_of

    scopes = chain(simulation, place)
    found, value = _overlay(simulation, scopes, LAW)
    if found:
        return value
    world = _world(simulation)
    return faction_of(world, place, settlement_of(world, place))


def market_authority_set(simulation: Mapping[str, Any], place: str) -> str:
    """The market authority explicitly set over ``place`` (by a grant, a charter or a peace), else "". Only this
    replaces the economy's derived ``faction`` (section 8)."""
    return _overlay(simulation, chain(simulation, place), MARKET)[1]


def market_authority_of(simulation: Mapping[str, Any], place: str) -> str:
    return market_authority_set(simulation, place) or sovereign_of(simulation, place)


def customs_authority_of(simulation: Mapping[str, Any], region: str) -> str:
    """Who levies customs entering ``region``: the overlay, else the first customs row's faction there."""
    found, value = _overlay(simulation, [region], CUSTOMS)
    if found:
        return value
    from app.apps.rpg.rules.economy.markets import economy_of

    rows = [_d(row) for row in _l(economy_of(_world(simulation)).get("laws"))
            if _s(_d(row).get("kind")) == "customs" and _s(_d(row).get("region")) == region]
    return next((_s(row.get("faction")) for row in sorted(rows, key=lambda row: _s(row.get("id")))
                 if _s(row.get("faction"))), "")


def sovereignty_set(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether the place's sovereignty was won in play (a peace, a grant, a sale, a secession, a founding), not
    authored."""
    return _overlay(simulation, chain(simulation, place), SOVEREIGN)[0]


def occupier_of(simulation: Mapping[str, Any], place: str) -> str:
    return _overlay(simulation, chain(simulation, place), OCCUPIER)[1]


def resistance_of(simulation: Mapping[str, Any], place: str) -> str:
    return _overlay(simulation, chain(simulation, place), RESISTANCE)[1]


def policy_authority_of(simulation: Mapping[str, Any], policy: str, place: str) -> str:
    """The one polity allowed to set ``policy`` at ``place`` (section 4), "" for none or an unknown policy."""
    kind = POLICY_AUTHORITY.get(policy, "")
    if kind == MARKET:
        return market_authority_of(simulation, place)
    if kind == CUSTOMS:
        return customs_authority_of(simulation, region_of(_world(simulation), place) or place)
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
        holder = customs_authority_of(simulation, region_of(world, place) or place)
    elif kind == "fines":
        holder = law_authority_of(simulation, place)
    elif kind == "dues":
        holder = sovereign_of(simulation, place)
    else:
        return ""
    return treasury_of_polity(holder) if holder else ""


def watch_rows(simulation: Mapping[str, Any], world: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """The watch rows as they hold today (section 4): each authored row, unless an overlay names its location (its
    overlay row stands in its place, or none where suppressed); then overlay rows for locations no authored row
    names, by location. With no overlay, the authored rows unchanged."""
    world = _world(simulation) if world is None else world
    authored = [row for row in _l(world.get("watch"))]
    overlay = S.watch_overlay(simulation)
    if not overlay:
        return authored
    out: list[Any] = []
    named: set[str] = set()
    for row in authored:
        place = _s(_d(row).get("location_id"))
        if place in overlay:
            named.add(place)
            if place not in {_s(_d(kept).get("location_id")) for kept in out} and isinstance(overlay[place],
                                                                                              Mapping):
                out.append(dict(overlay[place]))
            continue
        out.append(row)
    out += [dict(row) for place, row in sorted(overlay.items()) if place not in named and isinstance(row, Mapping)]
    return out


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


def world_with_watch(simulation: Mapping[str, Any], world: Mapping[str, Any]) -> dict[str, Any]:
    """The world model with its watch rows as they hold today; the same object where nothing overlays them."""
    if not S.watch_overlay(simulation):
        return _d(world)
    return {**world, "watch": watch_rows(simulation, world)}


__all__ = ["AUTHORITIES", "CUSTOMS", "LAW", "MARKET", "OCCUPIER", "POLICY_AUTHORITY", "RESISTANCE", "SOVEREIGN",
           "chain", "customs_authority_of", "law_authority_of", "market_authority_of", "market_authority_set",
           "may_set", "occupier_of", "policy_authority_of", "region_of", "resistance_of", "revenue_recipient",
           "settlement_of", "sovereign_of", "sovereignty_set", "taken", "treasury_of_polity", "watch_rows", "watch_taken", "won",
           "world_with_watch"]

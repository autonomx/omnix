"""Who holds authority over a place, and which policy holds there (politics.md, sections 4 and 8). Pure readings of the
campaign, for every rule that asks: whose polity a place is, whose law, whose market, who occupies it, and whether a
curfew holds. ``rules/politics/authority.py`` says who may set a policy and moves the authorities.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.politics_book import authority, ground_of, policies, polities
from app.apps.rpg.foundation.state.reads import world_of
from app.apps.rpg.foundation.state.settlements import region_holding, settlement_of

SOVEREIGN = "sovereign"
LAW = "law"
MARKET = "market"
CUSTOMS = "customs"
OCCUPIER = "occupier"
RESISTANCE = "resistance"
AUTHORITIES = (SOVEREIGN, LAW, MARKET, CUSTOMS, OCCUPIER)


def chain(simulation: Mapping[str, Any], place: str) -> list[str]:
    """The scopes an authority over ``place`` resolves through, the nearest first: the place, its settlement, its
    region (each once, none empty)."""
    world = world_of(simulation)
    out: list[str] = []
    for scope in (place, settlement_of(world, place), region_holding(world, place)):
        if scope and scope not in out:
            out.append(scope)
    return out


def _grounded(simulation: Mapping[str, Any], scope: str) -> str:
    """The polity whose authored ground names ``scope`` (the first by id), else ""."""
    return next((pid for pid, row in sorted(polities(simulation).items()) if scope in ground_of(_d(row))), "")


def overlaid(simulation: Mapping[str, Any], scopes: list[str], kind: str) -> tuple[bool, str]:
    """What the nearest of ``scopes`` that holds an authority of ``kind`` says of it, and whether any does."""
    table = authority(simulation)
    for scope in scopes:
        row = _d(table.get(scope))
        if kind in row:
            return True, _s(row.get(kind))
    return False, ""


def watch_group(world_model: Mapping[str, Any], *locations: str) -> str:
    """The group that keeps the peace at the first of ``locations`` a watch row names (``world_model.watch``)."""
    for location in locations:
        for row in _l(world_model.get("watch")):
            if location and _s(_d(row).get("location_id")) == location and _s(_d(row).get("group_id")):
                return _s(_d(row).get("group_id"))
    return ""


def sovereign_of(simulation: Mapping[str, Any], place: str) -> str:
    """Whose polity the place lawfully is: the overlay nearest in the chain, else the authored ground's, else ""."""
    scopes = chain(simulation, place)
    found, value = overlaid(simulation, scopes, SOVEREIGN)
    if found:
        return value
    return next((holder for holder in (_grounded(simulation, scope) for scope in scopes) if holder), "")


def law_authority_of(simulation: Mapping[str, Any], place: str) -> str:
    """Whose law holds: the overlay nearest in the chain, else the watch row's group, as ``watch_group``."""
    scopes = chain(simulation, place)
    found, value = overlaid(simulation, scopes, LAW)
    if found:
        return value
    world = world_of(simulation)
    return watch_group(world, place, settlement_of(world, place))


def market_authority_set(simulation: Mapping[str, Any], place: str) -> str:
    """The market authority explicitly set over ``place`` (by a grant, a charter or a peace), else "". Only this
    replaces the economy's derived ``faction`` (section 8)."""
    return overlaid(simulation, chain(simulation, place), MARKET)[1]


def market_authority_of(simulation: Mapping[str, Any], place: str) -> str:
    return market_authority_set(simulation, place) or sovereign_of(simulation, place)


def sovereignty_set(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether the place's sovereignty was won in play (a peace, a grant, a sale, a secession, a founding), not
    authored."""
    return overlaid(simulation, chain(simulation, place), SOVEREIGN)[0]


def occupier_of(simulation: Mapping[str, Any], place: str) -> str:
    return overlaid(simulation, chain(simulation, place), OCCUPIER)[1]


def resistance_of(simulation: Mapping[str, Any], place: str) -> str:
    return overlaid(simulation, chain(simulation, place), RESISTANCE)[1]


def nearest_policy(simulation: Mapping[str, Any], place: str, policy: str) -> Any:
    """The policy as it holds at ``place``: the nearest scope's that sets it, None for none."""
    table = policies(simulation)
    for scope in chain(simulation, place):
        row = _d(table.get(scope))
        if policy in row:
            return row[policy]
    return None


def watch_policy(simulation: Mapping[str, Any], places: list[str]) -> dict[str, Any]:
    """The law authority's policies over a law's places (section 8: strictness and curfew aren't laws of the market):
    ``strictness`` "up" or "down" where any of them holds one (up first), and the places under a ``curfew``."""
    steps = {_s(nearest_policy(simulation, place, "strictness")) for place in places}
    return {"strictness": "up" if "up" in steps else "down" if "down" in steps else "",
            "curfew": sorted(place for place in places if nearest_policy(simulation, place, "curfew") is True)}


def curfew_at(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a curfew holds at the place (crackdown, section 8)."""
    return bool(policies(simulation)) and nearest_policy(simulation, place, "curfew") is True


__all__ = ["AUTHORITIES", "CUSTOMS", "LAW", "MARKET", "OCCUPIER", "RESISTANCE", "SOVEREIGN", "chain",
           "curfew_at", "law_authority_of", "market_authority_of", "market_authority_set", "nearest_policy",
           "occupier_of", "overlaid", "resistance_of", "sovereign_of", "sovereignty_set", "watch_group",
           "watch_policy"]

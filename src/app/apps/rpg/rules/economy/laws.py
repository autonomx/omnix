"""The world's laws over trade (docs/rpg/design/world-economy.md, section 12). Pure.

A closed list of kinds, each a row of the world's (``world_model.economy_laws``, from its ``economy.laws`` section)
for a settlement (``place``) or a region (``region``, a claim's ground):

- ``market_tax``: a share of each retail sale's pre-tax amount, added to the buyer's gross and passed on by the seller
  to the market's treasury (section 9's three steps). A world that writes no laws has one in every town and city;
- ``customs``: a share of a load's worth at base prices, paid entering the region by whoever carries it, to the
  faction's treasury (``treasury:<faction>``);
- ``licence``: the hero trades market goods here only with the market's licence, bought once from its clerk;
- ``ban``: a group or a definition is not traded here (contraband; its black market is phase 8's);
- ``embargo``: no caravan runs between here and the named faction's markets;
- ``monopoly``: only the named holder sells a group or a definition here.

``derive`` makes the rows the economy's profile keeps (``economy.laws``); the helpers read them for a market, a region
or a route. A market's faction is the group that keeps its peace (``world_model.watch``), kept on its place.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.economy import figures as F

KINDS = ("market_tax", "customs", "licence", "ban", "embargo", "monopoly")
WORLD_LAWS = "economy_laws"  # the world model's authored rows
FACTION_TREASURY = "treasury:"  # a faction's treasury is ``treasury:<faction id>``, as a settlement's is


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _rate_k(row: Mapping[str, Any]) -> int:
    """A row's rate in thousandths, from ``rate_k`` or a share (``rate``: 0.05), within 0 and a half."""
    if _int(row.get("rate_k")):
        return max(0, min(F.LAW_RATE_MOST_K, _int(row.get("rate_k"))))
    value = row.get("rate")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(0, min(F.LAW_RATE_MOST_K, round(float(value) * F.K)))
    return 0


def checked(row: Mapping[str, Any], places: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
    """An authored row made the profile's, or why it is refused ("" when it holds)."""
    kind = _s(row.get("kind"))
    if kind not in KINDS:
        return {}, f"no law kind {kind!r}"
    out: dict[str, Any] = {"kind": kind, "place": _s(row.get("place")), "region": _s(row.get("region"))}
    if out["place"] and out["place"] not in places:
        return {}, f"{out['place']} is no market"
    if not out["place"] and not out["region"]:
        return {}, "a law holds in a place or a region"
    for key in ("group", "definition", "faction", "holder"):
        if _s(row.get(key)):
            out[key] = _s(row.get(key))
    if kind in ("market_tax", "customs"):
        out["rate_k"] = _rate_k(row)
        if not out["rate_k"]:
            return {}, f"a {kind} has a rate"
    if kind == "customs" and not (out["region"] and out.get("faction")):
        return {}, "customs hold in a region, for a faction"
    if kind == "licence":
        out["price"] = max(0, _int(row.get("price")))
        if not out["place"] or not out["price"]:
            return {}, "a licence is a market's, with a price"
    if kind in ("ban", "monopoly") and not (out.get("group") or out.get("definition")):
        return {}, f"a {kind} names a group or a definition"
    if kind == "monopoly" and not (out["place"] and out.get("holder")):
        return {}, "a monopoly is a market's, for one holder"
    if kind == "embargo" and not out.get("faction"):
        return {}, "an embargo names a faction"
    named = out.get("definition") or out.get("group") or ""
    out["id"] = _s(row.get("id")) or f"law:{kind}:{out['place'] or out['region']}:{out.get('faction') or ''}:{named}"
    return out, ""


def derive(world_model: Mapping[str, Any], places: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The profile's laws: the world's rows that hold, else a market tax in every town and city (section 25)."""
    authored = [row for row in _l(world_model.get(WORLD_LAWS)) if isinstance(row, Mapping)]
    if authored:
        made: dict[str, dict[str, Any]] = {}
        for row in authored:
            law, why = checked(row, places)
            if not why:
                made.setdefault(law["id"], law)
        rows = list(made.values())
    else:
        rows = [{"id": f"law:market_tax:{sid}", "kind": "market_tax", "place": sid, "region": "",
                 "rate_k": F.MARKET_TAX_K} for sid, place in sorted(places.items())
                if _s(_d(place).get("size")) in F.TOWNS]
    return sorted(rows, key=lambda row: row["id"])


def faction_of(world_model: Mapping[str, Any], *locations: str) -> str:
    """The group that keeps the peace at the first of ``locations`` a watch row names (``world_model.watch``)."""
    for location in locations:
        for row in _l(world_model.get("watch")):
            if location and _s(_d(row).get("location_id")) == location and _s(_d(row).get("group_id")):
                return _s(_d(row).get("group_id"))
    return ""


def _holds(row: Mapping[str, Any], market: str, places: Mapping[str, Any]) -> bool:
    if _s(row.get("place")):
        return _s(row.get("place")) == market
    return bool(_s(row.get("region"))) and _s(row.get("region")) == _s(_d(places.get(market)).get("region"))


def here(model: Mapping[str, Any], market: str, kind: str) -> list[dict[str, Any]]:
    """The laws of ``kind`` that hold in ``market`` (``model``: the profile, or anything with its laws and places)."""
    places = _d(model.get("settlements"))
    return [_d(row) for row in _l(model.get("laws"))
            if _s(_d(row).get("kind")) == kind and _holds(_d(row), market, places)]


def tax_k(model: Mapping[str, Any], market: str) -> int:
    """The market tax here, in thousandths of a sale's pre-tax amount (the highest that holds)."""
    return max((_int(row.get("rate_k")) for row in here(model, market, "market_tax")), default=0)


def tax_on(pre_tax: int, rate_k: int) -> int:
    """The tax on a sale of ``pre_tax``, rounded half up."""
    return F.share(pre_tax, rate_k) if rate_k and pre_tax > 0 else 0


def _names(row: Mapping[str, Any], group: str, definition: str) -> bool:
    if _s(row.get("definition")):
        return _s(row.get("definition")) == definition
    return _s(row.get("group")) == group


def is_banned(model: Mapping[str, Any], market: str, group: str, definition: str) -> bool:
    return any(_names(row, group, definition) for row in here(model, market, "ban"))


def monopolist(model: Mapping[str, Any], market: str, group: str, definition: str) -> str:
    """The one holder who may sell ``definition`` here, or ""."""
    return next((_s(row.get("holder")) for row in here(model, market, "monopoly") if _names(row, group, definition)),
                "")


def licence_price(model: Mapping[str, Any], market: str) -> int:
    return max((_int(row.get("price")) for row in here(model, market, "licence")), default=0)


def embargoed(model: Mapping[str, Any], one: str, other: str) -> bool:
    """Whether a law of either market bars trade with the other's faction."""
    places = _d(model.get("settlements"))
    for near, far in ((one, other), (other, one)):
        faction = _s(_d(places.get(far)).get("faction"))
        if faction and any(_s(row.get("faction")) == faction for row in here(model, near, "embargo")):
            return True
    return False


def customs_on(model: Mapping[str, Any], regions: list[str] | tuple[str, ...], home: str) -> list[dict[str, Any]]:
    """The customs a way through ``regions`` pays, entering each one that is not ``home`` (by the law's id)."""
    return [_d(row) for row in _l(model.get("laws")) if _s(_d(row).get("kind")) == "customs"
            and _s(_d(row).get("region")) in regions and _s(_d(row).get("region")) != home]


def treasury_of_faction(faction: str) -> str:
    return f"{FACTION_TREASURY}{faction}"


def faction_treasuries(model: Mapping[str, Any]) -> list[str]:
    """The factions' treasuries the laws pay into (customs), by id."""
    return sorted({treasury_of_faction(_s(_d(row).get("faction"))) for row in _l(model.get("laws"))
                   if _s(_d(row).get("kind")) == "customs" and _s(_d(row).get("faction"))})


def hero_customs(simulation: Mapping[str, Any], leaving: str, entering: str) -> tuple[list[Any], list[str]]:
    """What the hero pays entering ``entering``'s region from ``leaving``'s, on the trade goods carried (section 12):
    each customs law there, its share of their worth, from the purse (what the purse can't cover is waved through
    until smuggling, section 15, comes). Nothing between places of one region, or with no goods."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.foundation.state.coin_book import part_of
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.economy.trade import coins, purse

    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    region = _s(_d(locations.get(entering)).get("region_id"))
    if not region or region == _s(_d(locations.get(leaving)).get("region_id")):
        return [], []
    model, book = economy_of(world), _d(_sections.world_economy_of(simulation))
    worth, left = carrying.worth(simulation), purse(simulation)
    changes: list[Any] = []
    lines: list[str] = []
    for row in customs_on(model, [region], ""):
        treasury = treasury_of_faction(_s(row.get("faction")))
        due = min(left, F.share(worth, _int(row.get("rate_k"))))
        if due <= 0 or not part_of(book, treasury):
            continue
        left -= due
        changes.append(PurseChanged(delta_copper=-due, reason="customs", counterparty=treasury))
        lines.append(f"At the border the customs men count your goods and take {coins(due, simulation)}.")
    return changes, lines


__all__ = ["FACTION_TREASURY", "KINDS", "WORLD_LAWS", "checked", "customs_on", "derive", "embargoed",
           "faction_of", "faction_treasuries", "here", "hero_customs", "is_banned", "licence_price", "monopolist",
           "tax_k", "tax_on", "treasury_of_faction"]

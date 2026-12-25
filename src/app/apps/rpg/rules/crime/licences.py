"""A licence for a power the law forbids (powers.md, section 9): an item whose ``permit`` names the watch's place and the
source, in a form no road asks for. It is bought once and kept, good for the whole party wherever that row is the one
that counts. Pure.

- **Its terms** are the watch row's ``licence``: a ``name`` and a ``price`` in meals x1000, or ``"none"`` for a law with no
  way round it. A row that says nothing sells one at two meals, and so does a law that politics brought in.
- **Where** — the permit office of the watch's own settlement, or of the nearest one the hero can reach from the start.
  ``with_offices`` writes the settlements down as a campaign begins, for every watch whose row forbids a source, and for
  every watch when some polity distrusts one (its sittings, or its wars, may bring the law there later).
- **When** — only while the law is in force: the offers are worked out as they are asked for.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.world_view import WorldView
from app.apps.rpg.rules import permits
from app.apps.rpg.rules.crime import forbidden, law as L
from app.apps.rpg.foundation.state.settlements import settlement_of

OFFICES = "licence_offices"  # in the world model: a watch row's place -> the settlement whose office sells its licences
NONE = "none"


def with_offices(world_model: Mapping[str, Any], *, distrusting: bool) -> dict[str, Any]:
    """The world model with where each watch's licences are sold; as it was when no law is, or can come to be, against a
    source."""
    wanted = [_s(row.get("location_id")) for row in L.rows(world_model) if distrusting or _l(row.get("forbids"))]
    if not wanted:
        return dict(world_model)
    reachable = permits.open_from_start(world_model)
    places = {place: settlement_of(world_model, place) or permits.nearest_settlement(world_model, [place], reachable)
              for place in sorted(set(wanted))}
    return {**world_model, OFFICES: {place: sid for place, sid in places.items() if sid}}


def offices(world_model: Mapping[str, Any]) -> list[str]:
    """The settlements that need a permit office for their watches' licences."""
    return sorted({_s(sid) for sid in _d(world_model.get(OFFICES)).values()} - {""})


def _terms(row: Mapping[str, Any], source: str) -> dict[str, Any] | None:
    if source not in _l(row.get("forbids")):  # politics brought it in: today's terms, whatever the row says of its own
        return {}
    return None if row.get("licence") == NONE else _d(row.get("licence"))


def for_sale(simulation: Mapping[str, Any], settlement: str) -> list[dict[str, Any]]:
    """The licences a settlement's office sells now, one for each source and watch."""
    world = L.world_of(simulation)
    sold = [place for place, sid in sorted(_d(_d(_sections.world_model_of(simulation)).get(OFFICES)).items()) if sid == settlement]
    if not sold:
        return []
    from app.apps.rpg.rules.pricing import median_meal
    from app.apps.rpg.rules.rides import half_up

    rows = {_s(row.get("location_id")): row for row in L.rows(world)}
    out = []
    for place in sold:
        for source in forbidden.forbidden_at(simulation, place) if place in rows else ():
            terms = _terms(rows[place], source)
            if terms is None:
                continue
            price = terms.get("price")
            if not isinstance(price, int) or isinstance(price, bool) or price <= 0:
                price = permits.PRICE_K
            where = WorldView(world).place(place).called()
            name = forbidden.source_name(simulation, source)
            out.append({"id": forbidden.licence(source, place), "name": _s(terms.get("name")) or f"Licence for {name}, {where}",
                        "description": f"Leave to use {name} where the watch of {where} keeps the law.",
                        "price": max(1, half_up(price * max(1, median_meal(world)), permits.K))})
    return out


__all__ = ["NONE", "OFFICES", "for_sale", "offices", "with_offices"]

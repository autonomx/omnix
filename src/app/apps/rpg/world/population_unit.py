"""Which places are peopled together, and what the model is shown of them (docs/rpg/design/population.md, 1 and 5).

A town and every place in it (the atlas's buildings hosted by it) are one unit; in a city world (a cyber atlas's
urban regions) a district and its venues are (Q-27). The unit is read from the campaign's atlas, which is world
metadata a turn never reads: this runs in the job after an arrival. Pure: the atlas, the world model and the lore's
public text in, the unit and the model's digest out. Only public fields go to the model: places' names and
descriptions, the authored people's name, role and workplace, never their secrets (§5).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.population import HOME, PARTS, TRADE_KINDS, VALUE, is_made, trades_wanted, unit_count
from app.apps.rpg.rules.unfound import came_in_play
from app.apps.rpg.world.map_atlas import MapAtlas

MAX_DESCRIPTION = 1500
MAX_NAMES_SHOWN = 400
MAX_CREATURES_SHOWN = 30  # the creatures a made person's hire may name (guilds-and-fixers.md, 7)


def unit_at(atlas: MapAtlas, world_model: Mapping[str, Any], location_id: str) -> dict[str, Any] | None:
    """The unit the place belongs to (``id``, ``kind``: town or district, ``size``, ``anchor``, ``places``), or
    ``None`` for a place in no town (a road, a ruin)."""
    locations = _d(world_model.get("locations"))

    def shown(place_id: str) -> bool:
        row = _d(locations.get(place_id))
        # a place put up or found since is none of those people are made for (building-and-places.md, 3.4)
        return place_id in locations and row.get("hidden") is not True and not came_in_play(row)

    raised = _d(locations.get(location_id))
    if came_in_play(raised) and raised.get("hidden") is not True:  # asked about itself: the unit it lies in
        settlement = _s(_d(raised.get("land")).get("settlement"))
        if settlement in locations:
            return None if came_in_play(_d(locations.get(settlement))) else unit_at(atlas, world_model, settlement)
        beside = next((row.location_id for row in sorted(atlas.places, key=lambda row: row.location_id)
                       if shown(row.location_id) and settlement
                       and _s(_d(locations.get(row.location_id)).get("region_id")) == settlement
                       and row.role and row.kind in {"site", "building"} and not row.host), "")
        return unit_at(atlas, world_model, beside) if beside else None

    place = atlas.place(location_id)
    if place is None or not shown(location_id):
        return None
    town = place if place.kind == "town" else atlas.place(place.host) if place.kind == "building" and place.host else None
    if town is not None and town.kind == "town" and shown(town.location_id):
        hosted = sorted(row.location_id for row in atlas.places
                        if row.kind == "building" and row.host == town.location_id and shown(row.location_id))
        return {"id": town.location_id, "kind": "town", "size": town.size or "town", "anchor": town.location_id,
                "places": [town.location_id, *hosted]}
    region = _s(_d(locations.get(location_id)).get("region_id"))
    urban = {row.id for row in atlas.regions if row.terrain == "urban"}
    if atlas.art_style != "cyber" or not region or region not in urban:
        return None
    venues = sorted(row.location_id for row in atlas.places if row.role and row.kind in {"site", "building"}
                    and not row.host and shown(row.location_id)
                    and _s(_d(locations.get(row.location_id)).get("region_id")) == region)
    if not venues:
        return None
    return {"id": region, "kind": "district", "size": "district", "anchor": venues[0], "places": venues}


def _authored_here(world_model: Mapping[str, Any], places: set[str]) -> list[tuple[str, dict[str, Any]]]:
    """The world's own people of the unit (not the game master's, not made ones): based in it, or with a step of
    their day there."""
    steps = {_s(_d(row).get("npc_id")): {_s(_d(step).get("location_id")) for step in _l(_d(row).get("schedule"))}
             for row in _l(world_model.get("routines"))}
    return [(npc_id, _d(person)) for npc_id, person in sorted(_d(world_model.get("npcs")).items())
            if not npc_id.startswith("gm:") and not is_made(npc_id)
            and (_s(_d(person).get("location_id")) in places or steps.get(npc_id, set()) & places)]


def unit_inputs(unit: Mapping[str, Any], world_model: Mapping[str, Any], atlas: MapAtlas, *,
                place_text: Mapping[str, str] | None = None, density: str = "normal",
                creatures: Mapping[str, str] | None = None) -> dict[str, Any]:
    """What the checks need of the unit (``rules/population.checked_package``) and what the digest shows.
    ``creatures`` are the world's creatures by id (their names), which a made person's ``hire`` may name."""
    places = [_s(place) for place in _l(unit.get("places"))]
    locations, providers = _d(world_model.get("locations")), _d(world_model.get("providers"))
    authored = _authored_here(world_model, set(places))
    rows = []
    for place_id in places:
        row = _d(locations.get(place_id))
        atlas_place = atlas.place(place_id)
        role = atlas_place.role if atlas_place is not None else ""
        sold = {_s(kind) for provider in providers.values() if _s(_d(provider).get("location_id")) == place_id
                for kind in _l(_d(provider).get("service_kinds"))}
        rows.append({"id": place_id, "name": _s(row.get("name")), "kind": atlas_place.kind if atlas_place else "",
                     "role": role, "description": (_s((place_text or {}).get(place_id)) or _s(row.get("description")))
                     [:MAX_DESCRIPTION],
                     "missing": [kind for kind in trades_wanted(role, _l(row.get("services"))) if kind not in sold]})
    count = unit_count(_s(unit.get("size")), density, authored=len(authored))
    people = _d(world_model.get("npcs"))
    return {"unit": dict(unit), "count": count, "make": max(0, count - len(authored)), "places": rows,
            "authored": [{"name": _s(person.get("name")), "role": _s(person.get("role")),
                          "workplace": _s(person.get("location_id"))} for _, person in authored],
            # Names the made ones may not take: the world's people the hero may meet (a hidden one is not shown;
            # the fold skips a made person whose name the campaign has).
            "names_taken": sorted({_s(_d(person).get("name")) for npc_id, person in people.items()
                                   if _s(_d(person).get("name")) and not npc_id.startswith("gm:")
                                   and _d(person).get("hidden") is not True}),
            "secrets": [_s(secret) for person in people.values() for secret in _l(_d(person).get("secrets"))],
            "creatures": [{"id": _s(creature_id), "name": _s(name)} for creature_id, name
                          in sorted((creatures or {}).items())[:MAX_CREATURES_SHOWN] if _s(creature_id)]}


def digest(inputs: Mapping[str, Any], world: Mapping[str, Any]) -> dict[str, Any]:
    """What the model is shown (§5): the world's public lines, the unit's places, the authored people's public
    fields, the names taken, how many to make and the words it may answer with. Never a secret."""
    return {
        "world": {key: _s(world.get(key))[:900] for key in ("title", "tone", "genre", "description")},
        "unit": {"kind": _s(_d(inputs.get("unit")).get("kind")), "size": _s(_d(inputs.get("unit")).get("size"))},
        "places": [{"id": row["id"], "name": row["name"], "kind": row["kind"], "role": row["role"],
                    "description": row["description"], "needs_trader_for": row["missing"]}
                   for row in map(_d, _l(inputs.get("places")))],
        "authored_people": list(_l(inputs.get("authored"))),
        "names_taken": list(_l(inputs.get("names_taken")))[:MAX_NAMES_SHOWN],
        "make": int(inputs.get("make") or 0),
        "allowed": {"sells_kind": list(TRADE_KINDS), "value": list(VALUE),
                    "where": [*(_s(_d(row).get("id")) for row in _l(inputs.get("places"))), HOME],
                    "part_of_day": list(PARTS),
                    # what a person's ``hire`` may ask done (guilds-and-fixers.md, 7): a creature beaten
                    "hire_creatures": [dict(row) for row in map(_d, _l(inputs.get("creatures")))]},
    }


__all__ = ["digest", "unit_at", "unit_inputs"]

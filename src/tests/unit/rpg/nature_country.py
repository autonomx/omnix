"""A small country with one flood in it, for the tests of living nature (docs/rpg/design/living-nature.md).

The town and the city are joined by a short road through the ford and a long one over the hill; the farm lies beyond
the ford. ``flood`` closes what a test names, from the hour it names."""
from __future__ import annotations

import copy
from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce

HOUR, DAY = 60, 1440
NOON = 70 * DAY + 12 * HOUR
FORD_ROADS = ("town~ford", "ford~city")
HILL_ROADS = ("town~hill", "hill~city")


def _settlement(name: str, place: str) -> dict[str, Any]:
    return {"name": name, "region_id": "vale", "land": {"kind": "town", "size": "town", "settlement": place}}


def _ground(name: str, terrain: str) -> dict[str, Any]:
    return {"name": name, "region_id": "vale", "habitat_terrain": terrain,
            "land": {"kind": "site", "site": "landmark", "setting": "plain", "terrain": "temperate"}}


def _road(start: str, end: str, hours: int, **more: Any) -> dict[str, Any]:
    return {"id": f"{start}~{end}", "from": start, "to": end, "travel_time": f"{hours} hours", **more}


def country(*, here: str = "town", minute: int = NOON, needs: bool = False) -> dict[str, Any]:
    model = {"start_location_id": "town", "regions": {"vale": {"name": "The Vale"}},
             "locations": {"town": _settlement("Town", "town"), "city": _settlement("City", "city"),
                           "ford": _ground("The Ford", "water"), "hill": _ground("The Hill", "hills"),
                           "farm": _ground("The Farm", "fields")},
             "routes": [_road("town", "ford", 1), _road("ford", "city", 1), _road("town", "hill", 2),
                        _road("hill", "city", 2), _road("ford", "farm", 1)], "npcs": {}, "items": []}
    purse = {"gold": 0, "silver": 0, "copper": 500}
    return {"manifest": {"turn_count": 2}, "state": {"turn_count": 2, "world": {}}, "runtime_state": {"current_scene": {}},
            "simulation_state": {
                "world_model": model, "tick": 3, "location_id": here, "rng_seed": 7,
                "environment": {"absolute_minutes": minute, "weather_since": 0}, "survival": {"enabled": needs},
                "visited_locations": ["town", "city", "ford", "hill", "farm"],
                "campaign_rules": {"settings": {"floods_and_wildfires": "off", "situation_encounters": "off"}},
                "player_state": {"location_id": here, "hp": 20, "max_hp": 20, "currency": purse,
                                 "inventory_state": {"currency": purse, "items": []},
                                 "party_state": {"companions": []}}}}


def flood(*roads: str, closes: int = NOON - DAY, opens: int = NOON + 2 * DAY, ends: int = NOON + 5 * DAY,
          places: tuple[str, ...] = ("ford",), kind: str = "flood") -> dict[str, Any]:
    day = closes // DAY - 1
    rows = [{"place_id": place, "from": closes, "roads": sorted(roads) if not index else []}
            for index, place in enumerate(places)]
    return {"id": f"{kind}|vale|{day}", "kind": kind, "source": "season", "region_id": "vale", "origin": places[0],
            "day": day, "sign_from": day * DAY, "high_from": closes, "after_from": opens, "ends": ends, "taken": rows,
            "reached": [], "refuges": [], "known": {}}


def with_flood(document: dict[str, Any], event: dict[str, Any], *known_roads: str, places: tuple[str, ...] = (),
               minute: int | None = None) -> dict[str, Any]:
    """The campaign with the event kept, and what the hero knows of its roads and places."""
    changes: list[Any] = [c.NatureEventBegan(event=event)]
    if known_roads or places:
        at = minute if minute is not None else document["simulation_state"]["environment"]["absolute_minutes"]
        row = {"stage": "height", "minute": at}
        changes.append(c.NatureEventKnown(event_id=event["id"], known={
            **row, "how": "saw", "places": {place: dict(row) for place in places},
            "roads": {road: dict(row) for road in known_roads}}))
    return reduce(copy.deepcopy(document), changes)[0]


def known_roads(changes: list[Any]) -> dict[str, str]:
    """What a turn's changes teach the hero of roads."""
    return {road: held["stage"] for change in changes if change.type == "nature_event_known"
            for road, held in change.known["roads"].items()}

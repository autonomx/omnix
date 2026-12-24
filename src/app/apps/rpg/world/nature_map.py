"""Floods, wildfires and burnt ground as the map draws them (docs/rpg/design/living-nature.md, sections 4.4 and 8).

Read only, and only what the hero knows: the page never gets an event, a closure or a place it would have to hide."""
from __future__ import annotations

import heapq
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, nature_book
from app.apps.rpg.rules.nature import burnt, known as K
from app.apps.rpg.rules.nature.course import AFTER, HEIGHT, events_of
from app.apps.rpg.rules.nature.land import WILDFIRE, routes
from app.apps.rpg.rules.ways import road_open
from app.apps.rpg.rules.weather import hero_place, now
from app.apps.rpg.rules.wording import sentence


def _way_round(simulation: Mapping[str, Any], start: str, end: str, minute: int) -> str:
    """The first place on the shortest way that is open as far as the hero knows, by its name; "" for none, and for
    one through a place they have never heard of."""
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    graph = travel_graph_for_state(simulation)
    queue: list[tuple[int, str, str]] = [(0, start, "")]
    done: set[str] = set()
    while queue:
        spent, place, first = heapq.heappop(queue)
        if place == end:
            return K.name_of(simulation, first)
        if place in done:
            continue
        done.add(place)
        for edge in graph.outgoing(place):
            onward = edge.to_location
            if onward in done or (onward != end and not K.name_of(simulation, onward)):
                continue
            if not road_open(edge, simulation, minute, events="known"):
                heapq.heappush(queue, (spent + max(1, edge.minutes), onward, first or onward))
    return ""


def on_the_map(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """``{"places": {id: {"kind", "stage", "text"}}, "roads": [{"id", "from", "to", "stage", "text"}],
    "burnt": {id: text}}``; {} where the hero knows of nothing."""
    minute, here = now(simulation), hero_place(simulation)
    by_id = {route_id_of(route): route for route in routes(simulation)}
    places: dict[str, dict[str, str]] = {}
    roads: list[dict[str, str]] = []
    for held in K.believed(simulation, minute):
        for place, stage in held.places.items():
            places[place] = {"kind": held.kind, "stage": stage,
                             "text": sentence(K.said(simulation, held.kind, stage, place, here=here)) + "."}
        for road, stage in held.roads.items():
            route = by_id.get(road)
            if route is None or stage not in {HEIGHT, AFTER}:
                continue
            start, end = _s(route.get("from")), _s(route.get("to"))
            text = sentence(K.road_said(simulation, held.kind, stage, route)) + "."
            if stage == HEIGHT:
                text = K.road_line(simulation, held.event_id, route, minute) or text
                round_by = _way_round(simulation, start, end, minute)
                text += f" The way round is by {round_by}." if round_by else " You know no way round."
            roads.append({"id": road, "from": start, "to": end, "kind": held.kind, "stage": stage, "text": text})
    scorched = {place: burnt.forage_line(simulation, place, minute) for place in _burnt_known(simulation, here)
                if place not in places}
    drawn = {"places": places, "roads": sorted(roads, key=lambda row: row["id"]),
             "burnt": {place: text for place, text in scorched.items() if text}}
    return {key: value for key, value in drawn.items() if value}


def _burnt_known(simulation: Mapping[str, Any], here: str) -> list[str]:
    """The burnt places the hero knows to be burnt: where they stand, and those of a fire they saw or heard of."""
    told = {place for event in events_of(simulation) if event["kind"] == WILDFIRE for place in K.known_of(event)["places"]}
    return sorted(place for place in _d(_d(_sections.nature_of(simulation)).get(nature_book.BURNT))
                  if place == here or place in told)


__all__ = ["on_the_map"]

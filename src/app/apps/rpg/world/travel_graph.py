# N82-N84 — Travel Graph + Location Progression v1

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Tuple
from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.environment.calendar import next_season_outside, season_label
from app.apps.rpg.rules.ways import minutes_of, one_way, requires_of, ways_of


@dataclass(frozen=True)
class TravelEdge:
    from_location: str
    to_location: str
    label: str = ""
    direction: str = ""
    aliases: Tuple[str, ...] = ()
    required_flags: Tuple[str, ...] = ()
    blocked_by_flags: Tuple[str, ...] = ()
    travel_time_ticks: int = 1
    difficulty: str = "normal"
    closed_in: tuple[str, ...] = ()  # the seasons the road is shut (weather-and-seasons.md, 2.9)
    closed_line: str = ""  # the world's words for it ("The pass is snowed in until spring.")
    # travel-modes.md, section 5: the route the edge is, how it is travelled, and its exact time
    route_id: str = ""
    ways: tuple[str, ...] = ("road",)
    minutes: int = 0
    requires: tuple[str, ...] = ()


@dataclass
class TravelGraph:
    locations: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    edges: List[TravelEdge] = field(default_factory=list)

    def add_location(self, location_id: str, **metadata: Any) -> None:
        if not location_id:
            return
        existing = self.locations.setdefault(location_id, {})
        existing.update(metadata)

    def add_edge(
        self,
        from_location: str,
        to_location: str,
        *,
        label: str = "",
        direction: str = "",
        aliases: Iterable[str] = (),
        required_flags: Iterable[str] = (),
        blocked_by_flags: Iterable[str] = (),
        travel_time_ticks: int = 1,
        difficulty: str = "normal",
        bidirectional: bool = True,
        closed_in: Iterable[str] = (),
        closed_line: str = "",
        route_id: str = "",
        ways: Iterable[str] = ("road",),
        minutes: int = 0,
        requires: Iterable[str] = (),
    ) -> None:
        more: dict[str, Any] = {"route_id": route_id, "ways": tuple(ways) or ("road",),
                                "minutes": max(0, int(minutes or 0)), "requires": tuple(requires)}
        edge = TravelEdge(
            from_location=from_location,
            to_location=to_location,
            label=label or to_location,
            direction=direction,
            aliases=tuple(aliases),
            required_flags=tuple(required_flags),
            blocked_by_flags=tuple(blocked_by_flags),
            travel_time_ticks=max(1, int(travel_time_ticks or 1)),
            difficulty=difficulty or "normal",
            closed_in=tuple(closed_in),
            closed_line=closed_line,
            **more,
        )
        self.edges.append(edge)

        if bidirectional:
            reverse_direction = _reverse_direction(direction)
            self.edges.append(
                TravelEdge(
                    from_location=to_location,
                    to_location=from_location,
                    label=self.locations.get(from_location, {}).get("name") or from_location,
                    direction=reverse_direction,
                    aliases=tuple(aliases),
                    required_flags=tuple(required_flags),
                    blocked_by_flags=tuple(blocked_by_flags),
                    travel_time_ticks=max(1, int(travel_time_ticks or 1)),
                    difficulty=difficulty or "normal",
                    closed_in=tuple(closed_in),
                    closed_line=closed_line,
                    **more,
                )
            )

    def outgoing(self, location_id: str) -> List[TravelEdge]:
        return [edge for edge in self.edges if edge.from_location == location_id]

    def location_name(self, location_id: str) -> str:
        meta = self.locations.get(location_id) or {}
        return str(meta.get("name") or location_id)


def _reverse_direction(direction: str) -> str:
    value = (direction or "").strip().lower()
    return {
        "north": "south",
        "south": "north",
        "east": "west",
        "west": "east",
        "up": "down",
        "down": "up",
        "inside": "outside",
        "outside": "inside",
    }.get(value, "")


# Words of route labels and place names that say nothing about where a route goes ("travel to X").


# The one road check lives with the routes' ways (rules/ways.py), so a rule that needs it (word's travel,
# news-and-reputation.md, section 4) reads the same predicate; it is re-exported here for the travel code.
from app.apps.rpg.rules.ways import (  # noqa: E402, F401 - re-exported for the travel code
    BARRED,
    CLOSED_BY,
    NO_WAY,
    REQUIRES,
    WALKING,
    WARDED,
    held_access,
    road_open,
    state_flags as _state_flags,
)


def closed_line(edge: TravelEdge, state: Mapping[str, Any], name: str, minute: int | None = None) -> str:
    """What the hero is told of a road shut for the season: the world's own words, else when it opens again."""
    why = road_open(edge, state, minute, events="")
    if not why.startswith("closed:"):
        return ""
    if edge.closed_line:
        return edge.closed_line
    calendar = _calendar(state)
    opens = next_season_outside(edge.closed_in, why.removeprefix("closed:"), calendar)
    return (f"The way to {name} is closed until {season_label(opens, calendar).lower()}." if opens
            else f"The way to {name} is closed.")


def _environment(state: Mapping[str, Any]) -> Mapping[str, Any]:
    environment = _sections.environment_of(state) if isinstance(state, Mapping) else None
    return environment if isinstance(environment, Mapping) else {}


def _calendar(state: Mapping[str, Any]) -> dict[str, Any]:
    calendar = _environment(state).get("calendar")
    return dict(calendar) if isinstance(calendar, Mapping) else {}


def _minute(state: Mapping[str, Any], minute: int | None) -> int:
    if minute is not None:
        return int(minute)
    clock = _environment(state).get("absolute_minutes")
    return clock if isinstance(clock, int) and not isinstance(clock, bool) else 0


def _world_model(state: Mapping[str, Any]) -> Mapping[str, Any]:
    world_model = _sections.world_model_of(state) if isinstance(state, Mapping) else None
    return world_model if isinstance(world_model, Mapping) and world_model.get("locations") else {}


def _travel_ticks(travel_time: str) -> int:
    """Turn ticks for a route's travel time ("20 minutes", "4 hours"): one tick per started hour."""
    match = re.search(r"(\d+)\s*(minute|hour|day)", travel_time.lower())
    if not match:
        return 1
    minutes = int(match.group(1)) * {"minute": 1, "hour": 60, "day": 1440}[match.group(2)]
    return max(1, -(-minutes // 60))


def travel_graph_for_state(state: Mapping[str, Any]) -> TravelGraph:
    """The campaign's routes: its world model's (every campaign plays from a world; the engine has none of its own)."""
    world_model = _world_model(state)
    graph = TravelGraph()
    if not world_model:
        return graph
    for location_id, location in dict(world_model.get("locations") or {}).items():
        if isinstance(location, Mapping):
            graph.add_location(
                location_id,
                name=str(location.get("name") or location_id),
                aliases=list(location.get("aliases") or []),
                kind="published_location",
            )

    for route in world_model.get("routes") or ():
        if not isinstance(route, Mapping):
            continue
        origin, target = str(route.get("from") or ""), str(route.get("to") or "")
        if origin not in graph.locations or target not in graph.locations or origin == target:
            continue
        # Every route is its own edge each way it runs (travel-modes.md, section 5): two routes between the same
        # places (a road around and a ferry across) are two edges. Each way is named by where it leads (a reversed
        # edge would keep the other end's name as its alias, so "go to Starfall Village" in the village led back out).
        for start, end in ((origin, target),) if one_way(route) else ((origin, target), (target, origin)):
            graph.add_edge(
                start,
                end,
                label=f"travel to {graph.location_name(end)}",
                aliases=[graph.location_name(end).lower()],
                travel_time_ticks=_travel_ticks(str(route.get("travel_time") or "")),
                bidirectional=False,
                required_flags=[str(flag) for flag in route.get("required_flags") or () if str(flag)],
                blocked_by_flags=[str(flag) for flag in route.get("blocked_by_flags") or () if str(flag)],
                closed_in=[str(season) for season in route.get("closed_in") or () if str(season)],
                closed_line=str(route.get("closed_line") or ""),
                route_id=route_id_of(route),
                ways=ways_of(route),
                minutes=minutes_of(route),
                requires=requires_of(route),
            )
    return graph

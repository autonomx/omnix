"""The nearest settlement of every place, worked out once for many askers (after-hollowmere-plan.md, section 0a).

``travel.nearest_settlement`` builds the road network for each place it is asked about. A day of the world asks for
every person, many times. ``Nearest`` gives the same answers from one network: it is searched backwards, against the
arrows, once from each settlement (from all its places), which gives every place its minutes to every settlement. Then
the rule is ``travel``'s own: whole days, the means of word, the first by id of those as near. One search from all the
settlements at once would go by minutes, and name another town where two are the same days away.

It is the turn's: ``TurnWorld`` holds one and tells it what each fold wrote (``wrote``), since a fold writes the campaign
in place and a reader can't tell. Three things change with the clock and no write: a flood or a fire closes a road at
one minute and frees it at another, a bridge counts from the day after it was finished, and a season shuts and opens
roads. So what they come to at the minute asked about is compared at every asking.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.word import travel as T

_SIMULATION, _WORLD = "simulation_state", "world_model"
_ROADS = frozenset({"flags", "world_flags"})  # what a road needs, or is barred by
_NOT_ROADS = frozenset({"npcs"})  # the one part of the world model written all day, and no part of the answer


def moves_roads(path: str) -> bool:
    """Whether a write at ``path`` of the campaign (a JSON pointer, as the reducer's patch has it) can change which
    settlement is nearest: the world model (its routes, places and means of word; all of it but its people), the
    world's flags and the sieges."""
    section, part, key = (*path.split("/", 4)[1:4], "", "", "")[:3]
    if section != _SIMULATION:
        return not section  # the whole campaign
    if not part or part in _ROADS:
        return True
    if part == _WORLD:
        return key not in _NOT_ROADS
    return part == "politics" and key in ("", "sieges")


class Nearest:
    """The nearest settlement of each place, as ``travel.nearest_settlement`` answers it, kept while the roads are the
    same."""

    def __init__(self) -> None:
        self._clock: tuple[Any, ...] | None = None
        self._minutes: dict[str, dict[str, int]] = {}  # by settlement: each place that reaches it, and its minutes
        self._found: dict[str, tuple[str, int]] = {}

    def wrote(self, paths: Iterable[str]) -> None:
        """What a fold wrote: the answer goes when the roads may have changed."""
        if self._clock is not None and any(moves_roads(path) for path in paths):
            self._clock = None

    def of(self, simulation: Mapping[str, Any], place: str, minute: int | None = None) -> tuple[str, int]:
        """``travel.nearest_settlement(simulation, place, minute)``."""
        own = T.settlement_of(T.world_of(simulation), place)
        if own:
            return own, 0
        clock = _by_the_clock(simulation, minute)
        if clock != self._clock:
            self._clock, self._minutes, self._found = clock, _to_settlements(simulation, minute), {}
        if place not in self._found:
            self._found[place] = T.nearest_by_days(self._days(simulation, place)) if place else ("", 0)
        return self._found[place]

    def _days(self, simulation: Mapping[str, Any], place: str) -> dict[str, int]:
        world = T.world_of(simulation)
        starts = {place, *T.places_of(world, place)}  # a place in none may give its name to others: it is their settlement
        best = {settlement: min(minutes[start] for start in starts if start in minutes)
                for settlement, minutes in self._minutes.items() if not starts.isdisjoint(minutes)}
        return T.days_by_settlement(simulation, place, best)


def _by_the_clock(simulation: Mapping[str, Any], minute: int | None) -> tuple[Any, ...]:
    """What the roads read that changes with the clock and no write: those a flood or a fire closes, those mended, and
    the season."""
    from app.apps.rpg.foundation.core.seasons import season_on
    from app.apps.rpg.rules.economy.standing import eased_roads
    from app.apps.rpg.rules.nature import roads

    environment = _sections.environment_of(simulation)
    environment = environment if isinstance(environment, Mapping) else {}
    written = environment.get("absolute_minutes")
    now = minute if minute is not None else written if isinstance(written, int) and not isinstance(written, bool) else 0
    calendar = environment.get("calendar")
    return (frozenset(roads.closed(simulation, now)),
            eased_roads(simulation, None if minute is None else minute // T.MINUTES_PER_DAY),
            season_on(now // T.MINUTES_PER_DAY, dict(calendar) if isinstance(calendar, Mapping) else {}))


def _to_settlements(simulation: Mapping[str, Any], minute: int | None) -> dict[str, dict[str, int]]:
    """For every settlement, the places that reach it by open path and the minutes each takes."""
    world = T.world_of(simulation)
    back: dict[str, list[tuple[int, str]]] = {}
    for start, ways in T.open_edges(simulation, minute).items():
        for minutes, end in ways:
            back.setdefault(end, []).append((minutes, start))
    places: dict[str, set[str]] = {}
    for place in world.get("locations") or ():
        settlement = T.settlement_of(world, place)
        if settlement:
            places.setdefault(settlement, set()).add(place)
    return {settlement: T.quickest(back, sorted(places[settlement])) for settlement in sorted(places)}


__all__ = ["Nearest", "moves_roads"]

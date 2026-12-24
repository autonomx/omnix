"""Where a flood or a wildfire coming to the hero's place stops what they do (docs/rpg/design/living-nature.md, 4.4): a
wait, a night and a working are cut to the first whole tick at or after that minute, before they are resolved; an act
of hours is refused where they know it is taken, and asked about first where they saw the sign."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.nature import staying
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.ways import road_open
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import MINUTES_PER_TICK, Resolution, next_turn

# The acts that may take hours, a sleep among them. Whatever takes hours for another reason (a road, a fight lost, the
# cells) isn't begun as an act of hours, and a wait is always allowed.
OF_HOURS = frozenset({"rest", "work", "craft", "growth_service", "learn_power", "ability", "build", "rite", "practice"})
_WHY = {FLOOD: "the water has come up about you", WILDFIRE: "the fire has come to where you are"}


@dataclass(frozen=True)
class Cut:
    """An act cut short: how long it lasts, in whole ticks, and what is said of why."""

    minutes: int
    why: str


def cut_to(session: Mapping[str, Any], minutes: int) -> Cut | None:
    """How an act of ``minutes`` begun now is cut when a flood or a fire comes to the hero's place inside it; None when
    none does."""
    from app.apps.rpg.session.turn.world_tick import clock_minute

    simulation = _d(_sections.simulation_state_of(session))
    start = clock_minute(session)
    came = staying.comes(simulation, Ahead(session).until(start + minutes), hero_location(simulation), start,
                         start + minutes)
    if came is None:
        return None
    lasts = -(-(came[0] - start) // MINUTES_PER_TICK) * MINUTES_PER_TICK
    return Cut(lasts, _WHY[came[1]]) if lasts < minutes else None


def ways_through(document: Mapping[str, Any]) -> list[Any]:
    """The closed roads somebody shut in is offered to get through, in a town of its own too; [] for anyone else."""
    from app.apps.rpg.session.turn.travel_closed import crossing_cards
    from app.apps.rpg.session.turn.world_tick import clock_minute
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    simulation = _d(_sections.simulation_state_of(document))
    return list(crossing_cards(travel_graph_for_state(simulation), simulation, hero_location(simulation),
                               clock_minute(document)))


def stay_or_leave(document: Mapping[str, Any]) -> list[Any]:
    """The choice of somebody at a place they know is under water or burning: the nearest way out of it, or, shut in, a
    road to get through; and to stay."""
    from app.apps.rpg.session.turn.suggestions import card
    from app.apps.rpg.session.turn.world_tick import clock_minute
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    simulation, minute = _d(_sections.simulation_state_of(document)), clock_minute(document)
    here = hero_location(simulation)
    held = staying.known_taken(simulation, here, minute)
    if held is None:
        return []
    ways = ways_through(document)
    if not ways:
        graph = travel_graph_for_state(simulation)
        ways = [card(f"Leave for {graph.location_name(edge.to_location)}",
                     f"I go to {graph.location_name(edge.to_location)}.", "move", edge.to_location)
                for edge in graph.outgoing(here) if not road_open(edge, simulation, minute, events="known")][:1]
    return [*ways, card("Stay and wait", "I stay here and wait.", "wait",
                        reason="the water is about you" if held.kind == FLOOD else "each hour in the smoke costs you")]


def held_off(planned: PlannedAction, session: Mapping[str, Any], resolution: Resolution | None) -> Resolution | None:
    """``resolution``, or the refusal of an act of hours at a place the hero knows is under water or burning."""
    if resolution is None or resolution.refused or planned.mechanic not in OF_HOURS:
        return resolution
    why = _ask(staying.refusal, session, resolution)
    return resolution if not why else Resolution([next_turn(session)], [why], refused=True, told=False)


def asked_first(planned: PlannedAction, reading: Any, session: Mapping[str, Any], resolution: Resolution | None,
                played: Mapping[str, Any] | None = None) -> Resolution | None:
    """``resolution``, or the question before an act of more than two hours where the hero saw the sign: the card it
    offers plays the same act, confirmed."""
    if resolution is None or resolution.refused or planned.confirmed or planned.mechanic not in OF_HOURS:
        return resolution
    said = _ask(staying.warning, session, resolution)
    if not said:
        return resolution
    from app.apps.rpg.session.turn.roll_offer import offer_card
    from app.apps.rpg.session.turn.suggestions import card

    row = card("Go on with it anyway", "I go on with it anyway.", "wait")
    row = row.model_copy(update={"action": {**offer_card(planned, reading, played), "confirm_supplies": True}})
    return replace(Resolution([next_turn(session)], [said], refused=True, told=False), choices=(row,))


def _ask(rule: Any, session: Mapping[str, Any], resolution: Resolution) -> str:
    from app.apps.rpg.session.turn.world_tick import clock_minute

    simulation = _d(_sections.simulation_state_of(session))
    return rule(simulation, hero_location(simulation), resolution.minutes, clock_minute(session))


__all__ = ["Cut", "asked_first", "cut_to", "held_off", "stay_or_leave", "ways_through"]

"""Roads a flood or a wildfire has closed, on the hero's own way (docs/rpg/design/living-nature.md, 4.3 and 4.4).

A plan is made of what the hero knows; the road is walked by the truth. So a journey carries the events with it: what
begins on its days (``with_events``, the same records the turn's tick will keep), and what the hero learns of the roads
at each place they come to (``look``). A closed road is met at the place before it, never in the middle.

**Leaving is always possible.** When the roads the hero believes open lead to no settlement but the one they are in, they
may cross a closed one (``crossing``) at twice its time and with a check. It is their own exception: ``road_open`` still
says closed, so nobody and nothing else goes with them.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import HpChanged, ItemRemoved, NatureEventBegan, StateChange
from app.apps.rpg.rules.nature import known, land
from app.apps.rpg.rules.nature.course import Ahead, events_of
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE
from app.apps.rpg.rules.ways import CLOSED_BY, road_open

CROSSES_WITH = {FLOOD: "climb", WILDFIRE: "notice"}  # hand over hand along what stands above the water; a gap in the fire
CROSSINGS = 2  # the most roads offered at once
_CROSSED = {FLOOD: ("You find footing through the water, step by step.", "The water takes your feet from under you before you are across."),
            WILDFIRE: ("You find the gaps in the fire and are through.", "The fire closes on you before you are through it.")}
_PART_WAY = {FLOOD: ("You find footing in the water for as far as you come.", "The water takes your feet from under you on the way."),
             WILDFIRE: ("You find the gaps in the fire for as far as you come.", "The fire closes on you on the way.")}


def with_events(document: Mapping[str, Any], ahead: Ahead, minute: int) -> dict[str, Any]:
    """The journey's copy of the campaign with the records of what begins by ``minute``."""
    from app.apps.rpg.foundation.state.reducer import reduce

    kept = {event["id"] for event in events_of(_d(_sections.simulation_state_of(document)))}
    new = [NatureEventBegan(event=event) for event in ahead.new(minute) if event["id"] not in kept]
    return reduce(dict(document), new)[0] if new else dict(document)


def look(document: Mapping[str, Any], ahead: Ahead, here: str, minute: int
         ) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """The copy at a place on the way: what has begun by now, and what the hero sees of the roads there."""
    from app.apps.rpg.foundation.state.reducer import reduce

    on = with_events(document, ahead, minute)
    changes, lines = known.passing(_d(_sections.simulation_state_of(on)), here, minute)
    return (reduce(on, changes)[0] if changes else on), changes, lines


def _believed_closed(graph: Any, simulation: Mapping[str, Any], place: str, minute: int) -> list[Any]:
    return [edge for edge in graph.outgoing(place)
            if road_open(edge, simulation, minute, events="known").startswith(CLOSED_BY)]


def _within_reach(graph: Any, simulation: Mapping[str, Any], current: str, minute: int) -> list[str]:
    """The places the roads the hero believes open lead to, nearest first."""
    reached = [current]
    for place in reached:
        reached += [edge.to_location for edge in graph.outgoing(place) if edge.to_location not in reached
                    and not road_open(edge, simulation, minute, events="known")]
    return list(dict.fromkeys(reached))


def shut_in(graph: Any, simulation: Mapping[str, Any], current: str, minute: int) -> list[str]:
    """The places the hero can still go to, when none of them is in a settlement but the one they are in; [] when one
    is, or when no flood or fire has anything to do with it."""
    if wayside_spot(current) is not None or not events_of(simulation):
        return []
    reached = _within_reach(graph, simulation, current, minute)
    own = land.settlement(simulation, current)
    if any(land.settlement(simulation, place) not in {"", own} for place in reached):
        return []
    return reached if any(_believed_closed(graph, simulation, place, minute) for place in reached) else []


def crossing(graph: Any, simulation: Mapping[str, Any], current: str, target: str, route_id: str, minute: int) -> Any:
    """The road the hero chose to cross, when they are shut in and it is closed; None otherwise."""
    edge = next((edge for edge in graph.outgoing(current)
                 if edge.route_id == route_id and edge.to_location == target), None)
    if edge is None or not road_open(edge, simulation, minute).startswith(CLOSED_BY):
        return None
    return edge if shut_in(graph, simulation, current, minute) else None


def crossing_cards(graph: Any, simulation: Mapping[str, Any], current: str, minute: int) -> tuple[Any, ...]:
    """What somebody shut in is offered: the closed roads here, else the way to the nearest place that has one."""
    from app.apps.rpg.session.turn.suggestions import card

    reached = shut_in(graph, simulation, current, minute)
    if not reached:
        return ()
    cards = []
    for edge in _believed_closed(graph, simulation, current, minute)[:CROSSINGS]:
        event_id = road_open(edge, simulation, minute, events="known").removeprefix(CLOSED_BY)
        kind = next((event["kind"] for event in events_of(simulation) if event["id"] == event_id), FLOOD)
        name = graph.location_name(edge.to_location)
        through = "water" if kind == FLOOD else "fire"
        made = card(f"Try to get through the {through} to {name}", f"I try to get through the {through} to {name}.",
                    "move", edge.to_location, reason="slow, and it may hurt")
        cards.append(made.model_copy(update={"action": {**made.action, "cross": edge.route_id}}))
    if cards:
        return tuple(cards)
    near = next((place for place in reached if _believed_closed(graph, simulation, place, minute)), "")
    name = graph.location_name(near)
    return (card(f"Go to {name}, where the road is closed", f"I go to {name}.", "move", near),) if near else ()


def crossed(simulation: Mapping[str, Any], event_id: str, *, turn_key: str, across: bool = True
            ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...]]:
    """What getting through costs: a check at a moderate difficulty; failed, a blow that is never the hero's last, and
    something to eat that the water spoils. It turns nobody back. ``across`` False: they stopped before the far end."""
    from app.apps.rpg.foundation.core.d20 import deterministic_roll
    from app.apps.rpg.rules.checks import DIFFICULTIES, check
    from app.apps.rpg.rules.survival import _edible
    from app.apps.rpg.rules.wayside import HAZARD_DAMAGE

    kind = next(event["kind"] for event in events_of(simulation) if event["id"] == event_id)
    tried = check(simulation, CROSSES_WITH[kind], "", turn_key=turn_key, difficulty=DIFFICULTIES["moderate"],
                  second_chance=True, bare=True)
    changes, lines = list(tried.changes), list(tried.lines)
    done = tried.band != "failure"
    lines.append((_CROSSED if across else _PART_WAY)[kind][0 if done else 1])
    if not done:
        hp = int(_d(_sections.player_state_of(simulation)).get("hp") or 0)
        hp += sum(change.delta for change in changes if isinstance(change, HpChanged))
        damage = min(deterministic_roll(f"nature.crossing|{event_id}|{turn_key}", *HAZARD_DAMAGE), max(0, hp - 1))
        if damage:
            changes.append(HpChanged(delta=-damage))
            lines.append(f"It costs you {damage} health.")
        food = _edible(simulation, "hunger") if kind == FLOOD else []
        if food:
            changes.append(ItemRemoved(item_id=str(food[0][0].get("item_id") or ""), quantity=1))
            lines.append(f"The water spoils some of what you carry: {food[0][0].get('name') or 'food'} x1.")
    return changes, lines, tuple(tried.rolls)


__all__ = ["CROSSES_WITH", "crossed", "crossing", "crossing_cards", "look", "shut_in", "with_events"]

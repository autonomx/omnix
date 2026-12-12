"""The hero's trip on a line (docs/rpg/design/travel-modes.md, section 10): its life and its one event.

A trip is kept in the ``passage`` section while it is open (at most one). It is ``overnight`` at a day line's night
stop, ``interrupted`` where a hold-up stopped it, or ``held`` at a stop by a seasonal closure on the leg ahead (a trip
is only ever ``riding`` within a turn). **One rule decides a trip's staleness** (``stale``), called from the world
tick's ``passage`` step (a tick owner) and by every travel act on a trip, which refuses a stale one: an overnight trip
whose morning departure has gone, an interrupted one 30 minutes after its event ended or once the hero has left the
spot, a held one once the hero has left the stop (refunded the unused share of what the line kept). The trip's
**event** is decided once, at boarding (``decided``): at most one, a hold-up on a walkable edge or a fellow passenger at
the destination, on one seeded roll. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange, TripClosed
from app.apps.rpg.rules.ways import K, WALKABLE, half_up, ways_of

OVERNIGHT, INTERRUPTED, HELD = "overnight", "interrupted", "held"
REJOIN_MINUTES = 30  # an interrupted trip waits this long after its event ended
EVENT_HOURS = 4 * 60  # each started four hours of a ride's moving time is one wayside chance
EVENT_MOST = 3  # at most three times


def trip_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The open trip, or {}."""
    return _d(_d(_sections.passage_of(simulation)).get("trip"))


def refund(trip: Mapping[str, Any]) -> int:
    """A held trip's refund (section 10): the unused share of what the line kept,
    ``half_up((paid − meals_paid) × (fare_minutes − fare_minutes_travelled) ÷ fare_minutes)``, at least 0. Never
    capped: the line's holder always holds it."""
    paid, meals = int(trip.get("paid") or 0), int(trip.get("meals_paid") or 0)
    whole, travelled = int(trip.get("fare_minutes") or 0), int(trip.get("fare_minutes_travelled") or 0)
    if whole <= 0:
        return 0
    return max(0, half_up(max(0, paid - meals) * max(0, whole - travelled), whole))


def _hero_at(simulation: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def where(trip: Mapping[str, Any]) -> str:
    """The place the trip waits at: its stop, or the spot where its event stopped it."""
    at = _d(trip.get("at"))
    return _s(at.get("place")) or _s(at.get("stop"))


def stale(simulation: Mapping[str, Any], now: int) -> str:
    """Why the open trip is over at ``now`` ("" when it is not): ``missed`` (an overnight trip past its departure),
    ``lapsed`` (an interrupted one past its event's end + 30 minutes), ``left`` (the hero is not where it waits).
    The one staleness rule, for the tick and for every act on a trip."""
    trip = trip_of(simulation)
    if not trip:
        return ""
    status = _s(trip.get("status"))
    if _hero_at(simulation) != where(trip):
        return "left"
    if status == OVERNIGHT and now > int(trip.get("next_departure") or 0):
        return "missed"
    resolved_at = _d(trip.get("event")).get("resolved_at")
    if status == INTERRUPTED and resolved_at is not None and now > int(resolved_at) + REJOIN_MINUTES:
        return "lapsed"
    return ""


def closed(simulation: Mapping[str, Any], reason: str) -> tuple[list[StateChange], list[str]]:
    """The open trip closed for ``reason``: a held trip the hero gave up or left refunded the unused share from the
    line's holder; any other kept by the line."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.lines import LINE_PREFIX, line_of

    trip = trip_of(simulation)
    if not trip:
        return [], []
    line = line_of(simulation, _s(trip.get("line_id")))
    name = _s(line.get("name")) or "the line"
    changes: list[StateChange] = [TripClosed(trip_id=_s(trip.get("trip_id")), reason=reason)]
    lines: list[str] = []
    back = refund(trip) if _s(trip.get("status")) == HELD and reason in {"given_up", "left"} else 0
    if back > 0:
        changes.append(PurseChanged(delta_copper=back, reason="passage refunded",
                                    counterparty=f"{LINE_PREFIX}{_s(trip.get('line_id'))}"))
        lines.append(f"{name} gives you back {coins(back, simulation)} for the way not travelled.")
    elif reason == "missed":
        lines.append(f"{name} has left without you; your passage is gone.")
    elif reason in {"lapsed", "left"} and _s(trip.get("status")) == INTERRUPTED:
        lines.append(f"{name} has gone on without you.")
    return changes, lines


def lapse(simulation: Mapping[str, Any], *, after: int) -> tuple[list[StateChange], list[str]]:
    """The world tick's ``passage`` step: the open trip closed when it has gone stale by the clock ``after`` the
    turn (section 10, the trip's life)."""
    why = stale(simulation, after)
    return closed(simulation, why) if why else ([], [])


# -- the event, decided once at boarding ------------------------------------------------------------------------------
def _times(minutes: int) -> int:
    return min(EVENT_MOST, -(-max(0, minutes) // EVENT_HOURS))


def decided(simulation: Mapping[str, Any], line: Mapping[str, Any], legs: Sequence[Sequence[Mapping[str, Any]]],
            destination: str, trip_id: str) -> dict[str, Any]:
    """The trip's event (section 10): ``{"kind": "holdup", "leg", "edge", "share", "region"}``, ``{"kind":
    "traveller", "region"}`` or ``{"kind": ""}``. A hold-up only on an eligible edge (walkable, in a region whose deck
    holds a usable hostile card); its chance the wayside's hostile chance for each started four hours of moving time on
    those edges (at most three), less the line's guards, doubled in a dangerous region, weighed by what the hero
    carries; a fellow passenger the wayside's traveller chance by the whole moving time, none when the destination's
    deck has no traveller. One roll decides which, if either; a second, where."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.economy.carrying import worth
    from app.apps.rpg.rules.economy.figures import LOAD_WORTH_DOUBLES
    from app.apps.rpg.rules.lines import routes_of
    from app.apps.rpg.rules.pressures import dangerous
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.wayside import BASE_CHANCE, DANGER_WEIGHT, SETTING_OF, region_of, usable

    routes = routes_of(_d(_sections.world_model_of(simulation)))
    eligible: list[tuple[int, int, int, str]] = []  # (leg, edge, moving minutes, region)
    moving = 0
    for leg_index, leg in enumerate(legs):
        for edge_index, edge in enumerate(leg):
            minutes = int(edge.get("published") or 1)
            moving += minutes
            route = routes.get(_s(edge.get("route")), {})
            if not set(ways_of(route)) & set(WALKABLE):
                continue
            region = weather.road_region(simulation, route, _s(edge.get("to")))
            if region and any(_s(card.get("kind")) == "hostile" for card in usable(simulation, region)):
                eligible.append((leg_index, edge_index, minutes, region))
    hostile = 0
    if eligible:
        hostile = BASE_CHANCE["hostile"] * amount(simulation, SETTING_OF["hostile"]) * 10 // 100
        hostile *= _times(sum(row[2] for row in eligible))
        hostile = hostile * (K - int(line.get("guards") or 0)) // K
        hostile *= DANGER_WEIGHT if any(dangerous(simulation, row[3]) for row in eligible) else 1
        hostile = hostile * (K + min(K, worth(simulation) * K // LOAD_WORTH_DOUBLES)) // K
    region = region_of(simulation, destination)
    traveller = 0
    if region and any(_s(card.get("kind")) == "traveller" for card in usable(simulation, region)):
        traveller = BASE_CHANCE["traveller"] * amount(simulation, SETTING_OF["traveller"]) * 10 // 100 * _times(moving)
    if hostile + traveller > K:  # scaled down in proportion to sum to one
        total = hostile + traveller
        hostile, traveller = hostile * K // total, K - hostile * K // total
    roll = deterministic_roll(f"passage|{trip_id}|kind", 1, K) - 1
    if roll < hostile:
        total = sum(row[2] for row in eligible)
        at = deterministic_roll(f"passage|{trip_id}|position", 1, total) - 1
        for leg_index, edge_index, minutes, edge_region in eligible:
            if at < minutes:
                share = max(1, min(K - 1, (at * K + K // 2) // minutes))
                return {"kind": "holdup", "leg": leg_index, "edge": edge_index, "share": share, "region": edge_region}
            at -= minutes
    if roll < hostile + traveller:
        return {"kind": "traveller", "region": region}
    return {"kind": ""}


__all__ = ["EVENT_HOURS", "EVENT_MOST", "HELD", "INTERRUPTED", "OVERNIGHT", "REJOIN_MINUTES", "closed", "decided",
           "lapse", "refund", "stale", "trip_of", "where"]

"""Step 6: the world moves on for the time the turn took (roadmap §4.1, §4.5), as changes.

The one clock, the simulation's environment, advances by the turn's minutes (the regions' skies checkpointed
there, weather-and-seasons.md 2.2); the world's people go where their day takes them at the new hour, and who is
present where the hero stands follows; on each day
the clock crosses, people take the beats of their goals (``rules/routines.py``, EV-4); and the world's causal runtime
ticks (its pressures and the subsystems they push on). The hero's needs are the turn's body step's
(``session/turn/body.py``, needs.md), not the world's.
Events join here as their mechanics move onto the pipeline (RQ-4.3, RQ-4.4).
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.changes import (
    PersonWhereabouts,
    PresenceChanged,
    StateChange,
    WhereaboutsChanged,
    WorldTicked,
)
from app.apps.rpg.rules import routines, weather
from app.apps.rpg.rules.arc.clock import arc_day
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.economy import carrying
from app.apps.rpg.rules.economy.world import economy_day
from app.apps.rpg.rules.contracts import scaled_by_setting
from app.apps.rpg.session.causal_turn_runtime import causal_tick
from app.apps.rpg.world.environment_time import advance_environment_time
from app.apps.rpg.foundation.state import access as _sections

DEFAULT_START_MINUTE = routines.START_MINUTE


def _environment(document: Mapping[str, Any]) -> dict[str, Any]:
    """The clock: the simulation's environment, or the play screen's copy a campaign started with."""
    simulation = _d(_sections.simulation_state_of(document))
    return dict(_d(simulation.get("environment")) or _d(_d(_d(document.get("state")).get("world")).get("environment"))
                or {"absolute_minutes": DEFAULT_START_MINUTE})


def clock_minute(document: Mapping[str, Any]) -> int:
    """The campaign clock's absolute minutes now."""
    return int(_environment(document).get("absolute_minutes") or 0)


def _people(document: Mapping[str, Any], environment: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Where the world's people are at the clock's new time, who is present where the hero stands, and what the hero
    sees of the comings and goings."""
    simulation = _d(_sections.simulation_state_of(document))
    minute, since = int(environment.get("absolute_minutes") or 0), clock_minute(document)
    moved = routines.moves(simulation, minute, since=since)
    changes: list[StateChange] = []
    if moved:
        changes.append(WhereaboutsChanged(people=tuple(
            PersonWhereabouts(npc_id=npc_id, location_id=where.location_id, activity=where.activity)
            for npc_id, where in moved.items())))
    here = routines.hero_location(simulation)
    last_at, before = routines.present_now(simulation)
    after = routines.present_at(simulation, here, minute, since=since) if here else []
    if not here or (last_at == here and after == before):
        return changes, []
    changes.append(PresenceChanged(location_id=here, present_npc_ids=tuple(after)))
    seen = routines.comings_and_goings(_d(_sections.world_model_of(simulation)), before, after, moved) if last_at == here else []
    return changes, seen


MAX_PRESSURE_TICKS = 12  # the pressures move once for each hour the clock crosses, at most half a day's at once
SURFACED_PER_TURN = 2  # how many of the world's turns of fortune reach the hero in one turn (living world, RQ-4.4)
_WORD = {"pressure_escalated": "grows worse", "pressure_contained": "is held in check",
         "pressure_resolved": "is at an end", "pressure_reactivated": "stirs again"}


def _word(event_ids: list[str], runtime: Mapping[str, Any], region: str) -> list[str]:
    """What reaches the hero of the world's pressures turning (escalated, contained, resolved, stirring again): word of
    it, the hero's region first, at most ``SURFACED_PER_TURN``. A pressure that turned more than once in the turn's
    hours is told where it ended (the playtest: "grows worse" and "is held in check" in one night's word)."""
    plan: dict[Any, dict[str, Any]] = {_d(row).get("pressure_id"): _d(row) for row in _d(runtime.get("pressure_plan")).get("pressures") or ()}
    last: dict[str, str] = {}
    for event_id in event_ids:
        kind = event_id.rsplit(":", 1)[-1]
        for pressure_id in plan:
            if f":{pressure_id}:" in event_id and kind in _WORD:
                last[pressure_id] = kind
    heard = []
    for pressure_id, kind in last.items():
        row = plan[pressure_id]
        local = _d(row.get("next_tick_delta")).get("target_id") == region
        heard.append((not local, f"Word comes: {row.get('name') or pressure_id} {_WORD[kind]}."))
    return [line for _, line in sorted(heard, key=lambda item: item[0])][:SURFACED_PER_TURN]


def world_tick(
    document: Mapping[str, Any],
    *,
    minutes: int,
    turn_key: str,
) -> tuple[list[StateChange], dict[str, Any], list[str]]:
    """The world's changes for this turn, the causal runtime's receipt ({} for a world without one), and what the
    hero sees of it (people coming and going, and word of the world's pressures turning).

    The world's pressures move by its time, not its turns: once for each hour the clock crosses (a blow in a fight,
    none; a night's sleep, eight), at most ``MAX_PRESSURE_TICKS``; the campaign's world activity scales the hours.
    """
    changes: list[StateChange] = []
    sections: dict[str, Any] = {}
    seen: list[str] = []
    if minutes > 0:
        # the regions' skies are checkpointed at the new minute: every stored one and the hero's (Q-298)
        kept = weather.regions_to_keep(_d(_sections.simulation_state_of(document)))
        sections["environment"] = advance_environment_time(_environment(document), elapsed_minutes=minutes,
                                                           regions=kept)
        people, seen = _people(document, sections["environment"])
        changes.extend(people)
    before = clock_minute(document)
    after = int(_d(sections.get("environment")).get("absolute_minutes") or before)
    if after > before:  # the law carries out what its witnesses decided, and keeps its week (crime-and-law.md, 7, 8)
        from app.apps.rpg.rules.crime.tick import law_tick

        kept, told = law_tick(_d(_sections.simulation_state_of(document)), before=before, after=after,
                               turn=_sections.turn_count_of(document), pending=changes)
        changes.extend(kept)
        seen = [*seen, *told]
        # an open trip that has gone stale by the new clock closes (travel-modes.md, section 10)
        from app.apps.rpg.rules.passage import lapse

        lapsed, told = lapse(_d(_sections.simulation_state_of(document)), after=after)
        changes.extend(lapsed)
        seen = [*seen, *told]
    if after // routines.MINUTES_PER_DAY > before // routines.MINUTES_PER_DAY:  # a new day: people act on their goals
        beats, told = routines.daily_beats(_d(_sections.simulation_state_of(document)), before=before, after=after)
        changes.extend(beats)
        seen = [*seen, *told]
        # and the story threads' clocks run (main-story.md, 4 and 7)
        revision = int(_sections.state_revision_of(_sections.runtime_state_of(document)) or 0)
        days, told = arc_day(_d(_sections.simulation_state_of(document)), before=before, after=after, revision=revision)
        changes.extend(days)
        seen = [*seen, *told]
        # and the party's day: hirelings' wages (party.md, 1 and 4)
        upkeep, told = party_upkeep(_d(_sections.simulation_state_of(document)), before=before, after=after)
        changes.extend(upkeep)
        seen = [*seen, *told]
        # and every market advances, each day crossed (world-economy.md, 8 and 21), and the hero's animals are kept
        market_days, told = economy_day(_d(_sections.simulation_state_of(document)), before=before, after=after)
        changes.extend(market_days)
        seen = [*seen, *told]
        # and the brokers' boards, each day crossed, on the economy as the turn began (guilds-and-fixers.md, 7)
        from app.apps.rpg.rules.brokers.board import brokers_day

        boards, told = brokers_day(_d(_sections.simulation_state_of(document)), before=before, after=after)
        changes.extend(boards)
        seen = [*seen, *told]
        if market_days:
            first = int(getattr(market_days[0], "from_day", 0))
            kept, told = carrying.daily(_d(_sections.simulation_state_of(document)), from_day=first,
                                        to_day=after // routines.MINUTES_PER_DAY)
            changes.extend(kept)
            seen = [*seen, *told]
    receipt: dict[str, Any] = {}
    runtime: dict[str, Any] = {}
    events: list[str] = []
    hours = scaled_by_setting(_d(_sections.simulation_state_of(document)), "world_activity",
                              max(0, after // 60 - before // 60), roll_key=turn_key)  # as busy as the world is set
    for hour in range(min(MAX_PRESSURE_TICKS, hours)):
        ticking = {**dict(document), "runtime_state": {**_d(_sections.runtime_state_of(document)), **runtime},
                   "simulation_state": {**_d(_sections.simulation_state_of(document)), **sections}}
        receipt = causal_tick(ticking, turn_key=turn_key if hour == 0 else f"{turn_key}:{hour}", turn=0) or {}
        if not receipt.get("applied"):
            break
        sections.update(receipt.pop("simulation"))
        runtime.update(receipt.pop("runtime"))
        events += [str(event) for event in receipt.get("event_ids") or ()]
    if events:
        simulation = _d(_sections.simulation_state_of(document))
        place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(routines.hero_location(simulation)))
        seen = [*seen, *_word(events, _d(sections.get("causal_world_runtime")), str(place.get("region_id") or ""))]
    receipt.pop("simulation", None)
    receipt.pop("runtime", None)
    if receipt:
        receipt["event_ids"] = events
    if sections or runtime:
        changes.append(WorldTicked(simulation=sections, runtime=runtime, summary={
            "minutes": minutes, "tick": receipt.get("tick"), "event_ids": events}))
    return changes, receipt, seen


__all__ = ["MAX_PRESSURE_TICKS", "clock_minute", "world_tick"]

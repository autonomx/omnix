"""A working's turn (docs/rpg/design/powers.md, section 10): the hours it takes pass as a wait's do, on the hero's body, and
its end is ``rules/powers/workings.py``'s. In the wild a band may come upon it half way; that, hunger, thirst or a death
break it off, and then nothing is paid but the hours so far."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks, survival, wayside
from app.apps.rpg.rules.crime import notice
from app.apps.rpg.rules.powers import wards, workings
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.session.turn import cut_short
from app.apps.rpg.session.turn.acts.powers import seen_at_it
from app.apps.rpg.session.turn.nature_stop import cut_to
from app.apps.rpg.session.turn.resolved import done_in, MINUTES_PER_TICK, next_turn, refuse, Resolution, timed_changes
from app.apps.rpg.world.environment_time import advance_environment_time


def _hours(minutes: int) -> str:
    hours = max(1, round(minutes / 60))
    return f"{hours} hour{'' if hours == 1 else 's'}"


def _passed(minutes: int) -> TimeAdvanced:
    return TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)


def _at_its_end(session: Mapping[str, Any], minutes: int, changes: list[StateChange]) -> dict[str, Any]:
    """The campaign as the working ends, to judge its end by: what the hours did, and the clock those hours on. The clock
    itself is moved by the world's tick after the turn, so this document is only read."""
    ended, _ = reduce(dict(session), [_passed(minutes), *changes])
    simulation = _d(_sections.simulation_state_of(ended))
    clock = advance_environment_time(_d(simulation.get("environment")), elapsed_minutes=minutes)
    return {**ended, "simulation_state": {**simulation, "environment": clock}}


def worked(session: Mapping[str, Any], ability: Mapping[str, Any], target: str, *, turn_key: str) -> Resolution:
    """One turn: it is begun or refused, its hours are lived, and it ends or is broken off."""
    simulation = _d(_sections.simulation_state_of(session))
    work, refusal = workings.begin(session, ability, target)
    if work is None:
        return refuse(session, [refusal])
    name = work.power.name
    who = wards.who_is_there(simulation, work.ward) if work.ward else notice.present(simulation)
    again = checks.retried(simulation, checks.WORKING, work.target, hero_location(simulation), work.power.ability_id)
    # The one roll for a band, met half way through: hunger or a death that stops the hours before it leaves no roll.
    half = work.minutes // 2 // MINUTES_PER_TICK * MINUTES_PER_TICK
    flooded = cut_to(session, work.minutes)  # a flood or a fire comes here first (living-nature.md, 4.4)
    if wayside.in_the_wild(simulation) and (flooded is None or half < flooded.minutes):
        lived = cut_short.live_through(session, half, "awake", stop_at="stage", segment="working")
        card = None if lived.stopped or lived.died else wayside.band_within(simulation, work.minutes // 60, turn_key=turn_key)
        if card is not None:
            return _come_upon(session, name, half, lived, card, turn_key)
    lived = cut_short.live_through(session, flooded.minutes if flooded else work.minutes, "awake", stop_at="stage",
                                   segment="working")
    if lived.died:
        return cut_short.struck_down(session, [next_turn(session), *lived.changes], [f"{name} is broken off."], lived.died,
                                     lived.minutes, told=True)
    if lived.stopped:
        before = survival.stages(simulation)
        after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(session), lived.changes)[0])))
        return _broken_off(session, lived, f"You break {name} off after {_hours(lived.minutes)}: you are "
                                           f"{cut_short.stage_said(before, after) or 'weaker'}. Nothing it takes is used up.")
    if flooded:
        lived = replace(lived, minutes=lived.minutes or flooded.minutes)  # nothing is stepped in a world without needs
        return _broken_off(session, lived, f"You break {name} off after {_hours(lived.minutes)}: {flooded.why}. "
                                           "Nothing it takes is used up.")
    ended = _at_its_end(session, work.minutes, lived.changes)
    done = workings.finish(ended, ability, work, turn_key=turn_key, who=who, again=again)
    if done.lacking:
        return _broken_off(session, lived, f"{name} breaks off as it ends: {done.lacking[:1].lower()}{done.lacking[1:]} "
                                           "Nothing it takes is used up.")
    changes, lines, more = seen_at_it(ended, done, turn_key, who=who)
    minutes = work.minutes + more
    # The hours come before their end, as they were lived; the minutes an arrest takes come after.
    later = [_passed(more)] if more else []
    return Resolution([next_turn(session), _passed(work.minutes), *lived.changes, *changes, *later],
                        [f"{_hours(work.minutes)[:1].upper()}{_hours(work.minutes)[1:]} at {name}.", *lines], minutes=minutes,
                        needs="standard_turn", stepped=work.minutes, rolls=done.rolls)


def _broken_off(session: Mapping[str, Any], lived: Any, line: str) -> Resolution:
    return done_in(session, lived.minutes, lived.changes, [line], needs="standard_turn", stepped=lived.minutes)


def _come_upon(session: Mapping[str, Any], name: str, half: int, lived: Any, card: Mapping[str, Any], turn_key: str) -> Resolution:
    """A band comes upon the hero at work: the party is awake, so nobody is surprised, and the working is lost."""
    so_far = timed_changes(session, lived.changes, half)
    met, _ = reduce(dict(session), so_far)
    opened, said, fought = wayside.open_encounter(_d(_sections.simulation_state_of(met)), card, turn_key=turn_key, camp=True)
    return Resolution([*so_far, *opened, *([_passed(fought)] if fought else [])],
                        [f"{_hours(half)[:1].upper()}{_hours(half)[1:]} into {name} a band comes upon you, and it is broken off. "
                         "Nothing it takes is used up.", *said], minutes=half + fought, needs="standard_turn", stepped=half + fought)


__all__ = ["worked"]

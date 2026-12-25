"""A stretch of time that something stops: how the hours lived through are cut short by illness, somebody met, a camp
attacked at night or the hero's fall. Used by the waiting, sleeping and travelling acts."""
from __future__ import annotations
from dataclasses import replace
from typing import Any, Mapping
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.session.turn.resolved import done_in, MINUTES_PER_TICK, next_turn, Resolution, timed_changes


def live_through(session: Mapping[str, Any], minutes: int, activity: str, *, stop_at: str, segment: str) -> Any:
    """``minutes`` of the turn's time on the hero's body, from the turn's start, stopping as ``stop_at`` says; the
    members eat and drink from the pack first, as in any turn's time (a night's sleep left one parched beside a full
    waterskin, and trusting the hero less for it)."""
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn.body import members_fed
    from app.apps.rpg.session.turn.world_tick import clock_minute

    now, turn_key = clock_minute(session), str(next_turn(session).turn_count)
    after, fed = members_fed(dict(session), minutes=minutes, activity=activity, now=now,
                                   roll_key=f"{turn_key}:members:{segment}")
    lived = survival.elapse(_d(_sections.simulation_state_of(after)), now=now, minutes=minutes, activity=activity,
                            turn_key=turn_key, segment=segment, stop_at=stop_at)
    return replace(lived, changes=[*fed, *lived.changes])


STAGE_WORDS = {1: "{state}", 2: "{state} and weakened", 3: "{state} and weakened", 4: "{state} and failing"}


def stage_said(before: Mapping[str, int], after: Mapping[str, int]) -> str:
    """The new stage a need reached, in words: "starving", "parched and weakened", ..."""
    need = max((need for need in after if after[need] > before.get(need, 0)), key=lambda key: after[key], default="")
    if not need:
        return ""
    state = {"hunger": "starving", "thirst": "parched"}[need]
    return STAGE_WORDS.get(after[need], "{state}").format(state=state)


def expected_within(session: Mapping[str, Any], minutes: int) -> int:
    """The minutes until what the hero believes is on, that they are in or mean to be at, their own hearing, or a
    contest they are entered for, when it comes inside ``minutes`` from now, in whole ticks (at least one); else 0
    (undertakings.md, 11: it ends a wait)."""
    from app.apps.rpg.rules import contests
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.undertakings.played import expected_at
    from app.apps.rpg.session.turn.world_tick import clock_minute

    now = clock_minute(session)
    simulation = _d(_sections.simulation_state_of(session))
    expected = min((at for at in (expected_at(simulation, now), court.expected_at(simulation, now),
                                  contests.expected_at(simulation, now)) if at is not None), default=now + minutes)
    if expected >= now + minutes:
        return 0
    return max(MINUTES_PER_TICK, (expected - now) // MINUTES_PER_TICK * MINUTES_PER_TICK)


def cut_short_by(session: Mapping[str, Any], turn: Resolution, lived: Any, said: str) -> Resolution:
    """A wait the body stepped (``lived``): its changes with the turn's, stopped early with why, or a death's setback."""
    from app.apps.rpg.rules import survival

    if lived.died:
        return struck_down(session, [*turn.changes, *lived.changes], turn.lines, lived.died, turn.minutes, told=turn.told)
    lines = list(turn.lines)
    if lived.stopped:
        before = survival.stages(_d(_sections.simulation_state_of(session)))
        after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(session), lived.changes)[0])))
        lines.append(f"{said}: you are {stage_said(before, after) or 'weaker'}.")
    # the turn's ten-minute ticks may round the wait up: the body step lives the minutes past what was stepped
    return replace(turn, changes=[*turn.changes, *lived.changes], lines=lines, stepped=min(turn.minutes, lived.minutes))


def spotted_ahead(session: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.party.scouting import spotted

    return bool(spotted(_d(_sections.simulation_state_of(session))))


def turning_back(session: Mapping[str, Any], target: str) -> bool:
    """Whether a journey from where something was spotted goes back where the hero set out from (party.md, 3)."""
    from app.apps.rpg.rules.party.scouting import spotted

    return bool(target) and target == _s(spotted(_d(_sections.simulation_state_of(session))).get("came_from"))


def meet_spotted(session: Mapping[str, Any], said: str) -> Resolution:
    """What a scout spotted, met: it starts where the hero is (rules/party/scouting.meet)."""
    from app.apps.rpg.rules.party.scouting import meet

    met, lines, minutes = meet(_d(_sections.simulation_state_of(session)), turn_key=str(next_turn(session).turn_count))
    return done_in(session, minutes, met, [said, *lines], needs="standard_turn")


CAMP_NIGHT_SHARE = 50  # percent of the night slept before a camp is come upon (Q-184)


def camp_attacked(session: Mapping[str, Any], rested: Any, flooded: Any = None) -> Resolution | None:
    """A camp in the wild come upon in the night (Q-184, party.md, 3): after half the night, a hostile band of the
    region (``wayside.camp_due``) comes at it. A member keeping watch may see it coming (``callings.watch_notices``):
    then the party is up and ready, the hero choosing first; else it falls on them asleep and strikes first. The
    half night gives its share of the rest, without a full rest's effects. ``None`` when nothing comes, or the body
    or a flood (``flooded``) would wake the hero first (the night's own cut)."""
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.rules.party.callings import watch_notices
    from app.apps.rpg.rules.rest import night

    simulation = _d(_sections.simulation_state_of(session))
    turn_key = str(next_turn(session).turn_count)
    card = wayside.camp_due(simulation, turn_key=turn_key) if rested.kind == "camp" else None
    if card is None:
        return None
    half = max(MINUTES_PER_TICK, rested.minutes * CAMP_NIGHT_SHARE // 100)
    if flooded is not None and flooded.minutes <= half:
        return None
    lived = live_through(session, half, "asleep", stop_at="drain", segment="camp")
    if lived.stopped or lived.died:
        return None
    cut = night(simulation, kind="camp", share_of_night=CAMP_NIGHT_SHARE)
    slept = timed_changes(session, [*cut.changes, *lived.changes], half)
    woke, _ = reduce(dict(session), slept)
    watcher, noticed = watch_notices(simulation, turn_key=turn_key)
    opened, said, fought = wayside.open_encounter(_d(_sections.simulation_state_of(woke)), card, turn_key=turn_key,
                                                  camp=True, surprised=not noticed, seen_first=noticed)
    first = (f"In the night {watcher} sees them coming and wakes you: you are up and ready." if noticed
             else "In the night they fall on your camp while you sleep.")
    later = [TimeAdvanced(ticks=-(-fought // MINUTES_PER_TICK), minutes=fought)] if fought else []
    return Resolution([*slept, *opened, *later], [first, *said], minutes=half + fought, needs="standard_turn",
                      stepped=half + fought)


def night_cut_short(session: Mapping[str, Any], slept: Resolution, rested: Any, flooded: Any = None) -> Resolution:
    """A night's sleep stops when health would start to drain from going without, or at death (needs.md): the hours
    slept give their share of the night's rest, without a full rest's effects. Slept through, the night's body
    changes are the ones this check worked out (the rest only reads the survival record), so no second step runs."""
    from app.apps.rpg.foundation.state.changes import RestTaken, ServiceUsed
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.rest import night

    woken = expected_within(session, rested.minutes)  # up in time for what they mean to be at (undertakings, 11)
    if flooded is not None and (not woken or flooded.minutes <= woken):  # or a flood or a fire (living-nature.md, 4.4)
        woken = flooded.minutes
    else:
        flooded = None
    lived = live_through(session, woken or rested.minutes, "asleep", stop_at="drain", segment="sleep")
    if woken and not lived.stopped and not lived.died:
        return _woken(session, slept, rested, lived, woken, flooded)
    if not lived.stopped and not lived.died:
        return replace(slept, changes=[*slept.changes, *lived.changes], stepped=rested.minutes)
    if lived.died:
        return struck_down(session, [next_turn(session), *lived.changes], [], lived.died, lived.minutes, told=True)
    share = max(1, lived.minutes * 100 // max(1, rested.minutes))
    kept = [change for change in rested.changes if isinstance(change, (ServiceUsed, RestTaken))]
    simulation = _d(_sections.simulation_state_of(session))
    cut = night(simulation, kind=rested.kind, share_of_night=share)
    before = survival.stages(simulation)
    after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(session), lived.changes)[0])))
    hours = max(1, round(lived.minutes / 60))
    from app.apps.rpg.session.turn.world_tick import clock_minute

    up = (clock_minute(session) + lived.minutes) % 1440  # told "after 5 hours" alone, the telling had it be dawn at 23:10
    line = (f"You wake after {hours} hour{'s' if hours != 1 else ''}, at {up // 60:02d}:{up % 60:02d}"
            f"{' and still dark' if up >= 21 * 60 or up < 5 * 60 else ''}: you are {stage_said(before, after) or 'weaker'}.")
    return replace(slept, changes=timed_changes(session, [*kept, *cut.changes, *lived.changes], lived.minutes),
                   lines=[line], minutes=lived.minutes, stepped=lived.minutes)


def _woken(session: Mapping[str, Any], slept: Resolution, rested: Any, lived: Any, minutes: int,
           flooded: Any = None) -> Resolution:
    """A sleep cut short to be up in time for what the hero means to be at, or by a flood or a fire (``flooded``): the
    hours slept give their share of the night's rest, as a sleep cut short by need does."""
    from app.apps.rpg.foundation.state.changes import RestTaken, ServiceUsed
    from app.apps.rpg.rules.rest import night

    minutes = lived.minutes or minutes  # nothing is stepped in a world without needs
    share = max(1, minutes * 100 // max(1, rested.minutes))
    kept = [change for change in rested.changes if isinstance(change, (ServiceUsed, RestTaken))]
    cut = night(_d(_sections.simulation_state_of(session)), kind=rested.kind, share_of_night=share)
    hours = round(minutes / 60)
    slept_for = f"{hours} hour{'s' if hours != 1 else ''}" if hours else "a short sleep"
    line = f"You wake after {slept_for}" + (f": {flooded.why}." if flooded is not None else
                                             ", in time for what you mean to be at.")
    return replace(slept, changes=timed_changes(session, [*kept, *cut.changes, *lived.changes], minutes),
                   lines=[line], minutes=minutes, stepped=minutes)


def struck_down(session: Mapping[str, Any], changes: list[StateChange], lines: list[str], died: str, minutes: int, *,
          told: bool) -> Resolution:
    """A death of hunger or thirst in the turn's time (Q-78): the turn's changes so far, then the setback, its hours
    added to the turn's."""
    from app.apps.rpg.rules.combat.stakes import setback_turn
    from app.apps.rpg.session.turn.world_tick import clock_minute

    if not any(isinstance(change, TimeAdvanced) for change in changes) and minutes:
        changes = [*changes, TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)]
    fallen, _ = reduce(dict(session), changes)
    fell = setback_turn(fallen, reason=died, now=clock_minute(fallen), turn_key=str(next_turn(session).turn_count))
    later = [TimeAdvanced(ticks=-(-fell.minutes // MINUTES_PER_TICK), minutes=fell.minutes)] if fell.minutes else []
    return Resolution([*changes, *fell.changes, *later], [*lines, *fell.lines], minutes=minutes + fell.minutes,
                      needs=None, told=told, stepped=minutes + fell.minutes)


__all__ = ["CAMP_NIGHT_SHARE", "STAGE_WORDS", "camp_attacked", "cut_short_by", "expected_within", "live_through", "meet_spotted",
           "night_cut_short", "spotted_ahead", "stage_said", "struck_down", "turning_back"]

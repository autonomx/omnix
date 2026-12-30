"""Looking, waiting, and the question the game asks back."""
from __future__ import annotations

import math
from dataclasses import replace

from app.apps.rpg.foundation.state.changes import TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat.meetings import not_seen_here
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.progress import check_asked
from app.apps.rpg.rules.ride_acts import menders_told
from app.apps.rpg.rules.waiting import A_WHILE, wait_for, wait_minutes
from app.apps.rpg.session.turn import cut_short
from app.apps.rpg.session.turn.acts.play import not_here, Play
from app.apps.rpg.session.turn.acts.trying import check
from app.apps.rpg.session.turn.looking import look_closer
from app.apps.rpg.session.turn.nature_stop import cut_to
from app.apps.rpg.session.turn.resolved import MINUTES_PER_TICK, refuse, Resolution
from app.apps.rpg.session.turn.resolvers import outcome_lines, resolve
from app.apps.rpg.session.turn.travel import way_told
from app.apps.rpg.session.turn.world_tick import clock_minute


def look(play: Play) -> Resolution:
    planned, session, simulation = play.planned, play.session, play.simulation
    if not planned.target_id and planned.reason == "model_reading" and check_asked(simulation, "notice"):
        # "I watch the lockers: who comes and goes", where a quest asks for just that: its watch, not a look around.
        return check(play.instead(mechanic="check", ticks=1, reason="notice"))
    if planned.target_id:
        if spots.spot_here(simulation, planned.target_id):  # a look at a spot is a search of it, with its roll
            return check(play.instead(mechanic="check", ticks=1, reason="search"))
        if (closer := look_closer(planned, session)) is not None:
            return closer
    if planned.reason == "asks_who_mends":
        return refuse(session, [menders_told(simulation)])
    if planned.target_id:  # a person looked at must be here (N1: one away failed the turn)
        if (away := not_here(session, simulation, planned.target_id)) is not None:
            return away
        if planned.reason == "asks_the_way" and (way := way_told(session, planned.target_id)):
            return refuse(session, [way])
        # a creature looked for where none is: the game says where it keeps; no time passes
        if unseen := not_seen_here(simulation, planned.target_id):
            return refuse(session, [unseen])
    return _passed(play, needs="wait", told=True, paced=True)


def clarify(play: Play) -> Resolution:
    return _passed(play, told=False, paced=True)


def wait(play: Play) -> Resolution:
    """As long as the reading says: until evening, for three hours; else a while."""
    session, slots, now = play.session, play.slots, clock_minute(play.session)
    named = bool(slots.wait_minutes or slots.until_hour is not None or slots.tomorrow)
    minutes = wait_for(slots.wait_minutes, slots.until_hour, now % 1440, tomorrow=slots.tomorrow)
    if not named:  # "I wait until nightfall" was read as a wait with no time in it, and lasted half an hour
        minutes = wait_minutes(play.text, now % 1440)
        named = minutes != A_WHILE
    expected = cut_short.expected_within(session, minutes)  # what the hero means to be at (undertakings.md, 11)
    if play.planned.stop_at is not None:  # a grave illness begins inside it (disease-and-medicine.md, 3)
        minutes, named, expected = play.planned.stop_at - now, True, 0
    if expected:
        minutes, named = expected, True
    flooded = cut_to(session, minutes)  # a flood or a fire comes here first (living-nature.md, 4.4)
    if flooded:
        minutes, named, expected = flooded.minutes, True, 0
    lived = None
    if named:  # a named wait stops where a need reaches a new stage (needs.md)
        lived = cut_short.live_through(session, minutes, "awake", stop_at="stage", segment="wait")
        if lived.stopped or lived.died:  # a need cut it first: that is the line
            minutes, expected, flooded = max(MINUTES_PER_TICK, lived.minutes), 0, None
    waited = _passed(play.instead(ticks=max(1, math.ceil(minutes / 10))), needs="wait", told=False, paced=not named)
    if named:  # to the minute: rounded up to whole ticks, "until morning" ended after the eight o'clock coach had gone
        waited = replace(waited, minutes=minutes, changes=[
            change.model_copy(update={"minutes": minutes}) if isinstance(change, TimeAdvanced) else change
            for change in waited.changes])
    if expected or flooded:
        why = flooded.why if flooded else "it is nearly time"
        waited = replace(waited, lines=[*waited.lines, f"You stop waiting: {why}."])
    return cut_short.cut_short_by(session, waited, lived, "You stop waiting") if lived is not None else waited


def _passed(play: Play, *, told: bool, paced: bool, needs: str | None = None) -> Resolution:
    """The plan's own time, and what the hero then sees, from where they stand. Waiting is the game's own line, with no
    model call (F3: deterministic turns make none); looking is told."""
    changes = resolve(play.planned, play.session)
    document, _ = reduce(dict(play.session), changes)
    return Resolution(changes, outcome_lines(play.planned, document), minutes=play.planned.ticks * MINUTES_PER_TICK,
                      needs=needs, told=told, paced=paced)


__all__ = ["clarify", "look", "wait"]

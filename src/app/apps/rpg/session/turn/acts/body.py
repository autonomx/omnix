"""The hero's body and what they learn: care for the hurt, food and water found, a rest, a growth bought or taught."""
from __future__ import annotations

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.health import healers, treat as T
from app.apps.rpg.rules.health.asked import healers_told
from app.apps.rpg.rules.player import progression, services
from app.apps.rpg.rules.powers.learning import learn
from app.apps.rpg.session.turn.acts.play import not_here, Play
from app.apps.rpg.session.turn.resolved import came_to, done_in, next_turn, refuse, Resolution
from app.apps.rpg.session.turn.resting import rested
from app.apps.rpg.session.turn.unplayed import free_action
from app.apps.rpg.session.turn.world_tick import clock_minute


def treat(play: Play) -> Resolution:
    """One treatment, by the hero or a healer here (disease-and-medicine.md, 5 and 6). A refusal may still leave a note
    of who was turned away and why."""
    session, simulation = play.session, play.simulation
    patient, healer = play.planned.target_id, play.planned.second_target_id
    here = T.here(simulation)
    for someone in (patient, healer):
        if someone and someone not in here and (away := not_here(session, simulation, someone)) is not None:
            return away
    if patient and not healer and healers.is_healer(simulation, patient) and not T.wanted(simulation, patient):
        patient, healer = "", patient  # "have the healer see to my arm", read as aimed at the healer
    done = T.treat(simulation, play.planned.reason, patient=patient, healer=healer, ailment=play.slots.ailment,
                   turn_key=play.turn_key)
    if done.refused:
        no_healer = bool(healer) and healer in here and not healers.is_healer(simulation, healer)
        lines = [*done.lines, *(healers_told(simulation) if no_healer else ())]  # and where one is, not only the "no"
        return Resolution([next_turn(session), *done.changes], lines, refused=True, told=False)
    return done_in(session, done.minutes, list(done.changes), list(done.lines), needs="standard_turn", paced=True,
                   rolls=done.rolls, action_result={"kind": "check", **done.record} if done.record else None)


def provision(play: Play) -> Resolution:
    """Foraging, filling, boiling (needs.md)."""
    got = survival.provision(play.simulation, play.planned.reason, turn_key=play.turn_key,
                             now=clock_minute(play.session), good=play.slots.good)
    return came_to(play.session, got, needs="standard_turn")


def rest(play: Play) -> Resolution:
    return rested(play.session, play.slots)


def grow(play: Play) -> Resolution:
    slots = play.slots
    if not slots.choice and int(_d(_sections.player_state_of(play.simulation)).get("unspent_points") or 0) <= 0:
        return free_action(play.session, play.text)  # nothing named, no points waiting: "learn to swim" is an attempt
    grown = progression.spend_times(play.session, slots.choice, slots.quantity)
    return Resolution([next_turn(play.session), *grown.changes], grown.lines, refused=grown.refused, told=False,
                      action_result={"kind": "growth", **grown.detail})


def growth_service(play: Play) -> Resolution:
    """An augment, or a respec, from someone here (ability-trees.md)."""
    return _served(play, services.resolve(play.session, play.slots.choice, asked=play.planned.second_target_id))


def learn_power(play: Play) -> Resolution:
    """A power somebody here teaches (powers.md, 9)."""
    return _served(play, learn(play.session, play.slots.choice))


def _served(play: Play, served: services.ServiceOutcome) -> Resolution:
    result = {"kind": play.planned.mechanic, **served.detail}
    if served.refused:
        return refuse(play.session, served.lines, action_result=result)
    return done_in(play.session, served.minutes, served.changes, served.lines, needs="standard_turn", action_result=result)


__all__ = ["grow", "growth_service", "learn_power", "provision", "rest", "treat"]

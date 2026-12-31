"""The law about an act (crime-and-law.md): what it opens before one, what a trespass and those who saw one do."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ActCommitted, StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.fight import Opening, open_fight
from app.apps.rpg.rules.crime import law as L, reach, trespass
from app.apps.rpg.rules.crime.arrest import open_arrest
from app.apps.rpg.rules.intrigue.doors import counts
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import done_in, next_turn, Resolution


def went_to(planned: PlannedAction) -> str:
    """Where a journey goes: a hired passage to its stop, else the place chosen."""
    return planned.stop_id or planned.target_id


def law_around(planned: PlannedAction, session: Mapping[str, Any],
               resolve: Callable[[Mapping[str, Any]], Resolution]) -> Resolution:
    """The law before an action out of the cells (crime-and-law.md, 6 and 9): asked to leave and still there, the one
    who asked reports it, and the action goes on, resolved on the state after the report (turning oneself in then
    confesses nothing it already identified); else a pending arrest or a wanted hero's stop opens first, and the
    action waits. Every way a turn is taken passes here (the world map's journeys too)."""
    simulation = _d(_sections.simulation_state_of(session))
    there, said = trespass.still_there(simulation, turn=next_turn(session).turn_count,
                                       going_to=planned.target_id if planned.mechanic == "travel" else "")
    if there:
        reported, _ = reduce(dict(session), there)
        resolved = wards_saw(reported, resolve(reported))
        return replace(resolved, changes=[*there, *resolved.changes], lines=[*said, *resolved.lines])
    first = reach.law_first(simulation, turn_key=str(next_turn(session).turn_count))
    if first is None:
        return wards_saw(session, resolve(session))
    changes, lines, minutes = first
    if lines:  # the watch stops the hero: the action waits
        return done_in(session, minutes, changes, lines, needs="standard_turn")
    resolved = wards_saw(session, resolve(session))  # nothing came of it: the action goes on, the entry cleared
    return replace(resolved, changes=[*resolved.changes, *changes])


def trespassed(session: Mapping[str, Any], went: Resolution, planned: PlannedAction) -> Resolution:
    """A journey's resolution with what it does to a visit where the hero may not be (crime-and-law.md, 6): the one
    left ends; going in where they may not be is the act, noticed by whoever is there; a guard who saw it arrests."""
    from app.apps.rpg.session.turn.hidden import arrive_hidden, for_its_quest

    if went.refused:
        return went
    simulation = _d(_sections.simulation_state_of(session))
    goal = went_to(planned)
    # where the hero ends, not where they set out for: one turned away at an inner door is still on their visit
    ends = routines.hero_location(_d(_sections.simulation_state_of(reduce(dict(session), went.changes)[0])))
    left = trespass.leaving(simulation, ends if ends == routines.hero_location(simulation) else goal)
    changes = [*went.changes, *left]
    after, _ = reduce(dict(session), changes)
    arrived = _d(_sections.simulation_state_of(after))
    place = routines.hero_location(arrived)
    if place != goal or not trespass.trespassing(arrived, place):
        return arrive_hidden(session, replace(went, changes=changes) if left else went, planned, goal)
    turn_key = str(next_turn(session).turn_count)
    if not planned.entering and counts(arrived, place, minute=L.now(arrived) + went.minutes):
        # their dress got them in: whoever keeps the place has looked, on the road's last step
        dressed = trespass.guised(arrived, place, turn_key=turn_key)
        return replace(went, changes=[*changes, *dressed.changes])
    entered = trespass.entered(arrived, place, entering=planned.entering or "open", turn_key=turn_key)
    changes, lines = [*changes, *for_its_quest(entered.changes, planned)], [*went.lines, *entered.lines]
    reacted = crime_reaction(session, changes, arrest=entered.arrest, attacker="", turn_key=turn_key)
    minutes = went.minutes
    if reacted is not None:
        changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
    return replace(went, changes=changes, lines=lines, minutes=minutes, rolls=(*went.rolls, *entered.rolls))


def crime_reaction(session: Mapping[str, Any], changes: Sequence[StateChange], *, arrest: Mapping[str, Any],
                    attacker: str, turn_key: str) -> tuple[list[StateChange], list[str], int] | None:
    """What an act's noticers open in its own resolution (crime-and-law.md, 9), on the campaign as the act leaves
    it: an arrest by the guards who saw it (restitution first, then the fine as the band's toll), or a fight the
    victim starts. None when neither opens."""
    if not arrest and not attacker:
        return None
    after, _ = reduce(dict(session), list(changes))
    simulation = _d(_sections.simulation_state_of(after))
    if arrest:
        return open_arrest(simulation, _s(arrest.get("law_id")), [_s(npc) for npc in _l(arrest.get("npc_ids"))],
                           turn_key=turn_key)
    met = open_fight(simulation, Opening(foe=attacker, started_by_them=True), turn_key=turn_key)
    if met is None or met.refused:
        return None
    return list(met.changes), list(met.lines), met.minutes


def with_the_law(session: Mapping[str, Any], done: Any, *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """An act's own changes, lines and minutes (``rules/crime/noticed.SeenOutcome``) with what whoever saw it opens."""
    changes, lines, minutes = list(done.changes), list(done.lines), done.minutes
    reacted = crime_reaction(session, changes, arrest=done.arrest, attacker=done.attacker, turn_key=turn_key)
    if reacted is None:
        return changes, lines, minutes
    return [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]


def wards_saw(session: Mapping[str, Any], resolved: Resolution) -> Resolution:
    """A turn with what a ward that sees tells of the offences done under it (powers.md, 10), known at once."""
    acts = [change for change in resolved.changes if isinstance(change, ActCommitted)]
    if not acts:
        return resolved
    after, _ = reduce(dict(session), resolved.changes)
    told, lines = wards.reports(_d(_sections.simulation_state_of(after)), acts)
    return replace(resolved, changes=[*resolved.changes, *told], lines=[*resolved.lines, *lines]) if told else resolved


__all__ = ["crime_reaction", "law_around", "trespassed", "wards_saw", "went_to", "with_the_law"]

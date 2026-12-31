"""A turn of a hidden hero, and the turns that hide them (docs/rpg/design/stealth-and-intrigue.md, 10 and 11).

``out_first`` wraps every way a turn is taken: what doesn't fit with staying hidden comes out of hiding first, and
says so. ``stealth`` resolves the mechanic; a leg of following somebody is put together here, from the rule's roll and
a journey's own parts (the road, the door, the arrival), so that no part of it is a second way to travel."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CheckResolved, CombatAdvanced, StateChange, TimeAdvanced, TurnCounted, WorldTicked
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use, checks
from app.apps.rpg.rules.combat.fight import Command, Opening, open_fight
from app.apps.rpg.rules.combat.fighters import person_in_fight
from app.apps.rpg.rules.combat.shots import is_thrown
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime.trespass import entry
from app.apps.rpg.rules.ecology import hero_level
from app.apps.rpg.rules.interactions.items import bomb_of
from app.apps.rpg.rules.intrigue import following, free_ways, hiding
from app.apps.rpg.rules.intrigue.moves import act
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.session.turn.acts.law import crime_reaction, trespassed
from app.apps.rpg.session.turn.acts.road import journey
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.foundation.state.reads import simulation_of as _simulation
from app.apps.rpg.session.turn.resolved import came_to, done_in, MINUTES_PER_TICK, next_turn, refuse, Resolution, timed_changes
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.session.turn.world_tick import _environment
from app.apps.rpg.world.environment_time import advance_environment_time

PLAIN_SIGHT = "Nobody knows you followed, but there is nothing here to hide behind: you stand in plain sight."


def stays_hidden(session: Mapping[str, Any], planned: PlannedAction) -> bool:
    """Whether an action can be done from hiding: waiting, listening, watching, stealing, sneaking on, seeing to a
    guise, striking first."""
    if planned.mechanic == "stealth" and planned.target_id.startswith(free_ways.PREFIX):
        return free_ways.stays_unseen(planned.target_id)
    if MECHANICS[planned.mechanic].unseen:
        return True
    if planned.mechanic == "travel":
        return planned.entering == "sneak"
    if planned.mechanic == "fight":
        return planned.reason == "attack"
    if planned.mechanic == "check":
        return planned.reason in {"sneak", "notice"}
    if planned.mechanic == "undertaking":
        return planned.reason == "listen"
    if planned.mechanic == "ability" and planned.second_target_id:
        ability = ability_use.find(session, planned.target_id)
        effect = ability_use.in_fight(ability) if ability is not None else None
        return effect is not None and bool(effect.strikes or effect.aimed)
    if planned.mechanic == "use_item" and planned.second_target_id:
        from app.apps.rpg.rules.interactions.items import inventory_items

        simulation = _simulation(session)
        item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == planned.target_id), None)
        return bomb_of(simulation, planned.target_id) is not None or bool(item and is_thrown(item))
    return False


def out_first(planned: PlannedAction, session: Mapping[str, Any],
              resolve: Callable[[Mapping[str, Any]], Resolution]) -> Resolution:
    """The action, after coming out of hiding where it needs that. One refused leaves the hero hidden."""
    simulation = _simulation(session)
    if hiding.concealed(simulation) is None or stays_hidden(session, planned):
        return resolve(session)
    out, said = hiding.come_out(simulation, turn=next_turn(session).turn_count)
    resolved = resolve(reduce(dict(session), out)[0])
    if resolved.refused:
        return resolved
    return replace(resolved, changes=[*out, *resolved.changes], lines=[*said, *resolved.lines])


def for_its_quest(changes: Sequence[StateChange], planned: PlannedAction) -> list[StateChange]:
    """The sneaking of a journey, as the try of the quest whose step the line said it was for, when it said one."""
    quest = next(iter(planned.slots.topics), "")
    return [change.model_copy(update={"subject": quest}) if quest and isinstance(change, CheckResolved)
            and change.kind == "sneak" and not change.subject else change for change in changes]


def arrive_hidden(session: Mapping[str, Any], went: Resolution, planned: PlannedAction, goal: str) -> Resolution:
    """A journey sneaked into a place anybody may be in: the hero arrives hidden, if there is anywhere to hide."""
    if went.refused or planned.entering != "sneak":
        return went

    arrived = _simulation(reduce(dict(session), went.changes)[0])
    if hero_location(arrived) != goal or _d(_sections.combat_state_of(arrived)).get("active") is True:
        return went
    count = next_turn(session).turn_count
    tried: Any = hiding.hide(arrived, turn_key=str(count), turn=count, minute=L.now(arrived) + went.minutes)
    if tried.refused and planned.slots.topics:  # nowhere to hide, and still the quest's try: unseen on the way in
        tried = checks.check(arrived, "sneak", "", turn_key=str(count), subject=planned.slots.topics[0],
                             second_chance=True, quick_work=True)
    changes = [*went.changes, *for_its_quest(tried.changes, planned)]
    if tried.minutes:
        changes.append(TimeAdvanced(ticks=-(-tried.minutes // MINUTES_PER_TICK), minutes=tried.minutes))
    return replace(went, changes=changes, lines=[*went.lines, *tried.lines], minutes=went.minutes + tried.minutes,
                   rolls=(*went.rolls, *tried.rolls))


def stealth(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The ``stealth`` mechanic: a guise, hiding and coming out, following somebody, freeing somebody held."""
    if planned.target_id.startswith(free_ways.PREFIX):
        return _free(session, planned.target_id)
    if planned.target_id.startswith(following.PREFIX):
        return _follow(session, planned.target_id.removeprefix(following.PREFIX))

    count = next_turn(session).turn_count
    done = act(_simulation(session), planned.target_id, turn_key=f"turn:{count}", turn=count)
    return came_to(session, done)


def _free(session: Mapping[str, Any], target_id: str) -> Resolution:
    """A try at getting somebody out, and what it opens: the arrest by the guards who saw it, or the captors' fight."""
    count = str(next_turn(session).turn_count)
    tried = free_ways.act(_simulation(session), target_id, turn_key=f"turn:{count}")
    if tried.refused:
        return refuse(session, tried.lines)
    if tried.foes:
        came = _captors_fight(session, tried, turn_key=count)
    else:
        came = crime_reaction(session, tried.changes, arrest=tried.arrest, attacker="", turn_key=count) or ([], [], 0)
    if tried.frees:
        last = next((change for change in reversed(came[0]) if isinstance(change, CombatAdvanced)), None)
        came = ([change.model_copy(update={"combat_state": {**change.combat_state, "frees": tried.frees}})
                 if change is last else change for change in came[0]], came[1], came[2])
    minutes = tried.minutes + came[2]
    return done_in(session, minutes, [*tried.changes, *came[0]], [*tried.lines, *came[1]], rolls=tried.rolls,
                needs="standard_turn")


def _captors_fight(session: Mapping[str, Any], tried: free_ways.Freeing, *, turn_key: str
                   ) -> tuple[list[StateChange], list[str], int]:
    from app.apps.rpg.rules.wayside import band_rank

    simulation = _simulation(reduce(dict(session), tried.changes)[0])
    people = _d(L.world_of(simulation).get("npcs"))
    rows = tuple(person_in_fight(npc, _d(people.get(npc)), rank=band_rank(hero_level(simulation))) for npc in tried.foes)
    met = open_fight(simulation, Opening(band=rows, started_by_them=tried.started), turn_key=turn_key,
                     command=Command("confront" if tried.started else "attack", tried.foes[0]))
    return ([], [], 0) if met is None or met.refused else (list(met.changes), list(met.lines), met.minutes)


def _later(session: Mapping[str, Any], minutes: int) -> dict[str, Any]:
    """The campaign with its clock that much later: what the road is judged on, never a change of the turn's own (the
    tick moves the clock)."""
    environment = _environment(session)
    return reduce(dict(session), [WorldTicked(
        simulation={"environment": advance_environment_time(environment, elapsed_minutes=minutes)},
        summary={"minutes": minutes})])[0]


def _follow(session: Mapping[str, Any], npc_id: str) -> Resolution:
    simulation = _simulation(session)
    leg = following.follow(simulation, npc_id, turn_key=f"turn:{next_turn(session).turn_count}")
    if leg.refused:
        return refuse(session, leg.lines)
    if leg.seen:
        return done_in(session, leg.wait, leg.changes, leg.lines, rolls=leg.rolls, needs="standard_turn")
    name = following.name_of(simulation, npc_id)
    waited = reduce(_later(session, leg.wait), leg.changes)[0]
    door = None
    travel: Any = None
    if leg.place_id:
        door = entry(_simulation(waited), leg.place_id)
        if door is None:
            travel = resolve_travel(PlannedAction(mechanic="travel", target_id=leg.place_id, confirmed=True), waited)
            door = None if travel.refused else entry(_simulation(waited), leg.place_id,
                                                     arrives=L.now(_simulation(waited)) + int(travel.minutes or 0))
    if not leg.place_id or door is not None:  # its door is all the hero learns
        where = following.place_name(simulation, leg.place_id) if leg.place_id else "their home"
        minutes = leg.wait + following.SEEN_AFTER
        return done_in(session, minutes, leg.changes, [*leg.lines, f"{name} goes into {where}, where you may not go."],
                    rolls=leg.rolls, needs="standard_turn")
    if travel.refused:
        return refuse(session, travel.lines)
    planned = PlannedAction(mechanic="travel", target_id=leg.place_id, confirmed=True)
    went = trespassed(waited, journey(waited, travel), planned)
    went = _arrived_behind(waited, went, leg, npc_id, name)
    changes = [*timed_changes(session, leg.changes, leg.wait),
               *(change for change in went.changes if not isinstance(change, TurnCounted))]
    return replace(went, changes=changes, lines=[*leg.lines, *went.lines], minutes=leg.wait + went.minutes,
                   rolls=(*leg.rolls, *went.rolls))


def _arrived_behind(waited: Mapping[str, Any], went: Resolution, leg: following.Leg, npc_id: str, name: str
                    ) -> Resolution:
    """How the hero stands where they followed somebody to: hidden at the band they followed at, where one can hide;
    those already there look as they do at anyone hiding."""
    arrived = _simulation(reduce(dict(waited), went.changes)[0])
    if hero_location(arrived) != leg.place_id:
        return replace(went, lines=[*went.lines, f"You have lost sight of {name}."])
    if _d(_sections.combat_state_of(arrived)).get("active") is True:
        return went
    if leg.band == "cost":
        return replace(went, lines=[*went.lines, f"You have come in behind {name}, in plain sight."])
    count = next_turn(waited).turn_count
    tried = hiding.hide(arrived, turn_key=str(count), turn=count, minute=L.now(arrived) + went.minutes, band=leg.band,
                        but=(npc_id,))
    said = [PLAIN_SIGHT] if tried.lines[:1] and tried.lines[0].startswith(hiding.NOTHING_TO_HIDE_BEHIND[:-1]) else tried.lines
    return replace(went, changes=[*went.changes, *tried.changes], lines=[*went.lines, *said])


__all__ = ["PLAIN_SIGHT", "arrive_hidden", "out_first", "stays_hidden", "stealth"]

"""Step 4: each mechanic's resolver says what happens, as changes; it reads the campaign and writes nothing.

Alongside the changes it states the facts the narrator is told (``outcome_lines``): the runtime decides, the
narrator tells.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import LocationChanged, StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.rules.combat.meetings import hunted_here
from app.apps.rpg.rules.health.talk import looks_ill
from app.apps.rpg.rules.here_order import who_is_here
from app.apps.rpg.rules.places.known import described
from app.apps.rpg.rules.population import crowd_line
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.location_registry import current_location_id
from app.apps.rpg.rules.consequences import place_lines
from app.apps.rpg.rules.crime.cells import left_to_serve
from app.apps.rpg.rules.politics.told import soldiers_here
from app.apps.rpg.rules.powers import learning
from app.apps.rpg.rules.quest.progress import asked_here, read_in, shown_here
from app.apps.rpg.rules.spots import in_the_open, within_reach
from app.apps.rpg.rules.wayside import under_way
from app.apps.rpg.rules.contracts import A_WHILE, outward, said, sayable
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.world_tick import clock_minute
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_TICK = 10  # docs/rpg/design/time.md


def resolve(planned: PlannedAction, document: Mapping[str, Any]) -> list[StateChange]:
    """The changes the action makes: the turn is counted and the time it took passes."""
    changes: list[StateChange] = [TurnCounted(turn_count=_sections.turn_count_of(document) + 1)]
    simulation = _d(_sections.simulation_state_of(document))
    if not _s(_d(_sections.player_state_of(simulation)).get("location_id")):
        # A campaign created without placing the hero (the starter town until RQ-2.8) stands them where its
        # world begins, as the older turn path did on its first turn.
        changes.append(LocationChanged(location_id=current_location_id(dict(simulation))))
    if planned.ticks:
        changes.append(TimeAdvanced(ticks=planned.ticks, minutes=planned.ticks * MINUTES_PER_TICK))
    return changes


def outcome_lines(planned: PlannedAction, document: Mapping[str, Any]) -> list[str]:
    """What the hero perceives, as plain facts for the narration."""
    if planned.mechanic == "clarify":
        return [planned.question]
    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    location_id = _s(_d(_sections.player_state_of(simulation)).get("location_id") or simulation.get("location_id"))
    location = _d(_d(world.get("locations")).get(location_id))
    name = _s(location.get("name")) or _s(_d(document.get("state")).get("current_location_name")) or "this place"
    present = routines.present_now(simulation)[1]
    if planned.mechanic == "wait":
        waited = planned.ticks * MINUTES_PER_TICK
        how_long = "a while" if waited == A_WHILE else said(waited)
        return [f"You wait {how_long} in {name}; time passes.", *who_is_here(simulation, present, clock_minute(document), said="Around you"),
                *crowd_line(simulation, location_id, clock_minute(document))]
    stay = left_to_serve(simulation)
    locked = [f"The hero is locked in a cell here: {-(-stay // 60)} hours are still to serve."] if stay else []
    if planned.target_id:  # a close look at one thing: what the world says of it
        looked = _looked_at(simulation, world, planned.target_id)
        if looked:
            return [looked, *locked]
    lines = [f"You look around {name}.", *place_lines(simulation, location_id)]  # and what the world's facts changed
    lines += who_is_here(simulation, present, clock_minute(document), asked=planned.target_id)
    lines += crowd_line(simulation, location_id, clock_minute(document))  # unnamed: a phrase, never people (population.md)
    lines += soldiers_here(simulation, location_id)
    lines += under_way(simulation)  # others' fight, a situation: what is happening, and what could be done (encounters.md)
    lying = [_s(row.get("name")) for row in in_the_open(simulation, location_id)
             if _s(row.get("category")) == "quest" and not _s(row.get("spot"))]
    if any(lying):  # a story's thing, left out in plain sight; the rest is a matter of noticing (checks.notice)
        lines.append(f"Lying here: {', '.join(filter(None, lying))}.")
    lines += [f"What you found here: {told}" for told in shown_here(simulation)]
    for asks, checks in asked_here(simulation).values():
        if asks:  # talking someone round, aimed at no one person, is of a crowd: it is here, though no one of it is named
            crowd = " The crowd it is about is here, unnamed." if {"persuade", "intimidate", "deceive"} & set(checks) else ""
            lines.append(f"What the hero is here to do: {asks.rstrip('.')}.{crowd}")
    lines += hunted_here(simulation)
    if locked:  # behind a locked door: the sentence, and no paths to take (crime-and-law.md, 10)
        return [*lines, *locked]
    exits = routines.paths_from(world, location_id)
    if exits:
        lines.append(f"Paths lead to {', '.join(exits)}.")
    return lines


def _ailing(simulation: Mapping[str, Any], npc_id: str, name: str) -> str:
    """What a look at someone shows of their body: the playtest's look at a dumpling seller covered in the Sump Rot's
    sores was told that nothing in him looked wrong."""
    from app.apps.rpg.rules.health.talk import hurts

    ill, hurt = looks_ill(simulation, npc_id), hurts(simulation, npc_id)
    return (f" {name} is {ill}, plain for anyone to see." if ill else "") + (f" How they are hurt: {hurt}." if hurt else "")


def _looked_at(simulation: Mapping[str, Any], world: Mapping[str, Any], target_id: str) -> str:
    """A close look at one thing: a person, a place, a creature, an offer or something carried, by what the world says
    of it; "" for something it does not know."""
    person = _d(_d(world.get("npcs")).get(target_id))
    if person:
        secrets = tuple(_s(secret) for secret in _l(person.get("secrets")))
        from app.apps.rpg.rules.occupation import role_of

        role, about = role_of(simulation, target_id), sayable(outward(_s(person.get("description"))), secrets).rstrip(".")
        return (f"You look closely at {_s(person.get('name')) or target_id}" + (f", the {role}" if role else "")
                + (f": {about}." if about else ".") + _ailing(simulation, target_id, _s(person.get("name")) or "They"))
    place = _d(_d(world.get("locations")).get(target_id))
    if place:
        here = _s(_d(_sections.player_state_of(simulation)).get("location_id") or simulation.get("location_id"))
        named, about = _s(place.get("name")) or target_id, described(simulation, target_id, _s(place.get("description")))
        if target_id == here:
            return ""  # the place they stand in: looked around, with who is there and the ways on
        at = _s(_d(_d(world.get("locations")).get(here)).get("name")) or "where you stand"
        return (f"You look toward {named}. You are at {at}, not there."
                + (f" What is known of it: {about}" if about and about != named else ""))
    creature = _d(_d(_d(simulation.get("campaign_mechanics")).get("creatures")).get(target_id))
    if creature:
        return f"You study the {_s(creature.get('name')) or target_id}."
    carried = _sections.inventory_state_of(_d(_sections.player_state_of(simulation)))
    for item in _l(_d(carried).get("items")):
        item = _d(item)
        if target_id in {_s(item.get("item_id")), _s(item.get("id"))}:
            about = _s(item.get("description")) or _s(_d(item.get("fields")).get("description"))
            teaches = learning.written_of(simulation, learning.writing_of(simulation, item))
            about = " ".join([about.strip(), *read_in(simulation, target_id)]).strip()
            return (f"You look over your {_s(item.get('name')) or target_id}" + (f": {about}" if about else ".")
                    + (f" It teaches {teaches}, to whoever reads it through (an hour)." if teaches else ""))
    for _, item in within_reach(simulation):  # lying here, not picked up yet
        if target_id in {_s(item.get("item_id")), _s(item.get("id"))}:
            about = _s(item.get("description")).strip()
            return f"You look over the {_s(item.get('name')) or 'thing'}, lying here" + (f": {about}" if about else ".")
    for offers in _d(world.get("offers")).values():
        for offer in _l(offers):
            offer = _d(offer)
            if _s(offer.get("offer_id")) == target_id:
                return f"You look over {_s(offer.get('label')) or target_id}, which is for sale here."
    return ""


__all__ = ["outcome_lines", "resolve"]

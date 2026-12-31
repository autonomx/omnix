"""A threat that goes wrong (docs/rpg/design/real-people.md, 4, version 2; roadmap §7 Q-137).

A pure rule. When an intimidate check of the hero's fails outright (the ``failure`` band), outside any fight and aimed
at a person of the world, the person answers by their temperament, with no roll:
- hot and reckless (temper 4 or more, caution 2 or less): they attack, a confrontation they started, so the hero
  chooses first and bears none of the cost of attacking them;
- hot and careful, or careful at any temper (caution 4 or more): they call the watch on duty at the hero's place, a
  band whose toll is a fine; the hero's standing with the watch's group falls whatever they then do;
- anyone else, or with no watch on duty: they end the conversation.

Every reaction ends the conversation until the next day starts. Protected people (``rules/direction.protected``)
never attack: they call the watch, or end the conversation. Companions never react. The reaction is remembered by
the person and by those who saw it (``rules/people_memory.witnessed``). It is the same in a hardcore campaign.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ConversationEnded, StateChange, ThreatAnswered,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.fight import Opening, open_fight
from app.apps.rpg.rules.crime.watch import called_watch, watch_on_duty
from app.apps.rpg.rules.dialogue.profiles import Profile, profile_of
from app.apps.rpg.rules.routines import gone

WARNING = "A failed threat can turn on you."


def reaction_of(profile: Profile, *, protected: bool, watch: bool) -> str:
    """``attack``, ``guard`` or ``ended``, from temperament alone: a protected person who would attack calls the
    watch; a call with no watch on duty only ends the conversation."""
    temper, caution = profile.trait("temper"), profile.trait("caution")
    wanted = "attack" if temper >= 4 and caution <= 2 else "guard" if temper >= 4 or caution >= 4 else "ended"
    if wanted == "attack" and protected:
        wanted = "guard"
    return "ended" if wanted == "guard" and not watch else wanted


def sets_off(simulation: Mapping[str, Any], npc_id: str, *, kind: str, band: str) -> bool:
    """Whether a check sets a reaction off: an intimidate that failed outright, outside any fight, on a person of
    the world (no wayside stranger) who is here and not the hero's companion."""
    if kind != "intimidate" or band != "failure" or not npc_id:
        return False
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return False
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    if not person or person.get("stranger") or gone(simulation, npc_id):
        return False
    return npc_id in routines.present_now(simulation)[1] and npc_id not in routines.companions(simulation)


def answer_threat(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """How the person answers a threat that went wrong, on ``simulation`` as the check leaves it: the changes, the
    lines, and the minutes a fight opened takes. Call only when ``sets_off`` holds."""
    from app.apps.rpg.rules.direction import protected

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    name = _s(_d(people.get(npc_id)).get("name")) or "They"
    now = routines.clock(simulation)
    day = now // routines.MINUTES_PER_DAY
    band, group = watch_on_duty(simulation, npc_id)
    reaction = reaction_of(profile_of(simulation, npc_id), protected=npc_id in protected(simulation),
                           watch=bool(band))
    changes: list[StateChange] = [ThreatAnswered(npc_id=npc_id, reaction=reaction, day=day),  # type: ignore[arg-type]
                                  ConversationEnded(npc_id=npc_id, until=(day + 1) * routines.MINUTES_PER_DAY)]
    if reaction == "attack":
        met = open_fight(simulation, Opening(foe=npc_id, started_by_them=True), turn_key=turn_key)
        if met is not None and not met.refused:
            return ([*changes, *met.changes], [f"{name} won't be threatened, and comes at you.", *met.lines],
                    met.minutes)
        reaction = "ended"
        changes[0] = ThreatAnswered(npc_id=npc_id, reaction="ended", day=day)
    if reaction == "guard":
        watched = called_watch(simulation, npc_id, turn_key=turn_key, source="threat")
        if watched is not None:
            more, said, minutes = watched
            return [*changes, *more], [f"{name} shouts for the watch, and the watch comes.", *said], minutes
        changes[0] = ThreatAnswered(npc_id=npc_id, reaction="ended", day=day)
    return changes, [f"{name} turns away and won't hear another word from you today."], 0


__all__ = ["WARNING", "answer_threat", "reaction_of", "sets_off"]

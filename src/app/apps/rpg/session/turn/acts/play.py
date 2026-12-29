"""One planned act as its resolver gets it, and what every resolver asks of the campaign."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Any

from app.apps.rpg.foundation.contracts import called
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import next_turn, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card


@dataclass(frozen=True)
class Play:
    planned: PlannedAction
    session: Mapping[str, Any]
    text: str = ""  # the player's line, for the person who answers it: no resolver reads it for what is meant (EV-9)

    @cached_property
    def simulation(self) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(self.session))

    @property
    def slots(self) -> ReadingSlots:
        return self.planned.slots

    @property
    def turn_key(self) -> str:
        """What this turn's rolls are seeded with."""
        return str(next_turn(self.session).turn_count)

    @property
    def revision(self) -> int:
        return int(_sections.state_revision_of(_sections.runtime_state_of(self.session)) or 0)

    @property
    def fighting(self) -> bool:
        return _d(_sections.combat_state_of(self.simulation)).get("active") is True

    def instead(self, **changed: Any) -> Play:
        """The act this one turns out to be."""
        return replace(self, planned=self.planned.model_copy(update=changed))


def present(simulation: Mapping[str, Any]) -> list[Any]:
    """The ids of the people who are where the hero is."""
    return _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))


def not_here(session: Mapping[str, Any], simulation: Mapping[str, Any], npc_id: str) -> Resolution | None:
    """Someone the world knows, but not here: the game says so, and where their day has them, with the road there as a
    card ("I go to find Maren" was only told where she is); no time passes. None when ``npc_id`` is no person of the world, or is here."""
    world = _d(_sections.world_model_of(simulation))
    person = _d(_d(world.get("npcs")).get(npc_id))
    if not person or npc_id in present(simulation):
        return None
    name = _s(person.get("name")) or "They"
    if npc_id in captives.unknown_place(simulation):  # where they are isn't known, and isn't given away
        off = f"{name} is not here: they carried {called(name)} off." if captives.missed(simulation, npc_id) else ""
        return refuse(session, [off or f"{name} is not here."])
    places = _d(world.get("locations"))
    place_id = getattr(routines.whereabouts(simulation, routines.clock(simulation)).get(npc_id), "location_id", "")
    place = _s(_d(places.get(place_id)).get("name"))
    line = f"{name} is not here: at this hour, {called(name)} is at {place}." if place else f"{name} is not here."
    if not place and (out := routines.next_out(simulation, npc_id)) is not None:
        # "Where can I find Sabine Roux?" at supper time was told only that they aren't here: when they are out again.
        works = _s(_d(places.get(out[0])).get("name"))
        line = f"{name} is not here: at this hour, {called(name)} is at home, and from {out[1]:02d}:00 at {works}."
    elsewhere = place and place_id != _sections.player_state_of(simulation).get("location_id")
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    return refuse(session, [line], choices=(card(f"Go to {place}", f"go to {place}", "move", place_id),) if elsewhere and not fighting else ())


__all__ = ["Play", "not_here", "present"]

"""An order to a companion as the turn carries it out (party.md, 3; docs/rpg/design/fight-tactics.md, 8): in a fight on
the map with the ground it is given on, and the square to hold that a click or the line's words name.

Words name a square only through the choices given to the reading (``places_to_hold``): beside somebody, by a way out,
in a part of the place. Code picks the square; anything else the words name is no place the hero sees.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.fight_core import living_party_ids
from app.apps.rpg.rules.party.orders import order
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import square_said
from app.apps.rpg.world.tactical_field import TacticalField

ELSEWHERE = "elsewhere"  # the words named a place that is none of the choices
MOST_PLACES = 24


def _fight_here(document: Mapping[str, Any]) -> tuple[dict[str, Any], TacticalField] | None:
    """The fight on the map and its ground, with the squares the hero has seen there."""
    from app.apps.rpg.session.turn.fighting import ground_of

    combat = _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document))))
    found = ground_of(document, remembered=True) if combat.get("active") is True and distance.on_the_grid(combat) else None
    return (combat, found[0]) if found else None


def _cells_of(combat: Mapping[str, Any], field: TacticalField, key: str) -> tuple[list[tuple[int, int]], bool]:
    """The squares a choice is about, and whether they are to be held themselves (else a square beside one)."""
    kind, _, name = key.partition(":")
    if kind == "beside":
        body = field.body(combat, name)
        return ([cell for cell in body if field.sees(field.hero, cell)] if name != "player" else list(body)), False
    if kind == "way_out":
        return [(portal.source.cell[0], portal.source.cell[1]) for portal in field.definition.portals
                if portal.portal_id == name and not portal.secret and portal.source.map_id == field.definition.map_id], True
    if kind == "part":
        return [(cell[0], cell[1]) for zone in field.definition.zones if zone.zone_id == name and not zone.secret
                for cell in zone.cells], True
    return [], False


def places_to_hold(document: Mapping[str, Any]) -> dict[str, str]:
    """What the words of an order to hold may name in the fight on the map, each choice with what it is called: only what
    the hero sees or has seen; nothing with no fight on the map, or nobody to order."""
    simulation = _d(_sections.simulation_state_of(document))
    here = _fight_here(document)
    if here is None:
        return {}
    combat, field = here
    if not any(one != "player" for one in living_party_ids(combat)):
        return {}
    offered = {"beside:player": "beside the hero"}
    for actor, row in _d(combat.get("participants")).items():
        if actor != "player" and distance.in_the_fight(_d(row)) and _cells_of(combat, field, f"beside:{actor}")[0]:
            offered[f"beside:{actor}"] = f"beside {_s(_d(row).get('name')) or actor}"
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    for portal in field.definition.portals:
        key = f"way_out:{portal.portal_id}"
        if any(field.knows(cell) for cell in _cells_of(combat, field, key)[0]):
            leads = portal.target.map_id.rpartition(":")[2]
            named = _s(_d(places.get(f"loc:{leads}")).get("name")) or leads.replace("-", " ").replace("_", " ")
            offered[key] = f"the door or way out to {named}"
    for zone in field.definition.zones:
        key = f"part:{zone.zone_id}"
        if any(field.knows(cell) for cell in _cells_of(combat, field, key)[0]):
            offered[key] = zone.name
    return dict(list(offered.items())[:MOST_PLACES])


def ordered(session: Mapping[str, Any], planned: PlannedAction) -> RequestOutcome | None:
    """The order ``planned`` gives, by the party's own rule; ``None`` when who it is spoken to takes no orders."""
    simulation, slots = _d(_sections.simulation_state_of(session)), planned.slots
    here = _fight_here(session)
    if here is None:
        return order(simulation, planned.target_id, slots.order, target=planned.second_target_id)
    combat, field = here
    cell, unplaced = square_said(slots.square), False
    if slots.order == "stay" and cell is None and slots.place:
        cells, on = _cells_of(combat, field, slots.place)
        cell = field.hold_near(combat, planned.target_id, cells, on=on) if cells else None
        unplaced = cell is None
    return order(simulation, planned.target_id, slots.order, target=planned.second_target_id, ground=field, cell=cell,
                 unplaced=unplaced)


__all__ = ["ELSEWHERE", "ordered", "places_to_hold"]

"""Bodies as their player may see them (disease-and-medicine.md, sections 3 and 9): each condition by its words. An
illness not yet showing, an immunity and a wound that has closed are left out, and no row keeps a later stage, a
minute or a roll. ``ailing`` is how someone else is ill, for their card."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def shown_conditions(simulation: Mapping[str, Any], rows: Any) -> list[dict[str, Any]]:
    """A body's conditions as rows of ``kind``, ``label`` and, for an illness, its ``stage`` now."""
    from app.apps.rpg.rules.health.course import ILLNESS, stage
    from app.apps.rpg.rules.health.words import condition
    from app.apps.rpg.rules.routines import clock

    now, found = clock(simulation), []
    for row in rows if isinstance(rows, list) else ():
        if isinstance(row, str):
            found.append({"kind": row, "label": row.replace("_", " ")})
        elif said := condition(simulation, _mapping(row), now):
            kind = str(_mapping(row).get("kind") or "")
            found.append({"kind": kind, "label": said, **({"stage": stage(row, now)} if kind == ILLNESS else {})})
    return found


def _body(simulation: Mapping[str, Any], row: Any) -> Any:
    if not isinstance(row, Mapping) or not isinstance(row.get("conditions"), list):
        return row
    return {**row, "conditions": shown_conditions(simulation, row["conditions"])}


def with_shown_bodies(simulation: Mapping[str, Any], shown: Mapping[str, Any]) -> dict[str, Any]:
    """The simulation's view with the hero's, the party's and the fighters' conditions as they show."""
    view = dict(shown)
    if isinstance(player := view.get("player_state"), Mapping):
        player = _body(simulation, player)
        party = player.get("party_state")
        if isinstance(party, Mapping) and isinstance(party.get("companions"), list):
            player = {**player, "party_state": {**party, "companions": [_body(simulation, row)
                                                                      for row in party["companions"]]}}
        view["player_state"] = player
    combat = view.get("combat_state")
    if isinstance(combat, Mapping) and isinstance(combat.get("participants"), Mapping):
        view["combat_state"] = {**combat, "participants": {key: _body(simulation, row)
                                                           for key, row in combat["participants"].items()}}
    return view


def with_shown_sheet(simulation: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, Any]:
    """The sheet with the hero's and each member's conditions as they show; a member's come from the party's own row."""
    from app.apps.rpg.rules.health.effects import HERO, rows_of

    view = dict(state)
    if isinstance(player := view.get("player"), Mapping):
        view["player"] = {**player, "conditions": shown_conditions(simulation, list(rows_of(simulation, HERO)))}
    if isinstance(view.get("party"), list):
        view["party"] = [{**row, "conditions": shown_conditions(
            simulation, list(rows_of(simulation, str(row.get("npc_id") or ""))))}
            if isinstance(row, Mapping) and row.get("npc_id") else row for row in view["party"]]
    return view


def ailing(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """How someone is ill, as anyone could see it, for their card."""
    from app.apps.rpg.rules.health.talk import shows

    said = shows(simulation, npc_id)
    return {"ailing": said} if said else {}


__all__ = ["ailing", "shown_conditions", "with_shown_bodies", "with_shown_sheet"]

"""Version 76 (docs/rpg/design/fight-tactics.md, 3 and 13): squares for everybody in a fight on the map.

An open fight whose foes stand on squares says so itself (``on_grid``), and what each row kept of the hero's reach
(``in_reach``) goes: it is read from the squares now. Nobody is given a square here, since an upgrade has no map; whoever
has none, the companions first of all, gets one as the hero's next command begins.

Everyone else in it gets the habit their kind or their calling has (section 6), as if they joined the fight now; one that
holds, and stands somewhere, holds that.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections


def _settle(simulation: dict[str, Any], combat: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    from app.apps.rpg.rules.combat import habits
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    world = _sections.world_model_of(simulation)
    people = world.get("npcs") if isinstance(world, dict) else None
    foes = [row for row in rows if row.get("side") == "enemy"]
    for row in rows:
        if row.get("side") not in {"enemy", "ally"} or row.get("moves"):
            continue
        definition = campaign_creature_definition(simulation, str(row.get("definition_id") or ""))
        person = people.get(row.get("npc_id")) if isinstance(people, dict) else None
        own = habits.of_creature(definition) if definition and row.get("kind") != "person" else habits.of_person(
            {**(person if isinstance(person, dict) else {}), "tags": row.get("tags") or []}, foe=row.get("side") == "enemy")
        settled = habits.fitted({**row, **own}, alone=len(foes) == 1 and row is foes[0], later=bool(row.get("called")),
                                comes_for=bool(combat.get("law") or combat.get("hunters")))
        # No size, reach or pace: nobody had any before this version, and none starts in the middle of a fight.
        row.update({key: settled[key] for key in ("moves", "archetype") if key in settled})
        if row["moves"] == "hold" and isinstance(row.get("cell"), list):
            row["post"] = list(row["cell"])


def upgrade_fight_squares(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    combat = _sections.combat_state_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(combat, dict):
        return document
    people = combat.get("participants")
    rows = [row for row in (people.values() if isinstance(people, dict) else ()) if isinstance(row, dict)]
    for row in rows:
        row.pop("in_reach", None)
    if combat.get("active") is True and not combat.get("off_grid") and any(isinstance(row.get("cell"), list) for row in rows):
        combat["on_grid"] = True
    if combat.get("active") is True:
        _settle(simulation, combat, rows)
    return document


__all__ = ["upgrade_fight_squares"]

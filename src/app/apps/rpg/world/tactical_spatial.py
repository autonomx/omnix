"""The map as a fight stands on it: cover, who stands where, and what the player's grid shows of the turn (RQ-2.6;
docs/rpg/design/combat.md, action-points.md).

The fight itself is one rule (``rules/combat/fight.py``); the grid adds where everyone stands. A target behind cover is
harder to hit; one out of sight cannot be struck. What the fight asks of the ground is ``tactical_field.py``.
"""
from __future__ import annotations

from typing import Any, Literal, Mapping

from pydantic import Field

from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.distance import for_the_hero, gets_to, hero_weapon, in_the_fight, melee_reach
from app.apps.rpg.rules.combat.hero_acts import shot_range
from app.apps.rpg.rules.combat.offers import ammunition_view, blow_now
from app.apps.rpg.rules.fight_core import living_enemy_ids
from app.apps.rpg.world.map_actor_footprints import actor_footprint_cells
from app.apps.rpg.world.map_effective_geometry import effective_is_walkable, effective_terrain_rule
from app.apps.rpg.world.map_grid_contracts import GridActorPlacement, GridMapDefinition, GridPoint
from app.apps.rpg.world.map_grid_ground import DROP, WATER, ground_code
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot, FrozenRuntimeModel
from app.apps.rpg.world.map_observer_runtime import has_line_of_sight
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import distance, fight_perks, hero_turn, leftovers


CoverLevel = Literal["none", "half", "full"]
COVER: dict[CoverLevel, int] = {"none": 0, "half": 2, "full": 5}  # what each adds to the defence of whoever has it


class TacticalSpatialError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}:{detail}" if detail else code)


class TacticalSpatialPolicy(FrozenRuntimeModel):
    half_cover_bonus: int = Field(default=COVER["half"], ge=0, le=20)
    full_cover_bonus: int = Field(default=COVER["full"], ge=0, le=20)


class CoverAssessment(FrozenRuntimeModel):
    attacker_id: str
    target_id: str
    level: Literal["none", "half", "full", "blocked"]
    defense_bonus: int = Field(ge=0)
    cover_cells: tuple[GridPoint, ...] = ()
    exposed_target_cells: tuple[GridPoint, ...] = ()
    line_of_sight: bool = True


def hero_on_map(campaign_id: str) -> str:
    """The hero's actor on the campaign's maps (the fight calls them ``player``)."""
    return f"player:{campaign_id}"


def _people_names(simulation_state: Mapping[str, Any]) -> dict[str, str]:
    """The names of the people the grid may show: those at the hero's place, those present, and the hero's companions,
    as the world and its index name them. Without them the grid made names of ids ("Colette Moreau D3e453")."""
    world = _sections.world_model_of(simulation_state)
    index = _sections.npc_index_of(simulation_state)
    people = {**(index if isinstance(index, Mapping) else {}),
              **(world.get("npcs") or {} if isinstance(world, Mapping) and isinstance(world.get("npcs"), Mapping) else {})}
    player = _sections.player_state_of(simulation_state)
    player = player if isinstance(player, Mapping) else {}
    here = str(player.get("location_id") or "")
    presence = _sections.present_npc_state_of(simulation_state)
    present = {str(npc_id) for npc_id in (presence.get("present_npc_ids") or ()) } if isinstance(presence, Mapping) else set()
    party = _sections.party_state_of(player)
    companions = {str(row.get("npc_id")) for row in (party.get("companions") or ()) if isinstance(row, Mapping)}         if isinstance(party, Mapping) else set()
    return {
        str(npc_id): str(row["name"]) for npc_id, row in people.items()
        if isinstance(row, Mapping) and row.get("name")
        and (str(npc_id) in present or str(npc_id) in companions or (here and str(row.get("location_id") or "") == here))
    }


def _locked(participants: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The squares each prepared power will strike when its turn comes, whoever prepares it (powers.md, 7)."""
    return [{"actor_id": str(actor_id), "name": str(kept.get("name") or ""), "cells": [list(cell) for cell in kept["squares"]]}
            for actor_id, row in participants.items() if isinstance(row, Mapping) and in_the_fight(row)
            and isinstance(kept := row.get("preparing"), Mapping) and kept.get("squares")]


def _ground(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What powers left lying in the fight (fight-tactics.md, 12): its squares, a barrier's health as a word, and the
    rounds it has left, the one under way among them."""
    now = int(combat.get("round") or 1)
    return [{"id": str(row.get("id") or ""), "kind": str(row.get("kind") or ""), "name": str(row.get("name") or ""),
             "cells": [list(cell) for cell in leftovers.cells(row)], "health": leftovers.health_word(row) if row.get("health_max") else "",
             "rounds": max(1, int(row.get("until_round") or 0) - now)} for row in leftovers.lying(combat)]


def _walks(combat: Mapping[str, Any], hero: str) -> list[dict[str, Any]]:
    """The squares walked this round and the last, each walk in the order the fight's log has it (``n``, its place
    there): the ways the rules counted, for the map to walk its figures along (maps.md, "Walking")."""
    since = int(combat.get("round") or 1) - 1
    log = combat.get("combat_log")
    return [{"n": n, "actor_id": hero if entry.get("actor_id") == "player" else str(entry.get("actor_id") or ""),
             "path": [list(cell) for cell in entry["path"]]}
            for n, entry in enumerate(log if isinstance(log, list) else ()) if isinstance(entry, Mapping)
            and len(entry.get("path") or ()) > 1 and int(entry.get("round") or 0) >= since]


def grid_turn_summary(simulation_state: Mapping[str, Any], campaign_id: str, observer_actor_id: str) -> dict[str, Any]:
    """What the player's grid shows of the fight: whose turn it is, the hero's points left and what things cost, who can
    be struck; and, fight or not, the names of the people it may show (``actor_names``)."""
    combat = _sections.combat_state_of(simulation_state) if isinstance(_sections.combat_state_of(simulation_state), Mapping) else {}
    names = _people_names(simulation_state)
    if not combat or combat.get("active") is not True:
        return {"combat_active": False, "actor_names": names}
    hero = hero_on_map(campaign_id)
    current = str(combat.get("current_actor_id") or "")
    weapon = hero_weapon(simulation_state)
    blow, shoots = blow_now(simulation_state, combat)  # an empty weapon strikes as bare hands do
    participants = raw_participants if isinstance(raw_participants := combat.get("participants"), Mapping) else {}
    return {
        "combat_active": True,
        "round": int(combat.get("round") or 1),
        "current_actor_id": hero if current == "player" else current,
        "your_turn": current == "player" and observer_actor_id == hero,
        **{"points_left": 0, "max_points": 0, "first": True, "end_defence": 0,
           **(hero_turn.view(combat) if current == "player" else {})},
        # What each thing costs here, from the fight's own sums: the browser keeps no prices (action-points.md, 9).
        "prices": {"blow": blow, "square": points.SQUARE, "hard_square": points.HARD_SQUARE,
                   "open_ground": points.OPEN_GROUND, "step_clear": points.STEP_CLEAR,
                   "close_in": fight_perks.step_price(simulation_state, combat, points.CLOSE_IN)},
        "reach": shot_range(simulation_state) if shoots else melee_reach(weapon),
        "shoots": shoots,
        "ammunition": ammunition_view(simulation_state, combat),
        "off_grid": combat.get("off_grid") is True,
        "hostile_actor_ids": sorted(
            str(actor_id) for actor_id, row in participants.items()
            if isinstance(row, Mapping) and row.get("side") == "enemy" and int(row.get("hp") or 0) > 0
        ),
        # Who of the fight is on the hero's side, by the fight's own word, and the foes whose hand gets to the hero
        # (fight-tactics.md, 15): the screen works out neither.
        "ally_actor_ids": [actor_id for actor_id in for_the_hero(combat) if actor_id != "player"],
        "beside": [foe for foe in living_enemy_ids(dict(combat)) if gets_to(combat, foe, "player")],
        # Who was called into the fight, by whom: their mark on the map (fight-tactics.md, 12).
        "called": {
            str(actor_id): hero if row["summoned_by"] == "player" else str(row["summoned_by"])
            for actor_id, row in participants.items() if isinstance(row, Mapping) and row.get("summoned_by")
        },
        "locked": _locked(participants),  # be off them by then
        "ground": _ground(combat),
        "walks": _walks(combat, hero),
        # The fight's foes by name: their ids are the fight's own ("enemy:creature-echo-wolf:1").
        "actor_names": {**names, **{
            str(actor_id): str(row["name"]) for actor_id, row in participants.items()
            if isinstance(row, Mapping) and actor_id != "player" and row.get("name")
        }},
    }


def evaluate_cover(
    definition: GridMapDefinition,
    snapshot: CampaignMapInstanceSnapshot,
    *,
    attacker_id: str,
    target_id: str,
    policy: TacticalSpatialPolicy | None = None,
) -> CoverAssessment:
    """How well the target is covered from the attacker: blocked (no line of sight), full, half, or none."""
    attacker_cells = actor_footprint_cells(snapshot.actor(attacker_id))
    target_cells = actor_footprint_cells(snapshot.actor(target_id))
    exposed = tuple(
        cell for cell in target_cells
        if any(has_line_of_sight(definition, source, cell, snapshot=snapshot) for source in attacker_cells)
    )
    if not exposed:
        return CoverAssessment(attacker_id=attacker_id, target_id=target_id, level="blocked", defense_bonus=0,
                               exposed_target_cells=(), line_of_sight=False)
    level, bonus, cover_cells = cover_between(definition, snapshot, attacker_cells, target_cells, policy=policy)
    return CoverAssessment(attacker_id=attacker_id, target_id=target_id, level=level, defense_bonus=bonus,
                           cover_cells=cover_cells, exposed_target_cells=exposed, line_of_sight=True)


def cover_between(
    definition: GridMapDefinition,
    snapshot: CampaignMapInstanceSnapshot,
    attacker_cells: tuple[GridPoint, ...],
    target_cells: tuple[GridPoint, ...],
    *,
    policy: TacticalSpatialPolicy | None = None,
) -> tuple[CoverLevel, int, tuple[GridPoint, ...]]:
    """What stands before a body that is seen: how much cover it gives, what that adds to its defence, and its squares.
    Fighters give none (fight-tactics.md, 10)."""
    rules = policy or TacticalSpatialPolicy()
    dx, dy = _direction_toward(attacker_cells, target_cells)
    cover_cells = tuple(sorted({cell for x, y in target_cells if _gives_cover(definition, snapshot, cell := (x + dx, y + dy))},
                               key=lambda cell: (cell[1], cell[0])))
    if not cover_cells:
        return "none", 0, ()
    if len(cover_cells) >= len(target_cells):
        return "full", rules.full_cover_bonus, cover_cells
    return "half", rules.half_cover_bonus, cover_cells


def _gives_cover(definition: GridMapDefinition, snapshot: CampaignMapInstanceSnapshot, cell: GridPoint) -> bool:
    """Whether what lies on a square hides who stands behind it: anything nobody walks over but water and a drop."""
    if not _inside(definition, cell):
        return False
    rule = effective_terrain_rule(definition, snapshot, cell)
    return not rule.walkable and ground_code(rule) not in {WATER, DROP}


def footprint_distance(left: GridActorPlacement, right: GridActorPlacement) -> int:
    """Squares between two actors' footprints, diagonals counting one."""
    return min(max(abs(a[0] - b[0]), abs(a[1] - b[1]))
               for a in actor_footprint_cells(left) for b in actor_footprint_cells(right))


def _direction_toward(attacker_cells: tuple[GridPoint, ...], target_cells: tuple[GridPoint, ...]) -> GridPoint:
    attacker_x = sum(cell[0] for cell in attacker_cells) / len(attacker_cells)
    attacker_y = sum(cell[1] for cell in attacker_cells) / len(attacker_cells)
    target_x = sum(cell[0] for cell in target_cells) / len(target_cells)
    target_y = sum(cell[1] for cell in target_cells) / len(target_cells)
    dx, dy = _sign(attacker_x - target_x), _sign(attacker_y - target_y)
    if abs(attacker_x - target_x) > abs(attacker_y - target_y):
        dy = 0
    elif abs(attacker_y - target_y) > abs(attacker_x - target_x):
        dx = 0
    return dx, dy


def _sign(value: float) -> int:
    return 1 if value > 0 else -1 if value < 0 else 0


def _inside(definition: GridMapDefinition, cell: GridPoint) -> bool:
    return 0 <= cell[0] < definition.width and 0 <= cell[1] < definition.height


def _fighters(combat_state: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    """Everybody in the fight but the hero, whose square is the map's own."""
    if combat_state.get("active") is not True or not isinstance(combat_state.get("participants"), Mapping):
        return {}
    return {str(actor_id): row for actor_id, row in combat_state["participants"].items()
            if isinstance(row, Mapping) and actor_id != "player"}


def fighters_on_grid(snapshot: CampaignMapInstanceSnapshot, combat_state: Mapping[str, Any]) -> CampaignMapInstanceSnapshot:
    """The map as the fight sees it: everybody still in it standing where the fight put them, companions and foes alike
    (fight-tactics.md, 3), over as many squares as they are big (section 9). The fight owns where they stand
    (``combat_state.participants[*].cell``), so this is never stored on the map."""
    on_map = {actor.actor_id for actor in snapshot.actors}
    standing = tuple(
        GridActorPlacement(actor_id=actor_id, cell=(int(row["cell"][0]), int(row["cell"][1])),
                           footprint_width=distance.size_now(row), footprint_height=distance.size_now(row))
        for actor_id, row in sorted(_fighters(combat_state).items())
        if isinstance(row.get("cell"), (list, tuple)) and len(row["cell"]) == 2 and actor_id not in on_map
        and int(row.get("hp") or 0) > 0 and str(row.get("status") or "active") == "active"
    )
    return snapshot.model_copy(update={"actors": (*snapshot.actors, *standing)}) if standing else snapshot


def in_the_fight_on_grid(simulation_state: Mapping[str, Any]) -> set[str]:
    """Whoever takes part in a fight on the map: none of the place's people while it lasts, down or fled too."""
    combat = _sections.combat_state_of(simulation_state)
    return set(_fighters(combat)) if isinstance(combat, Mapping) and combat.get("on_grid") is True else set()


def people_on_grid(definition: GridMapDefinition, snapshot: CampaignMapInstanceSnapshot,
                   simulation_state: Mapping[str, Any],
                   runtime_state: Mapping[str, Any] | None = None) -> CampaignMapInstanceSnapshot:
    """The map as its place's people stand on it: who is here now (the routines' presence, ``present_npc_state``),
    each on an open square away from the map's edge (its ways out), picked from the map and their id so that they
    keep it between reads, the next open one when it is taken. Who is here is the routines', so it is never stored
    on the map (combat.md). A drawn room's grid places them by the room's own rule, as its drawing shows them, and
    outside a fight puts the hero beside the one they talk to (``runtime_state``; maps.md, "One layout")."""
    from app.apps.rpg.foundation.core.determinism import stable_sub_index

    if definition.metadata.get("drawn_from"):
        from app.apps.rpg.world.map_people import people_on_drawn_grid

        return people_on_drawn_grid(definition, snapshot, simulation_state, runtime_state,
                                    hero_id=hero_on_map(snapshot.campaign_id))
    presence = _sections.present_npc_state_of(simulation_state)
    presence = presence if isinstance(presence, Mapping) else {}
    if str(presence.get("location_id") or "") != snapshot.location_id:
        return snapshot
    on_map = {actor.actor_id for actor in snapshot.actors} | in_the_fight_on_grid(simulation_state)
    people = [str(npc_id) for npc_id in presence.get("present_npc_ids") or () if str(npc_id) and str(npc_id) not in on_map]
    squares = [(x, y) for y in range(1, definition.height - 1) for x in range(1, definition.width - 1)
               if effective_is_walkable(definition, snapshot, (x, y))]
    if not people or not squares:
        return snapshot
    taken = {cell for actor in snapshot.actors for cell in actor_footprint_cells(actor)}
    placed: list[GridActorPlacement] = []
    for npc_id in sorted(dict.fromkeys(people)):
        start = stable_sub_index({"map": definition.map_id, "person": npc_id}) % len(squares)
        cell = next((square for square in (*squares[start:], *squares[:start]) if square not in taken), None)
        if cell is None:
            break
        taken.add(cell)
        placed.append(GridActorPlacement(actor_id=npc_id, cell=cell))
    return snapshot.model_copy(update={"actors": (*snapshot.actors, *placed)}) if placed else snapshot


__all__ = [
    "COVER",
    "CoverAssessment",
    "CoverLevel",
    "TacticalSpatialError",
    "TacticalSpatialPolicy",
    "evaluate_cover",
    "fighters_on_grid",
    "in_the_fight_on_grid",
    "people_on_grid",
    "footprint_distance",
    "grid_turn_summary",
    "hero_on_map",
]

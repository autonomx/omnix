"""Transactional observer knowledge and safe map projection services."""
from __future__ import annotations

from typing import Any

from app.security.tenant_context import current_tenant
from app.persistence.unit_of_work import unit_of_work

from app.apps.rpg.rules.combat import aims, fight_perks
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.world.map_actor_footprints import actor_footprint_cells
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
from app.apps.rpg.world.map_people import who_is_here
from app.apps.rpg.world.tactical_field import field_of
from app.apps.rpg.world.tactical_spatial import fighters_on_grid, grid_turn_summary, people_on_grid
from app.apps.rpg.world.map_observer_runtime import (
    ObserverMapKnowledge,
    ObserverPerceptionPolicy,
    observe_map,
    perception_for,
    project_observer_knowledge,
)


def _knowledge_model(row: dict[str, Any]) -> ObserverMapKnowledge:
    return ObserverMapKnowledge.model_validate(
        {
            "campaign_id": row["campaign_id"],
            "map_instance_id": row["map_instance_id"],
            "observer_actor_id": row["observer_actor_id"],
            "knowledge_revision": row["knowledge_revision"],
            "observation_sequence": row["observation_sequence"],
            "observed_map_state_revision": row["observed_map_state_revision"],
            "policy": row["policy"],
            "visible_cells": row["visible_cells"],
            "known_cells": row["known_cells"],
            "detected_actor_ids": row["detected_actor_ids"],
            "known_portal_ids": row["known_portal_ids"],
            "known_spawn_point_ids": row["known_spawn_point_ids"],
            "known_zone_ids": row["known_zone_ids"],
        }
    )


def _load_map(
    work: Any,
    context: Any,
    map_instance_id: str,
    *,
    for_update: bool = False,
) -> tuple[CampaignMapInstanceSnapshot, GridMapDefinition]:
    instance = work.map_instances.get_instance(
        context,
        map_instance_id,
        for_update=for_update,
    )
    if instance is None:
        raise KeyError(f"map_instance_not_found:{map_instance_id}")
    definition_row = work.map_instances.get_definition(
        context,
        str(instance["map_id"]),
        int(instance["definition_revision"]),
    )
    if definition_row is None:
        raise KeyError(
            f"map_definition_not_found:{instance['map_id']}:"
            f"{instance['definition_revision']}"
        )
    return (
        CampaignMapInstanceSnapshot.model_validate(instance["snapshot"]),
        GridMapDefinition.model_validate(definition_row["document"]),
    )


def _campaign_turn(work: Any, context: Any, campaign_id: str,
                   observer_actor_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The campaign revision a tactical command must name and the observer's tactical turn (read-only), and the
    campaign as it stands (its fight, who is where, whom the hero talks to, what they can do)."""
    campaign = work.rpg.get_campaign(context, campaign_id)
    if campaign is None:
        return {"campaign_revision": None, "tactical": {"combat_active": False}}, {}
    state = dict(campaign.get("state") or {})
    return {
        "campaign_revision": int(campaign["revision"]),
        "tactical": grid_turn_summary(dict(state.get("simulation_state") or {}), campaign_id, observer_actor_id),
    }, state


def _with_foes(projection: dict[str, Any], definition: GridMapDefinition, snapshot: CampaignMapInstanceSnapshot,
               simulation: dict[str, Any], runtime: dict[str, Any] | None = None) -> dict[str, Any]:
    """The projection with the fight's foes and the place's people standing in any square the observer sees (the fight
    keeps where its foes stand, and the routines who is here: not the map); in a drawn room, the map's own actors
    where its rule shows them (the hero beside the one they talk to, maps.md "One layout")."""
    combat = raw_combat if isinstance(raw_combat := simulation.get("combat_state"), dict) else {}
    visible = {tuple(cell) for cell in projection.get("visible_cells") or ()}
    shown = {str(actor.get("actor_id")) for actor in projection.get("actors") or ()}
    on_map = {actor.actor_id for actor in snapshot.actors}
    standing = people_on_grid(definition, fighters_on_grid(snapshot, combat), simulation, runtime)
    cells = {actor.actor_id: list(actor.cell) for actor in standing.actors if actor.actor_id in on_map}
    own = [{**actor, "cell": cells.get(str(actor.get("actor_id")), actor.get("cell"))} if isinstance(actor, dict)
           else actor for actor in projection.get("actors") or ()]
    others = [actor.model_dump(mode="json") for actor in standing.actors
              if actor.actor_id not in on_map and actor.actor_id not in shown and not visible.isdisjoint(actor_footprint_cells(actor))]
    return ({**projection, "actors": [*own, *others]} if others or own != list(projection.get("actors") or ())
            else projection)


def _walks_seen(walks: list[dict[str, Any]], shown: dict[str, Any], visible: set[tuple[int, ...]]) -> list[dict[str, Any]]:
    """Of the ways walked, what the observer may see: only of who they see now, and only the squares in their sight,
    back from where the walk ended (somebody who came out of the dark is seen from there)."""
    seen = {str(actor.get("actor_id")) for actor in shown.get("actors") or () if isinstance(actor, dict)}
    rows = []
    for walk in walks:
        start = next((n + 1 for n in range(len(walk["path"]) - 1, -1, -1) if tuple(walk["path"][n]) not in visible), 0)
        if walk["actor_id"] in seen and len(walk["path"]) - start > 1:
            rows.append({**walk, "path": walk["path"][start:]})
    return rows


def _shown(turn: dict[str, Any], projection: dict[str, Any], definition: GridMapDefinition,
           snapshot: CampaignMapInstanceSnapshot, state: dict[str, Any], aiming: str = "") -> dict[str, Any]:
    """The turn and the projection as the grid shows them: on the hero's turn in a fight on this map, with the squares
    and the foes their points get to and the party to be ordered (``TacticalField.choices``), of those the hero has
    seen, and their powers to aim; ``aiming``: with where that one of them may go (fight-tactics.md, 15)."""
    simulation, runtime = dict(state.get("simulation_state") or {}), dict(state.get("runtime_state") or {})
    shown = _with_foes(projection, definition, snapshot, simulation, runtime)
    tactical = turn["tactical"]
    visible = {tuple(cell) for cell in projection.get("visible_cells") or ()}
    if tactical.get("locked"):  # of what somebody gathers, the squares the hero sees
        seen = [{**power, "cells": [cell for cell in power["cells"] if tuple(cell) in visible]}
                for power in tactical["locked"]]
        tactical = {**tactical, "locked": [power for power in seen if power["cells"]]}
        turn = {**turn, "tactical": tactical}
    if tactical.get("ground"):  # and of what lies there
        lying = [{**row, "cells": [cell for cell in row["cells"] if tuple(cell) in visible]} for row in tactical["ground"]]
        tactical = {**tactical, "ground": [row for row in lying if row["cells"]]}
        turn = {**turn, "tactical": tactical}
    shown = {**shown, "people": who_is_here(simulation, hero_location(simulation))}
    if tactical.get("walks"):
        tactical = {**tactical, "walks": _walks_seen(tactical["walks"], shown, visible)}
        turn = {**turn, "tactical": tactical}
    if tactical.get("your_turn") and not tactical["off_grid"]:
        combat = simulation["combat_state"]
        known = visible | {tuple(cell) for cell in projection.get("known_cells") or ()}
        ground = field_of(definition, snapshot, simulation, combat, runtime, known=known)
        if ground is not None:
            choices = ground.choices(combat, most=tactical["points_left"], blow=tactical["prices"]["blow"],
                                     reach=tactical["reach"], shoots=tactical["shoots"], seen=visible, known=known,
                                     simulation=simulation, free=fight_perks.free_steps(simulation, combat))
            turn = {**turn, "tactical": {**tactical, **choices, **aims.on_the_grid(state, ground, visible, aiming)}}
    return {**turn, "projection": shown}


def observe_campaign_map(
    map_instance_id: str,
    *,
    observer_actor_id: str,
    policy: ObserverPerceptionPolicy | None = None,
    expected_knowledge_revision: int | None = None,
    aiming: str = "",
    database: Any | None = None,
) -> dict[str, Any]:
    """The map as the observer sees it now, and their turn on it; ``aiming``: a power of theirs the grid is aiming."""
    context = current_tenant()
    with unit_of_work(database) as work:
        snapshot, definition = _load_map(
            work,
            context,
            map_instance_id,
            for_update=True,
        )
        turn, state = _campaign_turn(work, context, snapshot.campaign_id, observer_actor_id)
        previous_row = work.observers.get_knowledge(
            context,
            campaign_id=snapshot.campaign_id,
            map_instance_id=map_instance_id,
            observer_actor_id=observer_actor_id,
            for_update=True,
        )
        previous = _knowledge_model(previous_row) if previous_row is not None else None
        expected = previous.knowledge_revision if previous is not None else 0
        if expected_knowledge_revision is not None and int(
            expected_knowledge_revision
        ) != expected:
            raise ValueError(
                "observer_knowledge_revision_conflict:"
                f"{map_instance_id}:{observer_actor_id}:"
                f"{expected_knowledge_revision}:{expected}"
            )
        perception = policy or perception_for(definition, previous)
        if (
            previous is not None
            and previous.observed_map_state_revision == snapshot.map_state_revision
            and previous.policy == perception
        ):
            work.rollback()
            return {
                "ok": True,
                **_shown(turn, project_observer_knowledge(definition, snapshot, previous), definition, snapshot,
                         state, aiming),
                "status": "current",
                "reused": True,
                "knowledge": previous.model_dump(mode="json"),
                "event": None,
            }
        knowledge, event = observe_map(
            definition,
            snapshot,
            observer_actor_id=observer_actor_id,
            previous=previous,
            policy=perception,
        )
        stored = work.observers.put_observation(
            context,
            knowledge=knowledge,
            event=event,
            expected_knowledge_revision=expected,
        )
        work.commit()
    stored_knowledge = _knowledge_model(stored)
    return {
        "ok": True,
        **_shown(turn, project_observer_knowledge(definition, snapshot, stored_knowledge), definition, snapshot,
                 state, aiming),
        "status": "observed",
        "reused": False,
        "knowledge": stored_knowledge.model_dump(mode="json"),
        "event": event.model_dump(mode="json"),
    }


def load_campaign_observer_projection(
    map_instance_id: str,
    *,
    observer_actor_id: str,
    database: Any | None = None,
) -> dict[str, Any]:
    context = current_tenant()
    with unit_of_work(database) as work:
        snapshot, definition = _load_map(work, context, map_instance_id)
        turn, state = _campaign_turn(work, context, snapshot.campaign_id, observer_actor_id)
        row = work.observers.get_knowledge(
            context,
            campaign_id=snapshot.campaign_id,
            map_instance_id=map_instance_id,
            observer_actor_id=observer_actor_id,
        )
        events = work.observers.list_events(
            context,
            campaign_id=snapshot.campaign_id,
            map_instance_id=map_instance_id,
            observer_actor_id=observer_actor_id,
            limit=20,
        )
        work.rollback()
    if row is None:
        raise KeyError(
            f"observer_knowledge_not_found:{map_instance_id}:{observer_actor_id}"
        )
    knowledge = _knowledge_model(row)
    return {
        "ok": True,
        **_shown(turn, project_observer_knowledge(definition, snapshot, knowledge), definition, snapshot, state),
        "stale": knowledge.observed_map_state_revision != snapshot.map_state_revision,
        "knowledge": knowledge.model_dump(mode="json"),
        "recent_events": events,
    }

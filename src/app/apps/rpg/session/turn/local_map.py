"""The local map a turn leaves the hero on, and where a fight's foes stand on it (RQ-7.7; docs/rpg/design/combat.md).

A place the world draws a grid for has one map instance per campaign, made the first time the hero arrives (the hero
at the map's arrival square) and kept after: the play screen's grid follows the hero there. A fight on that map puts
its foes on it (``world/tactical_field.TacticalField.enter``): a foe beside the hero on a square beside them, any other
where it can't walk up and strike at once. From then on each moves by the fight's own turns. Where the foes stand is the
fight's own; a new
map instance is written in the turn's transaction, with the turn.

A place whose drawn map is a room has one layout (maps.md, "One layout"; roadmap §7 Q-63 to Q-66): its grid is made
from the drawing as it stands when the turn reads it (the design when ready, else the role's plan) and stored with the
turn as the campaign's own, so replay reads the stored grid, never the design. When the drawing changes, the grid
follows at the next turn there outside a fight, as a new revision with its own instance, the hero on the same square
or the nearest open one. A fight finishes on the layout it began on, and one that begins while the hero talks to
someone starts with the hero beside them, where the room showed them.
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import CombatAdvanced, LocalMapEntered, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.foundation.state import access as _sections

logger = logging.getLogger(__name__)


def _location_map_id(simulation: Mapping[str, Any], location_id: str) -> str:
    locations = _d(_sections.world_model_of(simulation)).get("locations")
    if isinstance(locations, Mapping):
        return _s(_d(locations.get(location_id)).get("map_id"))
    if isinstance(locations, list):
        return next((_s(_d(row).get("map_id")) for row in locations if _s(_d(row).get("location_id")) == location_id), "")
    return ""


def map_instance_id_for(session_id: str, map_id: str, revision: int = 1) -> str:
    """A campaign's instance of a map (the opening's is made the same way, ``published_launch``); a drawn room's grid
    has one for each revision of its layout."""
    return f"{session_id}:map:{map_id}:{revision}"


def _new_instance(session_id: str, location_id: str, map_id: str) -> tuple[Any, Any] | None:
    """The map's definition and a first visit's snapshot of it (the hero at its arrival square), or ``None`` when the
    world draws no grid for the place yet."""
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        stored = work.map_instances.latest_definition(current_tenant(), map_id)
        work.rollback()
    if stored is None:
        return None
    definition = GridMapDefinition.model_validate(stored["document"])
    return _arrived(session_id, location_id, definition, map_instance_id_for(session_id, map_id))


def _arrived(session_id: str, location_id: str, definition: Any, map_instance_id: str,
             cell: tuple[int, int] | None = None) -> tuple[Any, Any] | None:
    """A new instance of ``definition`` with the hero on ``cell`` (else the map's arrival square)."""
    from app.apps.rpg.world.map_grid_contracts import GridActorPlacement
    from app.apps.rpg.world.map_instance_runtime import MapMovementError, arrival_cell, create_map_instance_snapshot
    from app.apps.rpg.world.tactical_spatial import hero_on_map

    try:
        arrival = cell or arrival_cell(definition)
    except MapMovementError:  # a map with no square to arrive on is no map to stand on
        return None
    snapshot = create_map_instance_snapshot(
        map_instance_id=map_instance_id, campaign_id=session_id, location_id=location_id, definition=definition,
        actors=(GridActorPlacement(actor_id=hero_on_map(session_id), cell=arrival),))
    return definition, snapshot


def _existing(session_id: str, map_instance_id: str) -> tuple[Any, Any] | None:
    from app.apps.rpg.session.turn.tactical import map_for_turn

    try:
        return map_for_turn(map_instance_id, campaign_id=session_id)
    except KeyError:
        return None


def as_left(session_id: str, map_instance_id: str, written: Sequence[Mapping[str, Any]] = ()) -> tuple[Any, Any] | None:
    """A map's definition and snapshot as the turn under way leaves them: ``written`` holds what it has still to commit
    (the instances it made, then the map's events, in their order); with nothing of this map's, as stored."""
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
    from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    rows = [row for row in written if _s(row.get("map_instance_id")) == map_instance_id and row.get("snapshot")]
    if not rows:
        return _existing(session_id, map_instance_id)
    snapshot = CampaignMapInstanceSnapshot.model_validate(rows[-1]["snapshot"])
    definition = next((row["definition"] for row in rows if row.get("definition")), None)
    if definition is not None:
        return GridMapDefinition.model_validate(definition), snapshot
    stored = _existing(session_id, map_instance_id)
    if stored is not None:
        return stored[0], snapshot
    with unit_of_work() as work:  # an instance this turn made of a map already drawn
        latest = work.map_instances.latest_definition(current_tenant(), snapshot.map_id)
        work.rollback()
    return (GridMapDefinition.model_validate(latest["document"]), snapshot) if latest is not None else None


# --- a drawn room's grid ---------------------------------------------------------------------------------------------

def _drawn_grid(session_id: str, document: Mapping[str, Any], location_id: str) -> Any:
    """The grid of the drawn room ``location_id`` is in, as its drawing stands (revision 1, numbered when stored), or
    ``None`` where the place's drawn map is no room (the launch makes an opening's the same way)."""
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import drawn_grid

    return drawn_grid(session_id, document, location_id)


def _nearest_open(definition: Any, cell: tuple[int, int]) -> tuple[int, int] | None:
    """``cell`` when it is open on ``definition``, else the open square nearest it."""
    open_cells = [(x, y) for y in range(definition.height) for x in range(definition.width)
                  if definition.is_walkable((x, y))]
    return min(open_cells, key=lambda square: (max(abs(square[0] - cell[0]), abs(square[1] - cell[1])),
                                               abs(square[0] - cell[0]) + abs(square[1] - cell[1]),
                                               square[1], square[0]), default=None)


def _made(definition: Any, snapshot: Any, *, store_definition: bool) -> dict[str, Any]:
    """A new instance for the turn's commit, with its definition when the grid is new (the campaign's own)."""
    made = {"map_instance_id": snapshot.map_instance_id, "campaign_id": snapshot.campaign_id,
            "location_id": snapshot.location_id, "map_id": snapshot.map_id,
            "definition_revision": snapshot.definition_revision, "definition_hash": snapshot.definition_hash,
            "snapshot": snapshot.model_dump(mode="json")}
    return {**made, "definition": definition.model_dump(mode="json")} if store_definition else made


def _drawn_arrival(session_id: str, here: str, drawn: Any,
                   current: str) -> tuple[str, tuple[Any, Any] | None, dict[str, Any] | None]:
    """The instance of a drawn room's grid the hero stands on after this turn: the campaign's newest when its layout
    is the drawing's, else a new revision of it (the hero carried over from the older one, on the same square or the
    nearest open one). The target, its definition and snapshot when read or made, and what the commit writes."""
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, with_grid_definition_hashes
    from app.apps.rpg.world.map_interior_grid import same_layout
    from app.apps.rpg.world.tactical_spatial import hero_on_map
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        stored = work.map_instances.latest_definition(current_tenant(), drawn.map_id)
        work.rollback()
    latest = GridMapDefinition.model_validate(stored["document"]) if stored is not None else None
    if latest is not None and same_layout(latest, drawn):
        target = map_instance_id_for(session_id, drawn.map_id, latest.definition_revision)
        if target == current:
            return target, None, None
        existing = _existing(session_id, target)
        if existing is not None:
            return target, existing, None
        made = _arrived(session_id, here, latest, target)
        return (target, made, _made(*made, store_definition=False)) if made is not None else (current, None, None)
    revision = latest.definition_revision + 1 if latest is not None else 1
    grid = with_grid_definition_hashes(drawn.model_copy(update={"definition_revision": revision}))
    target = map_instance_id_for(session_id, grid.map_id, revision)
    cell = None
    if current.startswith(f"{session_id}:map:{grid.map_id}:"):  # the older layout: the hero's square on it
        before = _existing(session_id, current)
        hero = next((actor for actor in before[1].actors if actor.actor_id == hero_on_map(session_id)), None) \
            if before is not None else None
        cell = _nearest_open(grid, hero.cell) if hero is not None else None
    made = _arrived(session_id, here, grid, target, cell)
    return (target, made, _made(*made, store_definition=True)) if made is not None else (current, None, None)


def _beside_the_talk(definition: Any, snapshot: Any, document: Mapping[str, Any], session_id: str, turn_key: str,
                     *, made_now: bool, why: str = "talk") -> tuple[Any, dict[str, Any] | None]:
    """The hero walks up to the one they talk to in a drawn room and stands beside them, where the room shows them
    (maps.md "One layout"), and a fight that begins mid-talk starts there (Q-66, ``why="talk-to-fight"``): the
    snapshot with the hero there, and the move as the map's event (none for an instance this turn makes: it is made
    with the hero there). The grid's square is the hero's, so what they see is seen from beside the one they talk to."""
    from app.apps.rpg.world.map_instance_runtime import MoveActorCommand, reduce_map_event, resolve_move_command
    from app.apps.rpg.world.map_people import people_on_drawn_grid
    from app.apps.rpg.world.tactical_spatial import hero_on_map

    hero_id = hero_on_map(session_id)
    simulation = _d(_sections.simulation_state_of(document))
    shown = people_on_drawn_grid(definition, snapshot, simulation, _d(_sections.runtime_state_of(document)),
                                 hero_id=hero_id, fight=False)
    to = next((actor.cell for actor in shown.actors if actor.actor_id == hero_id), None)
    at = next((actor.cell for actor in snapshot.actors if actor.actor_id == hero_id), None)
    if to is None or at is None or to == at:
        return snapshot, None
    if made_now:
        made = _arrived(snapshot.campaign_id, snapshot.location_id, definition, snapshot.map_instance_id, to)
        return (made[1] if made is not None else snapshot), None
    try:
        event, _ = resolve_move_command(definition, snapshot, MoveActorCommand(
            # with the map's own count: a turn number comes round again after a rewind (rewind.md)
            command_id=f"{why}:{turn_key}:{snapshot.applied_event_sequence + 1}", actor_id=hero_id, destination=to,
            expected_map_state_revision=snapshot.map_state_revision))
    except ValueError:  # no way there: the hero stays (and a fight starts) where they stand
        return snapshot, None
    moved = reduce_map_event(snapshot, event)
    return moved, {"map_instance_id": snapshot.map_instance_id, "command_id": event.command_id,
                   "event_id": event.event_id, "event_type": event.event_type,
                   "event_sequence": event.event_sequence, "revision_before": event.map_state_revision_before,
                   "revision_after": event.map_state_revision_after, "event": event.model_dump(mode="json"),
                   "snapshot": moved.model_dump(mode="json")}


def _people_turned_foes(definition: Any, snapshot: Any, document: Mapping[str, Any], combat: Mapping[str, Any],
                        session_id: str) -> dict[str, Any]:
    """A fight beginning in a drawn room against someone standing in it: they start on the square they stood on
    (the room's rule, as the hero saw them), not on the first square beside the hero."""
    from app.apps.rpg.world.map_people import people_on_drawn_grid
    from app.apps.rpg.world.tactical_spatial import hero_on_map

    simulation = _d(_sections.simulation_state_of(document))
    shown = people_on_drawn_grid(definition, snapshot, simulation, _d(_sections.runtime_state_of(document)),
                                 hero_id=hero_on_map(session_id), fight=False)
    standing = {actor.actor_id: list(actor.cell) for actor in shown.actors}
    participants = {str(key): dict(row) for key, row in _d(combat.get("participants")).items()}
    turned = {key: {**row, "cell": standing[key]} for key, row in participants.items()
              if row.get("side") == "enemy" and key in standing and not isinstance(row.get("cell"), list)}
    return {**combat, "on_grid": True, "participants": {**participants, **turned}} if turned else dict(combat)


def _struck_by_hand(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> str:
    """The foe the hero's blow by hand opened the fight on; "" for a shot, an ability or no blow."""
    from app.apps.rpg.rules.combat.distance import hero_weapon, ranged_item

    if ranged_item(hero_weapon(simulation)) or combat.get("thrown"):  # shot at, or the last thing in hand thrown
        return ""
    first = next((row for row in map(_d, _l(combat.get("combat_log"))) if _s(row.get("actor_id")) == "player"
                  and _s(row.get("kind")) in {"attack", "ability"}), {})
    return _s(first.get("target_id")) if _s(first.get("kind")) == "attack" else ""


_PREPARE = None  # the arrival's reads, run while travel resolves (EV-7)
_PREPARED: dict[tuple[str, str], Any] = {}
_PREPARED_KEPT = 64
_PREPARED_LOCK = threading.Lock()
PREPARED_WAIT_SECONDS = 3.0


def prepare_arrival(session_id: str, document: Mapping[str, Any], location_id: str) -> None:
    """Start reading the destination's local map (the campaign's instance of it, else its definition) beside the
    travel rule, so the turn finds it read when the hero arrives (evolution roadmap EV-7). Only reads: what the turn
    then does with them is unchanged, and a journey that stops short leaves them unused. A drawn room's own drawing
    is read instead (so the turn finds it drawn)."""
    import contextvars
    from concurrent.futures import ThreadPoolExecutor

    global _PREPARE
    map_id = _location_map_id(_d(_sections.simulation_state_of(document)), location_id) if location_id else ""
    if not session_id or not map_id:
        return
    target = map_instance_id_for(session_id, map_id)
    if target == _s(_d(document.get("state")).get("current_map_instance_id")):
        return
    context = contextvars.copy_context()  # the turn's tenant
    with _PREPARED_LOCK:
        if _PREPARE is None:
            _PREPARE = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rpg-arrival")
        for key in [key for key in _PREPARED if key[0] == session_id]:  # one journey's reads a campaign: this turn's
            _PREPARED.pop(key, None)
        _PREPARED[(session_id, target)] = _PREPARE.submit(context.run, _read_arrival, session_id, document,
                                                          location_id, map_id, target)
        while len(_PREPARED) > _PREPARED_KEPT:
            _PREPARED.pop(next(iter(_PREPARED)), None)


def _read_arrival(session_id: str, document: Mapping[str, Any], location_id: str, map_id: str,
                  target: str) -> tuple[str, Any]:
    if _drawn_grid(session_id, document, location_id) is not None:  # a drawn room: its drawing is what is read
        return "drawn", None
    existing = _existing(session_id, target)
    return ("existing", existing) if existing is not None else ("new", _new_instance(session_id, location_id, map_id))


def _prepared(session_id: str, target: str) -> tuple[str, Any] | None:
    with _PREPARED_LOCK:
        future = _PREPARED.pop((session_id, target), None)
    if future is None:
        return None
    try:
        ready = future.result(timeout=PREPARED_WAIT_SECONDS)
    except Exception:  # read it again, as without preparation
        logger.warning("rpg_arrival_prepare_failed session=%s target=%s", session_id, target, exc_info=True)
        return None
    return ready if ready[0] != "drawn" else None


def _drawn_grid_or_none(session_id: str, document: Mapping[str, Any], location_id: str) -> Any:
    try:
        return _drawn_grid(session_id, document, location_id)
    except Exception:  # a room that cannot be drawn leaves the place the grid it had
        logger.warning("rpg_drawn_grid_failed session=%s location=%s", session_id, location_id, exc_info=True)
        return None


def on_the_local_map(
    session_id: str,
    document: Mapping[str, Any],
    *,
    moved: bool,
    pending_map_event: Mapping[str, Any] | None = None,
    turn_key: str = "",
) -> tuple[list[StateChange], list[dict[str, Any]], list[dict[str, Any]]]:
    """The changes that put the campaign on the hero's local map and its foes on the grid, the map instances the turn
    makes (to write with it) and the map's own events (the hero placed for a fight, Q-66). ``moved``: the hero changed
    place this turn; ``pending_map_event``: the hero's walk this turn, not yet written."""
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
    from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
    from app.apps.rpg.rules.combat.distance import hero_weapon, in_reach, melee_reach, on_the_grid
    from app.apps.rpg.rules.combat.foe_powers import laid
    from app.apps.rpg.rules.combat.others import member_role_of
    from app.apps.rpg.world.tactical_field import field_of

    simulation = _d(_sections.simulation_state_of(document))
    if not _d(_sections.world_model_of(simulation)).get("locations"):
        return [], [], []  # a campaign of no published world has no local maps
    here = routines.hero_location(simulation)
    current = _s(_d(document.get("state")).get("current_map_instance_id"))
    combat = _d(_sections.combat_state_of(simulation))
    fighting = combat.get("active") is True
    begins = fighting and combat.get("on_grid") is not True and not combat.get("off_grid")  # not on the grid yet
    changes: list[StateChange] = []
    created: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    loaded: tuple[Any, Any] | None = None
    under_way = fighting and not begins and bool(current) and not moved
    drawn = None if under_way else _drawn_grid_or_none(session_id, document, here)
    if under_way:
        pass  # a fight finishes on the layout it began on (Q-65)
    elif drawn is not None:
        target, loaded, made = _drawn_arrival(session_id, here, drawn, current)
        if made is not None:
            created.append(made)
        if target != current:
            changes.append(LocalMapEntered(map_instance_id=target))
            current = target
    else:
        map_id = _location_map_id(simulation, here)
        target = map_instance_id_for(session_id, map_id) if map_id else ""
        if target and target != current:
            ready = _prepared(session_id, target)  # read while travel resolved (EV-7), else read now
            kind, read = ready if ready is not None else ("existing", _existing(session_id, target))
            loaded = read if kind == "existing" else None
            fresh = read if kind == "new" else None
            if loaded is None and (fresh := fresh or _new_instance(session_id, here, map_id)) is not None:
                loaded = fresh
                created.append(_made(*fresh, store_definition=False))
            if loaded is not None:
                changes.append(LocalMapEntered(map_instance_id=target))
                current = target
        elif not target and current and moved:
            changes.append(LocalMapEntered(map_instance_id=""))  # a place with no grid: no other place's grid either
            current = ""

    def walk_up(definition: Any, snapshot: Any, why: str) -> Any:
        made_now = bool(created) and created[-1]["map_instance_id"] == snapshot.map_instance_id
        snapshot, event = _beside_the_talk(definition, snapshot, document, session_id, turn_key, made_now=made_now,
                                           why=why)
        if made_now:
            created[-1] = {**created[-1], "snapshot": snapshot.model_dump(mode="json")}
        elif event is not None:
            events.append(event)
        return snapshot

    def up_to_the_one_struck(ground: Any, snapshot: Any, standing: dict[str, Any]) -> Any:
        """The hero opened the fight with a blow by hand at someone across the room: they went up to them for it."""
        from app.apps.rpg.session.turn.fighting import way_event

        struck, reach = _struck_by_hand(simulation, standing), melee_reach(hero_weapon(simulation))
        if struck not in ground.foes(standing):  # one with no square yet comes to stand beside them
            return ground
        ground.read(standing, reach=reach)
        way = None if in_reach(standing, struck) else ground.approach(standing, struck, reach=reach)
        if way is None:
            return ground
        if created and created[-1]["map_instance_id"] == snapshot.map_instance_id:  # made this turn: with the hero there
            made = _arrived(snapshot.campaign_id, snapshot.location_id, ground.definition, snapshot.map_instance_id, way.path[-1])
            if made is not None:
                created[-1] = {**created[-1], "snapshot": made[1].model_dump(mode="json")}
        else:
            events.append(way_event(snapshot, way.path, way.cost, f"up-to:{turn_key or snapshot.map_state_revision}"))
        return ground.moved(way.path)

    if current and not fighting and drawn is not None and turn_key and not pending_map_event:
        # Outside a fight, the hero stands beside the one they talk to on the grid itself, not only in the picture.
        on_grid = loaded or _existing(session_id, current)
        if on_grid is not None and isinstance(on_grid[0], GridMapDefinition):
            walk_up(on_grid[0], on_grid[1], "talk")

    if current and fighting:
        if pending_map_event and _s(pending_map_event.get("map_instance_id")) == current:
            definition = (loaded or _existing(session_id, current) or (None, None))[0]
            snapshot = CampaignMapInstanceSnapshot.model_validate(pending_map_event["snapshot"])
            loaded = (definition, snapshot) if definition is not None else None
        elif loaded is None:
            loaded = _existing(session_id, current)
        if loaded is not None and isinstance(loaded[0], GridMapDefinition):
            definition, snapshot = loaded
            if begins and not pending_map_event and definition.metadata.get("drawn_from") and turn_key:
                snapshot = walk_up(definition, snapshot, "talk-to-fight")
            turned = combat
            if begins and definition.metadata.get("drawn_from"):
                turned = _people_turned_foes(definition, snapshot, document, combat, session_id)
            standing = deepcopy(dict(turned))
            ground = field_of(definition, snapshot, simulation, standing, _d(_sections.runtime_state_of(document)))
            if ground is not None and begins and not pending_map_event:
                ground = up_to_the_one_struck(ground, snapshot, standing)
            if ground is not None:
                ground.enter(standing, role_of=lambda npc_id: member_role_of(simulation, npc_id), leaving=True,
                             struck=_struck_by_hand(simulation, standing) if begins else "")
                ground.read(standing, reach=melee_reach(hero_weapon(simulation)))
                if begins and on_the_grid(standing):  # a power begun before the squares were known is put on them (powers.md, 7)
                    laid(standing, ground)
            if standing != combat:
                changes.append(CombatAdvanced(combat_state=standing))
    return changes, created, events


__all__ = ["as_left", "map_instance_id_for", "on_the_local_map"]

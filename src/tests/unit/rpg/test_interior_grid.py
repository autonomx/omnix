"""A drawn interior as its place's local grid (docs/rpg/design/maps.md, "One layout"; roadmap §7 Q-63): the same
walls, floors, door and furniture, furniture blocking movement but not sight."""

from __future__ import annotations

from collections import deque
from dataclasses import replace

import pytest

from app.apps.rpg.world.map_grid_contracts import GridActorPlacement, GridMapDefinition
from app.apps.rpg.world.map_instance_runtime import arrival_cell, create_map_instance_snapshot
from app.apps.rpg.world.map_interior_assembler import (
    InteriorPlan,
    PlannedPiece,
    RoomPlan,
    interior_map_definition,
)
from app.apps.rpg.world.map_interior_grid import ENCLOSED, FURNITURE, door_cell, furniture_cells, interior_grid
from app.apps.rpg.world.map_observer_runtime import has_line_of_sight
from app.apps.rpg.world.map_people import GridStanding, people_in_room, people_on_drawn_grid
from app.apps.rpg.world.tactical_spatial import evaluate_cover

ROLES = ("house", "healer", "shrine", "smithy", "stable", "storehouse", "market", "inn", "hall")


def _drawn(role: str = "inn", *, seed: int = 11, plan: InteriorPlan | None = None):
    return interior_map_definition(map_id="interior:loc:club", location_id="loc:club", name="Club", role=role,
                                   seed=seed, parent_map_id=None, art_style="village", plan=plan)


def _grid(drawn) -> GridMapDefinition:
    grid = interior_grid(drawn, map_id="drawn:campaign-1:interior:loc:club", location_id="loc:club",
                         world_id="world-1", world_revision=3)
    assert grid is not None
    return grid


def _reached(grid: GridMapDefinition, start: tuple[int, int]) -> set[tuple[int, int]]:
    seen, queue = {start}, deque([start])
    while queue:
        column, row = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cell = (column + dx, row + dy)
            if cell in seen or not (0 <= cell[0] < grid.width and 0 <= cell[1] < grid.height):
                continue
            if grid.is_walkable(cell):
                seen.add(cell)
                queue.append(cell)
    return seen


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("seed", (1, 11, 404))
def test_every_roles_drawing_is_a_grid_whose_floor_is_all_reached_from_the_door(role, seed):
    drawn = _drawn(role, seed=seed)
    grid = _grid(drawn)
    floor = {(column, row) for row, line in enumerate(grid.terrain_rows) for column, code in enumerate(line)
             if grid.is_walkable((column, row))}
    assert arrival_cell(grid) == (door_cell(drawn)[0], door_cell(drawn)[1] - 1)
    assert _reached(grid, arrival_cell(grid)) == floor


def test_the_grid_is_the_drawing_cell_for_cell():
    drawn = _drawn("inn")
    grid = _grid(drawn)
    furniture = furniture_cells(drawn)
    assert furniture  # an inn has its counter, tables and barrels
    assert (grid.width, grid.height) == (len(drawn.terrain.rows[0]), len(drawn.terrain.rows))
    for row, line in enumerate(drawn.terrain.rows):
        for column, code in enumerate(line):
            expected = FURNITURE if (column, row) in furniture else code
            assert grid.terrain_rows[row][column] in {expected, ENCLOSED}
            assert grid.terrain_rows[row][column] == expected or code in ".,krny"
    door = door_cell(drawn)
    assert grid.is_walkable(door)
    assert grid.metadata["drawn_from"] == drawn.map_id
    assert grid.metadata["door"] == list(door)


def test_floor_the_furniture_closes_off_is_stood_on_by_no_one_but_seen_across():
    drawn = _drawn("house", seed=11)  # its corner behind the hearth and chest is closed off from the door
    grid = _grid(drawn)
    enclosed = [(column, row) for row, line in enumerate(grid.terrain_rows) for column, code in enumerate(line)
                if code == ENCLOSED]
    assert enclosed
    for cell in enclosed:
        assert drawn.terrain.rows[cell[1]][cell[0]] in ".,krny"
        assert not grid.is_walkable(cell) and not grid.terrain_rule(cell).blocks_sight


def test_a_designed_plan_with_a_centrepiece_converts_too():
    nave = RoomPlan("nave", "Nave", "r", (PlannedPiece("star_pool", "Star pool", 4, 3, "center"),
                                          PlannedPiece("bench", "Bench", 2, 1, "free")))
    drawn = _drawn(plan=InteriorPlan((nave,), (16, 10), shape="round"))
    grid = _grid(drawn)
    assert sum(line.count(FURNITURE) for line in grid.terrain_rows) == 4 * 3 + 2
    assert _reached(grid, arrival_cell(grid)) >= {(column, row) for row, line in enumerate(grid.terrain_rows)
                                                  for column, code in enumerate(line) if code == "r"}


def test_furniture_blocks_the_way_but_not_the_view_so_it_is_cover():
    grid = _grid(_drawn("inn"))
    pieces = [(column, row) for row, line in enumerate(grid.terrain_rows) for column, code in enumerate(line)
              if code == FURNITURE]
    found = None
    for column, row in pieces:  # a piece with open floor beside it (the target) and open floor beyond (the attacker)
        target, attacker = (column, row + 1), (column, row - 2)
        if (all(0 <= cell[1] < grid.height for cell in (target, attacker))
                and grid.is_walkable(target) and grid.is_walkable(attacker)
                and grid.terrain_rows[row - 1][column] in {FURNITURE, *".,krny"}):
            found = (column, row), target, attacker
            break
    assert found is not None
    piece, target, attacker = found
    assert not grid.is_walkable(piece)
    snapshot = create_map_instance_snapshot(
        map_instance_id="campaign-1:map:drawn:1", campaign_id="campaign-1", location_id="loc:club", definition=grid,
        actors=(GridActorPlacement(actor_id="hero", cell=attacker), GridActorPlacement(actor_id="foe", cell=target)))
    assert has_line_of_sight(grid, attacker, target, snapshot=snapshot)
    cover = evaluate_cover(grid, snapshot, attacker_id="hero", target_id="foe")
    assert cover.level in {"half", "full"} and piece in cover.cover_cells


def test_a_map_that_is_no_drawn_interior_makes_no_grid():
    drawn = _drawn("inn")
    without_door = replace(drawn, objects=tuple(item for item in drawn.objects if item.kind != "entrance"))
    assert interior_grid(without_door, map_id="m", location_id="l", world_id="w", world_revision=1) is None
    town = replace(drawn, level="settlement")
    assert interior_grid(town, map_id="m", location_id="l", world_id="w", world_revision=1) is None


def _people_here(*, tick: int = 4, fight: bool = False) -> dict:
    people = ["npc:ada", "npc:bo", "npc:cy"]
    return {"location_id": "loc:club", "tick": tick,
            "present_npc_state": {"location_id": "loc:club", "present_npc_ids": people},
            "world_model": {"npcs": {npc: {"name": npc.removeprefix("npc:").title()} for npc in people}},
            **({"combat_state": {"active": True}} if fight else {})}


def _cells(markers, cell: int) -> dict[str, tuple[int, int]]:
    return {marker.id.removeprefix("marker:npc:"): (marker.x // cell, marker.y // cell) for marker in markers
            if marker.kind == "npc"}


def test_the_room_and_its_grid_put_everyone_on_the_same_squares():
    """One layout: the drawing and the grid place the people and the hero by one rule (maps.md, "One layout")."""
    drawn = _drawn("inn")
    grid = _grid(drawn)
    hero = arrival_cell(grid)
    door = next(item for item in drawn.objects if item.kind == "entrance")
    snapshot = create_map_instance_snapshot(
        map_instance_id="c:map:drawn:1", campaign_id="c", location_id="loc:club", definition=grid,
        actors=(GridActorPlacement(actor_id="player:c", cell=hero),))
    for runtime in ({}, {"dialogue_focus": {"target_id": "npc:bo"}}):
        room = people_in_room(drawn, _people_here(), runtime, location_id="loc:club", door=door,
                              standing=GridStanding(hero=hero))
        on_grid = people_on_drawn_grid(grid, snapshot, _people_here(), runtime, hero_id="player:c")
        cells = {actor.actor_id: actor.cell for actor in on_grid.actors}
        assert _cells(room.markers, drawn.terrain.cell) == {npc: cell for npc, cell in cells.items()
                                                            if npc.startswith("npc:")}
        assert (room.hero[0] // drawn.terrain.cell, room.hero[1] // drawn.terrain.cell) == cells["player:c"]
        for npc, cell in cells.items():
            assert grid.is_walkable(cell), npc
    talking = people_on_drawn_grid(grid, snapshot, _people_here(), {"dialogue_focus": {"target_id": "npc:bo"}},
                                   hero_id="player:c")
    spots = {actor.actor_id: actor.cell for actor in talking.actors}
    bo, me = spots["npc:bo"], spots["player:c"]
    assert max(abs(bo[0] - me[0]), abs(bo[1] - me[1])) == 1  # the hero beside the one they talk to


def test_in_a_fight_people_hold_their_spots_and_the_hero_stays_where_the_grid_has_them():
    grid = _grid(_drawn("inn"))
    hero = arrival_cell(grid)
    foe = (hero[0], hero[1] - 1)
    snapshot = create_map_instance_snapshot(
        map_instance_id="c:map:drawn:1", campaign_id="c", location_id="loc:club", definition=grid,
        actors=(GridActorPlacement(actor_id="player:c", cell=hero), GridActorPlacement(actor_id="enemy:1", cell=foe)))
    talking = {"dialogue_focus": {"target_id": "npc:bo"}}
    first = people_on_drawn_grid(grid, snapshot, _people_here(tick=4, fight=True), talking, hero_id="player:c")
    later = people_on_drawn_grid(grid, snapshot, _people_here(tick=9, fight=True), talking, hero_id="player:c")
    assert first == later  # no one drifts while the fight is on
    cells = {actor.actor_id: actor.cell for actor in first.actors}
    assert cells["player:c"] == hero and cells["enemy:1"] == foe
    assert len(set(cells.values())) == len(cells)  # no one on the hero's or the foe's square


def test_a_person_fought_in_the_room_is_drawn_as_the_foe_only():
    drawn = _drawn("inn")
    grid = _grid(drawn)
    door = next(item for item in drawn.objects if item.kind == "entrance")
    hero = arrival_cell(grid)
    bo = (hero[0], hero[1] - 1)
    room = people_in_room(drawn, _people_here(fight=True), {}, location_id="loc:club", door=door,
                          standing=GridStanding(hero=hero, foes=(("npc:bo", "Bo", bo),), fight=True))
    kinds = {marker.id: marker.kind for marker in room.markers}
    assert kinds["marker:foe:npc:bo"] == "danger" and "marker:npc:npc:bo" not in kinds
    assert {"marker:npc:npc:ada", "marker:npc:npc:cy"} <= set(kinds)


def test_the_same_drawing_makes_the_same_grid():
    assert _grid(_drawn("hall", seed=7)).definition_hash == _grid(_drawn("hall", seed=7)).definition_hash

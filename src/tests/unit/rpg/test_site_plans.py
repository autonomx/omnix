"""A site's own ground (docs/rpg/design/maps.md, "Sites' own maps"; roadmap §7 Q-67): each kind's plan laid out whole
by the interior assembler, its edge as the kind says, boats afloat beside the shore, and a grid the hero can arrive on.
A design may ask for a site in the open, with its edge, grass and pieces in the water; a stored design's own piece
named like a new outdoor piece keeps its drawing."""

from __future__ import annotations

import pytest

from app.apps.rpg.world.map_interior_assembler import ROCK, WATER, InteriorPlan, interior_map_definition
from app.apps.rpg.world.map_interior_design import checked_design, design_document
from app.apps.rpg.world.map_interior_grid import furniture_cells, interior_cells, interior_grid
from app.apps.rpg.world.map_site_plans import site_kinds, site_plan


def _ground(plan: InteriorPlan, seed: int = 5, kind: str = "port"):
    return interior_map_definition(map_id=f"interior:generated:loc:{kind}", location_id=f"loc:{kind}", name=kind,
                                   role="", seed=seed, parent_map_id="region:generated:reg:one", art_style="village",
                                   plan=plan)


def _pieces(definition) -> list:
    return [item for item in definition.objects if "furniture" in item.tags]


@pytest.mark.parametrize("kind", site_kinds())
def test_every_kind_is_laid_out_whole_with_a_way_in_the_grid_arrives_at(kind: str) -> None:
    for seed, setting in ((seed, setting) for seed in range(4) for setting in ("", "coast")):
        plan = site_plan(kind, setting)
        definition = _ground(plan, seed, kind)
        asked = sum(len(room.pieces) for room in plan.rooms)
        short = 1 if not setting else 2  # on a coast the sea takes its rows: a piece more may find no room
        assert len(_pieces(definition)) >= asked - short, (kind, seed, setting)
        cells = interior_cells(definition)
        assert cells is not None
        grid = interior_grid(definition, map_id=f"drawn:c:{definition.map_id}", location_id=f"loc:{kind}",
                             world_id="world:one", world_revision=1)
        assert grid is not None and grid.is_walkable(cells.arrival)


def test_an_open_site_runs_to_the_maps_edges_with_its_kinds_edge() -> None:
    rows = _ground(site_plan("port")).terrain.rows  # type: ignore[union-attr]
    assert set(rows[0]) == {WATER} and not {"#", "x"} & set("".join(rows))
    assert set(rows[-1]) - {WATER, ROCK}  # the way in is at the bottom, on open ground
    entrance = next(item for item in _ground(site_plan("port")).objects if item.kind == "entrance")
    assert entrance.label == "Way in"
    cave = _ground(site_plan("cave"), kind="cave").terrain.rows  # type: ignore[union-attr]
    assert set(cave[0]) == {ROCK} and cave[-1].count(ROCK) == len(cave[-1]) - 1  # rock round it but its way in
    tower = _ground(site_plan("tower"), kind="tower").terrain.rows  # type: ignore[union-attr]
    assert "#" in "".join(tower) and "x" in "".join(tower)  # walled, round
    assert site_plan("camp", "coast").edge == "water" and site_plan("camp").edge == ""  # the sea along a coast


def test_boats_lie_in_the_water_beside_the_shore_and_the_grid_keeps_it_water() -> None:
    definition = _ground(site_plan("port"))
    rows = definition.terrain.rows  # type: ignore[union-attr]
    boats = [item for item in _pieces(definition) if "boat" in item.tags]
    assert boats
    for boat in boats:
        column, bottom = boat.x // 200, boat.y // 200 - 1  # its foot's row (map_interior_assembler._furniture)
        assert rows[bottom][column] == WATER and rows[bottom + 1][column] != WATER  # beside the shore
    grid_rows = interior_cells(definition).rows  # type: ignore[union-attr]
    for cell in furniture_cells(definition):  # every square a boat lies on is water on the grid: no one walks there
        if rows[cell[1]][cell[0]] == WATER:
            assert grid_rows[cell[1]][cell[0]] == WATER, cell
    afloat = {cell for cell in furniture_cells(definition) if rows[cell[1]][cell[0]] == WATER}
    assert len(afloat) >= sum(int(tag[6:].split("x")[0]) * int(tag[6:].split("x")[1])
                              for boat in boats for tag in boat.tags if tag.startswith("cells:"))


def test_a_design_may_lay_a_site_out_in_the_open_and_is_read_back_the_same() -> None:
    answer = {"size": "large", "shape": "open", "edge": "water",
              "front": {"label": "Quay", "floor": "grass", "furniture": [
                  {"kind": "boat", "label": "Ferry", "cells": [4, 2], "where": "water"},
                  {"kind": "tree", "label": "Old willow", "cells": [2, 2], "where": "side"}]}}
    design, findings = checked_design(answer)
    assert design is not None and not findings
    assert (design.plan.shape, design.plan.edge, design.plan.rooms[0].floor) == ("open", "water", "g")
    assert [piece.where for piece in design.plan.rooms[0].pieces] == ["water", "side"]
    again, _ = checked_design(design_document(design))
    assert again == design
    walled, findings = checked_design({**answer, "shape": "square"})  # an edge belongs to the open only
    assert walled is not None and walled.plan.edge == "" and not findings
    odd, findings = checked_design({**answer, "edge": "lava"})
    assert odd is not None and odd.plan.edge == "" and "edge" in findings


def test_a_stored_designs_own_piece_named_like_a_new_outdoor_piece_keeps_its_drawing() -> None:
    shapes = [{"type": "circle", "cx": 1, "cy": 1, "r": 0.9, "fill": "stone.base"},
              {"type": "circle", "cx": 1, "cy": 1, "r": 0.6, "fill": "water"},
              {"type": "rect", "x": 0.2, "y": 0.9, "w": 1.6, "h": 0.2, "fill": "wood.base"}]
    answer = {"size": "small", "front": {"label": "Yard", "floor": "yard", "furniture": [{"kind": "well", "label": "Well", "where": "center"}]},
              "new_pieces": [{"id": "well", "label": "Well", "cells": [2, 2], "shapes": shapes}]}
    design, findings = checked_design(answer)
    assert design is not None and not findings and [drawing.kind for drawing in design.drawings] == ["piece:well"]
    table, findings = checked_design({**answer, "new_pieces": [{"id": "table", "label": "T", "cells": [2, 2],
                                                                "shapes": shapes}]})
    assert "piece_id:table" in findings  # an indoor piece's name stays reserved

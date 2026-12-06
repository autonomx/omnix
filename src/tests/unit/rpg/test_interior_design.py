"""A place's inside designed from its description (docs/rpg/design/maps.md, roadmap §7 Q-16): the model's answer is a
proposal kept only within the limits, drawn by the interior assembler, and stored to be read back the same."""

from __future__ import annotations

import json

from app.apps.rpg.world.map_contracts import MapPieceDrawing, MapPieceShape
from app.apps.rpg.world.map_interior_assembler import interior_map_definition
from app.apps.rpg.world.map_interior_design import checked_design, design_document, stored_design
from app.apps.rpg.world.map_serialization import canonical_map_json


def _pump() -> dict:
    return {"id": "salt_pump", "label": "Old salt pump", "cells": [3, 3], "light": {"reach": 2.5, "color": "glow"},
            "shapes": [{"type": "circle", "cx": 1.5, "cy": 1.5, "r": 1.4, "fill": "metal.base", "stroke": "metal.line",
                        "width": 0.04},
                       {"type": "circle", "cx": 1.5, "cy": 1.5, "r": 0.9, "fill": "metal.dark"},
                       {"type": "rect", "x": 1.3, "y": 0.2, "w": 0.4, "h": 2.6, "r": 0.05, "fill": "metal.light"},
                       {"type": "poly", "points": [[0.2, 1.5], [1.5, 0.2], [2.8, 1.5]], "closed": False,
                        "stroke": "cloth.1", "width": 0.05},
                       {"type": "line", "x1": 0.3, "y1": 0.3, "x2": 2.7, "y2": 2.7, "stroke": "metal.line"}]}


def _answer(**overrides) -> dict:
    answer = {
        "size": "medium", "shape": "round",
        "front": {"label": "Pump chamber floor", "floor": "dance", "furniture": [
            {"kind": "salt_pump", "label": "The old pump", "cells": [3, 3], "where": "center"},
            {"kind": "counter", "label": "Bar", "cells": [4, 1], "where": "back"},
            {"kind": "throne_of_lies", "label": "Nothing", "cells": [1, 1], "where": "free"},
        ]},
        "back": [{"label": "Coat check", "floor": "carpet", "furniture": [
            {"kind": "rack", "label": "Hardware rack", "cells": [3, 1], "where": "side"}]}],
        "new_pieces": [_pump()],
        "missing": ["the crowd", "  bass   in the floor  "],
    }
    answer.update(overrides)
    return answer


def test_a_design_keeps_its_rooms_floors_centrepiece_and_new_piece_and_drops_what_breaks_the_limits():
    design, findings = checked_design(_answer())
    assert design is not None
    assert [room.label for room in design.plan.rooms] == ["Pump chamber floor", "Coat check"]
    assert [room.floor for room in design.plan.rooms] == ["n", "k"] and design.plan.shape == "round"
    front = design.plan.rooms[0].pieces
    assert [(piece.kind, piece.where) for piece in front] == [("piece:salt_pump", "center"), ("counter", "back")]
    assert front[0].width == front[0].height == 3  # a new piece's size is its drawing's
    assert "unknown_piece:throne_of_lies" in findings
    (pump,) = design.drawings
    assert pump.kind == "piece:salt_pump" and len(pump.shapes) == 5 and (pump.light_reach, pump.light_paint) == (2.5, "glow")
    assert design.missing == ("the crowd", "bass in the floor")


def test_a_shape_outside_its_box_or_painted_with_anything_but_a_paint_name_is_dropped():
    pump = _pump()
    pump["shapes"] += [
        {"type": "rect", "x": 2, "y": 0, "w": 9, "h": 1, "fill": "metal.base"},  # wider than the piece
        {"type": "circle", "cx": 1, "cy": 1, "r": 0.5, "fill": "url(#x)"},  # not a paint
        {"type": "circle", "cx": 1, "cy": 1, "r": 0.5, "fill": "#ff0000"},
        {"type": "text", "x": 1, "y": 1, "fill": "metal.base"},  # no text in a picture
        {"type": "circle", "cx": float("nan"), "cy": 1, "r": 0.5, "fill": "glow"},
        {"type": "line", "x1": 0, "y1": 0, "x2": 1, "y2": 1, "fill": "glow"},  # a line needs a stroke
    ]
    design, findings = checked_design(_answer(new_pieces=[pump]))
    assert design is not None and len(design.drawings[0].shapes) == 5
    assert sum(finding.startswith("salt_pump.shape") for finding in findings) == 6


def test_a_new_piece_with_too_few_shapes_a_ready_pieces_name_or_a_bad_size_is_refused():
    thin = {**_pump(), "shapes": _pump()["shapes"][:2]}
    named = {**_pump(), "id": "table"}
    huge = {**_pump(), "id": "huge", "cells": [9, 1]}
    design, findings = checked_design(_answer(new_pieces=[thin, named, huge]))
    assert design is not None and design.drawings == ()
    assert {"salt_pump.too_few_shapes", "piece_id:table", "huge.cells"} <= set(findings)
    assert [piece.kind for piece in design.plan.rooms[0].pieces] == ["counter"]  # the pump has no drawing


def test_a_number_too_big_for_a_float_drops_its_shape_not_the_design():
    pump = _pump()
    pump["shapes"].append({"type": "circle", "cx": 10**400, "cy": 1, "r": 0.5, "fill": "glow"})
    pump["light"] = {"reach": 10**400, "color": "glow"}
    design, findings = checked_design(_answer(new_pieces=[pump]))
    assert design is not None and len(design.drawings[0].shapes) == 5 and design.drawings[0].light_reach == 0.0
    assert {"salt_pump.shape5", "salt_pump.light"} <= set(findings)


def test_a_stored_size_is_one_a_design_may_ask_for_so_every_room_is_laid_out():
    for size, expected in (([16, 10], (16, 10)), ([8, 6], (16, 10)), ([22, 15], (16, 10)), ([14, 9], (14, 9))):
        design, _ = checked_design(_answer(size=size))
        assert design is not None and design.plan.size == expected
        interior_map_definition(map_id="interior:generated:loc:club", location_id="loc:club", name="Club", role="inn",
                                seed=3, parent_map_id=None, art_style="cyber", plan=design.plan,
                                drawings=design.drawings, design="designed")


def test_values_outside_the_lists_fall_back_and_no_front_room_is_no_design():
    design, findings = checked_design(_answer(size="enormous", shape="hexagon",
                                              front={"label": "\x00Hall\n of\tthings" + "x" * 80, "floor": "lava"}))
    assert design is not None and design.plan.size == (16, 10) and design.plan.shape == "square"
    assert design.plan.rooms[0].floor == "." and design.plan.rooms[0].label.startswith("Hall of things")
    assert len(design.plan.rooms[0].label) <= 40 and {"size", "shape", "room0.floor"} <= set(findings)
    assert checked_design({"back": []}) == (None, ("no_front_room",))


def test_a_world_piece_is_reused_by_its_name_and_carried_in_the_design():
    shapes = tuple(MapPieceShape("circle", (0.5, 0.5, 0.4), fill="glow") for _ in range(3))
    lamp = MapPieceDrawing("piece:street_lamp", "Street lamp", 1, 1, shapes, light_reach=2.0, light_paint="glow")
    answer = _answer(new_pieces=[], front={"label": "Yard", "floor": "yard", "furniture": [
        {"kind": "street_lamp", "label": "Lamp", "where": "side"}, {"kind": "piece:street_lamp", "where": "free"}]})
    design, _ = checked_design(answer, library={lamp.kind: lamp})
    assert design is not None and design.drawings == (lamp,)
    assert [piece.kind for piece in design.plan.rooms[0].pieces] == ["piece:street_lamp", "piece:street_lamp"]


def test_a_stored_design_reads_back_as_it_was_and_draws_the_same():
    design, _ = checked_design(_answer())
    assert design is not None
    stored = json.loads(json.dumps(design_document(design)))
    assert stored_design(stored) == design
    assert stored_design("not a design") is None
    first = interior_map_definition(map_id="interior:generated:loc:club", location_id="loc:club", name="Club", role="inn",
                                    seed=5, parent_map_id=None, art_style="cyber", plan=design.plan,
                                    drawings=design.drawings, design="designed")
    again = interior_map_definition(map_id="interior:generated:loc:club", location_id="loc:club", name="Club", role="inn",
                                    seed=5, parent_map_id=None, art_style="cyber", plan=stored_design(stored).plan,
                                    drawings=stored_design(stored).drawings, design="designed")
    assert canonical_map_json(first) == canonical_map_json(again)
    assert first.design == "designed" and [piece.kind for piece in first.pieces] == ["piece:salt_pump"]
    assert any(item.tags[1] == "piece:salt_pump" for item in first.objects if item.kind == "prop")
    rows = first.terrain.rows  # type: ignore[union-attr]
    assert "n" in "".join(rows) and "k" in "".join(rows)

"""A building's inside laid out from a plan (docs/rpg/design/maps.md): centrepieces in the middle, the building grown
until its plan fits, and a role's own plan kept as it was."""

from __future__ import annotations

import pytest

from app.apps.rpg.world.map_contracts import MapDefinition
from app.apps.rpg.world.map_interior_assembler import (
    CELL,
    InteriorPlan,
    PlannedPiece,
    RoomPlan,
    interior_map_definition,
    role_plan,
)


def _lay_out(plan: InteriorPlan | None = None, *, role: str = "", seed: int = 11) -> MapDefinition:
    return interior_map_definition(map_id="interior:generated:loc:shrine", location_id="loc:shrine", name="Shrine",
                                   role=role, seed=seed, parent_map_id=None, art_style="village", plan=plan)


def _pieces(definition: MapDefinition) -> dict[str, tuple[int, int, int, int]]:
    """Each piece's label: its column, row, width and height in cells."""
    found = {}
    for item in definition.objects:
        if item.kind != "prop":
            continue
        width, height = (int(value) for value in item.tags[-1].removeprefix("cells:").split("x"))
        found[item.label] = ((item.x - width * CELL // 2) // CELL, item.y // CELL - height, width, height)
    return found


def _inside(definition: MapDefinition) -> tuple[int, int]:
    """The building's size in cells, walls included."""
    assert definition.terrain is not None
    rows = [row for row in definition.terrain.rows if "#" in row]
    return max(row.rindex("#") - row.index("#") + 1 for row in rows), len(rows)


def _shrine(size: tuple[int, int] = (14, 9)) -> InteriorPlan:
    nave = RoomPlan("nave", "Nave", ",", (
        PlannedPiece("candles", "Candles", 1, 1, "side"),
        PlannedPiece("bench", "Pilgrim bench", 2, 1, "free"),
        PlannedPiece("star_pool", "Star pool", 4, 3, "center"),
        PlannedPiece("wish_ledge", "Wish ledge", 3, 1, "back"),
    ))
    cell = RoomPlan("cell", "Keeper's cell", ".", (PlannedPiece("bed", "Cot", 1, 2, "back"),))
    return InteriorPlan((nave, cell), size)


def test_a_centrepiece_stands_in_the_middle_of_its_room_and_is_placed_first():
    definition = _lay_out(_shrine((18, 12)))
    pieces = _pieces(definition)
    assert set(pieces) == {"Candles", "Pilgrim bench", "Star pool", "Wish ledge", "Cot"}
    assert definition.objects[1].label == "Star pool"  # placed before the room's other pieces
    column, row, width, height = pieces["Star pool"]
    assert definition.terrain is not None
    rows = definition.terrain.rows
    bottom = max(y for y, line in enumerate(rows) if "#" in line)  # the front wall, with the door in it
    nave = [(x, y) for y, line in enumerate(rows) for x, code in enumerate(line) if code == "," and y < bottom]
    middle_x = (min(x for x, _ in nave) + max(x for x, _ in nave) + 1) / 2
    middle_y = (min(y for _, y in nave) + max(y for _, y in nave) + 1) / 2
    assert abs(column + width / 2 - middle_x) <= 1 and abs(row + height / 2 - middle_y) <= 1


def test_a_plan_too_big_for_its_building_grows_until_everything_fits():
    definition = _lay_out(_shrine((14, 9)))
    assert set(_pieces(definition)) == {"Candles", "Pilgrim bench", "Star pool", "Wish ledge", "Cot"}
    assert _inside(definition) > (14, 9)
    assert _inside(_lay_out(_shrine((14, 9)))) == _inside(definition)  # the same plan grows the same way


def test_a_plan_that_never_fits_keeps_its_centrepieces_over_the_rest():
    crowded = RoomPlan("hall", "Hall", ".", (
        *(PlannedPiece("table", f"Table {index}", 6, 6, "free") for index in range(5)),
        PlannedPiece("throne", "Throne dais", 5, 4, "center"),
    ))
    definition = _lay_out(InteriorPlan((crowded,)))
    pieces = _pieces(definition)
    assert "Throne dais" in pieces and len(pieces) < 6
    assert _inside(definition) > (14, 9)  # it grew, and kept the smallest size that placed the most


def test_every_piece_stands_on_the_floor_of_a_building_with_its_door():
    for seed in range(12):
        definition = _lay_out(_shrine(), seed=seed)
        assert definition.terrain is not None
        for column, row, width, height in _pieces(definition).values():
            for dx in range(width):
                for dy in range(height):
                    assert definition.terrain.rows[row + dy][column + dx] in {".", ","}
        assert sum(item.kind == "entrance" for item in definition.objects) == 1


def test_a_roles_own_plan_keeps_its_fixed_size_and_is_what_a_role_lays_out():
    plan = role_plan("inn")
    assert not plan.fitted and plan.size == (20, 12)
    assert [room.label for room in plan.rooms] == ["Common room", "Kitchen", "Cellar"]
    assert _lay_out(role="inn") == _lay_out(plan, role="anything")
    assert role_plan("no such role") == role_plan("house")


# Every role's interior over three seeds, as it was drawn before plans existed (the revisions' digest, taken from the
# assembler before the layout change): a role's own inside must not change.
ROLE_INTERIORS_DIGEST = "aa09528ca520523b50658d78d644c751e008d368e82618dc75132edd33541f10"


def test_every_roles_own_interior_is_drawn_exactly_as_before_plans():
    import hashlib
    import json

    from app.apps.rpg.world.map_interior_assembler import _SHELL
    from app.apps.rpg.world.map_serialization import definition_revision

    revisions = {}
    for role in [*_SHELL, "unknown"]:
        for seed in range(3):
            definition = interior_map_definition(map_id=f"interior:generated:p{seed}", location_id=f"p{seed}", name="P",
                                                 role=role, seed=seed * 7919, parent_map_id="settlement:x",
                                                 art_style="village")
            revisions[f"{role}:{seed}"] = definition_revision(definition)
    assert len(revisions) == 30
    assert hashlib.sha256(json.dumps(revisions, sort_keys=True).encode()).hexdigest() == ROLE_INTERIORS_DIGEST


@pytest.mark.parametrize("build", [
    lambda: PlannedPiece("pool", "Pool", 7, 1, "center"),
    lambda: PlannedPiece("pool", "Pool", 1, 1, "middle"),
    lambda: PlannedPiece("", "Pool", 1, 1, "free"),
    lambda: RoomPlan("nave", "Nave", "~", ()),
    lambda: InteriorPlan((RoomPlan("a", "A", ".", ()), RoomPlan("a", "A", ".", ()))),
    lambda: InteriorPlan(tuple(RoomPlan(f"r{index}", "R", ".", ()) for index in range(5))),
    lambda: InteriorPlan((RoomPlan("a", "A", ".", ()),), (24, 9)),
])
def test_a_plan_outside_the_layouts_limits_is_refused(build):
    with pytest.raises(ValueError):
        build()


def test_a_round_building_has_its_corners_cut_and_every_room_still_reached():
    for size in ((14, 9), (20, 12)):
        definition = _lay_out(InteriorPlan(_shrine(size).rooms, size, shape="round"))
        assert definition.terrain is not None
        rows = [row for row in definition.terrain.rows if "#" in row]
        top, bottom = rows[0], rows[-1]
        assert top.index("#") > rows[len(rows) // 2].index("#")  # the top corners are cut
        assert bottom.index("#") > rows[len(rows) // 2].index("#")
        assert "Star pool" in _pieces(definition)


def test_a_rooms_floor_may_be_carpet_stone_yard_or_a_dance_floor():
    rooms = tuple(RoomPlan(f"room{index}", f"Room {index}", floor, ()) for index, floor in enumerate("kryn"))
    definition = _lay_out(InteriorPlan(rooms, (20, 12)))
    assert definition.terrain is not None
    assert set("kryn") <= set("".join(definition.terrain.rows))
    with pytest.raises(ValueError):
        RoomPlan("room", "Room", "z", ())
    with pytest.raises(ValueError):
        InteriorPlan(rooms, (20, 12), shape="hexagon")

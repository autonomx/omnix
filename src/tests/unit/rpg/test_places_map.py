"""How the maps show the condition of buildings (docs/rpg/design/building-and-places.md, 8.4)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.places import known as K
from app.apps.rpg.world import map_condition as M
from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX, settlement_map_id
from app.apps.rpg.world.map_drawn import drawn_maps, forget_drawn_maps
from app.apps.rpg.world.map_interior_assembler import _SHELL, interior_map_definition
from app.apps.rpg.world.map_interior_design import SHAPES
from app.apps.rpg.world.map_interior_grid import interior_cells

from .places_world import atlas, CITY, HALL, INN, SMITHY, TOWN, document, hurt, made, sim


ATLAS = atlas(document())


def _at(doc: dict, place: str) -> dict:
    return made(doc, c.LocationChanged(location_id=place))


def _known(doc: dict) -> dict:
    return made(doc, *K.learned(sim(doc), sim(doc), []))


def _marks(doc: dict) -> dict[str, tuple[str, str]]:
    maps = drawn_maps(doc, atlas=ATLAS)
    town = settlement_map_id(TOWN)
    places = {item.id: item.location_id for item in maps.repository.get(town).objects}
    return {places[marker.object_id]: (marker.kind, marker.label)
            for marker in maps.browse_overlay(doc, town).markers if marker.kind in ("shut", "damaged")}


@pytest.mark.parametrize("role", sorted(_SHELL))
def test_every_roles_ruin_is_open_ground_with_broken_walls_and_can_be_walked(role: str) -> None:
    def drawn(plan=None):
        return interior_map_definition(map_id="interior:x", location_id="x", name="The Place", role=role, seed=7,
                                       parent_map_id=None, art_style="ink", plan=plan)

    ruin, whole = drawn(M.ruin_plan(role)), drawn()
    walls = sum(row.count("#") for row in ruin.terrain.rows)
    assert 0 < walls < sum(row.count("#") for row in whole.terrain.rows)
    assert not any("x" in row for row in ruin.terrain.rows)
    assert any("rubble" in item.tags for item in ruin.objects)
    assert interior_cells(ruin) is not None
    assert ruin == drawn(M.ruin_plan(role))


def test_no_design_may_ask_for_a_ruin() -> None:
    assert "ruin" not in SHAPES


def test_a_ruin_is_drawn_when_the_hero_knows_of_it_and_the_house_again_when_it_stands() -> None:
    forget_drawn_maps()
    whole = _at(document(), TOWN)
    inside = INTERIOR_PREFIX + SMITHY
    before = drawn_maps(whole, atlas=ATLAS).repository.get(inside)
    burnt = hurt(_at(whole, CITY), SMITHY, "ruined")
    assert drawn_maps(burnt, atlas=ATLAS).repository.get(inside) == before  # nobody has told them
    known = _known(_at(burnt, TOWN))
    maps = drawn_maps(known, atlas=ATLAS)
    assert maps.repository.get(inside) != before
    assert not maps.designable(inside) and not maps.redesignable(inside)
    rebuilt = made(known, c.PlaceConditionChanged(place_id=SMITHY, condition="sound", cause="repair", day=9))
    assert drawn_maps(_known(rebuilt), atlas=ATLAS).repository.get(inside) == before


def test_the_ruin_the_hero_stands_in_is_drawn_as_it_is() -> None:
    doc = _at(hurt(document(), SMITHY, "ruined"), SMITHY)
    assert M.drawn_ruins(sim(doc), SMITHY) == {SMITHY} and not M.drawn_ruins(sim(doc), TOWN)


def test_a_town_marks_each_place_that_is_not_sound_once() -> None:
    doc = _at(document(), TOWN)
    for place in (SMITHY, INN, HALL):  # the hero has been in them, so the map names them
        doc = _at(_at(doc, place), TOWN)
    assert not any(kind == "damaged" for kind, _ in _marks(doc).values())
    doc = hurt(hurt(hurt(doc, SMITHY, "ruined"), INN, "shut"), HALL, "damaged")
    assert not any(kind == "damaged" for kind, _ in _marks(_at(doc, CITY)).values())
    marks = _marks(_known(doc))
    assert marks[SMITHY] == ("damaged", "In ruins") and marks[INN] == ("damaged", "Out of use")
    assert marks[HALL] == ("damaged", "Damaged")


def test_a_padlock_says_that_its_place_is_damaged(monkeypatch) -> None:
    doc = _known(_at(hurt(document(), HALL, "damaged"), TOWN))
    monkeypatch.setattr("app.apps.rpg.rules.crime.places.mark",
                        lambda simulation, place: {"access": "shop", "shut": place == HALL, "locked": True})
    maps = drawn_maps(doc, atlas=ATLAS)
    definition = maps.repository.get(settlement_map_id(TOWN))
    markers = M.town_markers(definition, sim(doc), {item.id for item in definition.objects}, TOWN)
    assert [(marker.kind, marker.label) for marker in markers] == [("shut", "Shut, locked, damaged")]

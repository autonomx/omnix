"""A hidden place on the maps (docs/rpg/design/finds-and-old-stories.md, 4.4): on none before the find, laid over the
others at it, and nothing else on any map moves; and the ground the launch settles for it."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.rules import exploration
from app.apps.rpg.rules.crafts import stands
from app.apps.rpg.rules.economy.staples import settlements as stalls
from app.apps.rpg.rules.health.sick import bed_of
from app.apps.rpg.rules.places.serving import kinds_in
from app.apps.rpg.rules.unfound import unfound
from app.apps.rpg.world import map_raised as R
from app.apps.rpg.world.map_atlas import AtlasLore, place_fields, stored_atlas, world_model_graph
from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX, WORLD_MAP_ID, region_map_id
from app.apps.rpg.world.map_drawn import forget_drawn_maps
from app.apps.rpg.world.map_hidden import hidden_ground, in_order
from app.apps.rpg.world.map_repository import MapDefinitionNotFound
from app.apps.rpg.world.map_world_integration import _region_definition, canonical_world_map_model
from app.apps.rpg.world.population_unit import unit_at
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_map import ATLAS, TOWN_MAP, _drawn, _objects, _raise

VAULT, NICHE, CAVE = "loc:h:vault", "loc:h:niche", "loc:h:cave"


@pytest.fixture(autouse=True)
def _fresh():
    forget_drawn_maps()


def _hide(doc: dict, place: str, name: str, *roads: tuple[str, str], **row: Any) -> dict:
    doc = copy.deepcopy(doc)
    model = w.sim(doc)["world_model"]
    for row_ in model["locations"].values():  # the fixture's buildings have their exits as a list
        if isinstance(row_.get("exits"), list):
            row_["exits"] = {to: to for to in row_["exits"]}
    model.setdefault("unfound", {})[place] = {
        "name": name, "description": f"{name}, dry and swept.", "region_id": model["locations"][w.TOWN]["region_id"],
        "hidden": True, "exits": {}, "services": [], "roads": [{"to": to, "travel_time": time} for to, time in roads], **row}
    return doc


def _find(doc: dict, place: str) -> dict:
    return w.made(doc, exploration.site_found(w.sim(doc), place, "Found."))


def _vault(doc: dict | None = None, **row: Any) -> dict:
    return _hide(doc or w.document(), VAULT, "The Old Chapel", (w.INN, "2 minutes"), **row)


def _maps(doc: dict) -> dict[str, dict]:
    region = region_map_id(_drawn(doc).model.graph.locations[w.TOWN].region_id)
    return {map_id: _objects(doc, map_id) for map_id in (WORLD_MAP_ID, region, TOWN_MAP)}


def test_before_the_find_it_is_on_no_map_and_its_inside_is_none() -> None:
    doc = _vault()
    assert _maps(doc) == _maps(w.document())
    maps = _drawn(doc)
    assert VAULT not in maps.model.graph.locations and maps.atlas.place(VAULT) is None and VAULT not in maps._known()
    assert VAULT not in repr(maps.repository.get(TOWN_MAP))
    with pytest.raises(MapDefinitionNotFound):
        maps.repository.get(INTERIOR_PREFIX + VAULT)


def test_the_find_puts_a_building_in_its_town_and_moves_nothing() -> None:
    doc = _vault()
    after = _find(doc, VAULT)
    before, now = _maps(doc), _maps(after)
    changed = {map_id: [key for key in now[map_id] if now[map_id][key] != before[map_id].get(key)] for map_id in now}
    assert all(set(before[map_id]) <= set(now[map_id]) for map_id in now)
    assert [len(changed[map_id]) for map_id in now] == [0, 0, 1]
    item = now[TOWN_MAP][changed[TOWN_MAP][0]]
    assert item.location_id == VAULT and item.label == "The Old Chapel" and item.child_map_id == INTERIOR_PREFIX + VAULT
    place = _drawn(after).atlas.place(VAULT)
    assert (place.kind, place.host, place.role) == ("building", w.TOWN, "shrine")
    assert VAULT in _drawn(after)._known() and _drawn(after).repository.get(INTERIOR_PREFIX + VAULT).level == "interior"


def test_its_lot_is_free_until_then_and_what_was_raised_there_stays() -> None:
    doc = _vault()
    lot = R.lot_of(next(item for item in _objects(_find(doc, VAULT)).values() if item.location_id == VAULT))
    assert lot in [index for index, _ in _drawn(doc).free_lots(w.TOWN)]
    assert lot not in [index for index, _ in _drawn(_find(doc, VAULT)).free_lots(w.TOWN)]
    raised, house = _raise(doc, lot=lot)
    both = _objects(_find(raised, VAULT))
    at = {item.location_id: R.lot_of(item) for item in both.values() if item.location_id in {house, VAULT}}
    assert at[house] == lot and at[VAULT] != lot


def test_a_house_raised_after_the_find_moves_neither_it_nor_the_worlds_own() -> None:
    found = _find(_vault(), VAULT)
    lot = _drawn(found).free_lots(w.TOWN)[0][0]
    after, house = _raise(found, lot=lot)
    before, now = _objects(found), _objects(after)
    assert [now[key].location_id for key in now if now[key] != before.get(key)] == [house]


def test_a_place_out_of_town_is_a_site_near_where_its_road_leads_and_bends_no_road() -> None:
    doc = _hide(w.document(), CAVE, "The Dripping Cave", (w.GROVE, "40 minutes"))
    before, now = _maps(doc), _maps(_find(doc, CAVE))
    region = next(map_id for map_id in now if map_id not in {WORLD_MAP_ID, TOWN_MAP})
    assert now[TOWN_MAP] == before[TOWN_MAP]
    more = [item for key, item in now[region].items() if key not in before[region]]
    assert any(item.location_id == CAVE for item in more) and all(now[region][key] == row for key, row in before[region].items())
    place = _drawn(_find(doc, CAVE)).atlas.place(CAVE)
    assert (place.kind, place.site, place.host) == ("site", "cave", "")


def test_a_stored_atlas_gives_a_role_and_a_setting_and_never_a_town_or_a_host() -> None:
    from app.apps.rpg.world.map_drawn import drawn_maps

    row = {"location_id": VAULT, "kind": "town", "size": "city", "role": "storehouse", "host": w.CITY, "site": "x"}
    found = _find(_vault(), VAULT)
    place = drawn_maps(found, atlas={**ATLAS, "places": [*ATLAS["places"], row]}).atlas.place(VAULT)
    assert (place.kind, place.host, place.role, place.size) == ("building", w.TOWN, "storehouse", "")


def test_one_behind_another_stands_in_the_same_town_whatever_their_order() -> None:
    doc = _hide(_vault(), NICHE, "The Niche", (VAULT, "1 minutes"))
    assert in_order(unfound(w.sim(doc)["world_model"])) == [VAULT, NICHE]
    after = _find(_find(doc, VAULT), NICHE)
    assert _drawn(after).atlas.place(NICHE).host == w.TOWN
    assert R.beside(_drawn(after).model.graph, NICHE) == VAULT


def test_on_the_turns_own_map_the_others_keep_their_points() -> None:
    doc = _hide(_vault(), CAVE, "The Dripping Cave", (w.GROVE, "40 minutes"))

    def points(document: dict) -> dict:
        model = canonical_world_map_model(document)
        return {item.location_id: (item.x, item.y) for item in
                _region_definition(model, model.graph.locations[w.TOWN].region_id).objects if item.location_id}

    raised, _ = _raise(doc, lot=2)
    before, now = points(raised), points(_find(_find(raised, VAULT), CAVE))
    assert set(now) - set(before) == {VAULT, CAVE} and {VAULT, CAVE}.isdisjoint(before)
    assert all(now[key] == at for key, at in before.items()) and len({*now.values()}) >= len({*before.values()}) + 2


def _ground(doc: dict) -> dict:
    model = w.sim(doc)["world_model"]
    graph = world_model_graph(model)
    atlas = stored_atlas(ATLAS, graph, AtlasLore())
    for place, land in place_fields(atlas, model).items():
        model["locations"][place]["land"] = land
    return hidden_ground(atlas, model, unfound(model), AtlasLore(), ATLAS)


def test_the_launch_settles_its_ground_as_the_maps_will_lay_it() -> None:
    doc = _hide(_hide(_vault(), NICHE, "The Niche", (VAULT, "1 minutes")), CAVE, "The Dripping Cave", (w.GROVE, "40 minutes"))
    land = _ground(doc)
    assert (land[VAULT]["kind"], land[VAULT]["settlement"]) == ("building", w.TOWN) == (land[NICHE]["kind"], land[NICHE]["settlement"])
    assert land[CAVE]["kind"] == "site" and land[CAVE]["site"] == "cave" and "settlement" not in land[CAVE]
    assert all(row["terrain"] for row in land.values())


def test_after_the_find_nobody_lives_there_and_its_town_does_not_count_on_it() -> None:
    doc = _vault(land={"kind": "building", "settlement": w.TOWN, "terrain": "temperate", "setting": "plain"})
    before, after = w.sim(doc), w.sim(_find(doc, VAULT))
    assert after["world_model"]["locations"][VAULT]["found_after"] == 0
    assert kinds_in(after, w.TOWN) == kinds_in(before, w.TOWN) and stalls(after["world_model"]) == stalls(before["world_model"])
    atlas = _drawn(_find(doc, VAULT)).atlas
    unit = unit_at(atlas, after["world_model"], w.TOWN)
    assert VAULT not in unit["places"] and unit_at(atlas, after["world_model"], VAULT) == unit
    assert bed_of(after, "npc:nobody") == bed_of(before, "npc:nobody")


def test_a_hidden_mine_is_no_ground_the_world_is_known_to_bear() -> None:
    doc = w.document()
    model = w.sim(doc)["world_model"]
    model["locations"] = {w.TOWN: model["locations"][w.TOWN]}
    model["locations"]["loc:h:mine"] = {"name": "A Mine", "hidden": True, "land": {"kind": "site", "site": "mine"}}
    assert not stands.borne(w.sim(doc), "metal")
    model["locations"]["loc:h:mine"]["hidden"] = False
    assert stands.borne(w.sim(doc), "metal")



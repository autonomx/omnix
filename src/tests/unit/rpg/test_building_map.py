"""A place raised in play on the drawn maps and on the turn's own (docs/rpg/design/building-and-places.md, section 8.4):
it stands on its lot and nothing else on any map moves."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.places import known as K, raising
from app.apps.rpg.world import map_people, map_raised as R
from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX, WORLD_MAP_ID, region_map_id, settlement_map_id
from app.apps.rpg.world.map_drawn import drawn_maps, forget_drawn_maps
from app.apps.rpg.world.map_world_integration import _region_definition, canonical_world_map_model
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_orders import _money, _ordered

ATLAS = w.atlas(w.document())
TOWN_MAP = settlement_map_id(w.TOWN)


@pytest.fixture(autouse=True)
def _fresh():
    forget_drawn_maps()


def _raise(doc: dict, *, kind: str = "house", settlement: str = w.TOWN, lot: int | None = None, name: str = "Ash House",
           **more) -> tuple[dict, str]:
    change = raising.raised(w.sim(doc), kind=kind, settlement=settlement, name=name, day=3, lot=lot, **more)
    return w.made(doc, change), change.place_id


def _drawn(doc: dict):
    return drawn_maps(doc, atlas=ATLAS)


def _objects(doc: dict, map_id: str = TOWN_MAP) -> dict:
    return {item.id: item for item in _drawn(doc).repository.get(map_id).objects}


def test_a_house_stands_on_its_lot_and_nothing_else_in_the_town_changes() -> None:
    doc = w.document()
    lot, where = _drawn(doc).free_lots(w.TOWN)[2]
    assert where.startswith("by ")
    after, place = _raise(doc, lot=lot)
    before, now = _objects(doc), _objects(after)
    changed = [key for key in now if now[key] != before.get(key)]
    assert before.keys() == now.keys() and len(changed) == 1
    house = now[changed[0]]
    assert R.lot_of(house) == lot and house.location_id == place and house.label == "Ash House"
    assert house.child_map_id == INTERIOR_PREFIX + place and R.RAISED_TAG in house.tags
    assert lot not in [index for index, _ in _drawn(after).free_lots(w.TOWN)]
    assert _drawn(after).chain(place)[-1] == INTERIOR_PREFIX + place
    assert _drawn(after).repository.get(INTERIOR_PREFIX + place).level == "interior"


def test_the_world_and_the_region_are_drawn_as_if_nothing_had_been_raised_in_a_town() -> None:
    doc = w.document()
    after, _ = _raise(doc, lot=_drawn(doc).free_lots(w.TOWN)[0][0])
    region = region_map_id(_drawn(doc).model.graph.locations[w.TOWN].region_id)
    for map_id in (WORLD_MAP_ID, region):
        assert _objects(after, map_id) == _objects(doc, map_id)


def test_what_is_drawn_comes_from_the_kind_and_the_words_come_after_the_codes_own() -> None:
    doc = w.document()
    lots = [lot for lot, _ in _drawn(doc).free_lots(w.TOWN)]
    after, place = _raise(doc, kind="workshop", lot=lots[0], name="The Grand Temple", words="A castle with ten towers.",
                          work_id="building:town:1")
    maps = _drawn(after)
    assert maps.atlas.place(place).role == "smithy"
    told = maps.place_text[place]
    assert told.index("The Grand Temple") < told.index("small new workshop") < told.index("ten towers")


def test_a_place_with_no_lot_is_in_the_list_and_not_drawn() -> None:
    doc = w.document()
    after, place = _raise(doc, lot=None)
    before, now = _objects(doc), _objects(after)
    more = [item for key, item in now.items() if key not in before]
    assert len(more) == 1 and more[0].kind == "entrance" and more[0].location_id == place
    assert all(now[key] == item for key, item in before.items())
    assert _drawn(after).chain(place)[-1] == INTERIOR_PREFIX + place


def test_a_lot_held_by_an_order_is_free_for_nobody_else() -> None:
    doc, _ = _ordered("house")  # on lot 3
    assert 3 not in [index for index, _ in _drawn(doc).free_lots(w.TOWN)]
    assert _objects(doc).keys() == _objects(w.document()).keys() and _money(doc)


def test_the_hero_knows_what_is_theirs_and_what_they_pay_for() -> None:
    doc = w.document()
    after, place = _raise(doc, lot=_drawn(doc).free_lots(w.TOWN)[0][0])
    assert K.known_unseen(w.sim(after)) == [place] and place in _drawn(after)._known()
    others, _ = _raise(doc, lot=1, hero=False)
    assert not K.known_unseen(w.sim(others))


def test_people_at_home_stay_where_they_were(monkeypatch) -> None:
    doc = w.document()
    town = _drawn(doc).repository.get(TOWN_MAP)
    people = [f"npc:made:{number}" for number in range(40)]
    from app.apps.rpg.rules import population, routines

    monkeypatch.setattr(population, "population_of", lambda _: {"g": {"places": [w.TOWN], "people": people}})
    monkeypatch.setattr(routines, "whereabouts", lambda *_: {
        npc: type("At", (), {"location_id": ""})() for npc in people})
    before = {marker.id: marker.object_id for marker in map_people.people_at_home(town, w.sim(doc), w.TOWN)}
    houses = {item.id: item for item in town.objects if R.base_role(item) == "house" and item.kind == "building"}
    assert set(before.values()) <= set(houses)
    taken = sorted(set(before.values()) & {key for key, item in houses.items() if "named" not in item.tags})[0]
    after, _ = _raise(doc, lot=R.lot_of(houses[taken]))
    now = {marker.id: marker.object_id for marker in
           map_people.people_at_home(_drawn(after).repository.get(TOWN_MAP), w.sim(after), w.TOWN)}
    assert taken not in now.values()
    assert all(now[key] == house for key, house in before.items() if house != taken)


@pytest.mark.parametrize("count", (4, 9))
def test_on_the_turns_own_map_of_a_region_the_worlds_places_keep_their_points(count: int) -> None:
    doc = w.document()
    after = doc
    for number in range(count):
        after, _ = _raise(after, lot=number, name=f"House {number}")

    def points(document: dict) -> dict:
        model = canonical_world_map_model(document)
        region = model.graph.locations[w.TOWN].region_id
        return {item.location_id: (item.x, item.y) for item in _region_definition(model, region).objects if item.location_id}

    before, now = points(doc), points(after)
    assert all(now[key] == at for key, at in before.items())
    raised = [now[key] for key in now if key.startswith("built:")]
    assert len(raised) == count == len(set(raised))
    assert not set(raised) & set(before.values())


def test_a_house_where_there_is_no_town_is_a_place_of_its_own_beside_its_settlement() -> None:
    doc, hold = w.document(), "location:aurelia:cinderhold"
    w.sim(doc)["world_model"]["locations"][hold]["land"]["settlement"] = "settlement:the-hold"  # a district's place
    region = region_map_id(_drawn(doc).model.graph.locations[hold].region_id)
    before = _drawn(doc).repository.get(region)
    after, place = _raise(doc, settlement="settlement:the-hold")
    now = _drawn(after).repository.get(region)
    drawn = {item.id: item for item in now.objects}
    old = {item.id: item for item in before.objects if item.location_id or item.kind == "gate"}
    assert all(drawn[key] == item for key, item in old.items())
    more = [item for item in now.objects if item.location_id == place]
    assert len(more) == 1 and (more[0].x, more[0].y) not in {(item.x, item.y) for item in old.values()}
    assert now.bounds == before.bounds
    roads = {road.route_id: road for road in now.route_geometry}
    assert all(roads[road.route_id] == road for road in before.route_geometry)
    assert _drawn(after).chain(place)[-1] == INTERIOR_PREFIX + place

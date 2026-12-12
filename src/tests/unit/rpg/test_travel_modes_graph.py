"""Travel modes, phase 1a (docs/rpg/design/travel-modes.md, sections 5 and 19): the route graph keeps each route, the
one edge formula, the soonest-arrival search, and spots named by their route."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.core.wayside_spots import route_qualified, wayside_id, wayside_spot
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.ways import edge_minutes, half_up, track_pace, ways_of
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.session.turn.travel_search import Means, project, soonest
from app.apps.rpg.world.travel_graph import road_open, travel_graph_for_state


def _place(name):
    return {"name": name, "exits": {}}


def _world(routes, places=("a", "b", "c", "d", "e")):
    return {"start_location_id": "a", "locations": {place: _place(place.upper()) for place in places},
            "routes": routes, "npcs": {}}


def _campaign(world, *, at="a", needs=False):
    simulation = {"world_model": world, "tick": 1,
                  "player_state": {"location_id": at, "inventory_state": {"items": []}, "party_state": {}},
                  "quest_state": {"quests": []}}
    if not needs:
        simulation["survival_state"] = {"enabled": False}
    return {"manifest": {"turn_count": 1}, "state": {"turn_count": 1, "world": {}}, "runtime_state": {},
            "simulation_state": simulation}


SYNTHETIC = [  # two long roads against three short ones (section 5's synthetic graph)
    {"id": "long1", "from": "a", "to": "b", "travel_time": "50 minutes"},
    {"id": "long2", "from": "b", "to": "e", "travel_time": "50 minutes"},
    {"id": "short1", "from": "a", "to": "c", "travel_time": "20 minutes"},
    {"id": "short2", "from": "c", "to": "d", "travel_time": "20 minutes"},
    {"id": "short3", "from": "d", "to": "e", "travel_time": "20 minutes"},
]


def test_the_quickest_way_beats_the_fewest_roads() -> None:
    campaign = _campaign(_world(SYNTHETIC))
    simulation = campaign["simulation_state"]
    found = soonest(travel_graph_for_state(simulation), simulation, [(None, "a", 0)], "e", minute=0, awake=0,
                    means=Means(), camps=False)
    assert found is not None and [edge.route_id for edge in found.edges] == ["short1", "short2", "short3"]
    assert found.arrival == 60
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="e"), campaign)
    assert not went.refused and went.minutes == 60
    assert [change.location_id for change in went.changes if change.type == "location_changed"] == ["c", "d", "e"]


def test_a_way_with_a_little_less_marching_but_one_more_camp_loses() -> None:
    # Fifteen hours awake: one road of 6 h camps partway (more than 4 h left at 16 h awake); 4 h and then 2 h 20
    # march 20 minutes more but push on to arrive the same night.
    assert project(360, 15 * 60, camps=True)[0] == 60 + 480 + 300
    routes = [{"id": "one", "from": "a", "to": "e", "travel_time": "6 hours"},
              {"id": "two1", "from": "a", "to": "c", "travel_time": "4 hours"},
              {"id": "two2", "from": "c", "to": "e", "travel_time": "140 minutes"}]
    simulation = _campaign(_world(routes))["simulation_state"]
    found = soonest(travel_graph_for_state(simulation), simulation, [(None, "a", 0)], "e", minute=0,
                    awake=15 * 60, means=Means(), camps=True)
    assert [edge.route_id for edge in found.edges] == ["two1", "two2"] and found.arrival == 380


def test_equal_arrivals_go_to_fewer_roads_then_route_ids() -> None:
    routes = [{"id": "b-road", "from": "a", "to": "e", "travel_time": "40 minutes"},
              {"id": "a-road", "from": "a", "to": "e", "travel_time": "40 minutes"},
              {"id": "x1", "from": "a", "to": "c", "travel_time": "20 minutes"},
              {"id": "x2", "from": "c", "to": "e", "travel_time": "20 minutes"}]
    simulation = _campaign(_world(routes))["simulation_state"]
    found = soonest(travel_graph_for_state(simulation), simulation, [(None, "a", 0)], "e", minute=0, awake=0,
                    means=Means(), camps=False)
    assert [edge.route_id for edge in found.edges] == ["a-road"]


def test_parallel_routes_are_both_edges_and_flags_and_one_way_reach_them() -> None:
    routes = [{"id": "road", "from": "a", "to": "b", "travel_time": "3 hours"},
              {"id": "ferry", "from": "a", "to": "b", "travel_time": "1 hour", "ways": ["water"]},
              {"id": "chute", "from": "b", "to": "c", "travel_time": "10 minutes", "one_way": True},
              {"id": "gate", "from": "a", "to": "d", "travel_time": "10 minutes", "required_flags": ["gate_open"]}]
    simulation = _campaign(_world(routes))["simulation_state"]
    graph = travel_graph_for_state(simulation)
    a_to_b = [edge for edge in graph.outgoing("a") if edge.to_location == "b"]
    assert sorted(edge.route_id for edge in a_to_b) == ["ferry", "road"]
    ferry = next(edge for edge in a_to_b if edge.route_id == "ferry")
    assert ferry.ways == ("water",) and ferry.minutes == 60
    assert road_open(ferry, simulation) == "no_way"  # water is a line's way only
    assert not road_open(ferry, simulation, ways=frozenset({"water"}))
    assert [edge.to_location for edge in graph.outgoing("c")] == []  # the chute runs one way
    gate = next(edge for edge in graph.outgoing("a") if edge.route_id == "gate")
    assert road_open(gate, simulation) == "barred"
    assert ways_of({}) == ("road",)


def test_walking_takes_the_road_not_the_ferry() -> None:
    routes = [{"id": "road", "from": "a", "to": "b", "travel_time": "3 hours"},
              {"id": "ferry", "from": "a", "to": "b", "travel_time": "1 hour", "ways": ["water"]}]
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="b"), _campaign(_world(routes)))
    assert not went.refused and went.minutes == 180


def test_a_route_needing_a_permit_is_open_only_to_its_holder() -> None:
    routes = [{"id": "toll", "from": "a", "to": "b", "travel_time": "1 hour", "requires": ["harbour_pass"]}]
    campaign = _campaign(_world(routes))
    simulation = campaign["simulation_state"]
    edge = travel_graph_for_state(simulation).outgoing("a")[0]
    assert road_open(edge, simulation) == "requires:harbour_pass"
    simulation["player_state"]["inventory_state"]["items"] = [{"item_id": "p", "name": "Pass",
                                                               "permit": "harbour_pass"}]
    assert not road_open(edge, simulation)


def test_the_one_formula_rounds_once_and_the_track_takes_a_rides_advantage_only() -> None:
    simulation = _campaign(_world([]))["simulation_state"]
    minutes, effect = edge_minutes(simulation, {"travel_time": "20 minutes"}, "b", 0, means_k=1100)
    assert minutes == 22 and effect.none
    assert edge_minutes(simulation, {"travel_time": "25 minutes"}, "b", 0, means_k=1250)[0] == half_up(25 * 1250, 1000)
    assert track_pace(600) == 810 and track_pace(800) == 1000 and track_pace(1100) == 1100


def test_a_spot_names_its_route_and_an_old_spot_means_the_first_route() -> None:
    spot = wayside_spot(wayside_id("b", "a", 0.25, "ferry"))
    assert spot is not None and spot.route == "ferry" and spot.ends == ("a", "b") and spot.step == 15
    assert spot.pair_id == "wayside:15:a|b"
    routes = [{"id": "road", "from": "a", "to": "b"}, {"id": "ferry", "from": "a", "to": "b"}]
    assert route_qualified("wayside:15:a|b", routes) == "wayside:15:a|b#road"
    assert route_qualified("loc:x", routes) == "loc:x"
    assert wayside_spot("wayside:15:a|b#") is None


def test_a_journey_stopped_on_a_road_names_that_road_and_goes_on_by_it() -> None:
    routes = [{"id": "long", "from": "a", "to": "b", "travel_time": "4 hours"},
              {"id": "short", "from": "a", "to": "b", "travel_time": "2 hours"}]
    campaign = _campaign(_world(routes), at=wayside_id("a", "b", 0.5, "long"))
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="b"), campaign)
    assert not went.refused and went.minutes == 120  # half of the long road, not of the short one
    document, _ = reduce(copy.deepcopy(campaign), went.changes)
    assert document["simulation_state"]["player_state"]["location_id"] == "b"


def test_the_upgrade_gives_every_stored_spot_its_route() -> None:
    from app.apps.rpg.session.upgrades.travel_modes import upgrade_travel_modes

    routes = [{"id": "road", "from": "a", "to": "b", "travel_time": "1 hour"},
              {"id": "ferry", "from": "a", "to": "b", "travel_time": "1 hour", "ways": ["water"]}]
    campaign = _campaign(_world(routes), at="wayside:10:a|b")
    campaign["simulation_state"]["visited"] = {"wayside:10:a|b": 3, "a": 1}
    campaign["state"]["current_location_id"] = "wayside:10:a|b"
    upgraded = upgrade_travel_modes(campaign)
    assert upgraded["simulation_state"]["player_state"]["location_id"] == "wayside:10:a|b#road"
    assert list(upgraded["simulation_state"]["visited"]) == ["wayside:10:a|b#road", "a"]
    assert upgraded["state"]["current_location_id"] == "wayside:10:a|b#road"

"""Travel modes phase 3 (docs/rpg/design/travel-modes.md, "Phase 3 in detail"; Q-338 to Q-342): the Forge's way and
access, permits, breakdowns and theft."""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache

import pytest

from app.apps.rpg.foundation.state.changes import RideMarked, RideMoved
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import permits, rides
from app.apps.rpg.rules.economy import carrying

from .test_travel_modes_means import _campaign, _go, _row, _with


# -- the Forge's way and access (Q-342) -------------------------------------------------------------------------------
def test_a_signatures_way_and_access_must_agree_with_its_access_mode() -> None:
    from app.apps.rpg.genesis.forge.world_forge_spatial_routes import route_way_findings, signature_way

    assert route_way_findings({"access_mode": "foot_route"}) == ()  # older signatures stay valid
    assert route_way_findings({"access_mode": "Water crossing", "way": "Water"}) == ()
    assert route_way_findings({"access_mode": "foot_route", "way": "rail"}) == ("travel_route_way_not_foot_route",)
    assert route_way_findings({"access_mode": "foot_route", "way": "road", "required_access": "permit"}) \
        == ("travel_route_permit_needs_controlled_vehicle",)
    assert route_way_findings({"access_mode": "controlled_vehicle", "way": "road", "required_access": "none"}) \
        == ("travel_route_controlled_vehicle_needs_permit",)
    assert route_way_findings({"access_mode": "public_transit", "way": "hover"}) == ("travel_route_way_invalid",)
    assert signature_way({"access_mode": "controlled_vehicle", "way": "road", "required_access": "permit"}) \
        == (("road",), True, False)
    assert signature_way({"access_mode": "public_transit", "way": "rail"}) == (("rail",), False, True)
    assert signature_way({"access_mode": "portal_gate", "required_access": "none"}) == ((), False, False)
    assert signature_way({"access_mode": "foot_route", "way": "rail"}) == ((), False, False)  # disagreeing: nothing


def test_the_deterministic_profile_writes_a_way_and_access_that_agree() -> None:
    from app.apps.rpg.genesis.forge.world_forge_spatial_routes import (deterministic_spatial_route_signature,
                                                                         route_way_findings)

    signatures = [deterministic_spatial_route_signature(index) for index in range(12)]
    assert all(route_way_findings(row) == () for row in signatures)
    by_mode = {row["access_mode"]: row for row in signatures}
    assert by_mode["controlled_vehicle"]["required_access"] == "permit"
    assert by_mode["water_crossing"]["way"] == "water" and "way" not in by_mode["portal_gate"]


def test_spatial_reachability_reports_a_disagreeing_signature() -> None:
    from app.apps.rpg.genesis.worlds.generation_spatial_reachability import spatial_reachability_issues

    rows = [{"topic_id": "places", "content": {"entities": [
        {"id": "place:a", "kind": "place", "connected_place_ids": ["place:b"],
         "travel_route_signature": {"travel_time_band": "district_hour", "access_mode": "foot_route", "way": "rail",
                                    "route_blocker": "checkpoint", "failure_condition": "delay",
                                    "capacity_class": "convoy", "information_delay": "hours"}},
        {"id": "place:b", "kind": "place", "connected_place_ids": ["place:a"],
         "travel_route_signature": {"travel_time_band": "district_hour", "access_mode": "foot_route",
                                    "route_blocker": "checkpoint", "failure_condition": "delay",
                                    "capacity_class": "convoy", "information_delay": "hours"}}]}}]
    graph = {"metadata": {"spatial_route_contract": {"domain_ids": ["places"], "depth": "quick"}},
             "nodes": [{"topic_id": "places", "metadata": {"spatial_route_contract": {"required": True}}}]}
    codes = {issue.code for issue in spatial_reachability_issues(rows, graph)}
    assert "travel_route_way_not_foot_route" in codes


@lru_cache(maxsize=1)
def _forged() -> tuple[dict, dict, dict]:
    """A deterministic forged world's canon and topology before its travel is written in, and the world."""
    from app.apps.rpg.genesis.forge.world_forge_default import ReferenceSafeWorldForgeGenerator
    from app.apps.rpg.genesis.forge.world_forge_deterministic import DeterministicWorldForgeGenerator
    from app.apps.rpg.genesis.forge.world_forge_generation import generate_campaign_topics
    from app.apps.rpg.genesis.forge.world_forge_profile_generation import resolve_or_generate_genre_profile
    from app.apps.rpg.genesis.forge.world_forge_profile_graph import build_profile_topic_graph
    from app.apps.rpg.genesis.worlds.generation_jobs import canonical_hash
    from app.apps.rpg.genesis.worlds.generation_publication import compile_world_generation_publication

    profile = resolve_or_generate_genre_profile(genre="classic fantasy", description="Towns along a river.").profile
    graph = build_profile_topic_graph(profile, campaign_template="open_world", depth="quick", tone="hopeful",
                                      starting_location="place:harbor", runtime_capabilities={"living_world": True})
    context = {"world_id": "world:p3", "campaign_template": "open_world", "genre": "classic fantasy",
               "tone": "hopeful", "starting_location": "place:harbor",
               "world_brief": {"title": "River Towns", "description": "Towns along a river.",
                               "genre": "classic fantasy", "tone": "hopeful", "campaign_template": "open_world"},
               "resolved_genre_profile": profile.as_dict(), "resolved_profile_hash": profile.content_hash}
    generated = generate_campaign_topics(graph, generator=ReferenceSafeWorldForgeGenerator(
        DeterministicWorldForgeGenerator()), seed=17, campaign_context=context)
    rows = [{"topic_id": topic.topic_id, "status": "ready", "content": topic.as_dict(),
             "content_hash": canonical_hash(topic.as_dict())} for topic in generated.topics]
    world = {"id": "world:p3", "title": "River Towns", "genre": "classic fantasy", "seed": 17,
             "metadata": {"starting_location": "place:harbor"}}
    publication = compile_world_generation_publication(
        run={"run_id": "run:p3", "draft_revision": 1, "graph": graph.as_dict(),
             "context": {"generation_context": context}, "settings": {"generator_version": "deterministic-v1"}},
        world=world, topic_rows=rows, revision=1)
    revision = publication.world_revision
    assert publication.world_release.certification["launch_ready"] is True
    canon = {key: value for key, value in dict(revision.canon).items() if key != "travel"}
    return canon, {**dict(revision.topology), "routes": []}, world


def _signed(**signatures: dict) -> tuple[dict, dict]:
    from app.apps.rpg.genesis.forge.world_forge_travel import forged_travel

    canon, topology, world = deepcopy(_forged())
    for place, signature in signatures.items():
        entity = canon["entities"][place.replace("_", ":", 1)]
        entity["travel_route_signature"] = {**entity["travel_route_signature"], **signature}
        for key in ("way", "required_access"):
            if key not in signature:
                entity["travel_route_signature"].pop(key, None)
    return forged_travel(canon, topology, world)


def _route_to(topology: dict, place: str) -> dict:
    return next(route for route in topology["routes"] if place in (route["from"], route["to"]))


def test_a_forged_world_publishes_its_ways_and_lines_and_they_pass_release_validation() -> None:
    from app.apps.rpg.rules import lines

    from app.apps.rpg.genesis.forge.world_forge_travel import forged_travel

    canon, topology, world = deepcopy(_forged())
    canon, topology = forged_travel(canon, topology, world)
    assert canon["travel"]["era"] == "pre_industrial"
    assert topology["routes"] and all("ways" in route for route in topology["routes"]
                                      if not route["id"].startswith("route:joined:"))
    world_model = {"routes": topology["routes"], "locations": {}}
    assert lines.findings(canon["travel"], world_model) == []


def test_a_water_crossing_gets_a_boat_and_a_controlled_vehicle_a_permit() -> None:
    canon, topology = _signed(place_tide_2={"access_mode": "water_crossing", "way": "water",
                                            "required_access": "none"},
                              place_harbor={"access_mode": "foot_route", "way": "road", "required_access": "none"})
    route = _route_to(topology, "place:tide_2")
    assert route["ways"] == ["water"]
    boat = next(line for line in canon["travel"]["lines"] if line["legs"] == [[route["id"]]])
    assert boat["role"] == "boat" and boat["stops"] == [route["from"], route["to"]]
    canon, topology = _signed(place_tide_2={"access_mode": "controlled_vehicle", "way": "road",
                                            "required_access": "permit"},
                              place_harbor={"access_mode": "foot_route", "way": "road", "required_access": "none"})
    route = _route_to(topology, "place:tide_2")
    assert route["requires"] == [f"permit:{canon['entities']['place:tide_2']['region_id']}"]


def test_a_rail_corridor_with_no_rail_in_the_era_stays_a_road() -> None:
    canon, topology = _signed(place_tide_2={"access_mode": "rail_corridor", "way": "rail", "required_access": "none"},
                              place_harbor={"access_mode": "portal_gate"}, place_glass_3={"access_mode": "portal_gate"})
    assert "ways" not in _route_to(topology, "place:tide_2")
    assert not canon.get("travel", {}).get("lines")


def test_a_world_whose_places_name_no_way_is_left_as_it_was() -> None:
    canon, topology = _signed(place_tide_2={"access_mode": "portal_gate"}, place_harbor={"access_mode": "portal_gate"},
                              place_glass_3={"access_mode": "portal_gate"})
    assert "travel" not in canon and topology["routes"] == []


# -- permits (Q-338) --------------------------------------------------------------------------------------------------
def _gated(*, copper: int = 500) -> dict:
    document = _campaign(copper=copper)
    world = document["simulation_state"]["world_model"]
    world["locations"]["gate"] = {"name": "Gate", "region_id": "r2"}
    world["routes"].append({"from": "far", "to": "gate", "travel_time": "30 minutes", "requires": ["permit:r2"]})
    world["travel"]["permits"] = permits.resolved({}, world, 10)
    return document


def test_an_unauthored_permit_is_two_meals_sold_in_the_nearest_settlement() -> None:
    world = _gated()["simulation_state"]["world_model"]
    assert world["travel"]["permits"] == [{"id": "permit:r2", "name": "Travel permit",
                                           "description": "Leave to travel a road the law keeps.", "price": 20,
                                           "sold_in": "town"}]
    own = permits.resolved({"permits": [{"id": "permit:r2", "name": "Gate pass", "price": 5000, "sold_in": "town"}]},
                           world, 10)
    assert (own[0]["name"], own[0]["price"]) == ("Gate pass", 50)
    out_of_band = permits.resolved({"permits": [{"id": "permit:r2", "price": 999_000}]}, world, 10)
    assert out_of_band[0]["price"] == 20  # outside its band: the default


def test_a_road_needing_a_permit_is_refused_with_its_name_and_where_it_is_sold() -> None:
    document = _gated()
    document["simulation_state"]["player_state"]["location_id"] = "far"
    refused = _go(document, "gate")
    assert refused.refused
    assert "needs a permit you do not hold: Travel permit. The permit office in Town sells it." in refused.lines[0]


def test_the_permit_office_sells_a_permit_that_opens_the_road() -> None:
    from app.apps.rpg.foundation.state.changes import ItemAdded
    from app.apps.rpg.foundation.state.sections import copper_in
    from app.apps.rpg.rules.economy.markets import market_providers, permit_definitions
    from app.apps.rpg.rules.economy_figures import PERMITS_PREFIX

    document = _gated()
    world = document["simulation_state"]["world_model"]
    model = {"settlements": {"town": {"anchor": "town"}},
             "holders": {f"{PERMITS_PREFIX}town": {"kind": "seller", "settlement": "town"}}}
    providers, offers = market_providers(world, model)
    offer = offers[f"{PERMITS_PREFIX}town"][0]
    assert providers[f"{PERMITS_PREFIX}town"]["provider_name"] == "Permit office"
    assert (offer["label"], copper_in(offer["price"]), offer["stock"]) == ("Travel permit", 20, None)
    world["item_definitions"] = permit_definitions(world)
    from app.apps.rpg.rules.economy.trade import bought_items

    made = bought_items(document["simulation_state"], offer["effects"]["items_added"][0], label=offer["label"],
                        count=1, offer_copper=20)
    assert isinstance(made[0], ItemAdded) and made[0].fields.get("permit") == "permit:r2"
    holding = reduce(document, made)[0]
    holding["simulation_state"]["player_state"]["location_id"] = "far"
    went = _go(holding, "gate")
    assert not went.refused, went.lines


# -- breakdowns and repair (Q-339) ------------------------------------------------------------------------------------
def _rolls(monkeypatch: pytest.MonkeyPatch, prefix: str, value: int) -> None:
    from app.apps.rpg.rules import fight_core as runtime_core

    real = runtime_core.deterministic_roll

    def rolled(seed: str, low: int, high: int) -> int:
        if seed.startswith(prefix) and not seed.endswith("|where"):
            return low + value - 1 if value else low
        return real(seed, low, high)

    monkeypatch.setattr(runtime_core, "deterministic_roll", rolled)


def test_kit_wagons_and_vehicles_break_down_and_animals_never() -> None:
    fantasy = rides.resolved({"genre": "fantasy"}, {"locations": {}})["rides"]
    modern = rides.resolved({"genre": "modern"}, {"locations": {}})["rides"]
    assert (fantasy["ox_cart"]["breakdown"], fantasy["riding_horse"]["breakdown"], modern["car"]["breakdown"]) \
        == (10, 0, 20)
    assert rides.out_of_band({**rides.KITS["modern"]["rides"][2], "breakdown": 201})


def test_a_breakdown_leaves_the_ride_broken_on_the_road_and_the_party_walks_on(monkeypatch) -> None:
    _rolls(monkeypatch, "breakdown|", 1)
    document = _with(_campaign(), "car")
    went = _go(document, "far")
    after = reduce(document, went.changes)[0]
    row = _row(after, "carry:car:1")
    assert rides.place_of(row)[0] == "parked" and rides.place_of(row)[1].startswith("wayside:")
    assert row["broken"] is True and after["simulation_state"]["player_state"]["location_id"] == "far"
    assert any("breaks down on the road to Far; you leave it there and walk on" in line for line in went.lines)


def test_no_breakdown_when_the_roll_is_high(monkeypatch) -> None:
    _rolls(monkeypatch, "breakdown|", 1_000_000)
    document = _with(_campaign(), "car")
    after = reduce(document, _go(document, "far").changes)[0]
    assert rides.place_of(_row(after, "carry:car:1"))[0] == "with_party"


def _repairer(document: dict) -> dict:
    world = document["simulation_state"]["world_model"]
    world["providers"] = {"smith:town": {"provider_id": "smith:town", "provider_name": "Smith", "location_id": "town",
                                         "settlement": "town", "service_kinds": ["repair"]}}
    return document


def test_a_broken_ride_cannot_be_taken_and_is_mended_and_brought_in_by_a_repairer(monkeypatch) -> None:
    from app.apps.rpg.foundation.core.wayside_spots import wayside_id
    from app.apps.rpg.rules import ride_acts
    from app.apps.rpg.rules.pricing import median_meal

    document = _with(_campaign(copper=100_000), "car")
    spot = wayside_id("town", "far", 0.5)
    broken = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id=spot),
                               RideMarked(item_id="carry:car:1", marks={"broken": True})])[0]
    simulation = broken["simulation_state"]
    assert ride_acts.repair(simulation, "").refused  # no repairer here
    mended_here = _repairer(deepcopy(broken))
    done = ride_acts.repair(mended_here["simulation_state"], "")
    assert not done.refused, done.lines
    price = rides.definition_of(simulation, "car")["price"]
    paid = next(change for change in done.changes if change.type == "purse_changed")
    meal = median_meal(simulation["world_model"])
    assert -paid.delta_copper == price // 10 + 5 * meal  # ten hours' road, half of it: five walking hours
    after = reduce(mended_here, done.changes)[0]
    row = _row(after, "carry:car:1")
    assert rides.place_of(row) == ("parked", "town") and row["broken"] is False
    assert not ride_acts.take(after["simulation_state"], "").refused
    at_spot = deepcopy(broken)
    at_spot["simulation_state"]["player_state"]["location_id"] = spot
    assert ride_acts.take(at_spot["simulation_state"], "").refused


def test_a_repair_bought_mends_a_broken_ride_and_costs_nothing_when_none_is() -> None:
    """Gear repair sold for 43 credits did nothing: gear does not wear out (the Vesper-9 playthrough)."""
    from app.apps.rpg.rules.economy.trade import buy

    document = _repairer(_with(_campaign(copper=100_000), "car"))
    simulation = document["simulation_state"]
    simulation["world_model"]["offers"] = {"smith:town": [{
        "offer_id": "smith:town:repair", "service_kind": "repair", "label": "Repairs", "price": {"silver": 4}, "effects": {}}]}
    simulation["present_npc_state"] = {"present_npc_ids": ["smith:town"]}
    nothing = buy(simulation, "smith:town:repair")
    assert nothing.refused and not nothing.changes and "nothing that needs mending" in nothing.lines[0]
    assert "a tenth of the ride's price" in buy(simulation).lines[0]
    broken = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town"),
                               RideMarked(item_id="carry:car:1", marks={"broken": True})])[0]
    mended = buy(broken["simulation_state"], "smith:town:repair")
    assert not mended.refused and mended.minutes == 60, mended.lines
    assert _row(reduce(broken, mended.changes)[0], "carry:car:1")["broken"] is False


def test_who_mends_a_broken_ride_is_told_of_the_people_the_hero_knows() -> None:
    """The Vesper-9 playthrough: "Who around here could mend my broken e-bike?" only told who was in the room."""
    from app.apps.rpg.rules import ride_acts

    whole = _with(_campaign(copper=100_000), "car")
    broken = reduce(whole, [RideMoved(item_id="carry:car:1", place="parked", place_id="town"),
                            RideMarked(item_id="carry:car:1", marks={"broken": True})])[0]
    ask = "Who around here could mend my broken car?"
    assert ride_acts.menders_told(whole["simulation_state"]) == ""
    assert not ride_acts.asks_who_mends(whole["simulation_state"], ask)
    assert ride_acts.asks_who_mends(broken["simulation_state"], ask)
    assert not ride_acts.asks_who_mends(broken["simulation_state"], "Who fixed the election?")
    assert "No one you know of" in ride_acts.menders_told(broken["simulation_state"])
    here = _repairer(deepcopy(broken))["simulation_state"]
    here["world_model"].setdefault("npcs", {})["smith:town"] = {"name": "Ilse", "location_id": "town"}
    assert ride_acts.menders_told(here).startswith("Ilse does repairs in this town: mending the")
    paid = next(change for change in ride_acts.repair(here, "").changes if change.type == "purse_changed")
    offered = ride_acts.mending_offered(here, "smith:town", "Ilse, can you mend my car?")
    from app.apps.rpg.rules.economy.trade import coins

    assert coins(-paid.delta_copper, here) in offered and coins(-paid.delta_copper, here) in ride_acts.menders_told(here)
    assert ride_acts.mending_offered(here, "smith:town", "Ilse, how is trade?") == ""
    assert ride_acts.mending_offered(here, "someone-else", "Can you mend my car?") == ""
    here["world_model"]["providers"]["smith:town"].update(location_id="far", settlement="far")
    assert "No one you know of" in ride_acts.menders_told(here)
    here["hero_knowledge"] = {"entries": {key: {"kind": "met"} for key in ("smith:town", "far")}}
    assert "Ilse does repairs, at Far: " in ride_acts.menders_told(here)


# -- theft (Q-340) ----------------------------------------------------------------------------------------------------
def test_a_ride_left_on_the_road_may_be_stolen_and_found_again_for_nothing(monkeypatch) -> None:
    from app.apps.rpg.rules import ride_acts

    _rolls(monkeypatch, "ride_theft|", 1)
    document = _with(_campaign(), "riding_horse")
    left = reduce(document, [RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="farm")])[0]
    changes, lines = carrying.daily(left["simulation_state"], from_day=1, to_day=1)
    after = reduce(left, changes)[0]
    row = _row(after, "carry:riding_horse:1")
    assert rides.place_of(row) == ("parked", "town") and row["stolen"] is True
    assert [line for line in lines if not line.startswith("Feed")] == ["Your riding horse left at Farm is stolen in the night; the tracks lead toward Town."]
    purse = after["simulation_state"]["player_state"]["currency"]["copper"]
    changes, _ = carrying.daily(after["simulation_state"], from_day=2, to_day=2)
    assert not [change for change in changes if change.type == "purse_changed"]  # no feed or keep while stolen
    done = ride_acts.take(after["simulation_state"], "")
    taken = reduce(after, done.changes)[0]
    assert _row(taken, "carry:riding_horse:1")["stolen"] is False
    assert taken["simulation_state"]["player_state"]["currency"]["copper"] == purse


def test_paid_storage_keeps_a_ride_safe_and_a_hired_or_accompanying_one_is_never_stolen(monkeypatch) -> None:
    _rolls(monkeypatch, "ride_theft|", 1)
    document = _with(_campaign(), "riding_horse")
    stabled = reduce(document, [RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="town")])[0]
    changes, lines = carrying.daily(stabled["simulation_state"], from_day=1, to_day=1)
    assert not any(change.type == "ride_moved" for change in changes)
    assert lines == ["Feed for your animals: 2 copper.", "Storage for your rides: 1 copper."]
    changes, lines = carrying.daily(document["simulation_state"], from_day=1, to_day=1)  # with the party
    assert not any(change.type == "ride_moved" for change in changes)


def test_unpaid_storage_in_a_settlement_is_the_lower_chance(monkeypatch) -> None:
    _rolls(monkeypatch, "ride_theft|", carrying.THEFT_IN_A_SETTLEMENT + 1)
    document = _with(_campaign(copper=0), "car")
    parked = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town")])[0]
    changes, _ = carrying.daily(parked["simulation_state"], from_day=1, to_day=1)
    assert not any(change.type == "ride_moved" for change in changes)
    _rolls(monkeypatch, "ride_theft|", carrying.THEFT_IN_A_SETTLEMENT)
    changes, _ = carrying.daily(parked["simulation_state"], from_day=1, to_day=1)
    assert any(change.type == "ride_moved" for change in changes)


def test_a_line_passenger_needs_no_permit(monkeypatch) -> None:
    from . import test_travel_modes_passage as passage_tests

    passage_tests._no_event(monkeypatch)
    document = passage_tests._campaign(passage_tests.COACH)
    world = document["simulation_state"]["world_model"]
    next(route for route in world["routes"] if route["to"] == "city")["requires"] = ["permit:r2"]
    world["travel"]["permits"] = permits.resolved({}, world, 10)
    went = passage_tests._take(document, "coach", "city")
    assert not went.refused, went.lines
    assert passage_tests._here(passage_tests._after(document, went)) == "city"
    document["simulation_state"]["player_state"]["location_id"] = "mid"
    walked = _go(document, "city")
    assert walked.refused and "needs a permit you do not hold" in walked.lines[0]


def test_the_permit_office_is_never_only_behind_the_road_it_opens() -> None:
    document = _gated()
    world = document["simulation_state"]["world_model"]
    world["locations"]["gate"]["land"] = {"kind": "town", "size": "town", "settlement": "gate"}
    assert permits.resolved({}, world, 10)[0]["sold_in"] == "town"  # gate is nearer, but beyond the gate
    behind = permits.resolved({"permits": [{"id": "permit:r2", "sold_in": "gate"}]}, world, 10)
    assert behind[0]["sold_in"] == "town"
    world["routes"].append({"from": "ridge", "to": "gate", "travel_time": "30 minutes"})  # another way in, open
    assert permits.resolved({}, world, 10)[0]["sold_in"] == "gate"


def test_a_night_out_with_the_party_is_never_a_night_left_to_thieves(monkeypatch) -> None:
    _rolls(monkeypatch, "ride_theft|", 1)
    document = _with(_campaign(), "riding_horse")
    left = reduce(document, [RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="farm")])[0]
    _row(left, "carry:riding_horse:1")["nights"] = {"1": "road"}  # it was in camp with the party that night
    changes, _ = carrying.daily(left["simulation_state"], from_day=1, to_day=1)
    assert not any(change.type == "ride_moved" for change in changes)
    changes, _ = carrying.daily(left["simulation_state"], from_day=2, to_day=2)
    assert any(change.type == "ride_moved" for change in changes)


def test_a_ride_stolen_in_a_town_is_taken_to_another(monkeypatch) -> None:
    _rolls(monkeypatch, "ride_theft|", 1)
    document = _with(_campaign(copper=0), "car")
    document["simulation_state"]["world_model"]["locations"]["farm"]["land"] = {
        "kind": "town", "size": "village", "settlement": "farm"}
    parked = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town")])[0]
    changes, lines = carrying.daily(parked["simulation_state"], from_day=1, to_day=1)
    assert [change.place_id for change in changes if change.type == "ride_moved"] == ["farm"]
    assert lines[-1].endswith("the tracks lead toward Farm.")


def test_repair_from_a_room_parks_the_ride_outside_and_a_stolen_ride_is_found_before_it_is_mended() -> None:
    from app.apps.rpg.rules import ride_acts

    document = _repairer(_with(_campaign(copper=100_000), "car"))
    broken = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town"),
                               RideMarked(item_id="carry:car:1", marks={"broken": True})])[0]
    broken["simulation_state"]["player_state"]["location_id"] = "inn"
    done = ride_acts.repair(broken["simulation_state"], "")
    assert not done.refused and done.lines[0].endswith("it waits for you outside.")
    paid = next(change for change in done.changes if change.type == "purse_changed")
    assert -paid.delta_copper == rides.definition_of(broken["simulation_state"], "car")["price"] // 10  # no recovery
    assert rides.place_of(_row(reduce(broken, done.changes)[0], "carry:car:1")) == ("parked", "town")
    stolen = reduce(broken, [RideMarked(item_id="carry:car:1", marks={"stolen": True})])[0]
    refused = ride_acts.repair(stolen["simulation_state"], "")
    assert refused.refused and "was stolen; find it" in refused.lines[0]
    stolen["simulation_state"]["player_state"]["location_id"] = "town"
    found = ride_acts.take(stolen["simulation_state"], "")
    assert not found.refused and "still broken" in found.lines[0]
    row = _row(reduce(stolen, found.changes)[0], "carry:car:1")
    assert row["stolen"] is False and row["broken"] is True and rides.place_of(row) == ("parked", "town")


# -- review round 2 -----------------------------------------------------------------------------------------------
def test_a_ride_left_on_the_way_is_noted_only_for_the_camps_before_it_was_left() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.session.turn.travel import Walked, _nights

    walked = Walked(camps=2, camp_at=(22 * 60, 1440 + 22 * 60))
    noted = {change.item_id: change.nights
             for change in _nights(SimpleNamespace(used=["horse", "cart"]), walked, [("cart", 1)])}
    assert noted == {"horse": {"0": "road", "1": "road"}, "cart": {"0": "road"}}
    assert [change.item_id for change in _nights(SimpleNamespace(used=["cart"]), walked, [("cart", 0)])] == []


def test_a_ride_beside_the_party_s_camp_is_never_stolen(monkeypatch) -> None:
    _rolls(monkeypatch, "ride_theft|", 1)
    document = _with(_campaign(), "riding_horse")
    left = reduce(document, [RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="farm")])[0]
    left["simulation_state"]["player_state"]["location_id"] = "farm"
    changes, _ = carrying.daily(left["simulation_state"], from_day=1, to_day=1)
    assert not any(change.type == "ride_moved" for change in changes)


def test_cans_are_poured_only_into_a_ride_where_it_stands_and_never_a_stolen_one() -> None:
    from app.apps.rpg.rules.ride_acts import act

    document = _with(_campaign(), "motorbike", fuel_units=1)
    document["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": carrying.TANK_FUEL, "definition_id": carrying.TANK_FUEL, "qty": 3, "name": "Petrol (can)"})
    away = reduce(document, [RideMoved(item_id="carry:motorbike:1", place="parked", place_id="farm")])[0]
    assert act(away["simulation_state"], "fill", "").refused
    away["simulation_state"]["player_state"]["location_id"] = "farm"
    assert not act(away["simulation_state"], "fill", "").refused
    stolen = reduce(away, [RideMarked(item_id="carry:motorbike:1", marks={"stolen": True})])[0]
    assert act(stolen["simulation_state"], "fill", "").refused


def test_an_unnamed_repair_or_take_picks_the_ride_it_can_act_on() -> None:
    from app.apps.rpg.rules import ride_acts

    document = _repairer(_with(_campaign(copper=100_000), "car", "ox_cart"))
    both = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town"),
                             RideMoved(item_id="carry:ox_cart:2", place="parked", place_id="town"),
                             RideMarked(item_id="carry:car:1", marks={"broken": True, "stolen": True}),
                             RideMarked(item_id="carry:ox_cart:2", marks={"broken": True})])[0]
    mended = ride_acts.repair(both["simulation_state"], "")
    assert not mended.refused and "ox cart" in mended.lines[0]
    broken_first = reduce(both, [RideMarked(item_id="carry:car:1", marks={"broken": True, "stolen": False}),
                                 RideMarked(item_id="carry:ox_cart:2", marks={"broken": False})])[0]
    taken = ride_acts.take(broken_first["simulation_state"], "")
    assert not taken.refused and "ox cart" in taken.lines[-1]


def test_the_permit_reach_follows_one_way_roads_and_the_refusal_names_a_district_s_town() -> None:
    document = _gated()
    world = document["simulation_state"]["world_model"]
    world["locations"]["gate"]["land"] = {"kind": "town", "size": "town", "settlement": "gate"}
    world["routes"].append({"from": "gate", "to": "ridge", "travel_time": "30 minutes", "one_way": True})
    assert permits.resolved({}, world, 10)[0]["sold_in"] == "town"  # out of the gate only: still behind it
    world["locations"]["town"]["land"]["settlement"] = "burgh"
    world["locations"]["inn"]["land"]["settlement"] = "burgh"
    world["travel"]["permits"] = permits.resolved({}, world, 10)
    assert world["travel"]["permits"][0]["sold_in"] == "burgh"
    document["simulation_state"]["player_state"]["location_id"] = "far"
    assert "The permit office in Inn sells it." in _go(document, "gate").lines[0]


# -- review round 3 -----------------------------------------------------------------------------------------------
def test_a_line_is_held_by_a_closed_season_on_a_road_that_also_needs_a_permit(monkeypatch) -> None:
    from app.apps.rpg.rules.environment.calendar import derive_calendar_state

    from . import test_travel_modes_passage as passage_tests

    passage_tests._no_event(monkeypatch)
    document = passage_tests._campaign(passage_tests.COACH)
    gated = next(route for route in document["simulation_state"]["world_model"]["routes"] if route["to"] == "city")
    gated.update(requires=["permit:r2"], closed_in=[derive_calendar_state(8 * 60 + 190, {})["season_id"]])
    went = passage_tests._take(document, "coach", "city")
    assert not went.refused and went.destination == "mid"  # held at the stop before the closure, as without a permit


def test_every_ride_on_a_road_is_checked_again_after_one_is_left(monkeypatch) -> None:
    _rolls(monkeypatch, "breakdown|", 1)
    document = _with(_campaign(companions=("mira", "tom", "ada", "bo", "cy")), "car", "car")  # cy drives the second
    went = _go(document, "far")
    after = reduce(document, went.changes)[0]
    rows = [_row(after, item) for item in ("carry:car:1", "carry:car:2")]
    assert [(rides.place_of(row)[0], row.get("broken")) for row in rows] == [("parked", True), ("parked", True)]
    assert after["simulation_state"]["player_state"]["location_id"] == "far"
    assert sum("breaks down on the road to Far" in line for line in went.lines) == 2
    assert sum("does repairs could mend it" in line for line in went.lines) == 1


def test_the_ledger_clears_nights_before_the_days_charged() -> None:
    document = _with(_campaign(), "riding_horse")
    _row(document, "carry:riding_horse:1")["nights"] = {"0": "road", "2": "road", "5": "road"}
    changes, _ = carrying.daily(document["simulation_state"], from_day=2, to_day=3)
    marked = [change for change in changes if change.type == "ride_marked"]
    assert marked and marked[-1].cleared == ["0", "2"]


def test_a_ride_named_by_its_kind_is_the_one_the_act_can_carry_out() -> None:
    from app.apps.rpg.rules import ride_acts

    document = _with(_campaign(), "car", "car")
    both = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town"),
                             RideMoved(item_id="carry:car:2", place="parked", place_id="town"),
                             RideMarked(item_id="carry:car:1", marks={"broken": True})])[0]
    taken = ride_acts.take(both["simulation_state"], "car")
    assert not taken.refused
    assert rides.place_of(_row(reduce(both, taken.changes)[0], "carry:car:2"))[0] == "with_party"

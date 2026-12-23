"""Travel on the pipeline (RQ-2.1): roads, their time, who is there, quests advanced; refusals change nothing."""
from __future__ import annotations

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.quest.arrival import arrival_changes
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel import resolve_travel

WORLD = {
    "start_location_id": "loc:grove",
    "locations": {
        "loc:grove": {"name": "The Grove", "exits": {"east": "loc:village"}, "present_npcs": [{"id": "npc:liora", "name": "Liora"}]},
        "loc:village": {"name": "The Village", "description": "Farms and gate scars.", "region_id": "region:march",
                        "exits": {"west": "loc:grove", "north": "loc:ruins"},
                        "present_npcs": [{"id": "npc:orik", "name": "Orik"}]},
        "loc:ruins": {"name": "The Ruins", "exits": {"south": "loc:village"}},
    },
    "routes": [{"from": "loc:grove", "to": "loc:village", "travel_time": "20 minutes"},
               {"from": "loc:village", "to": "loc:ruins", "travel_time": "2 hours"}],
    "npcs": {"npc:orik": {"name": "Orik"}, "npc:liora": {"name": "Liora"}},
    "items": [{"id": "item:sigil", "name": "Wayfarer Sigil", "type": "trinket"}],
}


def _campaign(quests=()):
    return {
        "manifest": {"turn_count": 2}, "state": {"turn_count": 2, "title": "Wren in The Grove",
                                                 "current_location_name": "The Grove", "world": {}},
        "runtime_state": {"current_scene": {"present_npc_ids": ["npc:liora"]}},
        "simulation_state": {
            "world_model": WORLD, "tick": 3,
            "player_state": {"location_id": "loc:grove", "currency": {"gold": 0, "silver": 0, "copper": 5},
                             "inventory_state": {"currency": {"gold": 0, "silver": 0, "copper": 5}, "items": []},
                             "party_state": {"companions": [{"npc_id": "npc:liora", "name": "Liora"}]}},
            "quest_state": {"quests": [dict(quest) for quest in quests]},
        },
    }


def test_a_journey_moves_the_party_says_who_is_there_and_takes_the_roads_time() -> None:
    campaign = _campaign()
    travel = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:village"), campaign)
    assert not travel.refused and travel.minutes == 20
    # The road's walk on the body first (needs.md), the companion's carried along (party.md, 4), then the arrival;
    # a first visit earns experience.
    assert [change.type for change in travel.changes] == ["turn_counted", "needs_changed", "body_clocked",
                                                          "member_needs_changed", "location_changed", "presence_changed", "time_advanced",
                                                          "experience_gained"]
    assert travel.lines == ["You walk to The Village; the road takes 20 minutes.", "Here: Orik.", "With you: Liora.",
                            "You gain 15 experience."]
    document, _ = reduce(campaign, travel.changes)
    simulation = document["simulation_state"]
    assert simulation["player_state"]["location_id"] == "loc:village" and simulation["previous_location"] == "loc:grove"
    assert simulation["location_state"]["current_location_id"] == "loc:village"
    assert simulation["player_state"]["party_state"]["companions"][0]["location_id"] == "loc:village"
    assert document["state"]["title"] == "Wren in The Village" and document["state"]["current_location_id"] == "loc:village"
    scene = document["runtime_state"]["current_scene"]
    assert scene["location_id"] == "loc:village" and scene["summary"] == "Farms and gate scars."
    assert scene["present_npc_ids"] == ["npc:orik", "npc:liora"]


def test_a_place_further_off_is_one_journey_by_each_place_on_the_way() -> None:
    far = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ruins"), _campaign())
    assert not far.refused and far.destination == "loc:ruins" and far.minutes == 140  # one turn, both roads (EV-7)
    assert far.lines[:2] == ["You walk to The Ruins; the way takes 140 minutes.", "With you: Liora."]
    assert [change.location_id for change in far.changes if change.type == "location_changed"] == ["loc:village",
                                                                                                    "loc:ruins"]


def test_the_way_to_a_place_is_told_when_asked() -> None:
    from app.apps.rpg.session.turn.resolution import resolve_turn

    campaign = _campaign()
    campaign["simulation_state"]["world_model"]["locations"]["loc:island"] = {"name": "The Island", "exits": {}}
    try:
        for place, line in (("loc:village", "The Village is about 20 minutes from here."),
                            ("loc:ruins", "The Ruins is about 140 minutes from here, by way of The Village first."),
                            ("loc:island", "No road you know leads from here to The Island.")):
            told = resolve_turn(PlannedAction(mechanic="look", target_id=place, reason="asks_the_way"), campaign, "Where is it?")
            assert told is not None and told.refused and not told.told and told.lines == [line]
    finally:
        del campaign["simulation_state"]["world_model"]["locations"]["loc:island"]


def test_a_journey_stops_where_a_quests_place_is_reached() -> None:
    campaign = _campaign()
    campaign["simulation_state"]["quest_state"] = {"quests": [{"id": "quest:v", "title": "V", "status": "active",
                                                                "locations": ["loc:village"]}]}
    far = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ruins"), campaign)
    assert far.destination == "loc:village" and far.lines[0] == "You set out for The Ruins and stop at The Village, 20 minutes on. The Ruins is still ahead."


def test_a_place_no_road_reaches_and_the_place_the_hero_is_in_are_refused_and_change_nothing_else() -> None:
    campaign = _campaign()
    campaign["simulation_state"]["world_model"]["locations"]["loc:island"] = {"name": "The Island", "exits": {}}
    far = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:island"), campaign)
    assert far.refused and [change.type for change in far.changes] == ["turn_counted"]
    assert far.lines == ["No road leads from here to The Island. Available routes: The Village"]
    here = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:grove"), _campaign())
    assert here.refused and here.lines[0].startswith("You are already in The Grove.")


def test_reaching_a_quests_last_place_completes_it_and_pays_its_rewards() -> None:
    quest = {"id": "quest:first-night", "title": "First Night", "status": "active",
             "locations": ["loc:grove", "loc:village"], "visited_locations": ["loc:grove"],
             "rewards": ["item:sigil", "20 silver", "companion trust"]}
    changes, lines = arrival_changes(_campaign([quest])["simulation_state"], "loc:village")
    assert [change.type for change in changes] == ["quest_place_reached", "quest_status_changed", "purse_changed",
                                                   "item_added", "experience_gained", "level_reached"]
    assert lines[:2] == ["Quest complete: First Night. You receive 2 gold, Wayfarer Sigil.",
                         "You gain 100 experience."]  # fifty for each of its places (progression.md, tuned)
    assert changes[2].delta_copper == 200
    halfway = {**quest, "visited_locations": []}
    changes, lines = arrival_changes(_campaign([halfway])["simulation_state"], "loc:village")
    assert [change.type for change in changes] == ["quest_place_reached"]
    assert lines == ["Progress on First Night: 1 of 2 places reached."]


def test_a_quest_finished_earns_its_givers_regard() -> None:
    """The playtest: the captain's contract was finished and her regard did not move (a failed one costs 10)."""
    from app.apps.rpg.rules.quest.progress import DONE_REGARD

    quest = {"id": "quest:escort", "title": "Escort", "status": "active", "locations": ["loc:grove", "loc:village"],
             "visited_locations": ["loc:grove"], "giver_id": "npc:orik"}
    changes, _ = arrival_changes(_campaign([quest])["simulation_state"], "loc:village")
    regard = [change for change in changes if change.type == "regard_changed"]
    assert [(change.npc_id, change.delta) for change in regard] == [("npc:orik", DONE_REGARD)]


def test_a_journey_the_turns_roads_do_not_finish_says_the_place_is_still_ahead(monkeypatch) -> None:
    """The Vesper playthrough: four roads ended a mile short of the station, and the hero looked around a station
    they were not in; and four places found said "You gain 15 experience." four times."""
    import app.apps.rpg.session.turn.travel as travel_turn
    from app.apps.rpg.session.turn.resolvers import outcome_lines

    whole = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ruins"), _campaign())
    assert whole.lines[-1] == "You gain 30 experience." and sum("experience" in line for line in whole.lines) == 1
    monkeypatch.setattr(travel_turn, "MOST_ROADS", 1)
    streets = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ruins"), _campaign())
    assert streets.destination == "loc:ruins"  # many short roads, a city's streets, are one way
    monkeypatch.setattr(travel_turn, "A_SHORT_WAY", 1)
    campaign = _campaign()
    short = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ruins"), campaign)
    assert short.destination == "loc:village" and "The Ruins is still ahead" in short.lines[0]
    [far] = outcome_lines(PlannedAction(mechanic="look", target_id="loc:village"), campaign)
    assert "You are at The Grove, not there." in far and "Farms and gate scars." in far
    here = outcome_lines(PlannedAction(mechanic="look", target_id="loc:grove"), campaign)
    assert here[0] == "You look around The Grove."

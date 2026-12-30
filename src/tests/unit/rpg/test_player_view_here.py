"""The play screen's "Here": who is present and where the paths lead, by name, and nothing else of the world."""
from __future__ import annotations

import json

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.rules.routines import paths_from


def _campaign() -> dict:
    return {
        "state": {},
        "runtime_state": {},
        "simulation_state": {
            "player_state": {"location_id": "place:docks"},
            "present_npc_state": {"location_id": "place:docks", "present_npc_ids": ["npc:helix", "npc:gone", "npc:helix"]},
            "world_model": {
                "npcs": {"npc:helix": {"name": "Helix", "secrets": ["sold the cargo"]}},
                "locations": {
                    "place:docks": {"name": "Tidebreak Docks", "exits": {
                        "the market": "place:market", "market": "place:market", "the gate": "place:gate", "nowhere": "place:none"}},
                    "place:market": {"name": "Night Market"},
                    "place:gate": {"name": "Flood Gate", "description": "Its keeper is the traitor."},
                },
            },
        },
    }


def test_here_names_the_people_present_and_the_paths_from_this_place() -> None:
    here = player_session_view(_campaign())["here"]
    looks = [row.pop("look") for row in here["talk_to"]]
    assert here == {"people": ["Helix"], "talk_to": [{"id": "npc:helix", "name": "Helix"}],
                    "exits": ["Night Market", "Flood Gate"]}  # one each, though listed twice
    assert looks[0]["outfit"] == "commoner" and looks[0]["source"] == "derived"  # each person with their look


def test_here_carries_no_secret_of_the_world() -> None:
    shown = json.dumps(player_session_view(_campaign()))
    assert "sold the cargo" not in shown
    assert "traitor" not in shown
    assert "world_model" not in shown


def test_a_campaign_with_no_world_model_has_no_one_and_nowhere_to_show() -> None:
    assert player_session_view({"state": {}, "simulation_state": {}})["here"] == {"people": [], "talk_to": [], "exits": []}


def test_paths_from_leaves_out_a_place_the_world_does_not_name() -> None:
    world = {"locations": {"a": {"exits": {"north": "b", "south": "c"}}, "b": {"name": "B"}, "c": {}}}
    assert paths_from(world, "a") == ["B"]
    assert paths_from(world, "unknown") == []


def test_the_journal_is_sent_as_its_accounts_with_the_days_the_clock_counts():
    """A long campaign's rows behind the accounts were nine tenths of its page, and a campaign that began on day 301 of
    the year had "Day 311" in its journal beside "Day 11" on the clock."""
    document = _campaign()
    document["simulation_state"]["environment"] = {"calendar": {"opening_day": 301}, "absolute_minutes": 14400}
    entry = {"entry_id": "journal:day:311", "day": 311, "day_label": "Day 311", "title": "My journal", "text": "I rest.",
             "time": {"time_label": "20:14"}, "happened": [{"text": "I rest.", "place": "place:docks"}],
             "actions": ["rest"], "results": ["You rest."], "source_turns": [4]}
    document["runtime_state"]["player_journal"] = {"entries": [entry], "pending_actions": ["x"], "pending_results": []}
    shown = player_session_view(document)["runtime_state"]["player_journal"]
    assert shown == {"entries": [{"entry_id": "journal:day:311", "day": 311, "day_label": "Day 11", "title": "My journal",
                                  "text": "I rest.", "time": {"time_label": "20:14"}}]}
    del document["simulation_state"]["environment"]["calendar"]["opening_day"]
    assert player_session_view(document)["runtime_state"]["player_journal"]["entries"][0]["day_label"] == "Day 311"


def test_here_is_in_the_order_that_matters_to_the_hero_and_marks_who_waits_on_them() -> None:
    """A town's people panel listed 20 to 30 people at once, in no order (after-hollowmere-plan.md, 7)."""
    document = _campaign()
    simulation = document["simulation_state"]
    simulation["world_model"]["npcs"] = {
        "npc:a": {"name": "Abel", "light": True, "role": "porter"}, "npc:b": {"name": "Bess", "role": "the hidden heir"},
        "npc:c": {"name": "Cass"}, "npc:d": {"name": "Dov"}}
    simulation["present_npc_state"]["present_npc_ids"] = ["npc:a", "npc:b", "npc:c", "npc:d"]
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:d", "name": "Dov"}]}
    simulation["quest_state"] = {"quests": [{"quest_id": "quest:q", "status": "available", "giver_id": "npc:c"}]}
    here = player_session_view(document)["here"]
    assert here["people"] == ["Dov", "Cass", "Bess", "Abel"]
    kept = [{key: row[key] for key in ("companion", "for_you", "trade") if key in row} for row in here["talk_to"]]
    assert kept == [{"companion": True}, {"for_you": True}, {}, {"trade": "porter"}]  # no word of a stranger's role

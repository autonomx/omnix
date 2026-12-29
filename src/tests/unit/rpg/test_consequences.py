"""EV-1 (evolution roadmap 2026-10-29): facts a decision leaves, and what they change."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.quest_play_fields import quest_canon_fields, quest_play_of
from app.apps.rpg.genesis.worlds.world_play_sections import FactEffect, QuestPlay
from app.apps.rpg.rules import consequences as rule
from app.apps.rpg.rules.later import FactPass
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
QUEST = "quest:engine"
CROWN = "faction:crown"
SMITH = "npc:smith"


def _document(effects: list[dict]) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = document["simulation_state"]["world_model"]
    world["groups"] = {CROWN: {"name": "The Crown"}}
    world["group_members"] = [{"group_id": CROWN, "members": ["npc:princess"]}]
    world["quests"] = {QUEST: {"id": QUEST, "title": "The Engine", "steps": [{"id": "decide", "summary": "Decide", "any_of": [
        {"all_of": [{"talk": "npc:princess"}], "sets": [{"fact": "engine", "value": "mended", "told": "The engine runs."}]},
        {"all_of": [{"talk": "npc:princess"}], "sets": [{"fact": "engine", "value": "broken", "told": "It is gone."}]},
    ]}]}, "quest:later": {"id": "quest:later", "title": "Later", "status": "available"}}
    world["fact_effects"] = effects
    return document


def _led(document: dict, applied: list) -> tuple[dict, list, list[str]]:
    """What a turn's steps write as facts, and then what the pass over them leads to."""
    facts = FactPass(document["simulation_state"])
    made, lines = rule.turn_facts(document["simulation_state"], applied)
    after, _ = reduce(document, made)
    facts.note(made)
    more, said = facts.run(after["simulation_state"], pull=lambda runtime, pulls, cause: (runtime, None),
                           fold=lambda world, changes: reduce({"simulation_state": world}, changes)[0]["simulation_state"])
    after, _ = reduce(after, more)
    return after, [*made, *more], [*lines, *said]


def _decided(document: dict, branch: int) -> tuple[dict, list, list[str]]:
    return _led(document, [c.QuestStepCompleted(quest_id=QUEST, stage=1, step_id="decide", branch=branch)])


def test_a_way_taken_leaves_its_fact_known_with_its_line() -> None:
    after, made, lines = _decided(_document([]), 1)
    assert made == [c.FactSet(fact_id="engine", value="broken", source=f"{QUEST}:decide", told="It is gone.")]
    assert lines == ["It is gone."]
    assert rule.what_has_changed(after["simulation_state"]) == ["It is gone."]
    assert after["state"]["what_has_changed"] == ["It is gone."]


def test_one_time_effects_fire_when_their_condition_comes_to_hold_and_a_band_change_is_told() -> None:
    effects = [{"when": {"engine": "mended"}, "standing": {"group": CROWN, "delta": 30}},
               {"when": {"engine": "mended"}, "quest": {"opens": "quest:later"}}]
    after, made, lines = _decided(_document(effects), 0)
    assert c.StandingChanged(group_id=CROWN, delta=30, source="engine") in made
    assert any(isinstance(change, c.QuestOffered) and change.quest_id == "quest:later" for change in made)
    assert "The Crown now regards you with respect." in lines
    assert after["simulation_state"]["group_standing"] == {CROWN: 30}
    _, again, _ = _led(after, [])
    assert again == []  # nothing new holds: nothing fires again


def test_a_written_act_closes_no_quest_the_hero_has_taken_up() -> None:
    """All three endings of a written act closed the world's own finale, one step from its end (the Hollowmere
    playtest). The world author's own effect still may."""
    def closed(status: str, **row: object) -> list[str]:
        document = _document([{"when": {"engine": "mended"}, "quest": {"closes": "quest:later"}, **row}])
        document["simulation_state"]["quest_state"] = {"quests": [
            {"quest_id": "quest:later", "title": "Later", "status": status}]}
        _, made, _ = _decided(document, 0)
        return [change.status for change in made if isinstance(change, c.QuestStatusChanged)]

    act = {"source": {"quest_id": "gm:act", "thread_id": "main-1"}}
    assert closed("active", **act) == closed("inactive", **act) == closed("awaiting_chapter", **act) == []
    assert closed("available", **act) == closed("active") == ["failed"]


def test_effects_that_hold_are_read_by_the_rules_that_own_them() -> None:
    effects = [{"when": {"engine": "mended"}, "price": {"provider": SMITH, "percent": -10, "why": "power"}},
               {"when": {"engine": "broken"}, "closes": {"provider": SMITH}},
               {"when": {"engine": "mended"}, "place": {"location": "location:x", "line": "It hums."}},
               {"when": {"engine": "broken"}, "quest": {"closes": "quest:later"}}]
    mended, _, _ = _decided(_document(effects), 0)
    simulation = mended["simulation_state"]
    assert rule.price_factor(simulation, SMITH, "") == (pytest.approx(0.9), ["power"])
    assert rule.place_lines(simulation, "location:x") == ["It hums."]
    assert rule.closed_providers(simulation) == set()
    broken, _, lines = _decided(_document(effects), 1)
    assert rule.closed_providers(broken["simulation_state"]) == {SMITH}
    assert not rule.quest_open(broken["simulation_state"], {"id": "quest:later"})
    assert rule.quest_open(simulation, {"id": "quest:later"})


def test_a_quest_requires_and_forbids_facts() -> None:
    after, _, _ = _decided(_document([]), 0)
    simulation = after["simulation_state"]
    assert rule.quest_open(simulation, {"id": "q", "requires": {"engine": "mended"}})
    assert not rule.quest_open(simulation, {"id": "q", "forbids": {"engine": "mended"}})
    assert not rule.quest_open(simulation, {"id": "q", "requires": {"engine": "broken"}})


def test_a_waiver_is_given_once() -> None:
    document = _document([{"waive": {"provider": "npc:orik", "offer": "night", "why": "a welcome"}}])
    simulation = document["simulation_state"]
    simulation["world_model"]["offers"] = {"npc:orik": [{"offer_id": "npc:orik:night", "label": "A night"}]}
    assert rule.waived(simulation, "npc:orik", "night") == "a welcome"
    after, _, _ = _led(document, [c.ServiceReserved(offer_id="npc:orik:night", service_kind="lodging")])
    assert rule.waived(after["simulation_state"], "npc:orik", "night") == ""



def test_a_market_good_given_free_uses_its_waiver() -> None:
    document = _document([{"waive": {"provider": "holder:v:food", "offer": "bread", "why": "a welcome"}}])
    simulation = document["simulation_state"]
    simulation["world_model"]["offers"] = {"holder:v:food": [{"offer_id": "holder:v:food:bread", "offer_key": "bread",
                                                              "label": "Bread", "market_good": "goods:food"}]}
    given = [c.MarketGoodsMoved(moves=[{"holder": "holder:v:food", "market": "v", "definition": "goods:food",
                                        "delta": -1}]),
             c.TradeRemembered(provider_id="holder:v:food", deal="bought", what="Bread", copper=0)]
    made, _ = rule.turn_facts(simulation, given)
    assert [change.fact_id for change in made if isinstance(change, c.FactSet)] == ["waived:holder:v:food:bread"]
    paid = [given[0], c.TradeRemembered(provider_id="holder:v:food", deal="bought", what="Bread", copper=3)]
    assert not [change for change in rule.turn_facts(simulation, paid)[0] if isinstance(change, c.FactSet)]

def test_group_standing_shapes_the_stance_of_its_members() -> None:
    after, _, _ = _decided(_document([{"when": {"engine": "broken"}, "standing": {"group": CROWN, "delta": -60}}]), 1)
    assert rule.standing_with(after["simulation_state"], "npc:princess") == (CROWN, -60)
    assert rule.standing_band(-60) == "hostile" and rule.standing_band(0) == "neutral" and rule.standing_band(55) == "trusted"


def test_an_ending_tells_its_epilogue_from_the_facts_the_hero_knows() -> None:
    after, _, _ = _decided(_document([]), 0)
    after["simulation_state"]["world_model"]["quests"][QUEST]["tier"] = "finale"
    ended = [c.QuestStatusChanged(quest_id=QUEST, status="completed")]
    assert rule.epilogue(after["simulation_state"], ended) == ["The engine runs."]
    assert rule.epilogue(after["simulation_state"], []) == []


def test_a_long_campaigns_ending_tells_what_lasts_and_no_passing_scene() -> None:
    after, _, _ = _decided(_document([]), 0)
    simulation = after["simulation_state"]
    simulation["world_model"]["quests"][QUEST]["tier"] = "finale"
    order = 100
    for number in range(9):
        for fact_id, source in ((f"complication:{number}", "game_master"), (f"quest:gm:x:{number}:revealed", "gm:x"),
                                (f"quest:gm:x:{number}:ending", "gm:x")):
            order += 1
            simulation["world_facts"][fact_id] = {"value": True, "source": source, "known": True, "tick": order,
                                                  "told": f"{fact_id} told.", "order": order, "value_order": order}
    simulation["world_facts"]["bell_struck"] = {"value": True, "source": "game_master", "known": True, "tick": order,
                                                "told": "A bell is struck.", "order": 200, "value_order": 200}
    ended = [c.QuestStatusChanged(quest_id=QUEST, status="completed")]
    assert rule.epilogue(simulation, ended) == [
        "The engine runs.", *(f"quest:gm:x:{number}:ending told." for number in range(3, 9))]


def test_the_sections_round_trip_the_facts_a_way_leaves() -> None:
    row = {"id": QUEST, "sets": [{"fact": "done", "value": True, "told": "Done."}], "requires": {"engine": "mended"},
           "steps": [{"id": "decide", "summary": "Decide", "any_of": [
               {"all_of": [{"talk": "npc:a"}], "sets": [{"fact": "engine", "value": "mended", "told": "Runs."}]},
               {"all_of": [{"talk": "npc:b"}], "told": "Gone."}]}]}
    play = QuestPlay.model_validate(quest_play_of(row))
    assert quest_canon_fields(play) == {key: row[key] for key in ("steps", "sets", "requires")}
    with pytest.raises(ValueError):
        FactEffect.model_validate({"standing": {"group": CROWN, "delta": 5}})  # once, it needs a condition
    with pytest.raises(ValueError):
        FactEffect.model_validate({"when": {"a": 1}, "place": {"location": "l", "line": "x"},
                                   "closes": {"provider": SMITH}})  # one effect


def test_a_fact_can_replace_a_persons_day_or_send_them_away() -> None:
    from app.apps.rpg.rules.routines import clock, whereabouts

    document = _document([{"when": {"engine": "broken"}, "whereabouts": {"npc": "npc:princess", "location": ""}}])
    world = document["simulation_state"]["world_model"]
    world["npcs"]["npc:princess"] = {"id": "npc:princess", "name": "The Princess", "location_id": "location:x"}
    simulation = document["simulation_state"]
    assert whereabouts(simulation, clock(simulation))["npc:princess"].location_id == "location:x"
    broken, _, _ = _decided(document, 1)
    assert whereabouts(broken["simulation_state"], clock(simulation))["npc:princess"].location_id == ""  # gone


def test_a_fact_can_keep_somebody_to_certain_hours() -> None:
    from app.apps.rpg.rules.quest.layers import out_of_world

    evenings = {"npc": "npc:princess", "location": "location:dock", "from_hour": 22, "to_hour": 2}
    assert FactEffect.model_validate({"when": {"engine": "broken"}, "whereabouts": evenings}).whereabouts
    with pytest.raises(ValueError):
        FactEffect.model_validate({"when": {"engine": "broken"}, "whereabouts": {**evenings, "to_hour": None}})
    document = _document([{"when": {"engine": "broken"}, "whereabouts": evenings}])
    simulation = _decided(document, 1)[0]["simulation_state"]
    at = {hour: rule.moved_people(simulation, hour * 60)["npc:princess"][0] for hour in (1, 2, 12, 22, 23)}
    assert at == {1: "location:dock", 2: "", 12: "", 22: "location:dock", 23: "location:dock"}
    simulation["world_model"].setdefault("npcs", {})["npc:princess"] = {"name": "The princess"}
    assert not out_of_world(simulation, "npc:princess")  # nobody finds them by day, and they aren't gone


def test_a_fact_written_pulls_a_pressure_lever() -> None:
    simulation = _document([])["simulation_state"]
    simulation["causal_world_runtime"] = {"pressure_plan": {"pressures": [{
        "pressure_id": "p:unrest", "name": "Unrest", "region_id": "",
        "levers": [{"action": "fact:engine=broken", "effect": "raise", "amount": 10}]}]}}
    pulled: list[dict] = []

    def pull(runtime, pulls, cause):
        pulled.append(dict(pulls))
        return runtime, None

    for value in ("mended", "broken"):
        simulation["world_facts"] = {"engine": {"value": value}}
        FactPass.after(simulation, [c.FactSet(fact_id="engine", value=value)]).run(
            simulation, pull=pull, fold=lambda world, changes: world)
    assert pulled[0] == {} and set(pulled[1]) == {"p:unrest"}  # only the value the lever names pulls it


def test_a_quest_done_for_a_groups_own_person_is_worth_something_with_the_group() -> None:
    """The Hollowmere playtest: four bounties done for the Wardens' captain left the Wardens as they were, so that no
    favour, no candidate and no word of respect was ever to be had of them."""
    done = [c.QuestStatusChanged(quest_id=QUEST, status="completed")]

    def thanks(document: dict) -> tuple[list, list[str]]:
        made, lines = rule.turn_facts(document["simulation_state"], done)
        return [change for change in made if isinstance(change, c.StandingChanged)], lines

    document = _document([])
    quest = document["simulation_state"]["world_model"]["quests"][QUEST]
    assert thanks(document) == ([], [])  # nobody's own
    quest["giver_id"] = "npc:princess"
    assert thanks(document) == ([c.StandingChanged(group_id=CROWN, delta=5, source=QUEST)], [])
    document["simulation_state"]["group_standing"] = {CROWN: 15}
    assert thanks(document)[1] == ["The Crown now regards you with respect."]
    quest["broker"] = {"client": "npc:princess"}  # a broker's job is thanked by the broker's own rule
    assert thanks(document) == ([], [])


def test_what_the_worlds_author_wrote_of_a_quests_choice_stands_in_place_of_the_groups_thanks() -> None:
    document = _document([{"when": {"engine": "broken"}, "standing": {"group": CROWN, "delta": -30}}])
    document["simulation_state"]["world_model"]["quests"][QUEST]["giver_id"] = "npc:princess"
    made, _ = rule.turn_facts(document["simulation_state"], [c.QuestStatusChanged(quest_id=QUEST, status="completed")])
    assert not [change for change in made if isinstance(change, c.StandingChanged)]

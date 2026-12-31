"""The turn pipeline's steps for look and wait (RQ-1.4): plan, resolve, world tick, and the reducer."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state.changes import WorldTicked
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.session.turn import PlannedAction, TurnRequest, plan_action, run_planned_turn
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.resolvers import outcome_lines, resolve
from app.apps.rpg.session.turn.world_tick import causal_hours, world_tick


def _run(campaign, text, reading):
    planned = plan_action(reading)
    return run_planned_turn(campaign, request=TurnRequest(kind="player_text", session_id="rpg_test", text=text),
                            planned=planned, reading=reading, resolution=resolve_turn(planned, campaign, text))


def _campaign(**simulation):
    """A campaign as its creation leaves it: with the world map it opens on (``projected_map_state``)."""
    from app.apps.rpg.world.map_world_integration import projected_map_state

    campaign = {
        "manifest": {"session_id": "rpg_test", "turn_count": 3},
        "state": {"turn_count": 3, "current_location_name": "Gate"},
        "runtime_state": {"tick": 5},
        "simulation_state": {
            "tick": 5,
            "player_state": {"location_id": "loc:gate"},
            "survival": {"enabled": True, "hunger": 10, "thirst": 99, "fatigue": 0},
            "world_model": {"locations": {"loc:gate": {"name": "The Gate", "exits": {"north": "loc:inn"}},
                                          "loc:inn": {"name": "The Inn"}},
                            "npcs": {"npc:wren": {"name": "Wren"}}},
            "present_npc_state": {"present_npc_ids": ["npc:wren"]},
            **simulation,
        },
    }
    projected = projected_map_state(campaign)
    return reduce(campaign, [projected])[0] if projected is not None else campaign


@pytest.mark.parametrize(("reading", "planned"), [
    (IntentCandidate("look", confidence=0.9, reason="looks"), "look"),
    (IntentCandidate("wait", confidence=0.9, reason="waits"), "wait"),
    (IntentCandidate("look", confidence=0.5), "look"),  # decided by the intent call at its own confidence (EV-9)
    (IntentCandidate("wait", confidence=0.9, clauses=("wait", "look")), None),  # two steps
    (IntentCandidate("buy", target_id="offer:bread", target_kind="offer", confidence=0.9), "trade"),
    (IntentCandidate("sell", target_id="item:dagger", target_kind="item", confidence=0.9), "trade"),
    (IntentCandidate("give", target_id="item:dagger", target_kind="item", confidence=0.9), "give"),
    (IntentCandidate("give", confidence=0.5), None),  # nothing named to give: the intent call reads it
])
def test_single_step_readings_are_planned(reading, planned) -> None:
    plan = plan_action(reading)
    assert (plan.mechanic if plan else None) == planned


def test_look_counts_the_turn_and_passes_a_tick_and_states_what_is_seen() -> None:
    campaign = _campaign()
    changes = resolve(PlannedAction(mechanic="look"), campaign)
    assert [change.type for change in changes] == ["turn_counted", "time_advanced"]
    assert changes[0].turn_count == 4
    assert outcome_lines(PlannedAction(mechanic="look"), campaign) == [
        "You look around The Gate.", "Here: Wren.", "Paths lead to The Inn."]
    # A story's thing left out in plain sight is seen, and looked over; anything else is a matter of noticing.
    vial = {"item_id": "item:vial", "name": "Set-Down Vial", "category": "quest", "description": "Cloudy glass."}
    laid = _campaign(world_items={"by_location": {"loc:gate": [vial, {"item_id": "item:rag", "name": "Rag"}]}})
    assert "Lying here: Set-Down Vial." in outcome_lines(PlannedAction(mechanic="look"), laid)
    assert outcome_lines(PlannedAction(mechanic="look", target_id="item:vial"), laid) == [
        "You look over the Set-Down Vial, lying here: Cloudy glass."]


def test_a_hero_with_no_place_is_placed_where_the_world_begins() -> None:
    campaign = _campaign(player_state={}, world_model={"start_location_id": "loc:gate"})
    assert [change.type for change in resolve(PlannedAction(mechanic="wait"), campaign)][1] == "location_changed"


def test_the_world_tick_raises_no_needs_the_body_step_does() -> None:
    from app.apps.rpg.session.turn.body import body_step

    assert world_tick(_campaign(), minutes=0, turn_key="t")[0] == []
    lived = body_step(_campaign(), spans=[(60, "awake")], turn_key="turn:6", now=9 * 60)
    [needs, *_] = lived.changes
    # thirst stops at 100; past critical, fatigue rises a quarter faster at Mild (Q-78)
    assert needs.hunger in {2, 3} and needs.thirst == 1 and needs.fatigue in {3, 4}
    assert body_step(_campaign(survival={"enabled": False}), spans=[(60, "awake")], turn_key="t", now=0).changes == []


def test_the_one_clock_moves_by_the_turns_minutes_and_the_play_screen_shows_it() -> None:
    campaign = _campaign()
    campaign["state"]["world"] = {"environment": {"absolute_minutes": 9 * 60 + 50, "active_events": []}}
    changes, _, _ = world_tick(campaign, minutes=30, turn_key="turn:6")
    document, _ = reduce(campaign, changes)
    assert document["simulation_state"]["environment"]["absolute_minutes"] == 10 * 60 + 20
    assert document["state"]["world"]["environment"]["absolute_minutes"] == 10 * 60 + 20
    assert document["state"]["world"]["time"].endswith("10:20") and document["state"]["world"]["time"].startswith("Day 1")


def test_the_world_tick_may_replace_only_the_sections_it_owns() -> None:
    with pytest.raises(ValueError, match="does not own"):
        WorldTicked(simulation={"player_state": {}})
    document, _ = reduce(_campaign(), [WorldTicked(simulation={"economy_state": {"prices": 2}},
                                                   runtime={"causal_last_applied_tick": 6})])
    assert document["simulation_state"]["economy_state"] == {"prices": 2}
    assert document["runtime_state"]["causal_last_applied_tick"] == 6


def test_a_planned_turn_is_its_changes_reduced_onto_the_turn_start_campaign() -> None:
    campaign = _campaign()
    reading = IntentCandidate("wait", confidence=0.9, reason="waits")
    result = _run(campaign, "wait", reading)
    assert campaign["simulation_state"]["tick"] == 5  # the turn-start campaign is not touched
    document = result["session"]
    assert document["simulation_state"]["tick"] == 8 and document["state"]["turn_count"] == 4  # a while: 3 ticks
    assert document["simulation_state"]["survival"]["hunger"] == 11
    assert document["simulation_state"]["environment"]["absolute_minutes"] == 9 * 60 + 30
    assert [change["type"] for change in result["turn_pipeline"]["changes"]] == [
        "turn_counted", "time_advanced", "turn_played", "needs_changed", "body_clocked", "attributes_worn", "maximums_changed",
        "supplies_noted", "supplies_noted", "whereabouts_changed", "world_ticked", "entry_met", "entry_met",
        "direction_tracked", "journal_written"]  # nothing to eat or drink in the pack, thirst 99: going without  # the place the hero stands in and the person there (EV-1)
    assert document["simulation_state"]["npc_index"]["npc:wren"]["location_id"] == "loc:gate"  # in the scene: here
    # Thirst at 99 wears the hero down at once (needs.md): the narrator is told the body's new state in words.
    # The Gate is no town of the map's, and the pack is empty: a hero alone is told so once, as a party is.
    assert result["resolved_result"]["outcome_lines"] == [
        "You wait a while in The Gate; time passes.", "Around you: Wren.", "You have no food left in the pack.",
        "You have nothing left to drink.", "You are parched and weakened."]
    assert document["runtime_state"]["player_journal"]["entries"]


def test_a_bare_attack_in_a_fight_strikes_the_foe_in_front_of_the_hero() -> None:
    no_target = IntentCandidate("attack", confidence=0.9)
    assert plan_action(no_target) is None  # out of a fight, an attack needs someone to attack
    assert (plan_action(no_target, fighting=True).mechanic, plan_action(no_target, fighting=True).reason) == (
        "fight", "attack")  # the foe in front of the hero (combat.md)


def test_a_command_that_leaves_the_heros_turn_open_is_counted_but_not_played() -> None:
    """action-points.md, 7 (D9): in a fight only the end of the hero's turn cools an ability or feeds a stall."""
    from app.apps.rpg.session.turn.run import turn_still_open

    def fight(round_no: int, *, active: bool = True, encounter: str = "e1") -> dict:
        return {"simulation_state": {"combat_state": {"active": active, "encounter_id": encounter, "round": round_no}}}

    assert turn_still_open(fight(2), fight(2))  # a step on the grid, a command refused
    assert not turn_still_open(fight(2), fight(3))  # the foes have answered
    assert not turn_still_open(fight(2), fight(2, active=False))  # the fight is over
    assert not turn_still_open(fight(1, active=False), fight(1))  # it begins
    assert not turn_still_open(fight(2), fight(2, encounter="e2"))
    assert not turn_still_open({"simulation_state": {}}, {"simulation_state": {}})


def test_a_question_back_is_a_counted_turn_in_which_no_time_passes() -> None:
    campaign = _campaign()
    reading = IntentCandidate("clarify", reason="no_reading")
    planned = PlannedAction(mechanic="clarify", ticks=0, reason="unclear", question="Who are you speaking to?")
    result = run_planned_turn(campaign, request=TurnRequest(kind="player_text", session_id="rpg_test",
                                                            text="I talk to him."),
                              planned=planned, reading=reading, resolution=resolve_turn(planned, campaign, ""))
    assert [change["type"] for change in result["turn_pipeline"]["changes"]] == [
        "turn_counted", "turn_played", "direction_tracked", "question_asked"]
    assert result["session"]["simulation_state"]["direction"]["idle_run"] == 1  # play stood still
    assert result["clarification"] == "Who are you speaking to?"
    canonical = result["canonical_narrative_response"]
    assert [block["text"] for block in canonical["blocks"]] == ["Who are you speaking to?"]
    assert result["session"]["simulation_state"]["tick"] == 5


def test_a_turn_copies_the_campaign_once_and_leaves_the_one_it_was_given_alone(monkeypatch) -> None:
    """The turn takes one copy of the document (``TurnWorld.of``); every fold after changes that copy, which only the
    turn holds."""
    from copy import deepcopy

    from app.apps.rpg.session.turn import turn_world

    campaign = _campaign()
    before = deepcopy(campaign)
    owned: list[bool] = []
    copies: list[object] = []

    def noted(document, changes, *, copying=False, **how):
        if "manifest" in document:  # the campaign, not the world shown to a pass over the turn's facts
            owned.append(bool(how.get("owned")))
        return reduce(document, changes, **({} if copying else how))

    copy_campaign = turn_world.copy_campaign
    monkeypatch.setattr(turn_world, "copy_campaign", lambda document: copies.append(document) or copy_campaign(document))
    monkeypatch.setattr(turn_world, "reduce", noted)
    result = _run(campaign, "I look around.", IntentCandidate("look"))
    assert campaign == before
    assert len(copies) == 1 and all(owned) and len(owned) >= 3

    monkeypatch.setattr(turn_world, "reduce",
                        lambda document, changes, **how: noted(document, changes, copying=True, **how))
    copied = _run(deepcopy(before), "I look around.", IntentCandidate("look"))
    assert copied["session"] == result["session"]
    assert copied["turn_pipeline"]["changes"] == result["turn_pipeline"]["changes"]


def test_word_of_a_pressure_turning_reaches_the_hero() -> None:
    """RQ-4.4: the world's turns of fortune are told, the hero's region first, at most two a turn."""
    from app.apps.rpg.world.causal_runtime import bootstrap_causal_runtime

    def pressure(pressure_id: str, region: str, severity: float) -> dict:
        return {"pressure_id": pressure_id, "name": f"Danger in {region}", "severity": severity, "trend": "escalating",
                "escalation_threshold": 75.0, "resolution_threshold": 15.0,
                "next_tick_delta": {"target_id": region, "dimension": "trade_access", "operation": "decrease", "value": 1.0},
                "levers": []}

    runtime = bootstrap_causal_runtime({
        "present_day_state": {"state": {"region:a": {"trade_access": 30}, "region:b": {"trade_access": 30},
                                        "region:c": {"trade_access": 30}}},
        "pressure_plan": {"pressures": [pressure("pressure:b", "region:b", 74), pressure("pressure:a", "region:a", 74),
                                        pressure("pressure:c", "region:c", 74)]}})
    campaign = {"manifest": {}, "state": {"turn_count": 3}, "runtime_state": {}, "simulation_state": {
        "causal_world_runtime": runtime, "world_model": {"locations": {"loc:here": {"region_id": "region:a"}}},
        "player_state": {"location_id": "loc:here"}}}
    _, _, seen = world_tick(campaign, minutes=10, turn_key="turn:4")
    assert seen == []  # 09:00 to 09:10: no hour of the calendar crossed, so the pressures did not move
    # The pressures tick at the calendar's hours of each day (politics.md section 10, Q-375), keyed by the day.
    hours = [hour for hour in causal_hours(campaign["simulation_state"], 0) if hour > 9]
    hours += [24] if 0 in causal_hours(campaign["simulation_state"], 1) else []  # the midnight it ends on
    changes, receipt, seen = world_tick(campaign, minutes=15 * 60, turn_key="turn:4")  # to midnight
    # The hero's region first, at most two: it grew worse, and the world held it in check the next tick (Q-10); the
    # word is where it ended, not both. Then the next of the others.
    assert len(hours) >= 2
    assert seen == ["Word comes of Danger in region:a: it is held in check.", "Word comes of Danger in region:b: it is held in check."]
    ticked = [change for change in changes if change.type == "world_ticked" and "causal_world_runtime" in change.simulation]
    assert ticked[-1].simulation["causal_world_runtime"]["last_tick"] == len(hours)  # one move an hour of the calendar


def test_a_close_look_tells_what_the_world_says_of_the_thing() -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolvers import outcome_lines

    document = {"simulation_state": {
        "world_model": {"npcs": {"npc:liora": {"name": "Liora Fen", "role": "guide", "description": "A foxkin warden."}},
                        "locations": {"loc:grove": {"name": "The Grove"}}},
        "player_state": {"location_id": "loc:grove", "inventory_state": {"items": [
            {"item_id": "iron_dagger", "name": "Iron Dagger", "description": "Nicked, but sharp."}]}}}}
    assert outcome_lines(PlannedAction(mechanic="look", target_id="npc:liora"), document) == [
        "You look closely at Liora Fen, the guide: A foxkin warden."]
    assert outcome_lines(PlannedAction(mechanic="look", target_id="iron_dagger"), document) == [
        "You look over your Iron Dagger: Nicked, but sharp."]


@pytest.mark.parametrize("mechanic", ["quest", "talk"])
def test_taking_a_quest_on_in_words_to_the_one_who_asks_is_a_talk_they_answer(monkeypatch, mechanic) -> None:
    """The Vesper playthrough: "Tell me about that voucher, Dex. I'll take it on" took the quest and left Dex silent;
    the step it answered was done two lines later, by a line about something else."""
    from app.apps.rpg.rules.intent.reading import ReadingSlots
    from app.apps.rpg.session.turn import dialogue

    monkeypatch.setattr(dialogue, "_write_line", lambda *_args, **_kwargs: 'Wren nods. "A day, for a bunk."')
    quest = {"quest_id": "quest:voucher", "title": "A Day for a Bunk", "status": "available", "giver_id": "npc:wren",
             "objective": "Hear Wren out", "steps": [
                 {"id": "voucher", "summary": "Hear Wren out", "all_of": [{"talk": "npc:wren", "about": ["voucher"]}]},
                 {"id": "worth", "summary": "Find what it is worth", "all_of": [{"check": "notice"}]}]}
    campaign = _campaign(quest_state={"quests": [quest]})
    planned = PlannedAction(mechanic=mechanic, target_id="quest:voucher" if mechanic == "quest" else "npc:wren",
                            slots=ReadingSlots(step="quest:voucher|voucher|0"))
    resolution = resolve_turn(planned, campaign, "Tell me about that voucher. I'll take it on.")
    after = reduce(campaign, resolution.changes)[0]["simulation_state"]["quest_state"]["quests"][0]
    assert resolution.speech and after["status"] == "active" and any("A Day for a Bunk" in line for line in resolution.lines)
    exchanged = next(change for change in resolution.changes if getattr(change, "type", "") == "dialogue_exchanged")
    assert exchanged.step == "quest:voucher|voucher|0"  # the line that takes it on is the one that hears them out
    elsewhere = _campaign(quest_state={"quests": [quest]}, present_npc_state={"present_npc_ids": []})
    if mechanic == "quest":  # the one who asks is not here to answer: the quest is taken on all the same
        alone = resolve_turn(planned, elsewhere, "I'll take it on.")
        assert not alone.speech and not alone.refused

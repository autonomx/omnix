"""The dialogue plan (RQ-2.2; docs/rpg/design/dialogue.md): rules decide what is said, the model phrases it."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged,
    KnowledgeShared,
    QuestOffered,
    TradeRemembered,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dialogue.plan import (
    build_plan,
    line_keeps_the_plan,
    line_names_the_quest,
    line_names_the_wares,
    plan_changes,
)
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.session.turn import dialogue as turn_dialogue
from tests.support.rpg_reading import answered, planned

ORIK = "npc:orik"


def _simulation(*, trust: int = 0, known: list[str] | None = None) -> dict[str, Any]:
    return {
        "present_npc_state": {"present_npc_ids": [ORIK]},
        "relationship_state": {ORIK: {"trust": trust}},
        "dialogue": {"known_facts": {ORIK: known or []}},
        "world_model": {
            "npcs": {ORIK: {
                "name": "Orik Stonewake", "role": "innkeeper", "location_id": "loc:inn",
                "speech_style": "gruff and brief", "personality": ["wary"], "goals": ["keep the inn"],
                "description": "Runs the Stonewake inn.", "secrets": ["He buried the smuggler's gold under the cellar"],
            }},
            "knowledge": [{"npc_id": ORIK, "facts": [
                {"fact_id": "fact:road", "text": "The east road floods after rain.", "topics": ["road"]},
                {"fact_id": "fact:tower", "text": "Lights burn in the old tower.", "topics": ["tower"],
                 "shares": "when_trusted", "trust_needed": 40},
                {"fact_id": "fact:map", "text": "A map of the caves exists.", "topics": ["caves"],
                 "shares": "for_price", "price": {"silver": 2}},
            ]}],
            "offers": {ORIK: [{"label": "Room", "price": {"silver": 3}}, {"label": "Stew", "price": {"copper": 5}}]},
        },
        "quest_state": {"quests": [
            {"quest_id": "quest:rats", "title": "Rats in the Cellar", "objective": "Clear the cellar",
             "status": "available", "locations": ["loc:inn"]},
        ]},
    }


def test_a_fact_asked_about_is_shared_once_and_made_known() -> None:
    plan = planned(_simulation(), ORIK, "What do you know about the road east?")
    assert plan is not None and plan.reveals == ("The east road floods after rain.",)
    assert plan_changes(plan) == [KnowledgeShared(npc_id=ORIK, fact_id="fact:road")]
    again = planned(_simulation(known=["fact:road"]), ORIK, "Tell me about the road again")
    assert again is not None and again.reveals and plan_changes(again) == []



def test_the_speakers_own_name_asks_about_none_of_what_they_know() -> None:
    simulation = _simulation()
    simulation["world_model"]["knowledge"][0]["facts"].append(
        {"fact_id": "fact:kettle", "text": "Orik's kettle predicts the rain.", "topics": ["kettle"]})
    plan = planned(simulation, ORIK, "I ask Orik Stonewake what the stew costs.")
    assert plan is not None and plan.reveals == ()
    asked = planned(simulation, ORIK, "Orik, what about your kettle?")
    assert asked is not None and asked.reveals == ("Orik's kettle predicts the rain.",)
    simulation["world_model"]["offers"][ORIK].append({"label": "Orik's Own Ale", "price": {"copper": 9}})
    priced = planned(simulation, ORIK, "I ask Orik what the stew costs.")
    assert priced is not None and priced.wares == ("Stew for 5 copper",)  # not his ale, for his name

def test_a_trusted_fact_waits_for_trust_and_a_priced_one_names_its_price() -> None:
    wary = planned(_simulation(trust=10), ORIK, "What about the tower and the caves?")
    assert wary is not None and wary.reveals == () and wary.held_back == 1
    assert wary.for_a_price == ("caves for 2 silver",)
    assert wary.on_the_question == "they would rather not speak of it"  # kept back, and never denied
    trusted = planned(_simulation(trust=60), ORIK, "What about the tower?")
    assert trusted is not None and trusted.reveals == ("Lights burn in the old tower.",)
    assert trusted.stance == "friendly" and trusted.on_the_question == ""
    assert planned(_simulation(trust=-5), ORIK, "hello").stance == "wary"


def test_a_companion_is_told_they_travel_with_the_hero_and_how_the_party_stands() -> None:
    """Asked "Is Ines better?", Ines, just patched up in the hero's party, answered as a stranger at a counter."""
    simulation = _simulation()
    simulation["player_state"] = {"party_state": {"companions": [
        {"npc_id": ORIK, "name": "Orik Stonewake", "hp": 8, "max_hp": 26},
        {"npc_id": "npc:mira", "name": "Mira", "hp": 22, "max_hp": 22, "needs": {"hunger": 76}}]}}
    plan = planned(simulation, ORIK, "How are we all doing?")
    assert plan is not None and plan.context()["travels_with_the_hero"] == {
        "with_the_hero": True, "their_days": "spent on the road with the hero, and not at their own work or home",
        "how_they_are": "badly hurt",
        "others_in_the_party": [{"name": "Mira", "how_they_are": "unhurt, hungry"}]}
    # "Mother, Ysolde, let's go back", and Ysolde took the word for herself: nothing told her whose mother was there.
    simulation["world_model"]["npcs"].setdefault("npc:mira", {"name": "Mira"})["kin"] = [
        {"id": "kin:mira", "with": "hero", "tie": "child"}]
    kin = planned(simulation, ORIK, "Mother, Orik, let's go back")
    assert kin is not None and [row["to_the_hero"] for row in kin.context()["travels_with_the_hero"]["others_in_the_party"]] == ["parent"]
    simulation["player_state"].update(location_id="loc:inn")
    simulation["player_state"]["party_state"]["companions"][0]["remarked"] = ["place:loc:inn"]
    known = planned(simulation, ORIK, "Orik, what did you want to say about this place?")
    assert known is not None and "something to say" in known.context()["travels_with_the_hero"]["this_place"]
    simulation["player_state"]["party_state"]["companions"][0]["waiting_at"] = "loc:inn"
    waiting = planned(simulation, ORIK, "How are we all doing?")
    assert waiting is not None and "travels_with_the_hero" not in waiting.context()


def test_asked_for_work_they_offer_the_quest_where_they_stand() -> None:
    plan = planned(_simulation(), ORIK, "Got any work for me?")
    assert plan is not None and plan.quest_offer["quest_id"] == "quest:rats"
    assert QuestOffered(quest_id="quest:rats", npc_id=ORIK) in plan_changes(plan)
    for line, offered in (("Orik, word reached me that something troubles you. What is it?", True), ("How can I help you?", True),
                          ("What's the matter?", True), ("Can I help?", True), ("A cold night.", False),
                          ("Orik, you had something to ask me. What is it?", True), ("What did you want to ask me?", True),
                          ("What is your request?", True), ("You have something in your beard.", False),
                          ("I have something to ask you.", False)):
        theirs = _simulation()
        theirs["quest_state"]["quests"][0]["giver_id"] = ORIK
        assert bool(planned(theirs, ORIK, line).quest_offer) is offered, line  # their own request, though no work is named
    assert plan.fallback_line() == "There is something you could do: Rats in the Cellar. Clear the cellar."
    assert line_names_the_quest(plan, "There's something gnawing in my cellar, and I want it gone.")
    assert not line_names_the_quest(plan, "Help is what people offer when they want something back.")  # asked again
    assert line_names_the_quest(planned(_simulation(), ORIK, "hello"), "Evening.")  # nothing offered: nothing to name


def test_asked_what_is_sold_here_they_know_the_other_sellers_too() -> None:
    simulation = _simulation()
    world = simulation["world_model"]
    world["providers"] = {ORIK: {"provider_id": ORIK, "provider_name": "Orik Stonewake", "location_id": "loc:inn"},
                          "stall:food": {"provider_id": "stall:food", "provider_name": "The food stall", "stands": True,
                                         "location_id": "loc:inn"}}
    world["offers"]["stall:food"] = [{"label": "Hot pie", "price": {"copper": 3}},
                                     {"offer_id": "food:tea", "label": "Tea", "price": {"copper": 1}}]
    simulation["player_state"] = {"location_id": "loc:inn"}
    plan = planned(simulation, ORIK, "What are you selling?")
    assert plan is not None and plan.context()["sold_here_by_others"] == ["The food stall: Hot pie, Tea"]
    one = build_plan(simulation, ORIK, text="Who sells tea?", topics=("food:tea",))
    assert one is not None and one.context()["sold_here_by_others"] == ["The food stall: Tea"]
    asked_nothing = planned(simulation, ORIK, "What do you know about the road east?")
    assert asked_nothing is not None and "sold_here_by_others" not in asked_nothing.context()


def test_asked_what_a_thing_of_the_heros_is_worth_they_name_what_the_sale_would_pay() -> None:
    simulation = _simulation()
    simulation["world_model"]["providers"] = {ORIK: {
        "provider_id": ORIK, "provider_name": "Orik Stonewake", "location_id": "loc:inn", "service_kinds": ["shop_goods"],
        "buys": {"item_types": ["weapon"], "price_fraction": 0.5}}}
    simulation["present_npc_state"] = {"present_npc_ids": [ORIK]}
    simulation["player_state"] = {"location_id": "loc:inn", "inventory_state": {"items": [
        {"item_id": "item:gaff", "name": "Gaff", "category": "weapon", "qty": 1, "value": 40},
        {"item_id": "item:hat", "name": "Hat", "category": "clothing", "qty": 1, "value": 40}]}}
    plan = build_plan(simulation, ORIK, text="What's my gaff worth to you?", topics=("worth:item:gaff",))
    assert plan is not None and plan.would_pay == "they would give 4 silver for the hero's Gaff, if the hero sells it"
    sold = trade.sell(simulation, "item:gaff", ORIK)
    assert sold is not None and sold.lines == ["You sell the Gaff to Orik Stonewake for 4 silver."]  # the sale's price
    assert plan.context()["asked_what_they_would_pay"] == plan.would_pay and not plan.wares
    refused = build_plan(simulation, ORIK, text="And my hat?", topics=("worth:item:hat",))
    assert refused is not None and "Hat" in refused.would_pay and "give" not in refused.would_pay


def test_asked_what_they_sell_they_list_their_wares_with_prices() -> None:
    plan = planned(_simulation(), ORIK, "What do you sell?")
    assert plan is not None and plan.wares == ("Room for 3 silver", "Stew for 5 copper")
    assert plan.fallback_line() == "I have Room for 3 silver, Stew for 5 copper."
    told = replace(plan, news=("Orik Stonewake takes office in the Watch.", "The bridge is down."))
    assert told.fallback_line() == "Word is, the bridge is down."  # not of themself, as of a stranger
    assert replace(plan, news=("Orik Stonewake takes office in the Watch.",)).fallback_line() == plan.fallback_line()
    assert line_names_the_wares(plan, "A room is 3 silver, and the stew is 5 copper.")
    assert not line_names_the_wares(plan, "Welcome, traveler.")  # the prices are the game's: the plan lists them
    assert line_keeps_the_plan(plan, "Welcome, traveler.")  # but the line itself may be shown


def test_a_trader_is_told_the_heros_last_trades_with_them_from_the_ledger() -> None:
    document = {"simulation_state": _simulation()}
    trades = [TradeRemembered(provider_id=ORIK, provider_name="Orik", deal="bought", what="Stew", copper=5),
              TradeRemembered(provider_id="npc:else", provider_name="Else", deal="bought", what="Rope", copper=8),
              TradeRemembered(provider_id=ORIK, provider_name="Orik", deal="sold", what="Old Boots", copper=12),
              TradeRemembered(provider_id=ORIK, provider_name="Orik", deal="bought", what="2 × Room", copper=60),
              TradeRemembered(provider_id=ORIK, provider_name="Orik", deal="bought", what="Water", copper=0)]
    simulation = reduce(document, trades)[0]["simulation_state"]
    plan = planned(simulation, ORIK, "Good evening.")
    assert plan is not None and plan.dealings == (  # his last three, oldest first; another trader's are not his
        "the hero sold them Old Boots for 1 silver, 2 copper",
        "the hero bought 2 × Room from them for 6 silver",
        "the hero bought Water from them for nothing",
    )
    assert plan.context()["past_trades_with_hero"] == list(plan.dealings)
    stranger = planned(_simulation(), ORIK, "Good evening.")
    assert stranger is not None and "past_trades_with_hero" not in stranger.context()


def _offering(line: str, *things: str) -> str:
    """An answer whose OFFERS line lists ``things`` as none of what the plan holds."""
    return line + '\nOFFERS: {"offers": [' + ", ".join(f'{{"thing": "{thing}", "holds": 0}}' for thing in things) + "]}"


def _writer(*answers: str | None):
    """A line writer that gives ``answers`` in turn, and the reasons it was asked again (``again``)."""
    asked: list[str] = []

    def write(plan, scene, text, held=False, again="", offered=()):
        asked.append(again)
        return answers[len(asked) - 1]

    return write, asked


def test_an_answer_that_leaves_out_the_wares_is_asked_for_again_and_never_patched(monkeypatch) -> None:
    """2026-12-06 playtest: "what do we have to eat?" read as asking about wares; the speaker's answer, which named
    none, was replaced by "I have Gear repair for 4 silver, 8 copper." The owner: the character answers, and the
    plan's own words are for when the model cannot be reached. The answer is asked for once more, told why."""
    write, asked = _writer('Orik wipes the bar. "Sit down, you look half starved."',
                           'Orik nods at the board. "A room is 3 silver, and stew 5 copper."')
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "What do you sell?")
    assert asked == ["", "wares"]
    assert resolved.written_by_model and resolved.line == "A room is 3 silver, and stew 5 copper."
    assert resolved.scene == 'Orik nods at the board. "A room is 3 silver, and stew 5 copper."'
    assert resolved.changes[-1].npc_line == resolved.line
    # Asked again, it still names none: the second answer stands as written; the wares card lists the prices.
    write, asked = _writer('"Sit down, you look half starved."', '"Eat first, then we talk coin."')
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "What do you sell?")
    assert resolved.written_by_model and resolved.line == "Eat first, then we talk coin."
    assert "They sell Room for 3 silver, Stew for 5 copper." in resolved.lines  # the narrator is told the prices


def test_a_line_that_gives_away_a_secret_is_written_again_and_the_plans_line_waits_for_a_second_miss(
        monkeypatch) -> None:
    write, asked = _writer("I buried the smuggler's gold under the cellar.", '"The road? Floods when it rains."')
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "Tell me about the road")
    assert asked == ["", "kept"] and resolved.written_by_model and resolved.line == "The road? Floods when it rains."
    write, asked = _writer("{}", '"Gold? Under my cellar? Buried by a smuggler, aye."')
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "Tell me about the road")
    assert asked == ["", "no_words"]  # no words said, then a secret: the plan's own line
    assert not resolved.written_by_model and resolved.line == "The east road floods after rain."


def test_an_answer_that_offers_what_the_plan_does_not_hold_is_written_again(monkeypatch) -> None:
    """The 2026-12-06 replays: "the hot pot is yours to help yourself to", "there's a pot of broth ... I'd say that's
    a fair offer", from a speaker with no food to give. The writer's OFFERS line names what is offered; the retry is
    told it."""
    told: list[tuple[str, tuple[str, ...]]] = []
    answers = iter([_offering('Orik nods. "The pot is yours to help yourself to."', "the pot"),
                    '"That pot is spoken for, friend."\nOFFERS: {"offers": []}'])

    def write(plan, scene, text, held=False, again="", offered=()):
        told.append((again, offered))
        return next(answers)

    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "Nice weather.")
    assert told == [("", ()), ("offers", ("the pot",))] and resolved.line == "That pot is spoken for, friend."
    # Offered twice: the second answer is shown (the rules give the hero nothing), not the plan's own line.
    write, asked = _writer(_offering('"There\'s broth, a fair offer."', "broth"),
                           _offering('"Help yourself to the stew."', "the stew"))
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "Nice weather.")
    assert asked == ["", "offers"] and resolved.written_by_model and resolved.line == "Help yourself to the stew."
    # No OFFERS line, or one in no shape: no reading, and the answer stands as written.
    for raw in ('"Help yourself to the stew."', '"Help yourself to the stew."\nOFFERS: the stew'):
        write, asked = _writer(raw)
        monkeypatch.setattr(turn_dialogue, "_write_line", write)
        assert answered(_session(), ORIK, "Nice weather.").line == "Help yourself to the stew." and asked == [""]
    # What they sell is theirs to offer, asked about or not.
    write, asked = _writer('"A room, if you need one."\nOFFERS: {"offers": [{"thing": "a room", "holds": 1}]}')
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    assert answered(_session(), ORIK, "Nice weather.").line == "A room, if you need one." and asked == [""]


def test_what_the_retry_is_told_was_offered_is_data_before_the_world_text(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            return '"Floods, mostly."'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(turn_dialogue, "narration_draft_active", lambda: False)
    turn_dialogue._write_line(planned(_simulation(), ORIK, "hi"), {}, "hi", again="offers", offered=("the pot",))
    assert turn_dialogue._AGAIN["offers"].text in prompts[0]
    assert '"offered_but_not_theirs":["the pot"]' in prompts[0].rsplit("<<<WORLD_DATA", 1)[1]


def test_a_model_that_cannot_be_reached_is_not_asked_twice(monkeypatch) -> None:
    write, asked = _writer(None)
    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    resolved = answered(_session(), ORIK, "Tell me about the road")
    assert asked == [""] and not resolved.written_by_model and resolved.line == "The east road floods after rain."


def test_the_second_ask_says_why_and_never_repeats_the_first_answer(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            return "I buried the smuggler's gold under the cellar." if len(prompts) == 1 else '"Floods, mostly."'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(turn_dialogue, "narration_draft_active", lambda: False)
    resolved = answered(_session(), ORIK, "Tell me about the road")
    assert resolved.line == "Floods, mostly." and len(prompts) == 2
    assert turn_dialogue._AGAIN["kept"].text not in prompts[0] and "smuggler" not in prompts[1]
    # Why it is asked again comes before the world's text, which stays last and fenced (untrusted data).
    assert prompts[1].index(turn_dialogue._AGAIN["kept"].text) < prompts[1].rindex("<<<WORLD_DATA")
    assert prompts[1].rstrip().endswith("WORLD_DATA>>>")
    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: None)
    assert turn_dialogue._write_line(planned(_simulation(), ORIK, "hi"), {}, "hi") is None


def test_goods_sold_out_are_not_offered() -> None:
    simulation = _simulation()
    simulation["world_model"]["offers"][ORIK][1].update({"offer_id": f"{ORIK}:stew", "stock": 4})
    simulation["trade"] = {"stock": {f"{ORIK}:stew": 0}}
    plan = planned(simulation, ORIK, "What do you sell?")
    assert plan is not None and plan.wares == ("Room for 3 silver",)


def test_someone_the_world_does_not_know_has_no_plan() -> None:
    assert planned(_simulation(), "npc:nobody", "hello") is None


@pytest.mark.parametrize("line, keeps", [
    ("The road floods, mind you.", True),
    ("", False),
    ("I buried the smuggler's gold under the cellar, you know.", False),
    ("Gold? Buried under my cellar by a smuggler? Nonsense.", False),
])
def test_a_line_that_gives_away_a_secret_is_not_shown(line: str, keeps: bool) -> None:
    plan = planned(_simulation(), ORIK, "hello")
    assert plan is not None and line_keeps_the_plan(plan, line) is keeps


def _session(**kwargs: Any) -> dict[str, Any]:
    return {"simulation_state": _simulation(**kwargs), "runtime_state": {}}


def test_the_model_phrases_the_line_and_the_exchange_is_recorded(monkeypatch) -> None:
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda plan, exchanges, text, **_: "Orik Stonewake: \"It floods.\"")
    resolved = answered(_session(), ORIK, "Tell me about the road")
    assert resolved is not None and resolved.line == "It floods." and resolved.written_by_model
    assert resolved.changes[-1] == DialogueExchanged(npc_id=ORIK, name="Orik Stonewake",
                                                     player_line="Tell me about the road", npc_line="It floods.",
                                                     present=(ORIK,))
    assert KnowledgeShared(npc_id=ORIK, fact_id="fact:road") in resolved.changes


def test_a_secret_or_a_silent_model_falls_back_to_the_plans_own_line(monkeypatch) -> None:
    monkeypatch.setattr(turn_dialogue, "_write_line",
                        lambda plan, exchanges, text, **_: "I buried the smuggler's gold under the cellar.")
    leaked = answered(_session(), ORIK, "Tell me about the road")
    assert leaked is not None and leaked.line == "The east road floods after rain." and not leaked.written_by_model
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda plan, exchanges, text, **_: "")
    silent = answered(_session(), ORIK, "Nice boots")
    assert silent is not None and silent.line == ""
    assert silent.lines[-1] == "Orik Stonewake considers the question and says nothing useful."
    assert not any(isinstance(change, DialogueExchanged) for change in silent.changes)
    sky = answered(_session(), ORIK, "Nice weather")  # a local asked about the sky falls back to his word on it
    assert sky is not None and sky.line.startswith("The weather looks") and not sky.written_by_model
    for raw in ("{}", '{"line": "It floods."}', "<p>It floods.</p>", "...", "42"):  # no words said: no line
        monkeypatch.setattr(turn_dialogue, "_write_line", lambda plan, exchanges, text, raw=raw, **_: raw)
        result = answered(_session(), ORIK, "Tell me about the road")
        assert result is not None and result.line == "The east road floods after rain.", raw
        assert not result.written_by_model


def test_only_someone_present_answers() -> None:
    session = _session()
    session["simulation_state"]["present_npc_state"]["present_npc_ids"] = []
    assert answered(session, ORIK, "hello") is None


def test_asked_about_one_ware_they_name_that_one() -> None:
    plan = planned(_simulation(), ORIK, "What does a room cost?")
    assert plan is not None and plan.wares == ("Room for 3 silver",)
    assert line_names_the_wares(plan, "A room is three silver a night.")


def test_their_goals_lead_what_they_say_and_which_quest_they_offer() -> None:
    """RQ-4.3: a person's goals (the world's routines author them) bias the plan: the goals the hero's words touch
    first, and the quest that answers what they are after."""
    simulation = _simulation()
    simulation["world_model"]["routines"] = [{"npc_id": ORIK, "schedule": [], "goals": [
        {"goal_id": "goal:debts", "summary": "Pay off the brewer", "priority": 1, "topics": ["brewer", "debt"]},
        {"goal_id": "goal:wolves", "summary": "Keep the wolves from the road", "priority": 3, "topics": ["wolves"]}]}]
    simulation["quest_state"]["quests"].append(
        {"quest_id": "quest:wolves", "title": "Wolves on the Road", "objective": "Drive off the wolves",
         "status": "available", "giver_id": ORIK})
    plan = planned(simulation, ORIK, "Good evening.")
    assert plan.goals[:2] == ("Keep the wolves from the road", "Pay off the brewer") and plan.goals[2] == "keep the inn"
    assert plan.quest_offer == {}  # neither work nor a goal of theirs asked about
    asked = planned(simulation, ORIK, "Any trouble with the wolves?")
    assert asked.quest_offer["quest_id"] == "quest:wolves"  # a goal of theirs, and a quest that answers it
    work = planned(simulation, ORIK, "Do you have any work for me?")
    assert work.quest_offer["quest_id"] == "quest:wolves"  # of the two, the one their most pressing goal is after
    owed = planned(simulation, ORIK, "How is the debt to the brewer?")
    assert owed.goals[0] == "Pay off the brewer" and owed.quest_offer == {}  # touched, but no quest answers it


FRESH = "Fresh from the east: the road floods after rain."  # says what the plan has them tell


def test_a_held_replys_call_is_recorded_with_what_came_of_the_reply(monkeypatch) -> None:
    from app.apps.rpg.foundation import model_records

    def write(plan, exchanges, text, held=False, **_):
        call = model_records.begin("chat", ([{"role": "user", "content": text}],), {}, provider=None)
        model_records.finish(call, result="Held." if held else FRESH)
        return "Held." if held else FRESH

    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    session = {**_session(), "runtime_state": {"dialogue_focus": {"target_id": ORIK}}}
    with model_records.recording_required(settle_s=5) as used:
        turn_dialogue.hold_reply(session, "Nice weather.")
        turn_dialogue.resolve_dialogue(session, ORIK, "Nice weather.")
        turn_dialogue.settle_held_reply()
    assert [(row.kind, row.outcome) for row in used.records] == [("dialogue_held", {"outcome": "accepted"})]
    with model_records.recording_required(settle_s=5) as discarded:
        held = turn_dialogue.hold_reply(session, "Tell me about the road")
        turn_dialogue.resolve_dialogue(session, ORIK, "Tell me about the road", topics=("fact:road",))
        turn_dialogue.settle_held_reply()
        held.future.result(timeout=5)
    assert {row.kind: row.outcome for row in discarded.records} == {
        "dialogue": {"outcome": "accepted"},
        "dialogue_held": {"outcome": "unknown", "reason": "the turn did not use it"}}


def test_a_reply_written_beside_the_intent_call_is_used_only_for_the_plan_it_was_written_for(monkeypatch) -> None:
    """EV-9: in a conversation under way, the reply is written from the topic-free plan beside the intent call. It is
    used when the reading's topics add nothing to the plan; a line that asks of something they share is answered
    from its own plan, and the held reply is discarded (counted apart)."""
    written: list[tuple[str, bool]] = []

    def write(plan, exchanges, text, held=False, **_):
        written.append((text, held))
        return "Held." if held else FRESH

    monkeypatch.setattr(turn_dialogue, "_write_line", write)
    session = {**_session(), "runtime_state": {"dialogue_focus": {"target_id": ORIK}}}
    assert turn_dialogue.under_way(session) == ORIK
    assert turn_dialogue.under_way(_session()) == ""  # no conversation: nothing is written ahead

    turn_dialogue.hold_reply(session, "Nice weather.")
    small_talk = turn_dialogue.resolve_dialogue(session, ORIK, "Nice weather.")
    assert small_talk.line == "Held." and turn_dialogue.settle_held_reply() == "used"
    assert written == [("Nice weather.", True)]  # one call: the held reply

    written.clear()
    held = turn_dialogue.hold_reply(session, "Tell me about the road")
    asked = turn_dialogue.resolve_dialogue(session, ORIK, "Tell me about the road", topics=("fact:road",))
    assert asked.line == FRESH and turn_dialogue.settle_held_reply() == "discarded"
    held.future.result(timeout=5)  # its call ran, beside the turn's
    assert sorted(written) == [("Tell me about the road", False), ("Tell me about the road", True)]
    assert turn_dialogue.settle_held_reply() == ""  # settled once

    written.clear()  # the held reply could not reach the model: the turn does not try it again
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda *args, held=False, **_: written.append(held))
    turn_dialogue.hold_reply(session, "Nice weather.")
    unreached = turn_dialogue.resolve_dialogue(session, ORIK, "Nice weather.")
    assert written == [True] and not unreached.written_by_model and turn_dialogue.settle_held_reply() == "used"

"""What is told of the hero's animal: to the narrator, in the check of its prose, and on the play screen
(docs/rpg/design/living-nature.md, sections 7 and 8)."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.narration.narrative_engine import (
    DeterministicBeatPlanner,
    NarrativeBlock,
    NarrativeValidator,
    PresentationProfile,
    TurnPresentationRequest,
    writer_payload,
)
from app.apps.rpg.rules.nature import animal_told
from app.apps.rpg.session.turn import animals as turn
from src.tests.unit.rpg.test_nature_animal_turns import _next_day
from src.tests.unit.rpg.test_nature_animals import RATIONS, TODAY, _food, _hills, _kept, _rolls, _try
from tests.support.narrative_evidence_fixtures import bran_fixture_evidence


def _told(document: dict[str, Any]) -> dict[str, Any]:
    return animal_told.told(document["simulation_state"])


def _claims(document: dict[str, Any], text: str, evidence: str = "") -> list[str]:
    return animal_told.claimed(text, animal_told.facts(document["simulation_state"]), evidence)


# -- what is told ---------------------------------------------------------------------------------------------------------
def test_the_animal_is_told_in_words_and_its_trust_is_not():
    told = _told(_kept(_hills(RATIONS), name="Ash"))
    assert (told["name"], told["kind"], told["where"], told["at_side"]) == ("Ash", "Grey Wolf", "at your side", True)
    assert told["manner"] == "trusting" and not told["hurt"] and "trust" not in told and 40 not in told.values()
    assert _told(_hills(RATIONS)) == {}


def test_where_it_is_and_how_it_fares_are_told_as_they_stand():
    staying = _told(_kept(_hills(RATIONS), place="staying", place_id="town", hp=3))
    assert staying["where"].startswith("staying at ") and not staying["at_side"] and staying["hurt"]
    away = _told(_kept(_hills(RATIONS), state="away", away_until=TODAY + 3))
    assert "back" in away["where"] and away["hurt"] and not away["at_side"]


# -- what the prose may claim ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("text", "wrong"), [
    ("Your wolf pads after you.", ["a wolf of the hero's"]),
    ("Your horse stamps its feet.", ["a horse of the hero's"]),
    ("A wolf howls somewhere above the road.", []),
    ("The carter's horse stamps its feet.", []),
])
def test_an_animal_the_hero_hasnt_is_a_claim_to_refuse(text: str, wrong: list[str]):
    assert _claims(_hills(RATIONS), text) == wrong


@pytest.mark.parametrize(("text", "wrong"), [
    ("Ash trots at your side.", ["Ash at the hero's side"]),
    ("Your wolf is dead.", ["Ash dead"]),
    ("Your wolf is waiting where you left it.", []),
    ("A wolf lies dead in the ditch.", []),
])
def test_the_one_they_have_is_where_the_record_has_it_and_never_dead(text: str, wrong: list[str]):
    document = _kept(_hills(RATIONS), name="Ash", place="staying", place_id="town")
    assert _claims(document, text) == wrong


def test_one_at_their_side_may_be_said_to_be_there_and_the_evidence_is_no_claim():
    assert _claims(_kept(_hills(RATIONS)), "Your grey wolf trots at your side.") == []
    assert _claims(_hills(RATIONS), "Your wolf has moved on.", "your wolf has moved on.") == []


def _narration(document: dict[str, Any], text: str) -> tuple[dict[str, Any], set[str]]:
    simulation = document["simulation_state"]
    request = TurnPresentationRequest(
        request_id="request:animal", turn_id="turn:animal", campaign_id="campaign:animal", player_input="I look around.",
        actor_ids=("npc:bran",), target_actor_id="", presentation_profile=PresentationProfile.FAST,
        metadata={"animal_facts": animal_told.facts(simulation), "animal_told": animal_told.told(simulation)})
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    beat = plan.beats[0]
    block = NarrativeBlock(block_id="block:1", beat_id=beat.beat_id, sequence=beat.sequence, kind=beat.kind,
                           purpose=beat.purpose, text=text, speaker_id=beat.speaker_id, evidence_refs=beat.evidence_refs,
                           claim_refs=beat.required_claim_refs)
    report = NarrativeValidator().validate(request, plan, evidence, (block,))
    spoken = replace(request, metadata={**request.metadata, "dialogue_quality_context": {
        "llm_prose_required": True, "mode": "dialogue", "speaker_id": "npc:bran"}})
    assert "animal" not in writer_payload(spoken, plan, evidence)
    return writer_payload(request, plan, evidence), {issue.code for issue in report.issues}


def test_the_narrator_is_told_of_it_and_a_false_claim_is_sent_back():
    payload, issues = _narration(_kept(_hills(RATIONS), name="Ash"), "Ash trots at your side.")
    assert payload["animal"]["name"] == "Ash" and "unsupported_animal_claim" not in issues
    payload, issues = _narration(_hills(RATIONS), "Your wolf trots at your side.")
    assert "animal" not in payload and "unsupported_animal_claim" in issues


# -- the play screen ------------------------------------------------------------------------------------------------------
def test_the_partys_card_holds_what_it_can_be_told_and_nothing_in_a_fight():
    document = _kept(_hills(RATIONS), name="Ash")
    card = turn.panel_card(document)
    assert (card["name"], card["hp"] == card["max_hp"], card["guards"]) == ("Ash", True, False)
    assert [row["label"] for row in card["orders"]] == ["See to Ash", "Tell Ash to stay", "Tell Ash to guard you", "Let Ash go"]
    assert all(row["card"]["target_id"].startswith("animal:") and "offered_turn" in row["card"] for row in card["orders"])
    document["simulation_state"]["combat_state"] = {"active": True}
    assert turn.panel_card(document)["orders"] == []
    assert turn.panel_card(_hills(RATIONS)) == {}


def test_around_you_says_how_far_the_beast_is_won_and_why_not_now(monkeypatch):
    _rolls(monkeypatch, "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    today = turn.handling_here(document)
    assert "enough of you for today" in today["waits"] and today["offers"] == []
    held = turn.handling_here(_next_day(document))
    assert held["far"] == "knows you 1 of 3 days; 6 days are left to win it." and "waits" not in held
    assert [row["label"] for row in held["offers"]] == ["Handle the grey wolf (Trail Ration)"]
    document["simulation_state"]["player_state"]["inventory_state"]["items"] = [_food("Apple", 90, 1)]
    assert "meat" in turn.handling_here(document)["waits"]
    document["simulation_state"]["player_state"]["location_id"] = "town"
    assert turn.handling_here(document) == {}


def test_the_players_view_has_the_card_and_not_the_record(monkeypatch):
    _rolls(monkeypatch, "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    view = player_session_view(_kept(document))
    assert view["animal"]["manner"] == "trusting"
    held = str(view)
    assert "'trust'" not in held and "'handling'" not in held

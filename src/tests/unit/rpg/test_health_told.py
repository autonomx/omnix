"""What the narrator, the game master and the player's own view are told of sickness (disease-and-medicine.md, 9)."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.narration.game_master.direction_call import _outbreaks
from app.apps.rpg.rules.health.claims import claimed, facts, telling
from app.apps.rpg.rules.illness_kits import DAY
from tests.unit.rpg.health_worlds import MIRA, OSK, SQUARE, WEN, campaign, ill, member, opened, outbreak

NOW = 10 * DAY + 600
WAITING = {"caught": NOW - 60, "shows": NOW + DAY, "recovers": NOW + 4 * DAY, "ends": NOW + 5 * DAY}


def sim(document):
    return document["simulation_state"]


def test_the_writer_is_told_the_party_in_symptoms_and_never_a_waiting_illness() -> None:
    document = campaign(ill(now=NOW), members=(member(MIRA, ill("cough", now=NOW, **WAITING)),))
    told = telling(sim(document))
    assert len(told["party"]) == 1 and told["party"][0].startswith("the hero: ")
    assert "fever" not in told["party"][0].split() and "Mira" not in json.dumps(told)
    assert telling(sim(campaign())) == {}


def test_the_writer_isnt_told_how_one_out_of_the_heros_sight_is() -> None:
    here, away = (member(MIRA, ill(now=NOW), waiting_at=place, waiting_since=0) for place in (SQUARE, "place:elsewhere"))
    assert telling(sim(campaign(members=(here,))))["party"][0].startswith("Mira: ")
    assert telling(sim(campaign(members=(away,)))) == {}


def test_an_outbreak_is_the_places_mood_and_named_only_once_word_told() -> None:
    document = opened(campaign(), outbreak())
    assert telling(sim(document))["place"] == "a sickness is going round here"
    assert telling(sim(opened(campaign(), outbreak("Fenn")))) == {}


def test_the_game_master_reads_the_outbreaks_under_way_as_data() -> None:
    rows = _outbreaks(sim(opened(campaign(), outbreak(severity=4))))["outbreaks"]
    assert rows == [{"place": "Brack", "kind": "fever", "severity": 4}]
    assert _outbreaks(sim(opened(campaign(), outbreak(begins=30)))) == {}


def known(document):
    return facts(sim(document))


@pytest.mark.parametrize("text", [
    "You fell ill.", "You have caught a fever.", "Your fever climbs.", "Osk is gravely ill.",
    "Osk has come down with the flux.", "You lie sick with a fever.", "Osk's cough rattles the shutters.",
])
def test_an_illness_nobody_has_is_refused(text: str) -> None:
    assert [row.split()[-1] for row in claimed(text, known(campaign()))] == ["ill"]


@pytest.mark.parametrize("text", [
    "You are cured.", "Your fever breaks.", "You have fully recovered.", "You shake off the fever.",
])
def test_a_cure_nobody_made_is_refused_even_of_one_who_is_ill(text: str) -> None:
    assert claimed(text, known(campaign(ill(now=NOW)))) == ["you cured"]


@pytest.mark.parametrize("text", [
    "You look tired and cold.", "You recovered your sword from the mud.", "You are sick of the rain.",
    "If you fell ill here, nobody would know.", "Osk wipes the bar.", "A fever of building took the town.",
    "Have you caught a fever?", "You recover from the blow and stand.", "You might be ill.",
    "You have recovered from the fall.", "Osk's brother is ill.",
])
def test_other_prose_passes(text: str) -> None:
    assert claimed(text, known(campaign())) == []


def test_what_is_so_may_be_said_of_whose_it_is_only() -> None:
    held = known(campaign(ill(now=NOW)))
    assert claimed("You are feverish and lie ill.", held) == []
    assert claimed("Osk is ill.", held) == ["Osk ill"]
    assert claimed("You fall ill.", known(campaign()), "The hero falls ill with a fever.") == []
    over = {"caught": NOW - 9 * DAY, "shows": NOW - 8 * DAY, "recovers": NOW - 600, "ends": NOW + DAY}
    assert claimed("Your fever breaks. You are cured.", known(campaign(ill(now=NOW, **over)))) == []


def test_the_players_view_keeps_no_later_minute_and_no_hidden_illness() -> None:
    mine = ill(now=NOW, grave_in=2 * DAY)
    document = campaign(mine, members=(member(MIRA, ill("cough", now=NOW, **WAITING)),))
    document["state"] = {"player": {"name": "Ash", "conditions": [mine]},
                         "party": [{"npc_id": MIRA, "name": "Mira"}]}
    sim(document)["health"] = {"people": {OSK: [ill(now=NOW)], WEN: [ill("cough", now=NOW, **WAITING)]}}
    sim(document)["present_npc_state"]["present_npc_ids"] = [OSK, WEN]
    view = player_session_view(document)
    rows = view["simulation_state"]["player_state"]["conditions"]
    assert [set(row) for row in rows] == [{"kind", "label", "stage"}] and rows[0]["stage"] == "sick"
    assert view["state"]["player"]["conditions"] == rows and view["state"]["party"][0]["conditions"] == []
    text = json.dumps(view["simulation_state"]["player_state"])
    assert "recovers" not in text and "grave" not in text and "caught" not in text
    people = {row["id"]: row for row in view["here"]["talk_to"]}
    assert people[OSK]["ailing"] and "ailing" not in people[WEN]
    assert "conditions" in sim(document)["player_state"] and "caught" in sim(document)["player_state"]["conditions"][0]

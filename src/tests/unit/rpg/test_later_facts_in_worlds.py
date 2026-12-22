"""A world's later facts (docs/rpg/design/delayed-consequences.md, sections 4 and 7): the shapes the parser takes, what
keeps a world from publishing, and what its editor only reports."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.apps.rpg.genesis.worlds.play_section_later import later_notes
from app.apps.rpg.genesis.worlds.world_play_sections import (
    FactWrite,
    GoalBeat,
    parse_play_sections,
    play_section_findings,
    play_sections_document,
)

MARA, MARKET, STATION = "ent:actors:mara", "ent:places:market", "ent:places:station"
LATER = {"id": "dear", "fact": "bread", "value": "dear", "after_days": [7, 10], "told": "Bread is dear.",
         "told_at": [MARKET], "because": "You let the barge go."}
SILENT = {"id": "dear", "fact": "bread", "value": "dear", "after_days": 3, "silent": True}


def _canon(*sets: list[dict], effects: list[dict] = (), beats: list[dict] = (), quests: list[dict] = (), **step) -> dict:
    """A world with one quest of one step, a way for each of ``sets``."""
    return {
        "entities": {MARA: {"id": MARA, "kind": "npc", "name": "Mara", "location_id": STATION},
                     **{place: {"id": place, "kind": "location", "name": place} for place in (MARKET, STATION)}},
        "quests": [{"id": "ent:quests:barge", "title": "The Barge", **step, "steps": [
            {"id": "sell", "summary": "Decide", "any_of": [{"all_of": [{"talk": MARA}], "sets": rows} for rows in sets]}]},
            *quests],
        "fact_effects": list(effects),
        "routines": [{"npc_id": MARA, "goals": [{"goal_id": "g", "summary": "Something", "beats": list(beats)}]}],
    }


def _findings(canon: dict) -> list[str]:
    assert parse_play_sections(canon)[1] == (), parse_play_sections(canon)[1]
    return [row for row in play_section_findings(canon, location_ids={MARKET, STATION}, region_ids=set())
            if "later" in row or "unknown" in row]


def _notes(canon: dict) -> set[str]:
    return {row.removeprefix("play_section_later_fact_").partition(":")[0]
            for row in later_notes(parse_play_sections(canon)[0])}


def test_a_later_row_is_kept_as_written_and_a_plain_one_gains_nothing() -> None:
    row = {**LATER, "unless": {"barge": "through"}, "needs_alive": MARA, "hint": "The baker counts sacks."}
    plain = {"fact": "sold", "value": True, "told": "Sold."}
    [quest] = play_sections_document(_canon([plain, row]))["quests"]
    [first, second] = quest["steps"][0]["ways"][0]["sets"]
    assert first == plain
    assert {**second, "after_days": list(second["after_days"]), "told_at": list(second["told_at"])} == row
    assert _findings(_canon([plain, {**row, "unless": {"sold": True}}])) == []


@pytest.mark.parametrize("change", [
    {"id": ""}, {"told": ""}, {"told_at": None}, {"because": ""},  # one of its fields missing
    {"after_days": 0}, {"after_days": 121}, {"after_days": True}, {"after_days": [10, 7]}, {"after_days": [1, 2, 3]},
    {"told_at": MARKET}, {"told_at": []}, {"told_at": ["a", "b", "c", "d", "e", "f", "g"]},  # only "hero" stands bare
    {"told_to": "far"}, {"silent": True}, {"after_days": None},
])
def test_any_other_shape_is_refused(change: dict) -> None:
    with pytest.raises(ValidationError):
        FactWrite.model_validate({**LATER, **change})


def test_the_two_shapes_and_the_hero_are_taken_and_a_beat_has_no_hint() -> None:
    assert FactWrite.model_validate(LATER).waits == (7, 10)
    assert FactWrite.model_validate(SILENT).waits == (3, 3)
    assert FactWrite.model_validate({**LATER, "told_at": "hero"}).told_at == "hero"
    beat = {"id": "b", "chance": 0.5, "sets": [LATER]}
    assert GoalBeat.model_validate(beat)
    with pytest.raises(ValidationError, match="a_beats_fact_has_no_hint"):
        GoalBeat.model_validate({**beat, "sets": [{**LATER, "hint": "Soon."}]})


def test_told_at_the_word_hero_in_a_list_names_nowhere() -> None:
    assert _findings(_canon([{**LATER, "told_at": ["hero"]}])) == ["play_section_unknown_place:quests:hero"]


def test_what_keeps_a_world_from_publishing() -> None:
    assert _findings(_canon([LATER], [LATER])) == [  # the ways of a step share its address
        "play_section_repeated_later_fact:ent:quests:barge:sell#dear"]
    assert set(_findings(_canon([{**LATER, "needs_alive": "ent:actors:nobody", "unless": {"war": True}}]))) == {
        "play_section_unknown_person:quests:ent:actors:nobody", "play_section_unknown_fact:quests:war"}
    usual = {**LATER, "id": "usual", "value": "usual"}
    order = ["play_section_later_facts_out_of_order:ent:quests:barge:sell:bread"]
    assert _findings(_canon([LATER, {**usual, "after_days": 10}])) == order  # could fall on one day
    assert _findings(_canon([LATER, {**usual, "after_days": 11}])) == []
    assert _findings(_canon([LATER, {"fact": "bread", "value": "usual"}])) == order  # one at once is the newer deed
    assert _findings(_canon([{"fact": "bread", "value": "usual"}, LATER])) == []
    ways = [{"all_of": [{"talk": MARA}], "sets": [{**LATER, "id": f"r{way}-{row}", "fact": f"f{way}-{row}"}
                                                  for row in range(6)]} for way in range(7)]
    quests = [{"id": f"ent:quests:q{number}", "title": "Q", "steps": [
        {"id": "s", "summary": "Decide", "any_of": ways}]} for number in range(5)]
    assert "play_section_too_many_later_facts:210" in _findings(_canon([], quests=quests))
    assert _findings(_canon([], quests=quests[:4])) == []


def test_what_an_editor_only_reports() -> None:
    price = {"when": {"bread": "dear"}, "price": {"provider": MARA, "percent": 20}}
    opens = {"when": {"bread": "dear"}, "quest": {"opens": "ent:quests:barge"}}
    assert _notes(_canon([LATER], effects=[price])) == set()
    assert _notes(_canon([SILENT])) == {"unnoticed"}
    assert _notes(_canon([SILENT], effects=[price])) == {"unexplained"}
    assert _notes(_canon([{"fact": "bread", "value": "usual", "told": "Usual."}, SILENT])) == {
        "unnoticed", "leaves_the_old_line"}
    assert _notes(_canon([{**LATER, "told_at": "hero"}], effects=[price])) == {"known_at_once"}
    assert _notes(_canon([{**LATER, "told_at": "hero"}])) == set()
    beat = {"id": "b", "chance": 0.5, "sets": [{**LATER, "told_at": "hero"}]}
    assert _notes(_canon([], beats=[beat])) == {"known_at_once"}
    assert _notes(_canon([LATER], effects=[opens])) == {"quest_may_go_unheard"}
    canon = _canon([LATER], deadline_hours=120)
    canon["quests"][0]["steps"].append({"id": "wait", "summary": "Wait", "any_of": [
        {"all_of": [{"fact": "bread", "value": "dear"}]}]})
    assert _notes(canon) == {"after_the_deadline"}
    canon["quests"][0]["deadline_hours"] = 145  # the seventh midnight can be 144 hours and a minute away
    assert _notes(canon) == set()

"""What code refuses of a deep quest's layers before a world is published (deep-quests.md, sections 2, 5 and 9)."""
from __future__ import annotations

import copy
from typing import Any, Callable

import pytest

from app.apps.rpg.rules.quest.layer_checks import Known, layer_problems, spot_problems, spots_and_things

from .deep_quest_world import CULPRIT, GIVER, HERE, LOCKER, SHED, WITNESS, layered_quest, person, spot

PLACES = [{"id": HERE, "spots": [
    {"id": SHED, "name": "the shed", "check_difficulty": 10},
    {"id": LOCKER, "name": "a locker", "owner": CULPRIT, "check_difficulty": 12,
     "things": [{"item_id": "item:cap", "name": "a cap", "clue": "clue:cap"}]}]}]


def good() -> dict[str, Any]:
    quest = layered_quest()
    why = quest["layers"][1]
    why["parts"]["B"] = "He holds her brother's name"
    why["clues"] += [
        {"id": "brother", "line": "He asked after her brother.", "sources": [person(WITNESS)], "shows": {"B": "he uses it"}},
        {"id": "cap", "line": "Her brother's cap, in his hand.", "sources": [{"kind": "thing", "id": "clue:cap", "way": "look"}],
         "shows": {"B": "he has it"}}]
    return quest


def known() -> Known:
    spots, things = spots_and_things(PLACES)
    return Known(people=frozenset({GIVER, WITNESS, CULPRIT}), places=frozenset({HERE}), spots=spots, things=things)


def test_a_quest_that_can_be_played_has_nothing_wrong_with_it() -> None:
    assert layer_problems(good(), known()) == []
    assert spot_problems(HERE, PLACES[0]["spots"], known()) == []


def _clue(quest: dict[str, Any], clue_id: str) -> dict[str, Any]:
    return next(clue for layer in quest["layers"] for clue in layer["clues"] if clue["id"] == clue_id)


def _ending(quest: dict[str, Any], ending_id: str) -> dict[str, Any]:
    return next(row for layer in quest["layers"] for row in layer["endings"] if row["id"] == ending_id)


REFUSED: dict[str, tuple[Callable[[dict[str, Any]], Any], str]] = {
    "no experience": (lambda q: q.update(rewards=["40 silver"]), "names the experience"),
    "a spot named twice": (lambda q: _clue(q, "boots").update(sources=[spot(SHED), spot(SHED)]), "twice in the same way"),
    "a person on two terms": (lambda q: _clue(q, "owl").update(sources=[
        person(WITNESS, shares="when_trusted", trust_needed=60), person(WITNESS, shares="freely")]), "twice in the same way"),
    "trust in words": (lambda q: _ending(q, "tell").update(needs={"regard": {CULPRIT: "lots"}}), "is a whole number"),
    "steps too": (lambda q: q.update(steps=[{"id": "go"}]), "not both"),
    "five layers": (lambda q: q["layers"].extend([{"id": f"l{n}"} for n in range(3)]), "1 to 4 layers"),
    "a clue's id twice": (lambda q: _clue(q, "debt").update(id="seen"), "no clue's id"),
    "one part": (lambda q: q["layers"][0]["parts"].pop("B"), "2 to 4 parts"),
    "no loose end": (lambda q: q["layers"][0].pop("loose_end"), "leaves a loose end"),
    "a loose end about nobody": (lambda q: q["layers"][0]["loose_end"].update(about=["npc:nobody"]), "who is nobody"),
    "one clue for a part": (lambda q: q["layers"][0]["clues"].remove(_clue(q, "owl")), "part B is shown by one clue"),
    "one person's word": (lambda q: _clue(q, "note").update(sources=[person(WITNESS)]), f"without {WITNESS}"),
    "a thing in a gone spot": (lambda q: _clue(q, "brother").update(
        sources=[{"kind": "thing", "id": "clue:tally", "way": "look"}]), f"without {LOCKER}"),
    "nobody's clue": (lambda q: _clue(q, "seen").update(sources=[person("npc:nobody")]), "isn't there"),
    "one who never tells": (lambda q: _clue(q, "owl").update(sources=[person(WITNESS, shares="never")]), "can be reached"),
    "no price": (lambda q: _clue(q, "owl").update(sources=[person(WITNESS, shares="for_price")]), "names no price"),
    "a way that is none": (lambda q: _clue(q, "boots").update(sources=[{**spot(SHED), "way": "talk"}]), "is no way"),
    "no reason": (lambda q: _clue(q, "seen").update(shows={"A": ""}), "doesn't say why"),
    "no such part": (lambda q: _clue(q, "seen").update(shows={"D": "so"}), "no part of the answer"),
    "a false clue that shows": (lambda q: _clue(q, "seen").update(false=True, contradicted_by=["boots"]), "shows no part"),
    "a false clue unanswered": (lambda q: _clue(q, "seen").update(false=True, shows={}), "contradicts it"),
    "an ending for nobody": (lambda q: _ending(q, "tell").update(needs={"here": ["npc:nobody"]}), "who is nobody"),
    "shows what has no proof": (lambda q: _ending(q, "judge").update(needs={"show": ["seen"]}), "no clue with proof"),
    "a check that can't fail": (lambda q: _ending(q, "press").pop("failure"), "what failing comes to"),
    "no such effect": (lambda q: _ending(q, "tell").update(effects=[{"riches": {"npc": GIVER}}]), "is no effect"),
    "rules out nothing": (lambda q: _ending(q, "pay").update(rules_out=[["who", "none"]]), "rule out"),
    "pays oddly": (lambda q: _ending(q, "tell").update(pays="double"), "can't pay double"),
    "a thing that says it": (lambda q: _clue(q, "note")["gives"].update(item_id="item:clue-note"), "a clue is in it"),
}


@pytest.mark.parametrize("name", list(REFUSED))
def test_each_thing_that_would_break_it_is_named(name: str) -> None:
    quest = copy.deepcopy(good())
    change, said = REFUSED[name]
    change(quest)
    problems = layer_problems(quest, known())
    assert any(said in problem for problem in problems), problems


def test_a_spot_needs_its_name_its_difficulty_and_an_owner_there_is() -> None:
    problems = spot_problems(HERE, [{"id": "spot:a", "owner": "npc:nobody"}, {"id": "spot:a", "name": "x",
                                                                                 "check_difficulty": 9}], known())
    assert len(problems) == 4

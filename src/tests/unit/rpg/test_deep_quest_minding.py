"""Whoever minds the hero asking, and what they do about it (docs/rpg/design/deep-quests.md, section 2)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.quest_layers import asked_word
from app.apps.rpg.rules.quest import layers as L, layer_checks, log, matters, minding
from app.apps.rpg.rules.quest.asking import WARNED
from app.apps.rpg.rules.social import telling

from . import deep_quest_world as w
from .test_deep_quest_checks import known
from .test_deep_quest_talk import found, say

ROW = {"quest_id": w.QUEST, "layer_id": "who"}
AWAY = "location:aurelia:elsewhere"
CLEAR = {"id": "clear", "do": "destroy", "takes": w.SHED, "at": w.HERE, "line": "The shed is gone. Four post holes."}
WARN = {"id": "word", "do": "warn", "whom": w.WITNESS, "line": "Orik looks past you when you come in."}
LEAVE = {"id": "leave", "do": "away", "at": w.HERE, "line": "Her stall is folded up.",
         "sets": [{"fact": "liora", "value": "gone"}]}


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def later(document: dict[str, Any], minutes: int = 90) -> dict[str, Any]:
    _sim(document)["environment"]["absolute_minutes"] += minutes
    return document


def put(document: dict[str, Any], npc_id: str, place: str) -> dict[str, Any]:
    """Somebody moved between the grove and elsewhere."""
    model = _sim(document)["world_model"]
    model["locations"].setdefault(AWAY, {"id": AWAY, "name": "Elsewhere"})
    model["npcs"][npc_id].update(location_id=place, home_location_id=place)
    _sim(document)["npc_index"][npc_id].update(location_id=place)
    here = [npc for npc in _sim(document)["present_npc_state"]["present_npc_ids"] if npc != npc_id]
    _sim(document)["present_npc_state"]["present_npc_ids"] = [*here, *([npc_id] if place == w.HERE else [])]
    return document


def hero_at(document: dict[str, Any], place: str, *present: str) -> dict[str, Any]:
    simulation = _sim(document)
    simulation["world_model"]["locations"].setdefault(AWAY, {"id": AWAY, "name": "Elsewhere"})
    simulation["present_npc_state"] = {"location_id": place, "present_npc_ids": list(present)}
    simulation["player_state"]["location_id"] = place
    simulation["location_id"] = place
    return document


def ask(document: dict[str, Any]) -> tuple[dict[str, Any], list[c.StateChange], list[str]]:
    return w.play(document, c.QuestionHeard(**ROW, npc_ids=[w.CULPRIT]))


def pushed(document: dict[str, Any]) -> list[dict[str, Any]]:
    return w.layer(document, "who").get("pushed") or []


def test_whoever_stands_by_when_the_hero_asks_has_heard_it() -> None:
    _, after = say(w.world(w.minded()), w.WITNESS, f"ask|{w.QUEST}|who")
    assert set(w.layer(after, "who")["asked"]) == {w.WITNESS, w.CULPRIT}
    _, after = say(put(w.world(w.minded()), w.CULPRIT, AWAY), w.WITNESS, f"ask|{w.QUEST}|who")
    assert set(w.layer(after, "who")["asked"]) == {w.WITNESS}


def test_nobody_does_anything_before_they_could_know() -> None:
    after, changes, _ = w.play(later(w.world(w.minded())))
    assert not w.of(changes, c.PushedBack) and not pushed(after)


def test_an_offer_is_made_to_the_heros_face_taken_once_and_broken_by_asking_on() -> None:
    after, changes, lines = ask(w.world(w.minded()))
    assert [row.move_id for row in w.of(changes, c.PushedBack)] == ["coin"]
    assert any("holds out a purse" in line for line in lines)
    offer = matters.matter_id("take", w.QUEST, "who")
    assert offer in dict(matters.choices(_sim(after)))
    taken, _, _ = w.done(after, matters.act(_sim(after), offer, turn_key="t"))
    assert pushed(taken)[0]["offer"] == "taken"
    assert offer not in dict(matters.choices(_sim(taken)))
    assert matters.act(_sim(taken), offer, turn_key="t").refused
    broken, changes, _ = ask(later(taken, 5))
    assert pushed(broken)[0]["offer"] == "broken"
    assert [row.delta for row in w.of(changes, c.RegardChanged)] == [minding.BROKEN_REGARD]
    assert not w.of(ask(later(broken, 5))[1], c.RegardChanged)  # said once


def test_the_second_thing_waits_for_the_hero_to_ask_on() -> None:
    after, _, _ = ask(w.world(w.minded()))
    gone = put(later(after), w.CULPRIT, AWAY)
    assert [row["move"] for row in pushed(w.play(gone)[0])] == ["coin"]


def test_a_clue_is_put_away_behind_the_heros_back_and_the_mark_is_there() -> None:
    quest = w.minded(CLEAR)
    quest["layers"][0]["clues"][1]["shows"] = {}  # one clue in the shed, then, and the owl shows the same as the note
    quest["layers"][0]["clues"][1]["sources"] = [w.person(w.GIVER)]
    document, _, _ = ask(w.world(quest))
    assert not pushed(document)  # she stands there, and so does the hero
    document = later(put(document, w.CULPRIT, AWAY))
    assert not pushed(w.play(document)[0])  # the hero would see it done
    away = hero_at(document, AWAY + ":further")
    after, changes, lines = w.play(away)
    assert [row.takes for row in w.of(changes, c.PushedBack)] == [w.SHED]
    assert not any("post holes" in line for line in lines)
    assert "post holes" not in str(log.row(w.quest_of(after), _sim(after)))
    assert any("post holes" in line for line in L.withheld_lines(_sim(after)))
    place = _sim(after)["world_model"]["locations"][w.HERE]
    assert next(spot for spot in place["spots"] if spot["id"] == w.SHED)["gone"] is True
    back, changes, lines = w.play(hero_at(after, w.HERE, w.WITNESS))
    assert w.of(changes, c.MarkSeen) and any("post holes" in line for line in lines)
    assert not w.of(w.play(back)[1], c.MarkSeen)
    assert L.answerable(_sim(back), w.quest_of(back), w.layer(back, "who"))


def test_nothing_may_leave_a_question_without_an_answer() -> None:
    document = w.world(w.minded(CLEAR))
    assert not minding.spared(_sim(document), w.SHED)  # two clues lie there
    known = w.find(document, "who", "boots")
    assert minding.spared(_sim(known), w.SHED)  # one, and the owl still says when
    dead, _, _ = w.killed(w.find(w.world(w.minded(CLEAR)), "who", "seen"), w.WITNESS)
    assert not minding.spared(_sim(dead), w.SHED)  # nobody left to say when


def test_what_the_hero_holds_is_never_taken() -> None:
    document = w.find(w.world(w.minded({**CLEAR, "takes": "clue:note"})), "who", "note")
    note = next(row for row in _sim(document)["world_items"]["by_location"][w.HERE] if row.get("clue") == "clue:note")
    held = w.play(document, c.ItemPickedUp(item_id=note["item_id"], location_id=w.HERE))[0]
    assert not minding.spared(_sim(held), "clue:note")


def test_what_else_lay_in_a_spot_is_left_behind() -> None:
    document = w.world(w.minded(CLEAR))
    _sim(document)["world_items"]["by_location"].setdefault(w.HERE, []).append(
        {"item_id": "item:rake", "name": "a rake", "spot": w.SHED, "qty": 1})
    after = w.play(document, c.PushedBack(**ROW, npc_id=w.CULPRIT, move_id="clear", act="destroy", takes=w.SHED))[0]
    rake = next(row for row in _sim(after)["world_items"]["by_location"][w.HERE] if row.get("item_id") == "item:rake")
    assert "spot" not in rake


def test_somebody_warned_is_careful_and_says_so() -> None:
    document = later(put(ask(w.world(w.minded({**WARN, "at": ""})))[0], w.CULPRIT, AWAY))
    away = hero_at(document, AWAY + ":further")
    after = w.play(away)[0]
    assert pushed(after)[0]["whom"] == w.WITNESS
    after, _, lines = w.play(hero_at(after, w.HERE, w.WITNESS))
    assert any("looks past you" in line for line in lines)
    plan, after = say(after, w.WITNESS, f"ask|{w.QUEST}|who")
    assert "seen" not in found(after) and WARNED in str(plan)


def test_somebody_who_moves_away_leaves_a_fact_and_a_mark() -> None:
    document = hero_at(later(put(ask(w.world(w.minded(LEAVE)))[0], w.CULPRIT, AWAY)), AWAY + ":further")
    after, changes, _ = w.play(document)
    assert [(row.fact_id, row.value) for row in w.of(changes, c.FactSet) if row.fact_id == "liora"] == [("liora", "gone")]


def test_word_of_the_asking_reaches_whoever_minds() -> None:
    document = put(w.world(w.minded()), w.CULPRIT, AWAY)
    document = say(document, w.WITNESS, f"ask|{w.QUEST}|who")[1]
    quest, layer = w.quest_of(document), w.layer(document, "who")
    words = minding.words(_sim(document), w.WITNESS)
    assert [row["about"] for row in words] == [asked_word(w.QUEST, layer)]
    assert minding._knows_since(_sim(document), quest, layer) is None
    told = telling.heard(_sim(document), w.WITNESS, w.CULPRIT, words[0], 1, "k")
    assert told
    document = put(w.play(document, *told)[0], w.CULPRIT, w.HERE)
    after = w.play(document)[0]
    assert [row["move"] for row in pushed(after)] == ["coin"]
    assert not minding.word_stands(_sim(after), words[0]["about"])  # old news now


@pytest.mark.parametrize("state", ["set_aside", "finished", "calmed", "dead"])
def test_nobody_starts_anything_when_it_is_over(state: str) -> None:
    document = w.world(w.minded(until="seen"))
    if state == "calmed":
        document = w.find(document, "who", "seen")
    elif state == "dead":
        document = w.killed(document, w.CULPRIT)[0]
    else:
        w.quest_of(document)["status"] = "set_aside" if state == "set_aside" else "completed"
    w.layer(document, "who")["asked"] = {w.CULPRIT: 10**9}
    assert not w.of(w.play(document)[1], c.PushedBack)


def test_whoever_minds_puts_it_aside_in_their_own_words() -> None:
    document = ask(w.world(w.minded(aside="She says the accounts are nobody's business.")))[0]
    plan, _ = say(document, w.CULPRIT, f"ask|{w.QUEST}|who")
    assert "nobody's business" in str(plan)


def problems(*moves: dict[str, Any], **more: Any) -> list[str]:
    before = layer_checks.layer_problems(w.layered_quest(), known())
    return [line for line in layer_checks.layer_problems(w.minded(*moves, **more), known()) if line not in before]


@pytest.mark.parametrize(("move", "said"), [
    ({**CLEAR}, "more than one clue"),
    ({**CLEAR, "takes": "spot:nowhere"}, "which is nowhere"),
    ({**WARN, "whom": w.GIVER}, "could tell nothing of it"),
    ({**LEAVE, "sets": []}, "leaves a mark at a place"),
    ({"id": "coin", "do": "offer", "line": "Coin."}, "what is offered"),
    ({"id": "coin", "do": "offer", "silver": 5}, "has no line"),
    ({"id": "coin", "do": "sing", "line": "La."}, "nothing they can do"),
])
def test_a_move_that_cannot_be_made_is_named(move: dict[str, Any], said: str) -> None:
    assert any(said in line for line in problems(move))


def test_good_moves_have_no_problem() -> None:
    assert problems(WARN, LEAVE, until="seen") == []

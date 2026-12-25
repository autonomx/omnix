"""A deep quest asked about in talk (docs/rpg/design/deep-quests.md, sections 2, 5 and 6)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.dialogue import asks, disposition
from app.apps.rpg.rules.dialogue.plan import build_plan, plan_changes, speaker_topics
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest.asking import early_fact
from app.apps.rpg.rules.quest.layer_steps import clue_fact

from . import deep_quest_world as w

def clue(clue_id: str, layer_id: str = "who") -> str:
    return clue_fact(w.QUEST, layer_id, clue_id)


def say(document: dict[str, Any], npc_id: str, *topics: str) -> tuple[Any, dict[str, Any]]:
    """One line to somebody about these topics: their plan, and the campaign after the turn."""
    plan = build_plan(document["simulation_state"], npc_id, "So?", topics=topics)
    assert plan is not None
    return plan, w.play(document, *plan_changes(plan))[0]


def found(document: dict[str, Any], layer_id: str = "who") -> set[str]:
    return {clue["id"] for clue in L.clues_of(w.layer(document, layer_id)) if L.found(clue)}


def share(document: dict[str, Any], layer_id: str, clue_id: str, **terms: Any) -> dict[str, Any]:
    row = next(row for row in L.clues_of(w.layer(document, layer_id)) if row["id"] == clue_id)
    next(row for row in row["sources"] if row["kind"] == "person").update(terms)
    return document


def test_a_clue_told_in_talk_is_found_and_said_by_whoever_said_it() -> None:
    plan, after = say(w.world(), w.WITNESS, clue("seen"))
    assert plan.reveals == ("Orik saw Liora by the press.",)
    assert found(after) == {"seen"}
    told = next(row for row in L.clues_of(w.layer(after, "who")) if row["id"] == "seen")
    assert told["said_by"] == w.WITNESS


def test_the_reading_is_told_what_can_be_asked_and_never_an_answer() -> None:
    document = w.world()
    told = dict(speaker_topics(document["simulation_state"], w.WITNESS))
    assert "Who took the ledger?" in told[f"ask|{w.QUEST}|who"]
    assert "Who took the ledger?" in told[f"theory|{w.QUEST}|who"]
    assert not any("Liora" in label for topic, label in told.items() if w.QUEST in topic)
    assert not any("why" in topic.split("|") or topic.startswith("loose") for topic in told)
    assert not any(topic.startswith("told:") for topic, _ in speaker_topics(document["simulation_state"], w.CULPRIT))


def test_a_question_nobody_asked_yet_is_not_answered_and_what_is_said_early_is_no_clue() -> None:
    document = w.world()
    early = early_fact(w.QUEST, "why", "debt")
    assert early not in dict(speaker_topics(document["simulation_state"], w.CULPRIT))
    share(document, "why", "debt", early="Money's a private thing.")
    plan, after = say(document, w.CULPRIT, early)
    assert plan.reveals == ("Money's a private thing.",)
    assert found(after, "why") == set() and not w.layer(after, "why").get("state")
    plan, _ = say(document, w.CULPRIT, clue("debt", "why"))
    assert plan.reveals == ()


def test_the_open_question_asked_gets_the_first_thing_they_would_tell() -> None:
    plan, after = say(w.world(), w.WITNESS, f"ask|{w.QUEST}|who")
    assert plan.reveals == ("Orik saw Liora by the press.",)
    assert found(after) == {"seen"}


def test_an_idea_brings_out_what_they_would_tell_and_nothing_else() -> None:
    idea = f"theory|{w.QUEST}|who"
    plan, after = say(w.world(), w.WITNESS, idea)
    assert found(after) == {"seen"}  # they know, and would tell

    document = share(w.world(), "who", "seen", shares="never")
    plan, after = say(document, w.WITNESS, idea)
    assert found(after) == set() and plan.reveals == ()
    assert plan.on_the_question == "they would rather not speak of it"
    assert "Orik saw Liora by the press." in plan.withheld
    assert "Liora by the press" not in str(plan.context())

    plan, after = say(w.world(), w.CULPRIT, idea)  # she knows nothing a clue of this question holds
    assert found(after) == set() and "don't know" in plan.on_the_question


def test_an_idea_is_no_bargain_but_the_question_is() -> None:
    document = share(w.world(), "who", "seen", shares="for_price", price={"silver": 2})
    share(document, "who", "owl", shares="never")
    plan, _ = say(document, w.WITNESS, f"theory|{w.QUEST}|who")
    assert not plan.asking and plan.on_the_question
    plan, after = say(document, w.WITNESS, f"ask|{w.QUEST}|who")
    assert [row["terms"] for row in plan.asking] == ["2 silver"]
    assert found(after) == set()


def test_a_thing_paid_for_changes_hands_with_the_coin() -> None:
    """A hero who had paid for a reel was told that they had only to ask for it, and stood there without it."""
    for thing in ({"clue": "thing:reel", "item_id": "item:reel", "name": "cut reel", "qty": 1}, {}):
        document = share(w.world(), "who", "seen", shares="for_price", price={"silver": 2})
        share(document, "who", "owl", shares="never")
        if thing:
            next(row for row in L.clues_of(w.layer(document, "who")) if row["id"] == "seen")["gives"] = thing
        _, after = say(document, w.WITNESS, f"ask|{w.QUEST}|who")
        row = asks.payable_asks(after["simulation_state"], w.WITNESS)[0]
        paid = c.PurseChanged(delta_copper=-20, reason=f"{asks.PAY_REASON}{row['ask_id']}")
        after, changes, _ = w.play(after, paid)
        held = [c.AskMet, c.AskGranted] if thing else [c.AskMet]
        assert [type(change) for change in changes if isinstance(change, (c.AskMet, c.AskGranted, c.AskClosed))] == held
        assert found(after) == ({"seen"} if thing else set())
        bag = after["simulation_state"]["player_state"]["inventory_state"]["items"]
        assert ["cut reel" for item in bag if item.get("name") == "cut reel"] == (["cut reel"] if thing else [])


def test_somebody_who_would_never_tell_can_be_pressed() -> None:
    document = share(w.world(), "who", "seen", shares="never", opens={"pressed": True}, weight=2)
    simulation = document["simulation_state"]
    aim = disposition.aim(simulation, "intimidate", w.WITNESS, topics=(clue("seen"),))
    assert aim.subject == clue("seen") and isinstance(aim.difficulty, int)
    plan, after = say(document, w.WITNESS, clue("seen"))
    assert plan.reveals == () and len(plan.asking) == 1
    ask = next(row for row in after["simulation_state"]["npc_asks"].values() if row["subject"] == clue("seen"))
    assert set(ask["ways"]) == {"checks"}
    pressed = w.play(document, c.CheckResolved(kind="intimidate", target_id=w.WITNESS, natural=15, total=20,
                                               difficulty=10, band="success", subject=clue("seen")))[0]
    plan, after = say(pressed, w.WITNESS)
    assert plan.reveals == ("Orik saw Liora by the press.",) and found(after) == {"seen"}


def test_enough_of_the_other_clues_opens_a_closed_mouth() -> None:
    document = share(w.world(), "who", "owl", shares="never", opens={"clues": 1})
    plan, _ = say(document, w.WITNESS, clue("owl"))
    assert plan.reveals == ()
    plan, after = say(w.find(document, "who", "boots"), w.WITNESS, clue("owl"))
    assert plan.reveals == ("Orik heard the owl, and the door.",)
    assert "owl" in found(after)


def test_asking_about_what_never_added_up_takes_it_up_and_may_be_answered_at_once() -> None:
    document = w.find(w.world(), "who", "seen", "note")
    loose = f"loose|{w.QUEST}|who"
    assert "never reads" in dict(speaker_topics(document["simulation_state"], w.GIVER))[loose]
    _, after = say(document, w.GIVER, loose)
    assert w.layer(after, "why")["state"] == "open" and found(after, "why") == set()
    plan, after = say(document, w.CULPRIT, loose)
    assert plan.reveals == ("I owe him more than I have.",)
    assert found(after, "why") == {"debt"} and w.layer(after, "why")["state"] == "answered"


def test_reaching_a_place_can_be_enough() -> None:
    quest = w.layered_quest()
    quest["layers"][0]["clues"][0]["sources"] = [{"kind": "place", "id": w.HERE, "way": "reach"}]
    assert "seen" in found(w.world(quest))


def test_holding_a_thing_can_be_enough() -> None:
    quest = w.layered_quest()
    quest["layers"][0]["clues"][0]["sources"] = [{"kind": "thing", "id": "clue:note", "way": "hold"}]
    document = w.world(quest)
    note = {**quest["layers"][0]["clues"][2]["gives"], "spot": ""}
    document["simulation_state"]["world_items"]["by_location"].setdefault(w.HERE, []).append(note)
    assert "seen" not in found(w.play(document)[0]), "lying there isn't holding it"
    assert "seen" in found(w.play(document, c.ItemPickedUp(item_id=note["item_id"], location_id=w.HERE))[0])


def test_the_giver_is_told_the_question_and_never_where_its_answer_is() -> None:
    plan, _ = say(w.world(), w.GIVER)
    quest = next(row for row in plan.hero_quests if row["title"] == "The Quiet Ledger")
    assert quest == {"title": "The Quiet Ledger", "trying_to_find_out": "Who took the ledger?"}

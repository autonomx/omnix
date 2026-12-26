"""Juno Rask's quest as it ships (docs/rpg/design/deep-quests.md, sections 3 and 9), walked at random and by name: after
every step the document is saved and loaded, and section 2's table is held against what is there."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.consequences import moved_people
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.settling import NOBODY_KNOWS_MORE

from .deep_quest_walk import Walk as QuestWalk, everywhere, one_place
from .deep_quest_world import HERE, of
from .test_deep_quest_minding import AWAY, hero_at, later, put

BUNDLE = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds"
QUEST, TIDEBREAK = "ent:quests:a-shift-nobody-worked", "ent:places:tidebreak-docks"
JUNO, LOMAX, TARROW, SEFA, IMRE, ODA, KADE = PEOPLE = tuple(
    f"ent:actors:{name}" for name in ("juno-rask", "dell-lomax", "wil-tarrow", "sefa-hask", "imre", "oda-brandt",
                                      "selene-kade"))
CAB, BOX, SHED, LOCKER, CASE = (f"spot:tidebreak:{name}" for name in
                                ("crane-four-cab", "crane-four-control-box", "union-shed", "juno-locker", "imre-case"))
MITTEN = "item:childs-red-mitten"


def junos_world(rewritten: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] = lambda layers: layers) -> dict[str, Any]:
    """The starter world with Juno's quest under way, her people and the docks' spots where the hero stands.
    ``rewritten`` changes the quest's layers first."""
    additions = json.loads((BUNDLE / "lore-additions.json").read_text(encoding="utf-8").replace(TIDEBREAK, HERE))
    written = next(row for row in additions["topics"]["quests"]["entities"] if row["id"] == QUEST)
    place = next(row for row in additions["amend"]["places"]["entities"] if row["id"] == HERE)
    return one_place({"id": QUEST, "title": written["name"], "giver_id": JUNO, "rewards": written["rewards"],
                      "layers": rewritten(written["layers"])}, place["spots"], PEOPLE)


class Walk(QuestWalk):
    QUEST, PEOPLE, SPOTS = QUEST, PEOPLE, (CAB, BOX, SHED, LOCKER, CASE)
    THINGS = ("thing:red-mitten", "thing:day-receipt", "thing:cut-end", "thing:claims-page", "thing:recorder-strip")
    LOOKED_AT = "thing:red-mitten"
    ANSWERS = {0: [(LOMAX, "his-account"), CAB], 1: [(LOMAX, "lift-by-lift"), SHED],
               2: [SHED, BOX, (ODA, "old-guard"), (JUNO, "juno-tells")]}

    @classmethod
    def fresh(cls) -> dict[str, Any]:
        return junos_world()


@pytest.mark.parametrize("batch", range(8))
def test_whatever_is_done_in_whatever_order_the_table_holds(batch: int) -> None:
    for n in range(20):
        walk = Walk(batch * 1000 + n)
        for _ in range(45):
            walk.anything()


def test_the_walks_reach_every_end() -> None:
    """The walk above is worth something only if it goes everywhere the table does."""
    seen = everywhere(Walk, seeds=90, steps=80)
    assert {f"{at}:{state}" for at in range(3) for state in ("settled", "closed", "lost", "answered")} - seen == set()
    assert {"completed", "failed", "abandoned", "active", "inactive", "bottom last", "bottom let_lie", "paid full",
            "paid half"} - seen == set()
    assert {"QuestionLost", "EndingShut", "LayerSettled", "LooseEndTaken", "QuestionLetLie", "ClueLost",
            "ItemsHeld", "CompanionEquipped"} - seen == set()


# -- by name -----------------------------------------------------------------------------------------------------------


def coming_down(to: int) -> Walk:
    """The quest dug to the question at ``to``, with nothing settled above it."""
    walk = Walk()
    for at in range(to):
        walk.answer(at)
        walk.follow(at)
    assert walk.layer(to)["state"]
    return walk


@pytest.mark.parametrize(("at", "ending"), [(0, "close"), (1, "run-him-off"), (2, "without-her")])
def test_the_quest_can_stop_at_any_question(at: int, ending: str) -> None:
    walk = coming_down(at)
    walk.answer(at)
    walk.settle(at, ending)
    assert walk.quest["status"] == "completed" and walk.layer(at)["settled_by"] == ending
    assert walk.states()[:at] == ["closed"] * at, "a deeper ending closes what was left unsettled above it"
    assert bool(walk.quest.get("bottom")) is (at == 2)
    assert walk.quest["paid"] == ("experience" if ending == "without-her" else "full")


def test_settled_first_and_taken_up_again_it_is_paid_and_thanked_for_once() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    paid = [row for row in of(walk.said, c.ExperienceGained)]
    walk.follow(0)
    assert walk.quest["status"] == "active" and walk.states() == ["settled", "open", ""]
    walk.answer(1)
    followed = walk.settle(1, "run-him-off")
    assert walk.quest["status"] == "completed" and not of(followed, c.QuestStatusChanged)
    assert of(walk.said, c.ExperienceGained) == paid
    assert walk.settle(0, "close").refused, "what was settled stands"


def test_the_first_question_can_be_settled_while_the_second_is_open() -> None:
    walk = coming_down(1)
    walk.settle(0, "close")
    assert walk.quest["status"] == "completed" and walk.states() == ["settled", "open", ""]
    assert not walk.quest.get("bottom")
    walk.answer(1)  # what they come on while it is finished counts, and the quest stays as they left it
    assert walk.quest["status"] == "completed" and walk.states()[1] == "answered"
    walk.settle(1, "run-him-off")
    assert walk.states()[1] == "settled"


def test_sefas_death_alone_loses_nothing() -> None:
    walk = coming_down(1)
    walk.dies(SEFA)
    assert walk.states()[1] == "open"
    walk.answer(1)


def test_nobody_left_to_say_whose_night_it_was() -> None:
    """Imre and Lomax gone, and the cut end with them: the question is lost, let lie, and what was found out higher up
    can still be acted on."""
    walk = coming_down(1)
    walk.dies(IMRE)
    assert walk.states()[1] == "open", "one death never loses an answer"
    walk.dies(LOMAX)
    assert walk.states()[1] == "lost" and any("nobody and nothing is left" in line for line in walk.lines)
    walk.lie(1)
    assert walk.states()[:2] == ["answered", "closed"] and walk.quest["status"] == "active"
    walk.settle(0, "close")
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "let_lie"


def test_lost_before_it_was_ever_asked_it_opens_as_lost_and_says_nothing_until_then() -> None:
    walk = Walk()
    walk.answer(0)
    walk.dies(IMRE)
    walk.dies(LOMAX)
    assert walk.states() == ["answered", "", ""] and not walk.lines
    walk.follow(0)
    assert walk.states() == ["answered", "lost", ""]


def test_juno_killed_with_the_first_answer_in_hand_is_the_heros_own_doing() -> None:
    walk = Walk()
    walk.answer(0)
    assert walk.lie(0).refused
    walk.kill(JUNO)
    walk.lie(0)
    assert walk.quest["status"] == "failed" and any("You killed Juno Rask" in line for line in walk.lines)


def test_juno_dead_of_illness_is_nobodys_doing_and_the_work_is_paid_by_half() -> None:
    walk = Walk()
    walk.answer(0)
    walk.dies(JUNO)
    walk.lie(0)
    assert walk.quest["status"] == "completed" and walk.quest["paid"] == "half"


def test_every_spot_searched_on_the_first_day_gives_away_nothing_that_was_not_asked() -> None:
    walk = Walk()
    for spot in (BOX, SHED, LOCKER, CASE):
        walk.search(spot)
        walk.search(spot)
    walk.look()
    walk.search(CAB)
    found = {row.clue_id for row in of(walk.said, c.ClueFound)}
    assert found == {"receipt"} and walk.states() == ["answered", "", ""]


def test_the_mitten_taken_and_looked_at_on_the_first_day_means_something_two_questions_later() -> None:
    walk = Walk()
    walk.search(LOCKER)
    walk.take("thing:red-mitten")
    assert not of(walk.look() or [], c.ClueFound)
    for at in (0, 1):
        walk.answer(at)
        walk.follow(at)
    met = of(walk.look() or [], c.ClueFound)
    assert [row.clue_id for row in met] == ["page-in-the-mitten"] and met[0].gives["clue"] == "thing:claims-page"


def test_the_mitten_sold_before_anyone_asked_leaves_the_question_to_juno() -> None:
    walk = Walk()
    walk.search(LOCKER)
    walk.take("thing:red-mitten")
    walk.part_with("thing:red-mitten", "sold")
    for at in (0, 1):
        walk.answer(at)
        walk.follow(at)
    assert walk.states()[2] == "open"
    walk.kill(JUNO)
    assert walk.states()[2] == "lost", "who pulled it, and for whom, only the page and Juno could say"


@pytest.mark.parametrize("band", ["success", "failure"])
def test_the_strip_traded_away_is_gone_whichever_way_it_falls(band: str, monkeypatch: pytest.MonkeyPatch) -> None:
    walk = coming_down(2)
    walk.answer(2)
    assert walk.settle(2, "trade-it").refused, "the strip lies in the box yet"
    walk.take("thing:recorder-strip")
    monkeypatch.setattr(checks, "band_of", lambda margin, natural: band)
    walk.settle(2, "trade-it")
    written = next(row for row in walk.layer(2)["endings"] if row["id"] == "trade-it")
    outcome = written["failure"] if band == "failure" else written
    assert walk.layer(2)["settled_by"] == "trade-it" and bool(walk.layer(2).get("settled_failed")) is (band == "failure")
    assert outcome["told"] in [row.told for row in of(walk.said, c.LayerSettled)]
    assert not spots.thing(walk.simulation, "thing:recorder-strip")[1]


def test_the_second_settled_and_the_third_lost_and_let_lie_is_the_bottom() -> None:
    walk = coming_down(1)
    walk.settle(0, "close")
    walk.answer(1)
    walk.settle(1, "run-him-off")
    walk.kill(JUNO)
    walk.kill(ODA)
    walk.follow(1)
    assert walk.states()[2] == "lost" and walk.quest["status"] == "active"
    walk.lie(2)
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "let_lie", "finished before, it stays finished"


def test_a_loose_end_never_taken_up_stays_in_the_log_and_is_no_bottom() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    assert L.loose_ends(walk.quest) and not walk.quest.get("bottom")
    walk.log("inactive")
    assert walk.quest["status"] == "completed", "a finished quest isn't set aside"


def test_a_clue_come_on_while_it_is_set_aside_counts_and_starts_nothing() -> None:
    walk = Walk()
    walk.log("inactive")
    walk.search(CAB)
    assert walk.quest["status"] == "inactive" and walk.states()[0] == "answered"
    walk.log("active")
    assert walk.quest["status"] == "active"


def test_the_world_closing_it_keeps_what_was_settled_and_takes_the_rest() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    walk.closes()
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "closed" and not L.loose_ends(walk.quest)


def test_nothing_lies_under_the_last_question() -> None:
    walk = coming_down(2)
    walk.answer(2)
    outcome = walk.follow(2)
    assert not outcome.changes and (outcome.refused or outcome.lines == [NOBODY_KNOWS_MORE])


# -- who minds ---------------------------------------------------------------------------------------------------------


def asks(walk: Walk, at: int, npc: str) -> list[c.StateChange]:
    return walk.step("asks", [c.QuestionHeard(quest_id=QUEST, layer_id=walk.layer(at)["id"], npc_ids=[npc])])


def out_of_sight(walk: Walk, npc: str) -> None:
    """The hero gone from the docks, whoever minds gone from their usual place, and time enough to do something."""
    put(later(walk.document), npc, AWAY)
    hero_at(walk.document, AWAY + ":further")


def moves(walk: Walk) -> list[str]:
    return [row.move_id for row in of(walk.said, c.PushedBack)]


def test_imre_asked_about_folds_his_stool_and_can_still_be_found_of_an_evening() -> None:
    walk = Walk()
    asks(walk, 0, IMRE)
    assert not moves(walk), "not to the hero's face"
    out_of_sight(walk, IMRE)
    walk.step("time goes by", [])
    assert moves(walk) == ["folds-his-stool"] and walk.states()[0] == "open"
    hero_at(walk.document, HERE)
    walk.step("back at the docks", [])
    assert any("folding stool is gone" in line for line in walk.lines)
    effects = json.loads((BUNDLE / "fact-effects.json").read_text(encoding="utf-8"))
    simulation = json.loads(json.dumps(walk.simulation))
    simulation["world_model"]["fact_effects"] = effects["fact_effects"] if isinstance(effects, dict) else effects
    assert moved_people(simulation, 19 * 60)[IMRE][0] == TIDEBREAK
    assert moved_people(simulation, 11 * 60)[IMRE] == ("", "")
    assert not L.out_of_world(simulation, IMRE), "away by day isn't gone"


def test_imre_offers_coin_then_sells_the_end_and_the_question_keeps_an_answer() -> None:
    walk = coming_down(1)
    asks(walk, 1, IMRE)
    assert moves(walk)[-1:] == ["coin-to-stop"] and any("twelve silver" in line for line in walk.lines)
    later(walk.document, 5)
    asks(walk, 1, IMRE)
    out_of_sight(walk, IMRE)
    walk.step("time goes by", [])
    assert moves(walk)[-1:] == ["sells-the-end"] and walk.states()[1] == "open"
    put(hero_at(walk.document, HERE), IMRE, HERE)
    walk.step("back at the docks", [])
    assert any("gap in the reels" in line for line in walk.lines)
    walk.search(CASE)
    assert not spots.thing(walk.simulation, "thing:cut-end")[1]
    walk.answer(1)


def test_juno_offers_coin_then_the_box_goes_for_repair_and_leaves_its_bolt_holes() -> None:
    walk = coming_down(2)
    asks(walk, 2, JUNO)
    assert any("we're square" in line for line in walk.lines)
    later(walk.document, 5)
    asks(walk, 2, JUNO)
    out_of_sight(walk, JUNO)
    walk.step("time goes by", [])
    assert moves(walk)[-1:] == ["off-for-repair"] and walk.states()[2] == "open"
    hero_at(walk.document, HERE)
    walk.step("back at the docks", [])
    assert any("four clean bolt holes" in line for line in walk.lines)
    assert BOX not in {spot["id"] for spot in spots.spots_here(walk.simulation)}


def test_juno_does_nothing_more_once_she_has_told_it_herself() -> None:
    walk = coming_down(2)
    walk.told(JUNO, 2, "juno-tells")
    asks(walk, 2, JUNO)
    out_of_sight(walk, JUNO)
    walk.step("time goes by", [])
    assert not {"leave-it", "off-for-repair"} & set(moves(walk))

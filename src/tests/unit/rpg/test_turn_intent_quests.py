"""What a line says of the hero's quests that the model's reading missed (session/turn/intent_quests.py)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_lists import by_price, hired, taken_first, weapon_first
from app.apps.rpg.session.turn.intent_quests import as_reported, on_their_step, quest_managed, with_matters
from app.apps.rpg.session.turn.player_text import command_for

LOG = {"quest_state": {"quests": [{"quest_id": "q:shift", "title": "The Empty Shift", "status": "active"},
                                  {"quest_id": "q:done", "title": "Old Debts", "status": "completed"}]}}


@pytest.mark.parametrize(("line", "action"), [
    ("I drop The Empty Shift.", "abandon"), ("I give up on The Empty Shift", "abandon"),
    ("I abandon the quest The Empty Shift.", "abandon"), ("I set The Empty Shift aside.", "inactive"),
    ("Set aside the empty shift", "inactive"), ("I put The Empty Shift aside for now", "inactive"),
    ("I take The Empty Shift back up", "active"), ("I pick up The Empty Shift again", "active"),
    ("I resume The Empty Shift", "active"), ("I ask Juno about The Empty Shift", ""),
    ("I drop my knife by The Empty Shift board", ""), ("I drop Old Debts", "")])
def test_a_quest_of_the_log_is_managed_by_its_title(line: str, action: str) -> None:
    found = quest_managed(LOG, line)
    assert (found.slots.quest_action if found else "") == action
    assert found is None or (found.family, found.target_id) == ("quest", "q:shift")


@pytest.mark.parametrize("line", ["I check my journal", "Open the quest log.", "I look at my quests", "Show me my journal"])
def test_the_log_is_opened_by_its_name(line: str) -> None:
    found = quest_managed(LOG, line)
    assert found is not None and (found.family, found.slots.status) == ("status", ("quests",))
    carried = {**LOG, "player_state": {"inventory_state": {"items": [{"item_id": "i:j", "name": "Orik's Journal"}]}}}
    assert (quest_managed(carried, line) is None) == ("journal" in line)  # one they carry is the one they mean


@pytest.mark.parametrize(("line", "told"), [
    ("What do I have to do for The Empty Shift?", True), ("Where do I go for The Empty Shift?", True),
    ("What's next in The Empty Shift?", True), ("What does The Empty Shift need me to do?", True),
    ("Juno, what do you know of The Empty Shift?", False), ("What do you think about The Empty Shift?", False)])
def test_what_a_quest_of_the_log_asks_is_told_from_the_log(line: str, told: bool) -> None:
    found = quest_managed(LOG, line)
    assert (found is not None) == told
    assert found is None or found.slots.topics == (LOG["quest_state"]["quests"][0]["quest_id"],)  # and no other quest


def test_a_quest_is_known_by_its_title_up_to_where_it_goes_on() -> None:
    """The Hollowmere month: "What is there to do next for The Winter Vigil?" was told of the skill Vigil."""
    log = {"quest_state": {"quests": [{"quest_id": "q:vigil", "title": "The Winter Vigil of Saint Lull", "status": "active"},
                                      {"quest_id": "q:fork", "title": "The Fork and the Floor", "status": "active"}]}}
    found = quest_managed(log, "What is there to do next for The Winter Vigil?")
    assert found is not None and found.slots.topics == ("q:vigil",)
    for other in ("What is there to do for the fork?", "Where is the vigil?", "I drop the fork",
                  "I drop the winter vigil", "I return to the winter vigil", "I pick up the winter vigil",  # the thing itself
                  "I drop my fork and the floor"):
        assert quest_managed(log, other) is None, other
    dropped = quest_managed(log, "I drop The Winter Vigil of Saint Lull")
    assert dropped is not None and dropped.slots.quest_action == "abandon"
    for line, done in (("I abandon the Winter Vigil quest", "abandon"), ("I set the Winter Vigil quest aside", "inactive"),
                       ("I drop Fork and the Floor", "abandon")):
        found = quest_managed(log, line)
        assert found is not None and found.slots.quest_action == done, line


def test_a_word_to_the_fixer_of_a_job_that_is_done_reports_it() -> None:
    log = {"quest_state": {"quests": [{"quest_id": "broker:job:1", "opportunity_id": "job:1", "giver_id": "npc:nell",
                                       "title": "The Name", "status": "active"}]}}
    scene = SceneView((SceneEntity("npc:nell", "person", ("Nell",), here=True),
                       SceneEntity("broker:report:book|job:1", "broker", ("Report on The Name",), here=True)))
    told = IntentCandidate(family="talk", target_id="npc:nell", slots=ReadingSlots(topics=("broker:job:1",)))
    found = as_reported(told, scene, log)
    assert (found.family, found.target_id) == ("broker", "broker:report:book|job:1")
    for other in (replace(told, asks=True), replace(told, target_id="npc:static"), replace(told, slots=ReadingSlots())):
        assert as_reported(other, scene, log) is other
    assert as_reported(told, SceneView(scene.entities[:1]), log) is told  # the work itself isn't done


def test_the_cheapest_of_what_is_sold_is_bought_unasked() -> None:
    sold = {"world_model": {"offers": {"npc:cook": [{"offer_id": "o:bowl", "price": {"copper": 4}},
                                                    {"offer_id": "o:twists", "price": {"copper": 2}}]}}}
    both = [IntentCandidate(family="buy", target_id=offer, target_kind="offer", confidence=0.35) for offer in ("o:bowl", "o:twists")]
    assert [row.target_id for row in by_price(both, "I buy the cheapest and eat it", sold)] == ["o:twists"]
    assert [row.target_id for row in by_price(both, "The most expensive one, please", sold)] == ["o:bowl"]
    assert by_price(both, "I buy something hot", sold) is both and by_price(both, "I buy the cheapest", {}) is both


def test_a_blow_with_a_weapon_in_the_pack_takes_it_in_hand() -> None:
    pack = {"items": [{"item_id": "i:pole", "name": "Hook-Pole", "category": "weapon"},
                      {"item_id": "i:knife", "name": "Utility Knife", "category": "weapon"}], "equipment": {"main_hand": "i:knife"}}
    simulation = {"player_state": {"inventory_state": pack}}
    blow = [IntentCandidate(family="attack", target_id="npc:hesk", target_kind="person", confidence=0.9)]
    [drawn] = weapon_first(blow, "I attack Hesk with my hook-pole", simulation)
    assert (drawn.family, drawn.target_id) == ("equip", "i:pole")
    for line in ("I attack Hesk", "I attack Hesk with my utility knife", "I attack Hesk with my fists"):
        assert weapon_first(blow, line, simulation) is blow


def test_a_thing_lying_here_is_picked_up_before_it_is_put_on() -> None:
    """"I take the Ash-Gauze Hood and put it on." was answered "You carry nothing like that."."""
    here = {"player_state": {"location_id": "loc:inn", "inventory_state": {"items": [{"item_id": "i:cloak", "name": "Cloak"}]}},
            "world_items": {"by_location": {"loc:inn": [{"item_id": "i:hood", "name": "Ash-Gauze Hood"}]}}}
    worn = [IntentCandidate(family="equip", target_id="i:hood", target_kind="item", confidence=0.9)]
    [taken] = taken_first(worn, here)
    assert (taken.family, taken.target_id) == ("take", "i:hood")
    carried, asked = [replace(worn[0], target_id="i:cloak")], [replace(worn[0], asks=True)]
    assert taken_first(carried, here) is carried and taken_first(asked, here) is asked
    # "I take a vial off the shelf": nobody's, so it is picked up; a stall's ware, or somebody's own, is still stolen.
    [taken] = taken_first([replace(worn[0], family="steal")], here)
    assert (taken.family, taken.target_id) == ("take", "i:hood")
    ware = [replace(worn[0], family="steal", target_id="offer:hood")]
    owned = {**here, "world_model": {"locations": {"loc:inn": {"id": "loc:inn", "owner_id": "npc:iven"}},
                                     "npcs": {"npc:iven": {"name": "Iven"}}}}
    assert taken_first(ware, here) is ware
    theft = [replace(worn[0], family="steal")]
    assert taken_first(theft, owned) is theft
    here["player_state"]["inventory_state"]["items"].append({"item_id": "i:hood", "name": "Ash-Gauze Hood"})
    assert taken_first(worn, here) is worn  # carried already: another lying here isn't picked up in its place


def test_a_wage_agreed_to_and_the_asking_along_are_one_act() -> None:
    """"All right, two silver a day. Come with me" was asked back about: the wage paid, or the joining?"""
    simulation = {"npc_asks": {"ask:1": {"ask_id": "ask:1", "npc_id": "npc:ys", "kind": "recruit", "status": "open"},
                               "ask:2": {"ask_id": "ask:2", "npc_id": "npc:ys", "kind": "fact", "status": "open"}}}
    wage = IntentCandidate(family="pay", target_id="ask:1", target_kind="ask", confidence=0.9)
    along = IntentCandidate(family="party", target_id="npc:ys", target_kind="person", confidence=0.8)
    assert hired([along, wage], simulation) == [wage]
    for other in ([wage, replace(along, target_id="npc:wil")], [replace(wage, target_id="ask:2"), along], [along],
                  [wage, replace(along, slots=ReadingSlots(romance="ask"))]):
        assert hired(other, simulation) is other


def test_one_who_asked_a_wage_is_hired_by_the_line_that_pays_it() -> None:
    """"Corin, I'll pay you two silver a day, come with me" was told the wage again (the Hollowmere month)."""
    simulation = {"npc_asks": {"ask:1": {"ask_id": "ask:1", "npc_id": "npc:ys", "kind": "recruit", "subject": "recruit",
                                         "status": "open", "ways": {"coin": 20, "wage": 20}}},
                  "world_model": {"npcs": {"npc:ys": {"name": "Ys"}}}}
    along = [IntentCandidate(family="party", target_id="npc:ys", target_kind="person", confidence=0.8)]
    for line in ("Ys, I'll pay you two silver a day, come with me", "Ys, I'll pay your wage. Come along", "I hire Ys",
                 "All right, two silver a day. Come with me", "Ys, I'll pay you two silver a day, and food too, come with me"):
        assert [(row.family, row.target_id) for row in hired(along, simulation, line)] == [("pay", "ask:1")], line
    given = [replace(along[0], family="lend", slots=ReadingSlots(finance="give"))]
    assert [row.family for row in hired(given, simulation, "I pay Ys the wage they ask and they come with me")] == ["pay"]
    assert hired(given, simulation, "I give Ys two silver") is given
    for line in ("Ys, come with me", "Ys, come with me, I can't pay you", "Ys, I'll pay you one silver a day, come with me",
                 "I'll pay you later, Ys, come with me", "Ys, it's a day to the coast, come along",
                 "Ys, come with me, I'll pay you two silver a day once we are back", "Ys, come, they pay two silver a day there",
                 "Ys, come along, I'll pay you when the work is done", "Ys, come with me and earn two silver a day",
                 "Ys, I'll pay the ferryman, come with me", "Ys, the inn costs two silver a day, come with me"):
        assert hired(along, simulation, line) is along, line


def test_what_somebody_asks_is_offered_as_what_the_coin_does() -> None:
    scene = SceneView((SceneEntity("ask:1", "ask", ("pay Ysolde 2 silver or convincing for: joining your party",), here=True),))
    wage = IntentCandidate(family="pay", target_id="ask:1", target_kind="ask", confidence=0.9)
    assert command_for(wage, scene) == "pay Ysolde 2 silver for joining your party"


def test_a_matter_named_in_the_line_is_what_they_are_asked() -> None:
    wil = SceneEntity("npc:wil", "person", ("Wil",), here=True, topics=(
        ("work", "work, a job, a task"), ("told:1", "Lomax, last night, the picket, crane four"), ("quiet", "quiet day, money")))
    asked = IntentCandidate(family="talk", target_id="npc:wil", asks=True, slots=ReadingSlots(topics=("place:lanterns",)))
    line = "Wil, was Lomax up on crane four last night?"
    assert with_matters(asked, wil, line).slots.topics == ("told:1", "place:lanterns")
    assert with_matters(asked, wil, "Wil, how is Lomax?") is asked  # one word of it is no matter named
    named = IntentCandidate(family="talk", target_id="npc:wil", slots=ReadingSlots(topics=("quiet",)))
    assert with_matters(named, wil, line) is named  # what the model named of theirs stands


def test_a_quest_named_to_the_person_its_step_asks_for_is_that_step() -> None:
    """"I talk to Maren about the lives owed at changeover" left the step open that asks for that talk."""
    simulation = {"quest_state": {"quests": [{"quest_id": "q:lives", "title": "Lives Owed at Changeover"},
                                             {"quest_id": "q:face", "title": "A Daughter's Face"}]}}
    maren = SceneEntity("npc:maren", "person", ("Maren",), here=True,
                        steps=(("q:lives|step-3|0", "the divers' accounts"), ("q:face|step-1|0", "her daughter")))
    talk = IntentCandidate(family="talk", target_id="npc:maren", slots=ReadingSlots(topics=("q:lives",)))
    line = "I talk to Maren about the lives owed at changeover."
    assert on_their_step(talk, maren, line, simulation).slots.step == "q:lives|step-3|0"
    assert on_their_step(talk, maren, "Maren, how are the divers?", simulation) is talk  # no quest named
    assert on_their_step(talk, replace(maren, steps=maren.steps[1:]), line, simulation) is talk  # another quest's step
    twice = replace(maren, steps=(*maren.steps, ("q:lives|step-3|1", "the ropes")))
    assert on_their_step(talk, twice, line, simulation) is talk  # which of the two, the words don't say
    read = replace(talk, slots=ReadingSlots(step="q:face|step-1|0"))
    assert on_their_step(read, maren, line, simulation) is read

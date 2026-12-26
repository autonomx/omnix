"""A deep quest's questions: opened, answered, settled, lost, let lie, taken up; its pay and its bottom
(docs/rpg/design/deep-quests.md, sections 2, 7 and 8)."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.quest import layers as L, minding, searching
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.settling import NOBODY_KNOWS_MORE, closed_by_world, let_lie, settle, take_up
from tests.unit.rpg.deep_quest_world import (
    CULPRIT,
    GIVER,
    HERE,
    QUEST,
    SHED,
    WITNESS,
    done,
    find,
    killed,
    layer,
    layered_quest,
    minded,
    of,
    play,
    quest_of,
    world,
)
from app.apps.rpg.foundation.state.reads import reward_item_id


def _answered(document: dict | None = None) -> dict:
    return find(document or world(), "who", "seen", "note")


def _ending(document: dict, ending_id: str, layer_id: str = "who"):
    return settle(document["simulation_state"], QUEST, layer_id, ending_id, turn_key="t:1")


def _deeper(document: dict) -> dict:
    return done(document, take_up(document["simulation_state"], QUEST))[0]


def test_taking_the_quest_opens_its_first_question_and_nothing_under_it() -> None:
    document = world()
    assert layer(document, "who")["state"] == "open"
    assert "state" not in layer(document, "why")


def test_clues_for_every_part_answer_the_question_and_leave_the_loose_end() -> None:
    document = find(world(), "who", "seen")
    assert layer(document, "who")["state"] == "open"
    document = find(document, "who", "note")
    who = layer(document, "who")
    assert (who["state"], who["loose_end"]["state"]) == ("answered", "shown")
    assert quest_of(document)["status"] == "active"  # knowing isn't settling


def test_a_false_clue_shows_nothing() -> None:
    quest = layered_quest()
    quest["layers"][0]["clues"][0]["false"] = True
    document = find(world(quest), "who", "seen", "note")
    assert layer(document, "who")["state"] == "open"


def test_an_ending_settles_the_layer_pays_once_and_finishes_the_quest() -> None:
    document, followed, _ = done(_answered(), settled := _ending(_answered(), "tell"))
    assert [change.profile for change in of(settled.changes, c.QuestPaid)] == ["full"]
    assert [change.status for change in of(settled.changes, c.QuestStatusChanged)] == ["completed"]
    assert of(settled.changes, c.PurseChanged) and of(settled.changes, c.ExperienceGained)
    assert of(settled.changes, c.RegardChanged)
    [noted] = of(settled.changes, c.MemoryNoted)  # and she remembers why
    assert noted.npc_id == CULPRIT and "Tell Brindle" in noted.text
    assert (quest_of(document)["status"], layer(document, "who")["settled_by"]) == ("completed", "tell")
    assert of(followed, c.FactSet)[0].value == "told"
    assert _ending(document, "tell").refused
    assert not of(followed, c.QuestBottomReached)  # its loose end leads to a layer that is written


def test_the_giver_set_against_the_hero_pays_nothing_and_the_experience_still_comes() -> None:
    document = play(_answered(), c.RegardChanged(npc_id=GIVER, name="Brindle", delta=-60))[0]
    settled = _ending(document, "tell")
    assert not of(settled.changes, c.PurseChanged)
    assert of(settled.changes, c.ExperienceGained) and of(settled.changes, c.QuestPaid)


@pytest.mark.parametrize("ending", ["judge", "press"])
def test_what_an_ending_needs_is_there(ending: str) -> None:
    assert not _ending(_answered(), ending).refused


def test_an_ending_with_nothing_to_show_says_so_in_its_authors_words() -> None:
    document = _answered(find(world(), "who", "owl"))
    note = next(row for row in document["simulation_state"]["world_items"]["by_location"][HERE] if row.get("clue"))
    document["simulation_state"]["world_items"]["by_location"][HERE].remove(note)
    assert _ending(document, "judge").lines == ["That can't be done any more."]
    fresh = find(world(), "who", "seen", "owl")
    assert _ending(fresh, "judge").lines == ["And what do you have to put in front of an archon?"]


def test_a_check_failed_badly_shuts_the_ending_for_good_and_settles_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules import checks

    monkeypatch.setattr(checks, "band_of", lambda margin, natural: "failure")
    settled = _ending(_answered(), "press")
    assert [change.ending_id for change in of(settled.changes, c.EndingShut)] == ["press"]
    assert "She laughs at you." in settled.lines
    document, _, _ = done(_answered(), settled)
    assert layer(document, "who")["state"] == "answered" and quest_of(document)["status"] == "active"
    assert _ending(document, "press").refused


def test_an_ending_that_closes_the_way_down_is_the_bottom_and_serves_nobody() -> None:
    document = _answered()
    note = next(row for row in document["simulation_state"]["world_items"]["by_location"][HERE] if row.get("clue"))
    document, _ = reduce(document, [c.ItemPickedUp(item_id=note["item_id"], location_id=HERE)])
    settled = _ending(document, "burn")
    assert not of(settled.changes, c.QuestPaid) and not of(settled.changes, c.PurseChanged)
    after, followed, _ = done(document, settled)
    assert [change.reason for change in of(followed, c.QuestBottomReached)] == ["closed"]
    assert layer(after, "who")["loose_end"]["state"] == "gone" and not L.served(quest_of(after))
    assert take_up(after["simulation_state"], QUEST).refused


def test_going_back_opens_the_next_question_and_finishing_again_is_silent_and_unpaid() -> None:
    document = done(_answered(), _ending(_answered(), "judge"))[0]
    taken = take_up(document["simulation_state"], QUEST)
    assert [type(change) for change in taken.changes] == [c.QuestStatusChanged, c.LooseEndTaken]
    document = done(document, taken)[0]
    assert (quest_of(document)["status"], layer(document, "why")["state"]) == ("active", "open")
    document = find(document, "why", "debt")
    settled = _ending(document, "pay", "why")
    assert not of(settled.changes, c.QuestPaid) and not of(settled.changes, c.QuestStatusChanged)
    after, followed, _ = done(document, settled)
    assert quest_of(after)["status"] == "completed"
    assert [change.reason for change in of(followed, c.QuestBottomReached)] == ["last"]
    assert play(after)[1] == [] or not of(play(after)[1], c.QuestBottomReached)


def test_a_clue_of_one_question_counts_for_a_later_one_when_that_opens() -> None:
    document = _deeper(_answered(find(world(), "who", "owl")))
    assert layer(document, "why")["state"] == "answered"


def test_settling_a_deeper_question_closes_what_was_left_above_it() -> None:
    document = find(_deeper(_answered()), "why", "debt")
    settled = _ending(document, "pay", "why")
    after = done(document, settled)[0]
    assert (layer(after, "who")["state"], layer(after, "who")["passed_over"]) == ("closed", True)
    assert _ending(after, "tell").refused


def test_an_ending_that_contradicts_what_was_settled_is_ruled_out() -> None:
    document = find(_deeper(done(_answered(), _ending(_answered(), "tell"))[0]), "why", "debt")
    assert _ending(document, "pay", "why").lines == ["That can't be done any more."]


def test_a_question_nobody_can_answer_is_lost_and_comes_back_with_who_can() -> None:
    document = _answered_only_b()
    after, followed, lines = killed(document, WITNESS)
    assert not of(followed, c.QuestionLost)  # the prints in the shed still say it
    taken_down = copy.deepcopy(after)
    taken_down["simulation_state"]["world_model"]["locations"][HERE]["spots"][0]["gone"] = True
    lost, followed, lines = play(taken_down)
    assert layer(lost, "who")["state"] == "lost" and of(followed, c.QuestionLost)
    assert any("Who took the ledger?" in line for line in lines)
    lost["simulation_state"]["world_model"]["locations"][HERE]["spots"][0].pop("gone")
    assert layer(play(lost)[0], "who")["state"] == "open"


def _answered_only_b() -> dict:
    return find(world(), "who", "note")


def _without_the_shed(document: dict) -> dict:
    document["simulation_state"]["world_model"]["locations"][HERE]["spots"][0]["gone"] = True
    return document


def test_a_question_lost_by_the_heros_own_killing_fails_the_quest_and_says_which_act() -> None:
    document = _without_the_shed(killed(_answered_only_b(), WITNESS)[0])
    document = play(document)[0]
    settled = let_lie(document["simulation_state"], QUEST, "who")
    after, followed, lines = done(document, settled)
    assert quest_of(after)["status"] == "failed"
    name = document["simulation_state"]["world_model"]["npcs"][WITNESS]["name"]
    assert any(line == f"You killed {name}, and after that nobody could answer it." for line in lines)
    assert not of(followed, c.QuestPaid)


def test_a_question_lost_by_nobodys_act_pays_half_and_thanks_the_hero() -> None:
    document = _answered_only_b()
    document["simulation_state"]["world_model"]["npcs"][WITNESS]["dead"] = True
    document = play(_without_the_shed(document))[0]
    after, followed, _ = done(document, let_lie(document["simulation_state"], QUEST, "who"))
    assert quest_of(after)["status"] == "completed" and L.served(quest_of(after))
    assert [change.profile for change in of(followed, c.QuestPaid)] == ["half"]
    assert [change.reason for change in of(followed, c.QuestBottomReached)] == ["let_lie"]


def test_an_answered_question_with_ways_left_cant_be_let_lie() -> None:
    assert let_lie(_answered()["simulation_state"], QUEST, "who").refused


def test_the_world_closing_it_fails_an_unfinished_quest_and_keeps_a_finished_one() -> None:
    document = _answered()
    assert closed_by_world(quest_of(document)) == [c.QuestStatusChanged(quest_id=QUEST, status="failed")]
    document = _deeper(done(document, _ending(document, "judge"))[0])
    after, followed, _ = play(document, *closed_by_world(quest_of(document)))
    assert quest_of(after)["status"] == "completed" and layer(after, "who")["settled_by"] == "judge"
    assert layer(after, "why")["state"] == "closed"
    assert [change.reason for change in of(followed, c.QuestBottomReached)] == ["let_lie"]


def test_a_loose_end_with_nothing_under_it_changes_nothing() -> None:
    document = find(_deeper(_answered()), "why", "debt")
    after = done(document, _ending(document, "pay", "why"))[0]
    followed = take_up(after["simulation_state"], QUEST, "why")
    assert (followed.lines, followed.changes, followed.refused) == ([NOBODY_KNOWS_MORE], [], False)


def test_stories_kept_short_show_no_loose_end_and_lead_nowhere() -> None:
    document = _answered(play(world(), c.SettingsChanged(settings={"story_depth": "short"}))[0])
    assert take_up(document["simulation_state"], QUEST).refused


def test_a_finished_quest_cant_end_again() -> None:
    document = done(_answered(), _ending(_answered(), "judge"))[0]
    for status in ("completed", "failed", "abandoned"):
        with pytest.raises(ChangeRejected):
            reduce(document, [c.QuestStatusChanged(quest_id=QUEST, status=status)])


def test_giving_up_closes_every_question_and_is_refused_once_finished() -> None:
    from app.apps.rpg.rules.player.requests import manage_quest

    document = _answered()
    given = manage_quest(document["simulation_state"], QUEST, "abandon")
    after = play(document, *given.changes)[0]
    assert layer(after, "who")["state"] == "closed" and take_up(after["simulation_state"], QUEST).refused
    finished = _deeper(done(document, _ending(document, "judge"))[0])
    assert manage_quest(finished["simulation_state"], QUEST, "abandon").refused


def test_an_ending_waits_for_whoever_it_is_done_with() -> None:
    document = _answered()
    document["simulation_state"]["present_npc_state"]["present_npc_ids"] = [WITNESS]
    assert "isn't here" in _ending(document, "tell").lines[0]
    assert CULPRIT and not L.can_let_lie(document["simulation_state"], quest_of(document), layer(document, "who"))


def test_a_person_an_ending_makes_forget_can_tell_none_of_it_and_stands_witness_to_nothing() -> None:
    from app.apps.rpg.rules.quest.asking import _sources
    from app.apps.rpg.rules.quest.layers import missing_for

    quest = layered_quest()
    first = quest["layers"][0]
    first["endings"][0]["effects"] = [{"forgets": {"npc": WITNESS, "quest": True}}]
    first["clues"][3]["proof"] = WITNESS
    first["endings"][3]["needs"] = {"show": ["owl"]}
    known = find(world(quest), "who", "seen", "note", "owl")
    row = layer(known, "who")
    assert list(_sources(row, WITNESS)) and not missing_for(known["simulation_state"], quest_of(known), row, row["endings"][3])

    after = done(known, settle(known["simulation_state"], QUEST, "who", "tell", turn_key="t"))[0]

    row = layer(after, "who")
    assert not list(_sources(row, WITNESS)) and row["gone"][WITNESS]["by_hero"] is True
    assert missing_for(after["simulation_state"], quest_of(after), row, row["endings"][3]) == "never"


def test_a_reward_named_as_the_world_names_an_item_is_that_item() -> None:
    simulation = {"world_model": {"items": [{"id": "ent:items:chit", "name": "Union Meal Chit"}]}}
    assert reward_item_id(simulation, "union meal chit") == "ent:items:chit"
    assert reward_item_id(simulation, "item:lantern") == "item:lantern", "a line that is an id is that item"
    assert reward_item_id(simulation, "Brother Static's trust") == "" == reward_item_id(simulation, "")


def test_a_quest_under_way_from_the_opening_has_its_first_question_asked() -> None:
    from app.apps.rpg.foundation.state.quest_layers import begun

    row = begun(copy.deepcopy(layered_quest()), 480)
    assert [part.get("state") for part in row["layers"]] == ["open", *[None] * (len(row["layers"]) - 1)]
    assert row["layers"][0]["opened_at"] == 480
    assert begun(row, 600) == row, "asked once"
    assert begun({"quest_id": "q", "title": "Fetch"}, 480) == {"quest_id": "q", "title": "Fetch"}


def test_a_roll_over_a_thing_in_reach_says_its_name_and_never_its_id() -> None:
    from app.apps.rpg.rules.checks import check

    document = world()
    ground = document["simulation_state"].setdefault("world_items", {}).setdefault("by_location", {})
    ground.setdefault(HERE, []).append({"item_id": "legacy:thing-7", "name": "red mitten", "quantity": 1})
    rolled = check(document["simulation_state"], "steal", "legacy:thing-7", turn_key="t:1")
    assert "red mitten" in rolled.lines[0] and "legacy:" not in rolled.lines[0]


# -- what the hero has, and what the law has of theirs ------------------------------------------------------------------


def _with_the_note() -> dict:
    document = _answered()
    document = play(document, c.SpotSearched(location_id=HERE, spot_id=SHED))[0]
    return play(document, c.ItemPickedUp(item_id="item:a-torn-note", location_id=HERE))[0]


def _stands_in_the_way(document: dict, ending: str) -> str:
    who = layer(document, "who")
    return L.missing_for(document["simulation_state"], quest_of(document), who,
                         next(row for row in who["endings"] if row["id"] == ending))


def test_a_thing_in_the_pack_outlives_the_spot_it_came_from() -> None:
    document = _with_the_note()
    for spot in document["simulation_state"]["world_model"]["locations"][HERE]["spots"]:
        spot["gone"] = True
    after = play(document)[0]
    assert _stands_in_the_way(after, "burn") == "" and _stands_in_the_way(after, "judge") == ""


def test_what_the_law_takes_can_be_got_back() -> None:
    document = _with_the_note()
    held = play(document, c.ItemsHeld(item_ids=["item:a-torn-note"], law_id="law:watch"))[0]
    simulation = held["simulation_state"]
    assert _stands_in_the_way(held, "burn") == "things" and _stands_in_the_way(held, "judge") == "show"
    assert not minding.spared(simulation, "clue:note"), "nobody puts away what is in the evidence chest"
    back = play(held, c.HeldReturned(law_id="law:watch"))[0]
    assert _stands_in_the_way(back, "burn") == "" and _stands_in_the_way(back, "judge") == ""


def test_a_thing_lent_to_a_friend_is_not_gone() -> None:
    document = _with_the_note()
    for spot in document["simulation_state"]["world_model"]["locations"][HERE]["spots"]:
        spot["gone"] = True
    lent = play(document, c.CompanionJoined(npc_id=WITNESS, name="Orik"),
                c.CompanionEquipped(npc_id=WITNESS, item_id="item:a-torn-note", slot="trinket"))[0]
    assert spots.thing(lent["simulation_state"], "clue:note")[0] == spots.LENT
    assert _stands_in_the_way(lent, "burn") == "things" and _stands_in_the_way(lent, "judge") == "show"
    assert not minding.spared(lent["simulation_state"], "clue:note"), "nobody puts away what a friend is wearing"
    for back in (c.CompanionGearReturned(npc_id=WITNESS, slot="trinket"), c.CompanionLeft(npc_id=WITNESS)):
        after = play(lent, back)[0]
        assert _stands_in_the_way(after, "burn") == "" and _stands_in_the_way(after, "judge") == ""


def test_a_clue_that_names_its_spot_twice_is_found_once() -> None:
    quest = layered_quest()
    quest["layers"][0]["clues"][1]["sources"] *= 2
    document = world(quest)
    changes, _ = searching.search_spot(document["simulation_state"], SHED, "success")
    assert [row.clue_id for row in changes if isinstance(row, c.ClueFound)].count("boots") == 1
    assert next(row for row in layer(play(document, *changes)[0], "who")["clues"] if row["id"] == "boots")["found"] is not None


def test_a_question_whose_last_clue_the_law_holds_is_still_open() -> None:
    quest = layered_quest()
    who = quest["layers"][0]
    who["clues"] = [who["clues"][0], {**who["clues"][2], "sources": [{"kind": "thing", "id": "clue:note", "way": "look"}],
                                      "gives": {}}]
    document = world(quest)
    note = {**layered_quest()["layers"][0]["clues"][2]["gives"], "spot": ""}
    document["simulation_state"]["world_items"]["by_location"].setdefault(HERE, []).append(note)
    document = play(document, c.ItemPickedUp(item_id=note["item_id"], location_id=HERE))[0]
    held, changes, _ = play(document, c.ItemsHeld(item_ids=[note["item_id"]], law_id="law:watch"))
    assert layer(held, "who")["state"] == "open" and not [row for row in changes if isinstance(row, c.QuestionLost)]


def test_a_thing_given_back_goes_where_it_lay_or_on_the_floor_when_that_is_gone() -> None:
    def returned(document: dict) -> dict:
        after = play(document, c.ItemsReturned(act_id="act:1", item_ids=["item:a-torn-note"], to="floor", place_id=HERE))[0]
        return spots.thing(after["simulation_state"], "clue:note")[1]

    document = _with_the_note()
    assert returned(document)["spot"] == SHED
    for spot in document["simulation_state"]["world_model"]["locations"][HERE]["spots"]:
        spot["gone"] = True
    assert "spot" not in returned(document)


def test_what_waits_in_a_quest_is_withheld_until_it_is_come_to() -> None:
    quest = minded(aside="Ask me about something other than the shed.")
    quest["layers"][0]["parts"]["A"] = "Liora carried the ledger away."
    quest["layers"][0]["endings"][1]["failure"]["told"] = "She laughs until the lender's lamp goes out."
    document = world(quest)
    lines = L.withheld_lines(document["simulation_state"])
    for line in ("Liora carried the ledger away.", "Ask me about something other than the shed.",
                 "She laughs until the lender's lamp goes out."):
        assert line in lines
    known = L.withheld_lines(_answered(document)["simulation_state"])
    assert "Liora carried the ledger away." not in known and "She laughs until the lender's lamp goes out." in known


@pytest.mark.parametrize("won", [False, True])
def test_an_ending_that_wants_the_trust_of_the_dead_needs_what_they_had_given(won: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    quest = layered_quest()
    quest["layers"][0]["endings"] = [{**quest["layers"][0]["endings"][0], "needs": {"regard": {CULPRIT: 90}}}]
    document = _answered(world(quest))
    if won:
        monkeypatch.setattr("app.apps.rpg.rules.quest.layers.trust_of", lambda simulation, npc_id: 95)
    assert not L.can_let_lie(document["simulation_state"], quest_of(document), layer(document, "who"))
    document = killed(document, CULPRIT)[0]
    simulation, asked = document["simulation_state"], quest_of(document)
    assert L.can_let_lie(simulation, asked, layer(document, "who")) is not won
    ending = L.endings_of(layer(document, "who"))[0]
    assert L.missing_for(simulation, asked, layer(document, "who"), ending) == ("" if won else "never")

"""What people want from life, step 1 (docs/rpg/design/npc-lives.md, sections 2, 3, 4, 7, 8 and 10): the list, where
one comes from, trades and how well, ``goals_told``, telling the hero, the "now" line and what leaves the server."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import aspirations_book as book
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.aspirations import nature, trades, view
from app.apps.rpg.rules.dialogue.plan import ASPIRATION, build_plan, plan_changes, speaker_topics
from app.apps.rpg.rules.undertakings import bent
from app.apps.rpg.rules.undertakings.bent import Bent
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _document, _sim

NAIA, ORIK, BRINDLE = "npc:naia-of-the-open-hand", TOMAS, "npc:brindle-gearwing"  # Orik keeps the inn; Naia has no author's goal
MARK = {"goal_id": "teach", "summary": "Teach the old masonry to someone who will keep it", "aspires": "pass_it_on",
        "of": {"trade": "masonry"}}


def _with_goal(document: dict, npc: str, goal: dict) -> dict:
    document = copy.deepcopy(document)
    routines = document["simulation_state"]["world_model"].setdefault("routines", [])
    row = next((row for row in routines if row.get("npc_id") == npc), None)
    if row is None:
        row = {"npc_id": npc, "schedule": [], "goals": []}
        routines.append(row)
    row["goals"] = [*row.get("goals", []), goal]
    return document


def _character(**traits: int):
    return lambda *_: Bent({"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits})


# -- where one comes from -----------------------------------------------------------------------------------------------

def test_an_author_s_mark_comes_first_none_is_content_and_an_author_who_said_nothing_gives_none() -> None:
    marked = _sim(_with_goal(_document(), ORIK, {**MARK, "shares": "freely"}))
    wish = nature.aspiration_of(marked, ORIK)
    assert (wish["wants"], wish["of"], wish["because"]["author"], wish["kept"]) == (
        "pass_it_on", {"trade": "masonry"}, "teach", False)
    assert nature.aspiration_of(_sim(_with_goal(_document(), ORIK, {**MARK, "aspires": "none"})), ORIK) == {}
    unmarked = _sim(_with_goal(_document(), ORIK, {"goal_id": "inn", "summary": "Keep the inn full"}))
    assert nature.aspiration_of(unmarked, ORIK) == {}  # Q-711


def test_nature_is_the_same_each_time_and_never_reaches_those_never_picked() -> None:
    simulation = _sim(_document())
    assert nature.aspiration_of(simulation, NAIA) == nature.aspiration_of(simulation, NAIA)
    assert nature.aspiration_of(simulation, NAIA)["because"] == {"nature": True}
    assert nature.aspiration_of(simulation, MIRI) == {}  # a broker's keeper is never picked
    assert nature.excluded(simulation, MIRI)


def test_who_keeps_a_counter_is_never_given_a_place_of_their_own_or_better_work() -> None:
    simulation = _sim(_document())
    assert nature.keeps_counter(simulation, ORIK)
    assert not {"own_place", "better_work"} & set(nature.open_kinds(simulation, ORIK))
    assert "pass_it_on" in nature.open_kinds(simulation, ORIK)


def test_a_world_goal_may_not_both_aspire_and_have_beats_nor_a_person_mark_two() -> None:
    from pydantic import ValidationError

    from app.apps.rpg.genesis.worlds.world_play_sections import NpcGoal, NpcRoutine

    beat = {"id": "b1", "summary": "step", "location_id": "x"}
    with pytest.raises(ValidationError):
        NpcGoal.model_validate({**MARK, "beats": [beat]})
    with pytest.raises(ValidationError):
        NpcRoutine.model_validate({"npc_id": ORIK, "goals": [MARK, {**MARK, "goal_id": "two"}]})
    assert "aspires" not in NpcGoal.model_validate({"goal_id": "g", "summary": "s"}).model_dump()


# -- a trade, and how well ---------------------------------------------------------------------------------------------

def test_whoever_trades_from_a_place_keeps_shop_and_is_able_in_the_craft_their_job_names() -> None:
    simulation = _sim(_document())
    assert trades.levels(simulation, ORIK) == {"cooking": "able", "masonry": "able", "shopkeeping": "able"}
    assert trades.levels(simulation, ELARA) == {}  # an author's person with no ``trades``: none the game knows
    assert trades.of_job("a seller of tools") == [] and trades.of_job("the village smith") == ["smithing"]


def test_an_author_s_trades_are_read_and_a_level_not_given_is_drawn_never_master() -> None:
    document = _document()
    document["simulation_state"]["world_model"]["npcs"][ELARA]["trades"] = [
        {"trade": "weaving"}, {"trade": "healing", "level": "master"}, {"trade": "nonsense"}]
    found = trades.levels(_sim(document), ELARA)
    assert found["healing"] == "master" and found["weaving"] in ("learning", "able") and "nonsense" not in found


def test_a_level_learned_in_play_is_kept_over_the_world_s_and_a_person_holds_three_at_most() -> None:
    document = _apply(_document(), [c.TradeLevelMoved(npc_id=ELARA, trade="weaving", level="learning", day=2)])
    assert trades.levels(_sim(document), ELARA) == {"weaving": "learning"}
    document = _apply(document, [c.TradeLevelMoved(npc_id=ELARA, trade=trade, level="learning", day=2)
                                 for trade in ("smithing", "cooking")])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.TradeLevelMoved(npc_id=ELARA, trade="masonry", level="learning", day=3)])


# -- what the hero is told ---------------------------------------------------------------------------------------------

def test_a_marked_goal_stays_out_of_every_reader_until_the_hero_is_told_and_then_it_is_said(monkeypatch) -> None:
    document = _with_goal(_document(), ORIK, MARK)
    document["simulation_state"]["world_model"]["npcs"][ORIK]["goals"] = [MARK["summary"], "Keep the inn warm"]
    simulation = _sim(document)
    assert view.goals_told(simulation, ORIK) == []
    assert view.text_goals(simulation, ORIK, [MARK["summary"], "Keep the inn warm"]) == ["Keep the inn warm"]
    assert view.wants_hidden(simulation, ORIK)
    assert (ASPIRATION, "what they want from life, what they hope for in the long run") in speaker_topics(simulation, ORIK)
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    plan = build_plan(simulation, ORIK, "What do you want from life?", topics=(ASPIRATION,))
    assert MARK["summary"] not in plan.goals and plan.aspiration == "to pass on what they know of masonry"
    told = _apply(document, plan_changes(plan))
    assert view.known(_sim(told), ORIK)["wants"] == "pass_it_on"
    assert [goal["goal_id"] for goal in view.goals_told(_sim(told), ORIK)] == ["teach"]
    assert not view.wants_hidden(_sim(told), ORIK)
    again = build_plan(_sim(told), ORIK, "Tell me again", topics=(ASPIRATION,))
    assert not again.aspiration_changes  # known already: nothing new to keep


def test_whether_they_tell_is_code_s_trust_or_candour_and_an_author_s_never_holds_against_both(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=2))
    shy = build_plan(_sim(_with_goal(_document(), ORIK, MARK)), ORIK, "What do you want?", topics=(ASPIRATION,))
    assert shy.aspiration == "they would rather keep that to themselves for now" and not shy.aspiration_changes
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    never = build_plan(_sim(_with_goal(_document(), ORIK, {**MARK, "shares": "never"})), ORIK, "And you?",
                       topics=(ASPIRATION,))
    assert not never.aspiration_changes
    content = build_plan(_sim(_with_goal(_document(), ORIK, {**MARK, "aspires": "none"})), ORIK, "And you?",
                         topics=(ASPIRATION,))
    assert content.aspiration.startswith("nothing in particular")


def test_nature_s_wish_has_what_it_is_of_settled_when_its_row_is_written(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    monkeypatch.setattr(nature, "nature", lambda *_: "learn_trade")
    document = _document()
    plan = build_plan(_sim(document), BRINDLE, "What are you working toward?", topics=(ASPIRATION,))
    [moved, learned] = plan.aspiration_changes
    assert isinstance(moved, c.AspirationMoved) and moved.wants == "learn_trade"
    assert moved.of["trade"] in ("cooking", "guarding", "masonry")  # taught in the village, and not theirs yet
    assert isinstance(learned, c.AspirationLearned) and learned.aspiration_id == moved.id
    kept = _apply(document, plan_changes(plan))
    row = nature.row_of(_sim(kept), BRINDLE)
    assert row["state"] == "pursued" and row["of"] == moved.of and row["past"][-1]["became"] == "taken"


def test_the_now_line_is_code_s_and_says_a_job_taken_since() -> None:
    row = {"what": "hand", "where": "location:aurelia:wayfarer-guild", "for": MIRI, "hours": [8, 17], "since": 1,
           "undertaking": "", "replaces": [], "left": []}
    document = _apply(_document(), [c.WorkChanged(npc_id=ELARA, row=row)])
    line = view.now_line(_sim(document), ELARA, 30)
    assert line.startswith("For some weeks now") and "Miri" in line
    from app.apps.rpg.foundation.state import kinship

    today = kinship.today(_sim(document))
    assert build_plan(_sim(document), ELARA, "Hello").now == view.now_line(_sim(document), ELARA, today)


# -- the part and what leaves the server -------------------------------------------------------------------------------

def test_a_lesson_keeps_three_to_six_days_one_teacher_a_pupil_and_two_pupils_a_teacher() -> None:
    def lesson(lesson_id: str, pupil: str, teacher: str = ORIK, weekdays=(0, 2, 4)) -> c.LessonsAgreed:
        return c.LessonsAgreed(lesson={"id": lesson_id, "teacher": teacher, "pupil": pupil, "trade": "masonry",
                                       "at": "x", "hour": 19, "weekdays": list(weekdays), "since": 3})

    with pytest.raises(ChangeRejected):
        reduce(_document(), [lesson("l1", ELARA, weekdays=(1, 2))])
    document = _apply(_document(), [lesson("l1", ELARA), lesson("l2", MIRI)])
    with pytest.raises(ChangeRejected):
        reduce(document, [lesson("l3", NAIA)])  # two pupils already
    with pytest.raises(ChangeRejected):
        reduce(document, [lesson("l4", ELARA, teacher=NAIA)])  # a pupil has one teacher
    counted = _apply(document, [c.LessonsCounted(day=4, lessons=["l1"])])
    assert book.lesson_of(_sim(counted)["aspirations"], ELARA)["days"] == 1
    with pytest.raises(ChangeRejected):
        reduce(counted, [c.LessonsCounted(day=4, lessons=["l1"])])


def test_settlements_left_keep_the_last_twelve() -> None:
    document = _apply(_document(), [c.SettlementLeft(settlement=f"s{n}", day=n, minute=n * 1440) for n in range(14)])
    left = _sim(document)["aspirations"]["known"]["left"]
    assert len(left) == 12 and "s0" not in left and "s13" in left


def test_an_old_campaign_gains_an_empty_part() -> None:
    from app.apps.rpg.session.upgrades.aspirations import upgrade_aspirations

    document = _document()
    document["simulation_state"].pop("aspirations", None)
    assert upgrade_aspirations(document)["simulation_state"]["aspirations"] == {}


def test_only_learning_what_someone_wants_leaves_the_server_and_a_made_town_goes_by_ids(monkeypatch) -> None:
    from app.apps.rpg.rules.quest.story import public_change
    from app.apps.rpg.rules.undertakings import view as reports

    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    monkeypatch.setattr(nature, "nature", lambda *_: "learn_trade")
    plan = build_plan(_sim(_document()), BRINDLE, "What are you after?", topics=(ASPIRATION,))
    kept = reports.reported(list(plan.aspiration_changes), before=None, after=None)
    assert [change.type for change in kept] == ["aspiration_learned"]
    folded = c.PopulationFolded(unit_id="u", digest="d", slice=0, slice_count=1,
                                people=[{"npc": {"id": "pop:u:a", "role": "weaver"}, "routine": {"goals": ["x"]}}])
    assert public_change(folded).people == [{"npc": {"id": "pop:u:a"}}]
    assert public_change(c.ProfileExtended(npc_id=NAIA, fields={"wants": "a stall"})).fields == {}

"""Who may move somebody a story holds, and when a game master's move ends (life-stories.md; Q-992, Q-994, Q-1000)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import consequences, later, routines
from app.apps.rpg.rules.arc.clock import fold_move as force_move
from app.apps.rpg.rules.arc.setup import MAIN_THREAD
from app.apps.rpg.rules.life_stories import moves
from app.apps.rpg.rules.quest import story
from app.apps.rpg.session.turn.world_tick import _people
from tests.unit.rpg import test_story_quests as tales
from tests.unit.rpg.story_arc_campaign import (
    DAY, GROVE, ORIK, VILLAGE, _act, _apply, _begun, _clock, _document, _fold, _refused, _side, _sim)

SERAPHINE = "npc:seraphine-valecourt"
WEEK = 7 * DAY
BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"


def _held(document: dict, who: str, thread: str = "side-1", status: str = "running") -> dict:
    """``who`` made one of the people another thread's act has named."""
    row = next(row for row in _sim(document)["arc"]["threads"] if row["id"] == thread)
    row.update(status=status, acts=[{"act": 1, "quest_id": "quest:theirs", "cast": [who], "places": []}])
    return document


def _follow(document: dict, who: str) -> dict:
    _sim(document)["life_stories"] = {"open": {"npc_id": who}}
    return document


# -- who may ------------------------------------------------------------------------------------------------------

def test_the_game_master_moves_nobody_a_running_story_holds_and_may_once_it_is_over() -> None:
    document = _held(_side(_begun()), SERAPHINE)
    asked = {"npc_id": SERAPHINE, "location_id": GROVE}
    assert "a story has a hold" in routines.fold_move(document, asked).refused
    assert not routines.fold_move(_held(document, SERAPHINE, status="faded"), asked).refused


def test_the_person_followed_is_kept_from_the_game_master_and_a_force_and_not_from_an_act() -> None:
    document = _follow(_side(_begun()), SERAPHINE)
    assert "being followed" in routines.fold_move(document, {"npc_id": SERAPHINE, "location_id": GROVE}).refused
    simulation = _sim(document)
    assert moves.refused(simulation, SERAPHINE, "force") and moves.refused(simulation, SERAPHINE, "written")
    assert not moves.refused(simulation, SERAPHINE, "act")
    assert moves.kept(simulation, "game_master") == {SERAPHINE}


def _forced(document: dict, who: str) -> dict[str, Any]:
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0)])
    made = force_move(document, {"thread_id": MAIN_THREAD, "at": 3, "revision": 5, "move": {
        "fact": "sent", "rumour": "Somebody left in the night.",
        "effects": [{"whereabouts": {"npc": who, "location": GROVE, "activity": "waiting"}}]}})
    return next(change.entry for change in made.changes if isinstance(change, c.ArcRecorded))


def test_a_force_moves_its_own_threads_people_and_no_others() -> None:
    document, _ = _fold(_side(_begun()), 1, _act(1, "personal"))
    assert "failed" not in _forced(document, SERAPHINE)  # nobody's
    assert _forced(_held(document, SERAPHINE), SERAPHINE) == {"kind": "move", "at": 3, "failed": True}
    own = _held(document, SERAPHINE, thread=MAIN_THREAD)  # its own, though another holds them too
    assert "failed" not in _forced(_held(own, SERAPHINE), SERAPHINE)


SENDS = [{"title": "Found out", "when": {"told": True}, "told": "Liora knows.",
          "effects": [{"whereabouts": {"npc": SERAPHINE, "location": GROVE, "activity": "keeping away"}}]},
         {"title": "Unknown", "told": "The carts stay a mystery."}]


@pytest.mark.parametrize("package", [
    {"endings": SENDS},
    {"opposition": [{"npc": ORIK, "summary": "Keep the mill's secret", "beats": [{"chance": 0.5, "rumour": "Coins."}]},
                    {"npc": SERAPHINE, "summary": "Get away", "beats": [
                        {"chance": 0.5, "move": {"location": GROVE, "activity": "hiding"}}]}]}])
def test_an_act_moves_another_threads_person_only_by_a_crossing_that_names_them(package) -> None:
    document = _held(_side(_begun()), SERAPHINE)
    assert "only a crossing that names them" in _refused(document, 1, _act(1, "personal", **package))
    named = {"crosses": [{"thread": "side-1", "through": "An old favour", "changes": [{"person": SERAPHINE}]}]}
    _fold(document, 1, _act(1, "personal", **package, **named))
    _fold(_held(document, SERAPHINE, status="faded"), 1, _act(1, "personal", **package))


def test_a_story_written_in_play_moves_a_threads_person_only_when_it_needs_them() -> None:
    document, lead = tales._with_lead(tales._document())
    endings = [{**tales._package()["endings"][0], "effects": SENDS[0]["effects"]}, tales._package()["endings"][1]]
    folded = lambda package: story.fold_story(document, {"lead_id": lead, "package": package})  # noqa: E731
    assert not folded(tales._package(endings=endings)).refused
    _sim(document).setdefault("arc", {})["threads"] = [
        {"id": "side-1", "status": "running", "acts": [{"quest_id": "quest:theirs", "cast": [SERAPHINE]}]}]
    assert "only a story that needs them" in folded(tales._package(endings=endings)).refused
    stages = tales._package()["stages"]
    stages[1]["ways"].append({"label": "Ask Seraphine", "conditions": [{"kind": "talk", "subject": SERAPHINE}]})
    assert not folded(tales._package(endings=endings, stages=stages)).refused


def test_a_fact_the_game_master_sets_is_none_that_moves_anybody() -> None:
    document = _document()
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"road-shut": True}, "whereabouts": {"npc": SERAPHINE, "location": GROVE, "activity": "waiting"}}]
    assert consequences.authored_outcome(_sim(document), "road-shut")
    for waits in ({}, {"after_days": 3}):
        assert consequences.fold_fact(document, {"fact": "road-shut", "told": "The road is shut.", **waits}).refused


# -- when it ends -------------------------------------------------------------------------------------------------

def _tick(document: dict, minute: int) -> dict:
    changes, _ = _people(document, {"absolute_minutes": minute})
    return _clock(_apply(document, changes), minute)


def _index(document: dict, who: str) -> dict:
    return _sim(document)["npc_index"][who]


def _sent(document: dict, who: str, place: str = GROVE) -> dict:
    folded = routines.fold_move(document, {"npc_id": who, "location_id": place, "activity": "waiting"})
    assert not folded.refused, folded.refused
    return _apply(document, folded.changes)


def _dayless(document: dict, who: str) -> dict:
    world = _sim(document)["world_model"]
    world["routines"] = [row for row in world["routines"] if row["npc_id"] != who]
    _sim(document)["player_state"]["location_id"] = VILLAGE  # nobody goes from beside the hero until something turns them
    return document


def _start() -> tuple[dict, int]:
    document = _document()
    return document, _sim(document)["environment"]["absolute_minutes"]


def test_a_game_masters_move_ends_after_seven_days_and_their_own_day_has_them_back() -> None:
    document, start = _start()
    usual = routines.whereabouts(_sim(document), start + WEEK)[SERAPHINE]
    document = _sent(document, SERAPHINE)
    assert _tick(document, start + WEEK - 1) and _index(_tick(document, start + WEEK - 1), SERAPHINE)["location_id"] == GROVE
    assert SERAPHINE in routines.beat_moves(_sim(document), start + WEEK - 1)
    document = _tick(document, start + WEEK)
    assert _index(document, SERAPHINE)["location_id"] == usual.location_id != GROVE
    assert "lent" not in _index(document, SERAPHINE) and not routines.beat_moves(_sim(document))


def test_another_move_starts_the_week_again() -> None:
    document, start = _start()
    document = _tick(_sent(document, SERAPHINE), start + 5 * DAY)
    document = _tick(_sent(document, SERAPHINE, VILLAGE), start + 10 * DAY)
    assert _index(document, SERAPHINE)["location_id"] == VILLAGE
    assert not routines.beat_moves(_sim(_tick(document, start + 12 * DAY)))


def test_what_the_move_covered_holds_again() -> None:
    document, start = _start()
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"hired": True}, "whereabouts": {"npc": SERAPHINE, "location": VILLAGE, "activity": "at the mill"}}]
    document = _apply(document, [c.FactSet(fact_id="hired", value=True)])
    document = _sent(document, SERAPHINE)
    assert _index(_tick(document, start + DAY), SERAPHINE)["location_id"] == GROVE
    assert _index(_tick(document, start + WEEK), SERAPHINE)["activity"] == "at the mill"


def test_they_go_even_with_the_hero_beside_them() -> None:
    document, start = _start()
    simulation = _sim(document)
    simulation["world_model"]["routines"] = [
        *(row for row in simulation["world_model"]["routines"] if row["npc_id"] != SERAPHINE),
        {"npc_id": SERAPHINE, "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "home"}]}]
    document = _sent(document, SERAPHINE)
    simulation = _sim(document)
    simulation["player_state"]["location_id"] = GROVE
    simulation["present_npc_state"] = {"location_id": GROVE, "present_npc_ids": [SERAPHINE]}
    def at(minute: int, since: int) -> str:
        return routines.whereabouts(simulation, minute, since=since)[SERAPHINE].location_id
    assert at(start + WEEK - 5, start + WEEK - 10) == GROVE
    assert at(start + WEEK + 5, start + WEEK - 5) == VILLAGE


def test_somebody_with_no_day_goes_back_to_where_the_world_put_them() -> None:
    document, start = _start()
    document = _dayless(document, SERAPHINE)
    home = routines.whereabouts(_sim(document), start)[SERAPHINE].location_id
    document = _tick(_sent(document, SERAPHINE), start + DAY)
    assert _index(document, SERAPHINE)["lent"] is True
    old = _tick(document, start + DAY)  # a save from before the mark
    del _index(old, SERAPHINE)["lent"]
    assert _index(_tick(document, start + WEEK), SERAPHINE)["location_id"] == home != GROVE
    assert _index(_tick(old, start + WEEK), SERAPHINE)["location_id"] == home


def test_a_fact_that_no_longer_holds_lets_somebody_with_no_day_go_home_too() -> None:
    document, start = _start()
    document = _dayless(document, SERAPHINE)
    home = routines.whereabouts(_sim(document), start)[SERAPHINE].location_id
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"hired": True}, "whereabouts": {"npc": SERAPHINE, "location": GROVE, "activity": "at the mill"}}]
    document = _tick(_apply(document, [c.FactSet(fact_id="hired", value=True)]), start + DAY)
    assert _index(document, SERAPHINE)["location_id"] == GROVE
    document = _tick(_apply(document, [c.FactSet(fact_id="hired", value=False)]), start + 2 * DAY)
    assert _index(document, SERAPHINE)["location_id"] == home


def test_a_later_step_that_moves_nobody_doesnt_make_an_old_move_new() -> None:
    document, start = _start()
    step = {"person_id": SERAPHINE, "goal_id": "leave", "source": "day"}
    document = _apply(document, [c.BeatAdvanced(**step, beat="b1", location_id=VILLAGE, activity="packing", at_minute=start)])
    document = _sent(_clock(document, start + DAY), SERAPHINE)
    document = _apply(document, [c.BeatAdvanced(**step, beat="b2", at_minute=start + 2 * DAY)])
    assert routines.beat_moves(_sim(document), start + 3 * DAY)[SERAPHINE][0] == GROVE
    assert routines.beat_moves(_sim(document), start + 9 * DAY)[SERAPHINE] == (VILLAGE, "packing")  # the author's stays


def test_gates_that_keep_them_leave_the_place_lent(monkeypatch) -> None:
    from app.apps.rpg.rules.politics import effective
    from app.apps.rpg.rules.word import travel

    document, start = _start()
    document = _dayless(document, SERAPHINE)
    home = routines.whereabouts(_sim(document), start)[SERAPHINE].location_id
    document = _tick(_sent(document, SERAPHINE), start + DAY)
    monkeypatch.setattr(travel, "settlement_of", lambda world, place: place)
    monkeypatch.setattr(effective, "quarantined", lambda simulation, day: frozenset({home}))
    for day in (8, 9):  # kept out twice over: the mark outlives the first
        document = _tick(document, start + day * DAY)
        assert _index(document, SERAPHINE)["location_id"] == GROVE and _index(document, SERAPHINE)["lent"] is True
    monkeypatch.setattr(effective, "quarantined", lambda simulation, day: frozenset())
    assert _index(_tick(document, start + 10 * DAY), SERAPHINE)["location_id"] == home


# -- what is the person's own, or the world's, holds whoever has them -----------------------------------------------

def _written_step(document: dict, who: str, **more) -> dict:
    """An author's step that sends ``who`` to the grove on the third day. No shipped world has one."""
    world = _sim(document)["world_model"]
    row = next((row for row in world["routines"] if row["npc_id"] == who), None)
    if row is None:
        world["routines"].append(row := {"npc_id": who, "schedule": []})
    row["goals"] = [{"goal_id": "leave", "summary": "Get away", "beats": [
        {"id": "gone-to-the-grove", "chance": 1.0, "after_day": 3,
         "move": {"location": GROVE, "activity": "waiting for a boat"}, **more}]}]
    return document


@pytest.mark.parametrize("held", [_held, _follow])
def test_a_step_an_author_wrote_moves_them_by_its_day_or_brought_forward_and_holds_over_the_game_masters(held) -> None:
    document = held(_written_step(_side(_begun()), SERAPHINE), SERAPHINE)
    assert not list(routines.daily_beats(lambda: _sim(document), 2))
    [(changes, _)] = list(routines.daily_beats(lambda: _sim(document), 3))
    assert _index(_tick(_apply(document, changes), 3 * DAY + 600), SERAPHINE)["location_id"] == GROVE
    brought = _clock(document, 3 * DAY + 600)
    folded = routines.fold_beat(brought, {"npc_id": SERAPHINE, "goal_id": "leave"})
    assert not folded.refused, folded.refused
    assert _index(_tick(_apply(brought, folded.changes), 3 * DAY + 601), SERAPHINE)["location_id"] == GROVE


def test_a_game_masters_move_over_an_authors_step_ends_where_the_step_had_them() -> None:
    document = _written_step(_document(), SERAPHINE)
    [(changes, _)] = list(routines.daily_beats(lambda: _sim(document), 3))
    document = _tick(_apply(document, changes), 4 * DAY)
    document = _tick(_sent(document, SERAPHINE, VILLAGE), 4 * DAY + 60)
    assert _index(document, SERAPHINE)["location_id"] == VILLAGE
    document = _tick(document, 4 * DAY + WEEK + 60)
    assert (_index(document, SERAPHINE)["location_id"], _index(document, SERAPHINE)["activity"]) == (
        GROVE, "waiting for a boat")


@pytest.mark.parametrize("held", [_held, _follow])
def test_a_fact_that_waited_moves_somebody_a_story_holds_on_its_day(held) -> None:
    document = held(_side(_begun()), SERAPHINE)
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"hired": True}, "whereabouts": {"npc": SERAPHINE, "location": GROVE, "activity": "at work"}}]
    now = routines.clock(_sim(document)) // DAY
    document = _apply(document, [c.LaterFactSet(row_id="row:1", source="quest:x", fact_id="hired", value=True, due=now + 5,
                                                silent=True)])
    for day in range(now + 1, now + 6):
        for changes, _ in later.landings(lambda: _sim(document), day):
            document = _apply(document, changes)
        document = _tick(document, day * DAY)
        there = _index(document, SERAPHINE).get("activity") == "at work"
        assert there is (day == now + 5)


def test_a_game_masters_move_ends_the_same_in_a_game_saved_and_loaded() -> None:
    document, start = _start()
    document = _dayless(document, SERAPHINE)
    home = routines.whereabouts(_sim(document), start)[SERAPHINE].location_id
    document = _tick(_sent(document, SERAPHINE), start + DAY)
    loaded = json.loads(json.dumps(document, sort_keys=True))
    for day in range(2, 9):
        document, loaded = _tick(document, start + day * DAY), _tick(loaded, start + day * DAY)
        assert _index(loaded, SERAPHINE) == _index(document, SERAPHINE)
    assert _index(loaded, SERAPHINE)["location_id"] == home


def test_the_facts_of_the_shipped_worlds_that_move_somebody_for_good_are_these() -> None:
    """Each is written by a quest's step and nothing takes it back: whoever it moves stays moved, and a settled life
    or a story reads them as somebody who isn't at home. A new one is to be looked at before it joins the list."""
    found, written = [], {}
    for path in sorted(BUNDLES.rglob("*.json")):
        for row in _rows(json.loads(path.read_text(encoding="utf-8"))):
            if isinstance(row.get("whereabouts"), dict):
                found += [(path.parent.name, row["whereabouts"]["npc"], fact, value) for fact, value in row["when"].items()]
            if isinstance(row.get("fact"), str) and "value" in row:
                written.setdefault(row["fact"], set()).add(row["value"])
    vesper = "vesper-9-city-of-borrowed-minds"
    assert found == [(vesper, "ent:actors:imre", "imre_stool", "folded"),
                     (vesper, "ent:actors:imre", "patient_margin_night", "broker_gone")]
    assert written["imre_stool"] == {"folded", "gone"}  # "gone" only beside the second one, which sends Imre away
    assert "broker_gone" in written["patient_margin_night"]


def _rows(value: Any):
    if isinstance(value, dict):
        yield value
        value = list(value.values())
    for one in value if isinstance(value, list) else ():
        yield from _rows(one)


def test_a_save_from_before_the_mark_is_given_it_while_they_stand_where_a_fact_put_them() -> None:
    document, start = _start()
    document = _dayless(document, SERAPHINE)
    home = routines.whereabouts(_sim(document), start)[SERAPHINE].location_id
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"hired": True}, "whereabouts": {"npc": SERAPHINE, "location": GROVE, "activity": "at the mill"}}]
    document = _tick(_apply(document, [c.FactSet(fact_id="hired", value=True)]), start + DAY)
    del _index(document, SERAPHINE)["lent"]
    document = _tick(document, start + 2 * DAY)
    assert _index(document, SERAPHINE)["lent"] is True and SERAPHINE not in routines.moves(
        _sim(document), start + 2 * DAY, since=start + 2 * DAY)  # once
    document = _tick(_apply(document, [c.FactSet(fact_id="hired", value=False)]), start + 3 * DAY)
    assert _index(document, SERAPHINE)["location_id"] == home

"""The life stories in a turn (docs/rpg/design/life-stories.md, sections 4, 6 and 7): the record kept with the campaign,
the player's two choices, the setting, the small experience at the end, and that the record itself is never sent."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state import access
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.life_stories import opening, telling, turns, who
from app.apps.rpg.rules.quest.progress import QuestNotice
from tests.unit.rpg.test_life_stories_record import OWES, U, _begun, _fails, _heard, _hears, _trouble
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

ALL = {ELARA, MIRI, ORIK, TOMAS}


@pytest.fixture(autouse=True)
def _everybody_reached(monkeypatch) -> None:
    monkeypatch.setattr(who, "reached", lambda simulation: set(ALL))
    monkeypatch.setattr(opening, "may", lambda simulation: set(ALL))


def _set(document: dict, **settings) -> dict:
    return _apply(document, [c.SettingsChanged(settings=settings)])


def _campaign() -> dict:
    """Ambitions are off in a campaign from before them, and without them nobody has a story."""
    return _set(_document(), ambitions="on")


def _turn(document: dict, *changes, on: int = 0) -> tuple[dict, list[str]]:
    """A turn as the pipeline does it: its changes, then the record's."""
    if on:
        document["simulation_state"].setdefault("environment", {})["absolute_minutes"] = on * 1440 + 600
    after = _apply(document, list(changes))
    made, lines = turns.kept(_sim(document), _sim(after), changes)
    return _apply(after, made), lines


def _chosen(document: dict, chosen: turns.Chosen) -> dict:
    assert not chosen.refused, chosen.lines
    return _apply(document, chosen.changes)


def _following(npc_id: str = TOMAS) -> dict:
    document, _ = _turn(_campaign(), _trouble(), _heard(), on=1)
    return _chosen(document, turns.follow(_sim(document), npc_id))


def _written(document: dict) -> tuple[dict, list[str]]:
    """The turn after, in which the words of every chapter without any come, code's own."""
    simulation = _sim(document)
    return _turn(document, *(telling.plainly(simulation, *telling.waiting(simulation, story, n))
                             for story, n in telling.chapters_wanted(simulation)))


def _open(document: dict) -> dict:
    return turns.book_of(_sim(document))[B.OPEN]


def test_a_turn_that_does_something_for_them_opens_it_and_says_so_to_the_player_alone() -> None:
    document, lines = _turn(_campaign(), _trouble(), _heard(), _begun(), on=1)
    assert not lines and not _open(document)
    document, lines = _turn(document, c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2,
                                                        did={"move": "help", "step": "s1"}), on=2)
    assert _open(document)["npc_id"] == TOMAS
    [line] = lines
    assert isinstance(line, QuestNotice) and "goes on without you too" in line


def test_a_chapter_comes_with_the_news_and_is_spoken_of_once_it_can_be_read() -> None:
    document, lines = _written(_following())
    assert len(lines) == 1 and "first chapter" in lines[0] and isinstance(lines[0], QuestNotice)
    document, _ = _turn(document, _begun(), _hears(on=2), on=2)
    document, lines = _turn(document, _fails(on=5), on=5)
    assert len(_open(document)["chapters"]) == 2 and not lines
    document, lines = _written(document)
    assert len(lines) == 1 and "new chapter" in lines[0]
    assert _written(document)[1] == [] and _turn(document, on=6)[1] == []


def test_the_last_chapter_of_one_that_is_over_is_spoken_of_too() -> None:
    document, _ = _turn(_written(_following())[0], c.TroubleSettled(trouble_id=OWES, how="paid", day=5), on=5)
    document, lines = _turn(document, _heard(OWES, TOMAS, "over", 6, instead=(OWES,)), on=6)
    assert turns.book_of(_sim(document))[B.OVER] and any("come to its end" in line for line in lines)
    assert any("last chapter" in line for line in _written(document)[1])


def test_follow_and_stop_are_choices_that_can_be_taken_back() -> None:
    document = _following()
    simulation = _sim(document)
    assert turns.follow(simulation, TOMAS).refused
    assert turns.stop(simulation, ORIK).refused
    left = _chosen(document, turns.stop(simulation))
    assert not _open(left) and [row["npc_id"] for row in turns.book_of(_sim(left))[B.ASIDE]] == [TOMAS]
    assert turns.stop(_sim(left)).refused
    again = turns.follow(_sim(left), TOMAS)
    assert "again" in again.lines[0] and _open(_chosen(left, again))["id"] == _open(document)["id"]


def test_nobody_can_be_followed_whose_life_the_hero_knows_nothing_of() -> None:
    document, _ = _turn(_campaign(), _trouble(), on=1)
    for npc_id in (TOMAS, ORIK, "", "npc:nobody"):
        chosen = turns.follow(_sim(document), npc_id)
        assert chosen.refused and not chosen.changes


@pytest.mark.parametrize("off", [{"life_stories": "off"}, {"undertakings": "off"}, {"ambitions": "off"}])
def test_with_it_off_the_open_one_is_put_aside_once_and_none_opens(off) -> None:
    document = _set(_following(), **off)
    document, lines = _turn(document, on=2)
    book = turns.book_of(_sim(document))
    assert not book[B.OPEN] and len(book[B.ASIDE]) == 1 and not lines
    assert turns.kept(_sim(document), _sim(document), []) == ([], [])
    assert turns.follow(_sim(document), TOMAS).refused
    fresh, _ = _turn(_set(_campaign(), **off), _trouble(), _heard(), _begun(), on=1)
    fresh, lines = _turn(fresh, c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2,
                                                  did={"move": "help", "step": "s1"}), on=2)
    assert not lines and not access.life_stories_of(_sim(fresh))


@pytest.mark.parametrize("how", ["paid", "forgiven"])
def test_every_end_pays_the_same_small_experience_and_nothing_else(how) -> None:
    document, _ = _turn(_following(), c.TroubleSettled(trouble_id=OWES, how=how, day=5), on=5)
    # the hero hears of it in a talk, and the story closes
    document["simulation_state"]["environment"]["absolute_minutes"] = 6 * 1440
    heard = _heard(OWES, TOMAS, "over", 6, instead=(OWES,))
    made, lines = turns.kept(_sim(document), _sim(_apply(document, [heard])), [heard])
    [kept] = [one for one in made if isinstance(one, c.LifeStoriesKept)]
    [paid] = [one for one in made if not isinstance(one, c.LifeStoriesKept)]
    assert kept.over[-1]["end"] == "settled" and paid.amount == turns.ENDED_XP
    assert any("come to its end" in line for line in lines)


def test_one_that_only_made_room_is_not_an_end() -> None:
    was = B.part_of({"open": {}, "aside": [{"id": "life:a:1", "npc_id": "a"}]})
    now = {**was, "aside": [], "over": [{"id": "life:a:1", "npc_id": "a", "end": "room"}]}
    assert turns._ended(was, now) == []
    now["over"][0]["end"] = "settled"
    assert len(turns._ended(was, now)) == 1


def test_the_record_refuses_what_no_rule_would_write() -> None:
    document = _following()
    story = _open(document)
    for parts in ({"open": {**story, "npc_id": "npc:nobody"}}, {"open": {**story, "id": ""}}, {"aside": [story]},
                  {"aside": [{**story, "id": f"life:{n}", "npc_id": TOMAS} for n in range(B.ASIDE_MOST + 1)]}):
        with pytest.raises(ChangeRejected):
            _apply(document, [c.LifeStoriesKept(day=2, **parts)])


def test_the_record_is_neither_in_the_players_view_nor_in_a_turns_report() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import SIMULATION_VIEW, player_session_view
    from app.apps.rpg.rules.undertakings.view import HIDDEN

    document = _following()
    document, _ = _turn(document, c.TroubleSettled(trouble_id=OWES, how="paid", day=4), on=4)
    assert _open(document)["events"]  # it holds what the hero hasn't heard
    assert "life_stories" not in SIMULATION_VIEW and c.LifeStoriesKept in HIDDEN
    shown = json.dumps(player_session_view(document), default=str)
    assert "counted_from" not in shown and _open(document)["events"][0]["id"] not in shown


def test_a_button_of_the_card_is_a_turn_and_one_that_cant_be_done_is_refused(monkeypatch) -> None:
    from app.apps.rpg.session.turn import matter, run

    document, _ = _turn(_campaign(), _trouble(), _heard(), on=1)
    taken: dict = {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kwargs: taken.update(kwargs) or {"ok": True})
    ctx = SimpleNamespace(session_id="s", player_input="You follow them.", trace_id="t")

    def pressed(move: str, npc_id: str) -> dict:
        return matter.life_story_turn(ctx, document, {"type": "life_story", "move": move, "npc_id": npc_id})

    assert pressed("follow", TOMAS) == {"ok": True}
    assert taken["planned"].mechanic == "life_story"
    assert [type(one) for one in taken["resolution"].changes] == [c.LifeStoriesKept]
    for move, npc_id in (("stop", TOMAS), ("follow", ORIK), ("burn", TOMAS)):
        refused = pressed(move, npc_id)
        assert refused["error"] == "life_story_refused" and refused["status_code"] == 409


def test_the_one_followed_is_left_out_of_what_lives_do_by_chance() -> None:
    from app.apps.rpg.rules.family.lives import excluded

    document, _ = _turn(_campaign(), _trouble(), _heard(), on=1)
    before = excluded(_sim(document))
    followed = excluded(_sim(_chosen(document, turns.follow(_sim(document), TOMAS))))
    assert followed == before | {TOMAS}


def test_one_that_came_to_its_end_while_put_aside_is_taken_up_for_its_last_chapter() -> None:
    document = _written(_following())[0]
    document = _chosen(document, turns.stop(_sim(document)))
    document, _ = _turn(document, c.TroubleSettled(trouble_id=OWES, how="paid", day=5), on=5)
    document, _ = _turn(document, _heard(OWES, TOMAS, "over", 6, instead=(OWES,)), on=6)
    chosen = turns.follow(_sim(document), TOMAS)
    assert not chosen.refused and any("come to its end" in line for line in chosen.lines)
    assert any(isinstance(one, c.ExperienceGained) for one in chosen.changes)
    after = _chosen(document, chosen)
    [over] = turns.book_of(_sim(after))[B.OVER]
    assert not _open(after) and over["end"] == "settled" and over["last"]["told"]
    assert turns.follow(_sim(after), TOMAS).refused


def test_one_taken_up_again_by_what_the_hero_does_is_said_so() -> None:
    document = _following()
    document = _chosen(document, turns.stop(_sim(document)))
    document, _ = _turn(document, _begun(), on=2)
    document, lines = _turn(document, c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2,
                                                        did={"move": "help", "step": "s1"}), on=2)
    assert _open(document)["npc_id"] == TOMAS
    assert len(lines) == 1 and "again" in lines[0] and isinstance(lines[0], QuestNotice)

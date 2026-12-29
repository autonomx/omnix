"""The game master's facts that wait (docs/rpg/design/delayed-consequences.md, section 6): what it may leave for a later
day and of which cause, that nothing is proposed twice, what it is shown, and how its rows land."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c, facts_book
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.narration.game_master import direction_call
from app.apps.rpg.rules import chronicle, consequences, later, later_game_master as own
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
VILLAGE = "location:aurelia:starfall-village"
CAUSE_LINE = "You let the barge go."
SECRET = "Liora poisoned the old well"


def _document() -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    simulation = document["simulation_state"]
    world = simulation["world_model"]
    world["quests"], world["fact_effects"], world["routines"] = {}, [], []
    world["npcs"]["npc:liora-fen"]["secrets"] = [SECRET]
    simulation["quest_state"] = {"quests": [
        {"quest_id": "quest:done", "title": "The Lost Lamp", "status": "completed", "steps": []},
        {"quest_id": "quest:lost", "title": "The Race", "status": "failed", "steps": []},
        {"quest_id": "quest:open", "title": "The Open One", "status": "active", "steps": []}]}
    return _fold(document, [
        c.FactSet(fact_id="barge", value="gone", told=CAUSE_LINE),
        c.FactSet(fact_id="unheard", value=True, known=False, told="A door was left open."),
        c.FactSet(fact_id="lineless", value=True)])


def _fold(document: dict, changes: list) -> dict:
    return reduce(document, changes)[0]


def _payload(name: str = "bargemen", days: object = 3, **more) -> dict:
    return {"fact": name, "value": "angry", "told": f"The {name} talk.", "after_days": days, "because_of": "barge",
            "told_at": [VILLAGE], **more}


def _propose(document: dict, payload: dict) -> dict:
    """The document with a proposal the rules take, on a day that has room for it."""
    done = consequences.fold_fact(_new_day(document), payload)
    assert not done.refused, done.refused
    return _fold(document, [change for change in done.changes if isinstance(change, (c.LaterFactSet, c.FactSet))])


def _new_day(document: dict) -> dict:
    simulation = document["simulation_state"]
    return {**document, "simulation_state": {**simulation, "direction": {**simulation.get("direction", {}), "events": {}}}}


def _refused(document: dict, payload: dict) -> str:
    return consequences.fold_fact(_new_day(document), payload).refused


def _part(document: dict) -> dict:
    return document["simulation_state"]["later_facts"]


def _rows(document: dict) -> list[str]:
    return [row["fact"] for _, row in own.waiting(document["simulation_state"])]


def _day(document: dict, day: int) -> tuple[dict, list]:
    held, made = [document], []
    for changes, _said in later.landings(lambda: held[0]["simulation_state"], day):
        held[0] = _fold(held[0], changes)
        made += changes
    return held[0], made


def _today(document: dict) -> int:
    return later.today(document["simulation_state"])


def _settled(changes: list) -> list[tuple[str, str]]:
    return [(change.outcome, change.reason) for change in changes if isinstance(change, c.LaterFactSettled)]


# -- proposing ---------------------------------------------------------------------------------------------------


def test_a_fact_left_for_a_later_day_waits_under_the_name_its_order_gives() -> None:
    before = _document()
    done = consequences.fold_fact(before, _payload())
    row, counted = done.changes
    assert isinstance(row, c.LaterFactSet) and row.row_id == "" and row.because == CAUSE_LINE
    assert isinstance(counted, c.DirectionTracked) and counted.day is not None  # one of the day's events
    after = _fold(before, done.changes)
    order = _part(before)["order"] + 1
    assert list(_part(after)["rows"]) == [f"game_master:{order}"]
    assert _part(after)["made"] == []  # an order is never given twice
    assert _part(after)["rows"][f"game_master:{order}"]["due"] == _today(before) + 3
    assert "bargemen" not in after["simulation_state"]["world_facts"]


@pytest.mark.parametrize("days", [1, 15, 0, -3, "3", True, [3, 4], 2.5])
def test_it_waits_from_two_to_fourteen_days(days: object) -> None:
    assert "2 to 14 days" in _refused(_document(), _payload(days=days))


@pytest.mark.parametrize(("cause", "line"), [
    ("barge", CAUSE_LINE), ("quest:done", 'You finished "The Lost Lamp".'), ("quest:lost", 'You failed at "The Race".'),
    ("quest:open", ""), ("unheard", ""), ("lineless", ""), ("no-such-thing", ""), ("", ""), (None, ""), (["barge"], "")])
def test_its_cause_is_the_own_line_of_a_fact_the_hero_knows_or_of_a_quest_that_is_over(cause: object, line: str) -> None:
    done = consequences.fold_fact(_document(), _payload(because_of=cause))
    if line:
        assert done.changes[0].because == line  # never the model's words
    else:
        assert "its cause" in done.refused


def test_a_fact_known_only_as_it_once_was_is_no_cause() -> None:
    document = _fold(_document(), [c.FactSet(fact_id="barge", value="back", known=False, told="The barge is back.")])
    assert "its cause" in _refused(document, _payload())


@pytest.mark.parametrize("place", ["nowhere", [], [VILLAGE, VILLAGE], ["nowhere"], VILLAGE, None, [None]])
def test_it_is_told_to_the_hero_or_at_one_place(place: object) -> None:
    assert "at one place" in _refused(_document(), _payload(told_at=place))
    assert not _refused(_document(), _payload(told_at="hero"))


def test_a_line_is_needed_and_names_no_secret() -> None:
    assert _refused(_document(), _payload(told=" ")) == "a later fact needs its line"
    assert _refused(_document(), _payload(told=f"{SECRET}.")) == "its line names a secret"


def test_three_wait_at_once_and_an_authors_do_not_count() -> None:
    document = _fold(_document(), [c.LaterFactSet(row_id="quest:x#one", source="quest:x", fact_id="theirs", value=True,
                                                  due=99, told="Theirs.", because="So.", told_at=[VILLAGE])])
    for name in ("one", "two", "three"):
        document = _propose(document, _payload(name))
    assert "wait already" in _refused(document, _payload("four"))
    assert not _refused(document, {"fact": "now", "value": True, "told": "Now."})  # one for today is no waiting one


def test_the_same_thing_is_not_proposed_twice() -> None:
    document = _propose(_document(), _payload("bridge_gate", told="The gate is shut, they say."))
    for again in (_payload("Bridge Gate", told="Other words."), _payload("other", told="the gate is  shut they say"),
                  {"fact": "other", "value": True, "told": "The gate is shut; they say!"}):
        assert "waits for its day" in _refused(document, again)
    landed, _ = _day(document, _today(document) + 3)
    assert landed["simulation_state"]["world_facts"]["bridge_gate"]["value"] == "angry"
    for again in (_payload("bridge_gate", value="shut"), _payload("bridge_gate"), _payload("bridge-gate"),
                  _payload("other", told="THE GATE IS SHUT, THEY SAY")):
        assert _refused(landed, again)
    assert not _refused(landed, _payload("other", told="The gate is open, they say."))


def test_the_line_the_player_reads_stays_as_it_was_written() -> None:
    document = _propose(_document(), _payload(told="The  Gate, they say, is SHUT!"))
    landed, _ = _day(document, _today(document) + 3)
    assert landed["simulation_state"]["world_facts"]["bargemen"]["told"] == "The  Gate, they say, is SHUT!"


def test_a_hundred_refused_proposals_leave_nothing_behind() -> None:
    document = _document()
    before = json.dumps(document, sort_keys=True)
    for index in range(100):
        done = consequences.fold_fact(document, _payload(f"omen_{index}", because_of="unheard"))
        assert done.refused and not done.changes
    assert json.dumps(document, sort_keys=True) == before


# -- landing -----------------------------------------------------------------------------------------------------


def test_one_lands_a_day_the_lowest_order_first_whatever_day_each_was_due() -> None:
    document = _document()
    start = _today(document)
    for name, days in (("one", 4), ("two", 2), ("three", 4)):
        document = _propose(document, _payload(name, days))
    names = []
    for day in range(start + 1, start + 7):
        document, made = _day(document, day)
        names.append([change.fact_id for change in made if isinstance(change, c.FactSet)])
    assert names == [[], ["two"], [], ["one"], ["three"], []]


def test_one_still_waiting_three_days_after_its_day_is_dropped() -> None:
    document = _document()
    start = _today(document)
    for name in ("one", "two", "three"):
        document = _propose(document, _payload(name, 2))
    document, made = _day(document, start + 5)  # days nothing landed on: all three are late together
    assert _settled(made) == [("dropped", "too late")] * 3
    assert not _rows(document) and [row["fact"] for row in _part(document)["dropped"]] == ["one", "two", "three"]


def test_the_checks_are_made_again_on_the_day_and_one_dropped_leaves_the_day_to_the_next() -> None:
    document = _document()
    for name in ("one", "two", "three"):
        document = _propose(document, _payload(name, 2))
    world = document["simulation_state"]["world_model"]
    document = _fold(document, [c.FactSet(fact_id="one", value="angry", told="By another way.")])
    world = document["simulation_state"]["world_model"]
    world["fact_effects"] = [{"when": {"two": "angry"}, "price": {"region": "r", "percent": 5}}]
    document, made = _day(document, _today(document) + 2)
    assert _settled(made) == [("dropped", "contradiction"), ("dropped", "an author's outcome"), ("landed", "")]
    assert document["simulation_state"]["world_facts"]["three"]["value"] == "angry"


def test_a_line_that_names_a_secret_by_its_day_is_dropped() -> None:
    document = _propose(_document(), _payload(told="The mill burned in the night."))
    document["simulation_state"]["world_model"]["npcs"]["npc:liora-fen"]["secrets"] = ["The mill burned in the night"]
    _, made = _day(document, _today(document) + 3)
    assert _settled(made) == [("dropped", "a secret in its line")]


def test_one_dropped_is_not_proposed_again_for_thirty_days_and_the_list_is_cleaned() -> None:
    document = _propose(_document(), _payload(days=2))
    document, _ = _day(document, _today(document) + 5)
    dropped = _today(document) + 5
    part = _part(document)
    assert facts_book.dropped_lately(part, dropped + 29) and not facts_book.dropped_lately(part, dropped + 30)
    assert "dropped lately" in _refused(document, _payload(told="Other words."))
    assert "dropped lately" in _refused(document, _payload("other", told="the bargemen talk"))
    for number in range(60):  # three rows, each waiting two days and dropped when a day turns over, for months
        day = dropped + 2 * (number + 1)
        for place in range(3):
            row = c.LaterFactSet(source="game_master", fact_id=f"f{number}_{place}", value=True, due=day, told="So.")
            document = _fold(document, [row])
            identity = own.waiting(document["simulation_state"])[-1][0]
            document = _fold(document, [c.LaterFactSettled(row_id=identity, outcome="dropped", reason="too late", day=day)])
        assert len(_part(document)["dropped"]) <= 45
    assert len(_part(document)["dropped"]) == 45


def test_an_authors_row_dropped_is_not_kept_on_that_list() -> None:
    document = _fold(_document(), [c.LaterFactSet(row_id="quest:x#one", source="quest:x", fact_id="theirs", value=True,
                                                  due=1, told="Theirs.", because="So.", told_at=[VILLAGE])])
    document = _fold(document, [c.LaterFactSettled(row_id="quest:x#one", outcome="dropped", reason="unless", day=1)])
    assert "dropped" not in _part(document)


def test_only_the_game_masters_row_goes_without_a_name() -> None:
    for row in (c.LaterFactSet(source="quest:x", fact_id="a", value=True, due=1),
                c.LaterFactSet(row_id="game_master:7", source="game_master", fact_id="a", value=True, due=1)):
        with pytest.raises(ChangeRejected):
            _fold(_document(), [row])


def test_it_lands_as_any_later_fact_does_with_its_word_and_its_cause_in_the_chronicle() -> None:
    before = _propose(_document(), _payload())
    after, made = _day(before, _today(before) + 3)
    word = next(change for change in made if isinstance(change, c.WordMade)).word
    assert word["id"].startswith("later:game_master:")
    fact = after["simulation_state"]["world_facts"]["bargemen"]
    assert (fact["source"], fact["because"]) == ("game_master", CAUSE_LINE)
    rows = chronicle.select(before["simulation_state"], after["simulation_state"], made, seen_taken=True)
    assert [(row["text"], row["cause"]) for row in rows if row.get("cause")] == [("The bargemen talk.", CAUSE_LINE)]


def test_one_told_to_the_hero_reaches_them_on_its_day() -> None:
    before = _propose(_document(), _payload(told_at="hero"))
    after, made = _day(before, _today(before) + 3)
    assert facts_book.known_as_it_is(after["simulation_state"]["world_facts"]["bargemen"])
    assert not [change for change in made if isinstance(change, c.WordMade)]


# -- what the model is shown -------------------------------------------------------------------------------------


def test_the_model_sees_which_facts_the_hero_knows_and_its_own_waiting_rows_only() -> None:
    document = _fold(_document(), [c.LaterFactSet(row_id="quest:x#one", source="quest:x", fact_id="theirs", value=True,
                                                  due=99, told="A thing not to be told.", because="So.", told_at=[VILLAGE]),
                                   c.FactSet(fact_id="told_secret", value=True, told=f"{SECRET}.")])
    document = _propose(document, _payload())
    state = direction_call._state(document)
    assert state["facts"]["barge"] == {"value": "gone", "hero_knows": True, "line": CAUSE_LINE}
    assert state["facts"]["unheard"] == {"value": True, "hero_knows": False}
    assert state["facts"]["lineless"] == {"value": True, "hero_knows": True}
    assert "line" not in state["facts"]["told_secret"]
    assert state["waiting"] == [{"fact": "bargemen", "value": "angry", "told": "The bargemen talk.",
                                 "told_at": [VILLAGE], "in_days": 3}]
    assert "A thing not to be told." not in json.dumps(state)


def test_a_proposal_is_checked_before_it_is_stored() -> None:
    document = _document()
    rows = [{"kind": "gm_fact", "reason": "why", "payload": payload} for payload in (
        _payload(), _payload(days=40), _payload(because_of="unheard"), _payload(told_at="elsewhere"),
        {"fact": "now", "value": True, "told": "Now."})]
    kept, dropped = direction_call.checked(document, rows)
    assert [row["payload"]["fact"] for row in kept] == ["bargemen", "now"] and len(dropped) == 3

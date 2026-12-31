"""Who can be reached, and when (docs/rpg/improvements-after-vesper-9.md, 5): a line about a service knows whether it can
be had now, a sleeper woken doesn't answer as if at work, and a talk stands where it is held."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dialogue import reach
from app.apps.rpg.rules.dialogue.disposition import WOKEN, state_of_mind
from app.apps.rpg.rules.dialogue.plan import common_knowledge
from app.apps.rpg.rules.dialogue.scene import scene_context
from app.apps.rpg.rules.health.asked import _when
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from tests.unit.rpg.test_crime_reach import ALDRIC, FLAGON, SQUARE, TOMAS, _at, _sim
from tests.unit.rpg.test_intrigue_captives import CAVE, MIRA, _with_mira

BRAN, ELARA, BRYN = "npc:bran", "npc:elara", "npc:bryn"
NOON, NIGHT, EVENING = 12 * 60, 3 * 60, 20 * 60


def _scheduled(minute: int, npc: str, *steps: tuple[int, int, str, str]) -> dict[str, Any]:
    sim = _sim(_at(SQUARE, minute))
    routine = next(row for row in sim["world_model"]["routines"] if row["npc_id"] == npc)
    routine["schedule"] = [{"from_hour": start, "to_hour": end, "location_id": place, "activity": "", "state": state}
                           for start, end, place, state in steps]
    return sim


def test_the_hours_are_the_ones_their_day_keeps_at_the_counter() -> None:
    assert reach.service_hours(_sim(_at()), BRAN) == "06:00 to 00:00"
    assert reach.service_hours(_sim(_at()), ELARA) == "07:00 to 19:00 and 23:00 to 00:00"  # supper elsewhere
    assert reach.service_hours(_sim(_at()), ALDRIC) == ""  # he sells nothing
    late = _scheduled(NOON, ELARA, (0, 4, SQUARE, "awake"), (4, 20, SQUARE, "asleep"), (20, 24, SQUARE, "awake"))
    assert reach.service_hours(late, ELARA) == "20:00 to 04:00"  # one span, past midnight
    assert reach.service_hours(_scheduled(NOON, ELARA, (0, 24, SQUARE, "awake")), ELARA) == "at every hour"


@pytest.mark.parametrize(("minute", "now", "service"), [
    (NOON, "awake", "can be had now"), (NIGHT, "asleep", "cannot be had now: they are asleep"),
    (EVENING, "awake", "cannot be had now: they are not at it")])
def test_a_service_can_be_had_when_its_keeper_is_awake_and_at_it(minute: int, now: str, service: str) -> None:
    told = reach.told(_sim(_at(SQUARE, minute)), ELARA)
    assert (told["now"], told["service_now"]) == (now, service)
    assert told["service_hours"].startswith("07:00 to 19:00")


def test_one_who_cannot_know_the_hours_is_told_that_they_do_not() -> None:
    """The playtest: somebody of another place gave a clinic's hours, and they were made up."""
    sim = _sim(_at(minute=NOON))
    asked_of_a_neighbour = reach.told(sim, ELARA, knower=TOMAS)
    assert asked_of_a_neighbour["service_hours"].startswith("07:00")
    far = reach.told(sim, ELARA, knower=BRYN)  # he lives in another town
    assert far == {"service_now": reach.NOT_KNOWN, "service_hours": reach.NOT_KNOWN}
    # And so the line's facts say it, of the person and of the place asked about.
    [person] = common_knowledge(sim["world_model"], (ELARA,), BRYN, simulation=sim)
    assert person["service_hours"] == reach.NOT_KNOWN and person["pronouns"]
    [place] = [row for row in common_knowledge(sim["world_model"], (SQUARE,), BRYN, simulation=sim) if row.get("services")]
    assert [row["service_hours"] for row in place["services"]] == [reach.NOT_KNOWN] * len(place["services"])


def test_the_dead_and_the_carried_off_are_not_told_as_reachable() -> None:
    held, _ = reduce(_with_mira(), [c.CaptiveTaken(npc_id=MIRA, place_id=CAVE, since=900, by="way:1", why="fled")])
    assert reach.told(_sim(held), MIRA) == {}  # not even whether she is awake: nobody knows where she is
    sim = _sim(_at())
    assert reach.told(sim, TOMAS) == {"now": "awake"}
    sim["world_model"]["npcs"][TOMAS]["dead"] = True
    assert reach.told(sim, TOMAS) == reach.told(sim, "npc:nobody") == {}


def test_a_healer_asleep_is_told_as_asleep_and_answers_as_one_woken(monkeypatch: pytest.MonkeyPatch) -> None:
    """The playtest: a healer woken at night answered as if at work, since a hurt hero hid that she had been woken."""
    from app.apps.rpg.rules.health import talk

    sim = _sim(_at(SQUARE, NIGHT, (ELARA,)))
    assert _when(sim, ELARA) == " (asleep now, at work 07:00 to 19:00 and 23:00 to 00:00)"
    assert _when(_sim(_at(SQUARE, NOON)), ELARA) == " (at work 07:00 to 19:00 and 23:00 to 00:00)"
    [row] = reach.here_told(sim, [ELARA])
    assert row["now"] == "asleep" and row["service_now"].endswith("asleep")
    assert state_of_mind(sim, ELARA).startswith(WOKEN)
    monkeypatch.setattr(talk, "hurts", lambda *_: "badly cut")
    assert state_of_mind(sim, ELARA) == f"{WOKEN}; hurt: badly cut"


def test_words_said_to_no_one_among_several_ask_whom_they_are_for() -> None:
    """The month in Hollowmere: a question asked in a crowd was told there was no one there to hear it."""
    simulation = {**_sim(_at(SQUARE, NOON)), "present_npc_state": {"present_npc_ids": [BRAN, ELARA]}}
    said = "I ask who is looking for an escort"
    document = {"simulation_state": simulation, "runtime_state": {"tick": 1}}
    found = resolve_turn(PlannedAction(mechanic="talk", slots=ReadingSlots(topics=("quest:cart",))), document, said)
    assert found is not None and found.refused and found.lines == ["Whom do you say it to?"]
    assert {(row.command, row.action["family"], *row.action["slots"]["topics"]) for row in found.choices} == {
        (said, "talk", "quest:cart")}
    assert [row.action["target_id"] for row in found.choices] == [BRAN, ELARA]


def test_a_talk_stands_where_it_is_held() -> None:
    """The playtest: a companion on open docks spoke as if in a room."""
    outside, inside = _sim(_at(SQUARE, NOON, (TOMAS,))), _sim(_at(FLAGON, NOON, (TOMAS,)))
    assert reach.standing_in(outside) == {"place": "Market Square", "under_a_roof": False}
    assert reach.standing_in(inside)["under_a_roof"] is True and reach.standing_in({}) == {}
    scene = scene_context(outside, {}, TOMAS)
    assert scene["where_they_talk"]["under_a_roof"] is False
    assert scene["people_here"][0]["name"] == "Tomas" and scene["people_here"][0]["now"] == "awake"


# -- what is still open between them -----------------------------------------------------------------------------


def _quest(**step: Any) -> dict[str, Any]:
    sim = _sim(_at(present=(TOMAS,)))
    sim["quest_state"] = {"quests": [{"quest_id": "q", "title": "The Ledger", "status": "active",
                                      "steps": [{"id": "s1", "summary": "Get Tomas to name the thief", **step}]}]}
    return sim


def test_an_ending_that_needs_more_of_them_is_said_to_be_open() -> None:
    gated = _quest(all_of=[{"talk": TOMAS, "about": ["ledger"]}], needs="information")
    [row] = reach.not_settled(gated, TOMAS, ())
    assert (row["quest"], row["still_to_do"]) == ("The Ledger", "Get Tomas to name the thief")
    assert row["their_part"].startswith("they have not agreed")
    [free] = reach.not_settled(_quest(all_of=[{"talk": TOMAS}]), TOMAS, ())
    assert "their_part" not in free  # open, and nothing of theirs is held back


def test_what_this_line_settles_and_what_is_another_s_is_not_told() -> None:
    gated = _quest(all_of=[{"talk": TOMAS, "about": ["ledger"]}], needs="information")
    assert reach.not_settled(gated, TOMAS, ("The Ledger",)) == ()
    assert reach.not_settled(gated, ALDRIC, ()) == ()
    gated["quest_state"]["quests"][0]["status"] = "completed"
    assert reach.not_settled(gated, TOMAS, ()) == ()

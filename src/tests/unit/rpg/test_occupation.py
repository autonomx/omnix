"""Work and free hours (undertakings.md, section 3): marks on steps, real days for the shipped worlds (Q-707),
``work_of``, ``role_of``, the record of work taken since (``jobs``, ``WorkChanged``) and ``routines.days_of``."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.genesis.worlds.world_play_sections import NpcRoutine
from app.apps.rpg.rules import occupation, routines
from app.apps.rpg.rules.population import marked_day
from tests.unit.rpg.test_story_quests import _document, _sim

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"
SHIPPED = {"aurelia": BUNDLES / "aurelia-echoes-beyond-the-gate" / "play-sections.json",
           "vesper": BUNDLES / "vesper-9-city-of-borrowed-minds" / "play-sections.json",
           "starter": BUNDLES / "the-market-road" / "world.source.json"}
HOUR = 60


def _routines(path: Path) -> list[NpcRoutine]:
    def find(node):
        if isinstance(node, dict):
            if isinstance(node.get("routines"), list):
                return node["routines"]
            return next((found for value in node.values() if (found := find(value)) is not None), None)
        return None

    return [NpcRoutine.model_validate(row) for row in find(json.loads(path.read_text(encoding="utf-8")))]


@pytest.mark.parametrize("world", sorted(SHIPPED))
def test_every_shipped_person_has_a_real_marked_day(world: str) -> None:
    # Q-707: no day of one step, every step marked, and some free waking hour in every day (Bran, Orik and Captain
    # Rhea had none).
    for routine in _routines(SHIPPED[world]):
        steps = routine.schedule
        assert len(steps) >= 2, routine.npc_id
        assert all(step.kind in occupation.KINDS for step in steps), routine.npc_id
        free = [hour for hour in range(24) for step in steps if step.from_hour <= hour < step.to_hour
                and step.state == "awake" and step.kind in ("home", "leisure")]
        assert free, f"{routine.npc_id} has no free hour"


def test_a_step_kind_and_a_job_are_kept_only_when_written() -> None:
    plain = NpcRoutine.model_validate({"npc_id": "a", "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": "x"}]})
    assert "kind" not in plain.model_dump(mode="json")["schedule"][0] and "job" not in plain.model_dump(mode="json")
    written = NpcRoutine.model_validate({"npc_id": "a", "job": {"for": "a"},
                                         "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": "x", "kind": "work"}]})
    assert written.model_dump(mode="json")["job"] == {"for": "a"}
    with pytest.raises(ValueError):
        NpcRoutine.model_validate({"npc_id": "a", "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": "x",
                                                                "kind": "travel"}]})


# A small town of the fixture's world: Elara's stall is her work and her supper isn't (scenario 47).
SQUARE, INN, ROAD = "location:aurelia:starfall-village", "location:aurelia:arrival-grove", "location:aurelia:valecourt"
# People of the fixture's world, standing in for a stallholder, a porter, an older world's smith, a one-step day and
# a second hand at the counter.
ELARA, TOMAS, ORIK, ONE_STEP, HAND = "npc:liora-fen", "npc:orik-stonewake", "npc:seraphine-valecourt", \
    "npc:vael-ardyn", "npc:brindle-gearwing"
LATER = 4 * 24 * HOUR  # a few days on, so nobody is still held in the hero's scene


def _town(**extra) -> dict:
    document = _document()
    world = _sim(document)["world_model"]
    world["routines"] = [
        {"npc_id": ELARA, "schedule": [
            {"from_hour": 0, "to_hour": 7, "location_id": SQUARE, "activity": "asleep above her stall", "state": "asleep",
             "kind": "home"},
            {"from_hour": 7, "to_hour": 19, "location_id": SQUARE, "activity": "selling at her stall", "kind": "work"},
            {"from_hour": 19, "to_hour": 23, "location_id": INN, "activity": "arguing prices over supper",
             "kind": "leisure"},
            {"from_hour": 23, "to_hour": 24, "location_id": SQUARE, "activity": "closing up", "kind": "work"}]},
        {"npc_id": TOMAS, "schedule": [
            {"from_hour": 0, "to_hour": 6, "location_id": SQUARE, "activity": "asleep", "state": "asleep", "kind": "home"},
            {"from_hour": 6, "to_hour": 18, "location_id": SQUARE, "activity": "hauling crates", "kind": "work"},
            {"from_hour": 18, "to_hour": 24, "location_id": SQUARE, "activity": "in the loft", "kind": "home"}],
         **extra.get("tomas", {})},
        {"npc_id": ORIK, "schedule": [  # an older world: nothing marked
            {"from_hour": 0, "to_hour": 6, "location_id": ROAD, "activity": "asleep", "state": "asleep"},
            {"from_hour": 6, "to_hour": 9, "location_id": INN, "activity": "breakfast"},
            {"from_hour": 9, "to_hour": 17, "location_id": ROAD, "activity": "pouring at the forge"},
            {"from_hour": 17, "to_hour": 24, "location_id": INN, "activity": "drinking"}]},
        {"npc_id": ONE_STEP, "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": ROAD,
                                           "activity": "watching the road"}]},
    ]
    world["providers"] = {ELARA: {"provider_id": ELARA, "location_id": SQUARE}}
    return document


def test_work_is_read_from_the_marks() -> None:
    simulation = _sim(_town())
    work = occupation.work_of(simulation, ELARA)
    assert (work.place, work.hours, work.for_, work.guessed, work.source) == (SQUARE, ((7, 19), (23, 24)), ELARA, False,
                                                                              "marked")
    assert work.covers(12) and not work.covers(20)
    assert 19 in occupation.free_hours(simulation, ELARA) and 12 not in occupation.free_hours(simulation, ELARA)
    assert 3 not in occupation.free_hours(simulation, ELARA)  # asleep


def test_whoever_trades_from_a_place_works_for_themselves_and_the_others_there_for_them() -> None:
    simulation = _sim(_town())
    assert occupation.work_of(simulation, TOMAS).for_ == ELARA
    # Both work for Elara at her place: an employer and her hand are workmates
    assert occupation.workmates(simulation, ELARA) == [TOMAS] and occupation.workmates(simulation, TOMAS) == [ELARA]
    own = _sim(_town(tomas={"job": {"for": TOMAS}}))
    assert occupation.work_of(own, TOMAS).for_ == TOMAS  # the world says he works for himself


def test_two_at_one_counter_for_one_employer_are_workmates_whatever_their_shifts() -> None:
    # Scenario 52: two who work one counter on different shifts are workmates.
    document = _town()
    world = _sim(document)["world_model"]
    world["routines"][1]["schedule"] = [
        {"from_hour": 0, "to_hour": 14, "location_id": SQUARE, "activity": "asleep", "state": "asleep", "kind": "home"},
        {"from_hour": 14, "to_hour": 22, "location_id": SQUARE, "activity": "minding the counter", "kind": "work"},
        {"from_hour": 22, "to_hour": 24, "location_id": SQUARE, "activity": "in the loft", "kind": "home"}]
    world["routines"].append({"npc_id": HAND, "schedule": [
        {"from_hour": 0, "to_hour": 6, "location_id": SQUARE, "activity": "asleep", "state": "asleep", "kind": "home"},
        {"from_hour": 6, "to_hour": 14, "location_id": SQUARE, "activity": "minding the counter", "kind": "work"},
        {"from_hour": 14, "to_hour": 24, "location_id": INN, "activity": "about", "kind": "leisure"}]})
    simulation = _sim(document)
    assert occupation.workmates(simulation, TOMAS) == sorted([ELARA, HAND])
    assert occupation.workmates(simulation, HAND) == sorted([ELARA, TOMAS])


def test_a_day_with_no_marks_is_guessed_and_a_guess_makes_no_workmate_or_employer() -> None:
    simulation = _sim(_town())
    work = occupation.work_of(simulation, ORIK)
    assert (work.place, work.hours, work.guessed, work.for_, work.with_) == (ROAD, ((9, 17),), True, "", ())
    whole = occupation.work_of(simulation, ONE_STEP)
    assert (whole.hours, whole.guessed) == (occupation.WHOLE_DAY_WORK, True) or whole.hours == (occupation.WHOLE_DAY_WORK,)
    # Scenario 47: a person with one step a day is free in the evening and nobody's workmate by accident.
    assert occupation.free_hours(simulation, ONE_STEP) == [18, 19, 20]
    assert occupation.workmates(simulation, ONE_STEP) == []


def _stall(document: dict, npc: str = TOMAS, **row) -> dict:
    row = {"what": "stall", "where": INN, "hours": [10, 16], "since": 4, **row}
    return reduce(document, [c.WorkChanged(npc_id=npc, row=row)])[0]


def test_a_new_job_takes_the_old_works_hours_away_and_empty_hours_are_at_home() -> None:
    simulation = _sim(_stall(_town()))
    day = routines.days_of(simulation)[TOMAS]
    at = {hour: next(step for step in day if routines._covers(step, hour + 0.5)) for hour in range(24)}
    assert at[12]["location_id"] == INN and at[12]["kind"] == "work"
    assert at[8]["location_id"] == routines.HOME and at[17]["location_id"] == routines.HOME  # not the old work
    assert at[3]["state"] == "asleep" and at[20]["location_id"] == SQUARE  # sleep and the evening stay
    where = routines.whereabouts(simulation, LATER + 8 * HOUR, since=LATER)
    assert where[TOMAS].location_id == ""  # at home, which is no place: never their old workplace
    assert routines.whereabouts(simulation, LATER + 12 * HOUR, since=LATER)[TOMAS].location_id == INN
    work = occupation.work_of(simulation, TOMAS)
    assert (work.place, work.hours, work.for_, work.source) == (INN, ((10, 16),), TOMAS, "job")
    assert occupation.role_of(simulation, TOMAS) == "stallkeeper"


def test_new_hours_never_take_sleep() -> None:
    simulation = _sim(_stall(_town(), hours=[4, 12]))
    day = routines.days_of(simulation)[TOMAS]
    assert next(step for step in day if routines._covers(step, 4.5))["state"] == "asleep"
    assert next(step for step in day if routines._covers(step, 7.5))["location_id"] == INN


def test_a_guessed_work_step_is_the_one_a_row_takes_out() -> None:
    simulation = _sim(_stall(_town(), npc=ORIK, hours=[10, 16], replaces=[9, 17]))
    day = routines.days_of(simulation)[ORIK]
    at = {hour: next(step for step in day if routines._covers(step, hour + 0.5)) for hour in range(24)}
    assert at[9]["location_id"] == routines.HOME and at[12]["location_id"] == INN and at[7]["location_id"] == INN
    assert at[7]["activity"] == "breakfast"  # the rest of the written day stands


def test_out_of_work_spends_the_work_hours_at_home() -> None:
    simulation = _sim(_stall(_town(), npc=ELARA, what="none", where="", hours=[]))
    assert occupation.work_of(simulation, ELARA) is None
    assert routines.whereabouts(simulation, LATER + 12 * HOUR, since=LATER)[ELARA].location_id == ""
    assert occupation.role_of(simulation, ELARA) == ""


def test_the_record_of_work_refuses_what_it_cant_hold() -> None:
    document = _town()
    for row in ({"what": "baker", "where": INN, "hours": [8, 9]}, {"what": "stall", "where": INN, "hours": [8]},
                {"what": "stall", "where": "", "hours": [8, 9]},
                {"what": "stall", "where": INN, "hours": [8, 9], "left": [{"where": SQUARE, "how": "coldly"}]}):
        with pytest.raises(ChangeRejected):
            reduce(document, [c.WorkChanged(npc_id=TOMAS, row=row)])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.WorkChanged(npc_id="npc:nobody", row={"what": "stall", "where": INN, "hours": [8, 9]})])
    ended = reduce(_stall(document), [c.WorkChanged(npc_id=TOMAS, row=None)])[0]
    assert _sim(ended)["jobs"] == {} and occupation.work_of(_sim(ended), TOMAS).place == SQUARE


def test_shops_hours_and_a_report_due_follow_the_new_day() -> None:
    from app.apps.rpg.rules.crime import notice

    simulation = _sim(_stall(_town()))
    morning = 4 * 24 * HOUR + 7 * HOUR
    assert notice.next_step_minute(simulation, TOMAS, morning) == 4 * 24 * HOUR + 10 * HOUR  # the new hours begin


def test_a_made_persons_day_keeps_its_work_home_and_sleep() -> None:
    day = marked_day([{"from_hour": 0, "to_hour": 6, "where": "home", "doing": "at home"},
                      {"from_hour": 6, "to_hour": 18, "where": "p:stall", "doing": "selling"},
                      {"from_hour": 18, "to_hour": 21, "where": "p:inn", "doing": "drinking"},
                      {"from_hour": 21, "to_hour": 24, "where": "home", "doing": "at home"}], "p:stall")
    assert [(step["from_hour"], step["to_hour"], step["kind"], step["state"]) for step in day] == [
        (22, 6, "home", "asleep"), (6, 18, "work", "awake"), (18, 21, "leisure", "awake"), (21, 22, "home", "awake")]
    late_out = marked_day([{"from_hour": 12, "to_hour": 16, "where": "square", "doing": "gossiping on the bench"}], "home")
    assert [(step["from_hour"], step["to_hour"]) for step in late_out if step["state"] == "asleep"] == [(22, 6)]
    night_work = marked_day([{"from_hour": 16, "to_hour": 2, "where": "inn", "doing": "pouring"}], "inn")  # no night at home
    assert [(step["from_hour"], step["to_hour"]) for step in night_work if step["state"] == "asleep"] == [(8, 16)]
    at_home = marked_day([{"from_hour": 0, "to_hour": 24, "where": "home", "doing": "at home"}], "home")
    assert [(step["from_hour"], step["to_hour"], step["kind"], step["state"]) for step in at_home] == [
        (22, 6, "home", "asleep"), (6, 22, "home", "awake")]
    # The Hollowmere playtest: a lodging-house keeper went home at two, and no traveller could take her bed.
    keeper = marked_day([{"from_hour": 6, "to_hour": 14, "where": "town", "doing": "letting beds"}], "town", lets_beds=True)
    assert [(step["from_hour"], step["to_hour"], step["activity"]) for step in keeper] == [
        (22, 6, "asleep"), (6, 14, "letting beds"), (14, 16, "at home"), (16, 22, "letting beds")]
    # The Vesper-9 playthrough: an old man at home all day was "sleeping" awake from midnight and asleep from four.
    written = marked_day([{"from_hour": 0, "to_hour": 24, "where": "home", "doing": "sleeping"}], "home")
    assert [(step["activity"], step["state"]) for step in written] == [("asleep", "asleep"), ("at home", "awake")]


def test_role_of_answers_for_work_and_the_world_role_is_never_written() -> None:
    document = _stall(_town())
    before = copy.deepcopy(_sim(_town())["world_model"]["npcs"][TOMAS])
    assert _sim(document)["world_model"]["npcs"][TOMAS] == before
    assert occupation.role_of(_sim(_town()), TOMAS) == before.get("role", "")


@pytest.mark.parametrize("change", [lambda document: document, _stall])
def test_one_persons_day_and_workplace_are_those_of_everybodys(change) -> None:
    """The Hollowmere playtest: a campaign page made every townsperson's day eleven thousand times to learn who heals
    here. One person's day is read alone, and where they work without asking whom it is for or with whom."""
    simulation = _sim(change(_town()))
    world = simulation["world_model"]
    days = routines.written_days(world)
    assert days and routines.written_day(world, "nobody") == [] == routines.written_day(world, "")
    for npc_id in world["npcs"]:
        assert routines.written_day(world, npc_id) == days.get(npc_id, [])
        work = occupation.work_of(simulation, npc_id)
        assert occupation.workplace_of(simulation, npc_id) == (work.place if work and not work.guessed else "")
    twice = {**world, "routines": [*world["routines"], {"npc_id": TOMAS, "schedule": []}]}
    assert routines.written_day(twice, TOMAS) == routines.written_days(twice)[TOMAS] == []

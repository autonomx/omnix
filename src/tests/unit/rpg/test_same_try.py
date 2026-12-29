"""What a check teaches, and which tries are the same one again (docs/rpg/design/perks-and-styles.md, 3.3; its
scenarios 4 and 5)."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce, tries_book as tries
from app.apps.rpg.rules import checks, forecast
from app.apps.rpg.rules.dialogue import disposition
from app.apps.rpg.session.turn.acts import trying

from . import test_power_workings as workings_world
from .test_real_people import DEPOT, PELL, TAMSIN, TRACE, _simulation
from .test_weather_seasons import _campaign as _moor

BROTHER = "fact:brother"
GATE = "fact:gate"
FACT_GATE, FACT_BROTHER = f"fact:{GATE}", f"fact:{BROTHER}"


def _document(simulation: dict[str, Any] | None = None) -> dict[str, Any]:
    simulation = _simulation() if simulation is None else simulation
    player = simulation["player_state"]
    player["progression"] = {"xp": 0, "level": 1}
    player["skills"] = {
        "persuasion": {"level": 1, "xp": 0, "attribute": "charisma", "role": "check", "checks": ["persuade"]},
        "survival": {"level": 1, "xp": 0, "attribute": "wisdom", "role": "check", "checks": ["notice"]}}
    return {"simulation_state": simulation, "runtime_state": {}, "state": {}}


def _rolled(document: dict[str, Any], want: str, *, kind: str = "persuade", target: str = PELL,
            **more: Any) -> checks.CheckOutcome:
    """The check for the first turn whose band is the one wanted."""
    for turn in range(600):
        outcome = checks.check(document["simulation_state"], kind, target, turn_key=str(turn), **more)
        if outcome.band == want:
            return outcome
    raise AssertionError(f"no roll came to {want}")


def _practice(changes: Any) -> int:
    """Where the changes leave a bar that stood at nothing."""
    return next((change.xp for change in reversed(list(changes)) if isinstance(change, c.SkillProgressed)), 0)


def _paid(outcome: checks.CheckOutcome) -> tuple[int, int]:
    """The practice and the experience it gave."""
    return _practice(outcome.changes), sum(
        change.amount for change in outcome.changes if isinstance(change, c.ExperienceGained))


def _edge(outcome: checks.CheckOutcome) -> str:
    return "worse" if outcome.record.get("edge") == "disadvantage" else ""


def _unpractised(document: dict[str, Any]) -> dict[str, Any]:
    fresh = copy.deepcopy(document)
    for row in fresh["simulation_state"]["player_state"]["skills"].values():
        row["xp"] = 0
    return fresh


# -- what a first try teaches (scenario 4) ---------------------------------------------------------------------------
@pytest.mark.parametrize(("band", "worth", "practice"), [
    ("strong", 13, 10), ("success", 16, 15), ("cost", 16, 7), ("failure", 16, 7), ("failure", 13, 5),
    ("cost", 10, 2), ("failure", 10, 0), ("failure", 12, 0)])
def test_a_try_teaches_by_its_difficulty_and_its_band(band: str, worth: int, practice: int) -> None:
    assert checks.taught(band, worth) == practice


def test_a_hard_try_that_fails_teaches_half_and_gives_no_experience() -> None:
    document = _document()
    practice, experience = _paid(_rolled(document, "success", difficulty=16))
    assert practice == 15 and experience > 0
    assert _paid(_rolled(document, "failure", difficulty=16)) == (7, 0)
    assert _paid(_rolled(document, "failure", difficulty=10)) == (0, 0)


# -- the same try again (scenario 5) ----------------------------------------------------------------------------------
def test_the_same_success_twice_teaches_once() -> None:
    document = _document()
    first = _rolled(document, "success", difficulty=13, about=FACT_GATE)
    after = _unpractised(reduce(document, first.changes)[0])
    second = _rolled(after, "success", difficulty=13, about=FACT_GATE)
    assert _paid(first)[0] == 10 and _paid(second) == (0, 0)
    assert "worse" in _edge(second) and "worse" not in _edge(first)
    other = _rolled(after, "success", difficulty=13, about=FACT_BROTHER)
    assert _paid(other)[0] == 10 and "worse" not in _edge(other)
    later = copy.deepcopy(after)
    later["simulation_state"]["tick"] += tries.WINDOW_TICKS + 1
    assert _paid(_rolled(later, "success", difficulty=13, about=FACT_GATE))[0] == 10


STEP_GATE = tries.about("quest:gate|ask|0")
SENT_BY_FACT = tries.claimed("sent_by", GATE, asks=True)
SENT_BY_STEP = tries.claimed("sent_by", "quest:gate|ask|0", asks=True)


@pytest.mark.parametrize(("earlier", "new", "same"), [
    (FACT_GATE, FACT_BROTHER, False), (FACT_GATE, FACT_GATE, True), ("", FACT_GATE, True), (FACT_GATE, "", True),
    (STEP_GATE, FACT_GATE, True), (FACT_GATE, STEP_GATE, True), (STEP_GATE, tries.about("quest:gate|meet|0"), False),
    (tries.JOIN, FACT_GATE, False), (STEP_GATE, tries.JOIN, False), (tries.JOIN, tries.JOIN, True),
    (tries.JOIN, "", True), (FACT_GATE, tries.claimed("belong", "loc:hall"), True),
    (tries.claimed("belong", "loc:hall"), tries.claimed("belong", "loc:keep"), False),
    (tries.claimed("belong", "loc:hall"), tries.claimed("not_me", "act:1"), True),
    (SENT_BY_FACT, SENT_BY_STEP, True), (SENT_BY_FACT, tries.claimed("sent_by", BROTHER, asks=True), False),
    (SENT_BY_FACT, SENT_BY_FACT, True), (SENT_BY_FACT, tries.JOIN, False)])
def test_two_names_are_two_requests_only_of_one_sort(earlier: str, new: str, same: bool) -> None:
    assert tries.same_matter(earlier, new) is same


def test_only_talk_is_about_something() -> None:
    document = _document()
    row = c.CheckResolved(kind="haggle", target_id=PELL, natural=3, total=5, difficulty=13, band="failure",
                          location_id="loc:market", about=FACT_GATE)
    simulation = reduce(document, [row])[0]["simulation_state"]
    assert checks.retried(simulation, "haggle", PELL, "loc:market", about=FACT_BROTHER) == 1
    row = row.model_copy(update={"kind": "persuade"})
    simulation = reduce(document, [row])[0]["simulation_state"]
    assert checks.retried(simulation, "persuade", PELL, "loc:market", about=FACT_BROTHER) == 0
    assert checks.retried(simulation, "persuade", TAMSIN, "loc:market", about=FACT_GATE) == 0
    assert checks.retried(simulation, "persuade", PELL, "loc:elsewhere", about=FACT_GATE) == 0


# -- what the line is about, as the check's one subject is read --------------------------------------------------------
def _knowing() -> dict[str, Any]:
    simulation = _simulation()
    simulation["world_model"]["knowledge"][0]["facts"] += [
        {"fact_id": BROTHER, "text": "His brother drowned.", "shares": "freely", "topics": [BROTHER]},
        {"fact_id": GATE, "text": "The gate is barred at dusk.", "shares": "never", "topics": [GATE]}]
    return simulation


def test_a_check_is_about_the_one_thing_of_theirs_it_names_an_ask_or_not() -> None:
    simulation = _knowing()

    def about(*topics: str, step: str = "", who: str = PELL, kind: str = "persuade") -> str:
        return disposition.aim(simulation, kind, who, topics=topics, step=step).about

    assert about(DEPOT) == f"fact:{DEPOT}"  # an ask it would make
    assert about(BROTHER) == FACT_BROTHER  # given freely
    assert about(GATE) == FACT_GATE  # refused
    assert about(BROTHER, GATE) == "" and about() == "" and about("fact:unheard-of") == ""
    assert about(who=TAMSIN, step=TRACE) == f"step:{TRACE}"
    assert about(step=TRACE) == ""  # a step, and not theirs
    assert about("recruit") == tries.JOIN


def test_an_unnamed_line_taken_for_their_one_open_ask_is_about_it() -> None:
    from app.apps.rpg.rules.dialogue import asks

    from .test_real_people import _apply
    from app.apps.rpg.rules.dialogue.plan import build_plan, plan_changes

    simulation = _knowing()
    asked = _apply(simulation, plan_changes(build_plan(simulation, PELL, "And the depot?", topics=(DEPOT,), revision=1)))
    assert len(asks.payable_asks(asked, PELL)) == 1
    aimed = disposition.aim(asked, "persuade", PELL)
    assert aimed.subject == DEPOT and aimed.about == f"fact:{DEPOT}"
    assert disposition.aim(asked, "persuade", PELL, topics=(BROTHER,)).about == FACT_BROTHER


# -- the list that is kept --------------------------------------------------------------------------------------------
def test_the_list_keeps_two_hours_and_never_fewer_than_twenty() -> None:
    rows: list[dict[str, Any]] = []
    for tick in range(30):
        rows = tries.kept(rows, {"tick": tick, "n": tick})
    assert [row["n"] for row in rows] == list(range(10, 30))
    for number in range(35):  # all in one hour
        rows = tries.kept(rows, {"tick": 30, "n": 100 + number})
    assert len(rows) == 12 + 35 and rows[0]["n"] == 18  # the ticks 18 to 29 are within two hours
    for number in range(40):
        rows = tries.kept(rows, {"tick": 30, "n": 200 + number})
    assert len(rows) == tries.MOST and rows[-1]["n"] == 239


def test_a_list_full_of_recent_checks_makes_every_try_a_later_repeat() -> None:
    document = _document()
    row = {"kind": "sneak", "target_id": "", "location_id": "loc:market", "tick": 10, "band": "success"}
    document["simulation_state"]["checks"] = {"last": row, "history": [dict(row) for _ in range(tries.MOST)]}
    simulation = document["simulation_state"]
    assert checks.retried(simulation, "persuade", PELL, "loc:market") == 2
    assert _paid(_rolled(document, "success", difficulty=13)) == (0, 0)
    simulation["checks"]["history"][0]["tick"] = -5
    assert checks.retried(simulation, "persuade", PELL, "loc:market") == 0


def test_a_row_without_a_name_keeps_the_shape_it_had() -> None:
    row = c.CheckResolved(kind="persuade", target_id=PELL, natural=3, total=5, difficulty=13, band="failure")
    named = row.model_copy(update={"about": FACT_GATE})
    assert "about" not in reduce(_document(), [row])[0]["simulation_state"]["checks"]["last"]
    assert reduce(_document(), [named])[0]["simulation_state"]["checks"]["last"]["about"] == FACT_GATE


# -- the sky and a working -------------------------------------------------------------------------------------------
def test_the_sky_read_twice_before_one_front_pays_once_and_answers_both_times() -> None:
    places = {"place:moor": {"name": "The moor", "region_id": "region:moor", "environment": {"exposure": "outdoor"}},
              "place:tor": {"name": "The tor", "region_id": "region:moor", "environment": {"exposure": "outdoor"}}}
    for seed in range(40):
        simulation = _moor(places=places)
        simulation["environment"]["environment_seed"] = seed
        simulation["rng_seed"] = seed
        document = _document(simulation)
        first = forecast.forecast(simulation)
        if first.changes[0].band == "success":
            break
    assert _practice(first.changes) == forecast.PRACTICE
    after = reduce(document, first.changes)[0]
    after["simulation_state"]["player_state"]["location_id"] = "place:tor"
    second = forecast.forecast(after["simulation_state"])
    assert second.lines[0] == first.lines[0]
    assert [change.kind for change in second.changes if isinstance(change, c.CheckResolved)] == ["forecast"]
    assert not [change for change in second.changes if isinstance(change, c.SkillProgressed)]


def test_a_working_repeated_teaches_nothing_and_costs_what_it_costs() -> None:
    document = workings_world._wild()
    ability = workings_world._working(requires_skill={"skill_id": "arcana", "min_level": 0})
    document["simulation_state"]["player_state"]["skills"] = {"arcana": {"level": 1, "xp": 0, "attribute": "intelligence"}}
    from app.apps.rpg.rules.powers import workings

    work, _ = workings.begin(document, ability, "")
    turn = next(str(turn) for turn in range(400) if workings.finish(
        document, ability, work, turn_key=str(turn), who=()).band == "success")
    first = workings.finish(document, ability, work, turn_key=turn, who=())
    assert len([change for change in first.changes if isinstance(change, c.SkillProgressed)]) == 2  # the roll, the use
    taught = [change.xp for change in first.changes if isinstance(change, c.SkillProgressed)]
    assert taught[1] == taught[0] + 5 > 5  # one on top of the other
    for again_turn in range(400):
        again = workings.finish(document, ability, work, turn_key=str(again_turn), who=(), again=1)
        if again.band == "success":
            break
    assert not [change for change in again.changes if isinstance(change, (c.SkillProgressed, c.ExperienceGained))]
    paid = [[change for change in done.changes if isinstance(change, (c.ResourcesChanged, c.ItemRemoved))]
            for done in (first, again)]
    assert paid[0] == paid[1] and paid[0]


def test_a_price_is_talked_down_only_with_somebody_who_names_one() -> None:
    """A haggle with a factor who sold nothing was rolled and won, over goods she never had."""
    simulation = _simulation(silver=10)
    said = trying._asks_no_price(simulation, TAMSIN)
    assert said == "Tamsin Vey has nothing for sale, so there is no price to talk down."
    simulation["world_model"]["providers"] = {
        PELL: {"provider_id": PELL, "provider_name": "Pell Okafor", "location_id": "loc:market",
               "service_kinds": ["shop_goods"]}}
    simulation["world_model"]["offers"] = {PELL: [
        {"offer_id": f"{PELL}:rope", "offer_key": "rope", "provider_id": PELL, "label": "Rope",
         "service_kind": "shop_goods", "price": {"silver": 1}}]}
    assert trying._asks_no_price(simulation, PELL) == ""
    assert trying._asks_no_price(simulation, TAMSIN).endswith("no price to talk down. Selling here: Pell Okafor.")
    asked = _simulation(quest_steps=[
        {"id": "meet", "summary": "Meet", "all_of": [{"talk": PELL}]},
        {"id": "terms", "summary": "Bring her terms down", "all_of": [{"check": "haggle", "target": TAMSIN}]}])
    assert trying._asks_no_price(asked, TAMSIN) == ""  # a quest asks for it
    assert trying._asks_no_price(asked, PELL)  # of her, not of anybody

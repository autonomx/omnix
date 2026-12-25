"""What can be done about an occupation (docs/rpg/design/politics.md, section 14, *As designed for play*;
improvements-after-vesper-9.md, 7): who is loyal, the jobs and what they add, the ambush with its losses and its
offence, the promise that counts only for a hero who is there, the sovereign's paid weeks, the chance by the Politics
setting, and what the hero is told of it all."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.crime import law
from app.apps.rpg.rules.politics import allegiance, day as P, government, told
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import resistance as X
from app.apps.rpg.rules.politics import war as W
from app.apps.rpg.rules.quest.progress import quest_progress
from tests.unit.rpg.test_politics_day import COUNCIL, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN, _day, _sim
from tests.unit.rpg.test_politics_war import WEEK, _occupied, _war_day
from app.apps.rpg.foundation.state.authorities import law_authority_of, occupier_of

BRYN, MARTA = "npc:bryn", "npc:marta"
RNG = "app.apps.rpg.foundation.core.determinism.rng_for"


def _row(document: dict) -> dict:
    return X.occupations(_sim(document))[_town(document)][1]


def _bands(document: dict) -> int:
    return X.garrison(_sim(document), _row(document))[1]["strength"]


def _held(*, took: int = 1, bands: int | None = None, influence: int = 0, setting: int = 100) -> dict:
    """An occupied town with the hero in it, among two who are loyal."""
    document = _occupied()
    simulation, town = _sim(document), _town(document)
    row = _row(document)
    row.update(took=took, resistance=influence)
    simulation["politics"]["forces"][row["garrison"]]["strength"] = took if bands is None else bands
    simulation["player_state"]["location_id"] = town
    simulation.setdefault("campaign_rules", {}).setdefault("settings", {})["politics"] = {0: "calm", 100: "usual", 150: "turbulent"}[setting]
    for npc in (BRYN, MARTA):
        simulation["world_model"]["npcs"][npc]["location_id"] = town
    return document


def _turn(document: dict, applied: list | None = None, *, present: tuple[str, ...] = (BRYN, MARTA)
          ) -> tuple[dict, list[str]]:
    """The consequences a turn has for the resistance: its quests judged, then its step."""
    lines: list[str] = []
    applied = list(applied or [])
    with patch.object(routines, "present_at", lambda *_args, **_kwargs: list(present)):
        moved, _ = quest_progress(_sim(document), applied, lambda _quest: ([], []))
        document = reduce(document, moved)[0] if moved else document
        changes, lines = X.turn(_sim(document), [*applied, *moved])
    return (reduce(document, changes)[0] if changes else document), lines


def _jobs(document: dict) -> list[dict]:
    return X._jobs(_sim(document))


def _taken(document: dict) -> dict:
    quest = _jobs(document)[-1]
    return reduce(document, [c.QuestStatusChanged(quest_id=quest["quest_id"], status="active")])[0]


def _later(document: dict, days: int = 1) -> dict:
    _sim(document)["environment"]["absolute_minutes"] = routines.clock(_sim(document)) + days * routines.MINUTES_PER_DAY
    return document


def _spoken(npc: str) -> c.DialogueExchanged:
    return c.DialogueExchanged(npc_id=npc)


def _act(document: dict, kind: str, *, won: str = "", present: tuple[str, ...] = (BRYN,)
         ) -> tuple[dict, list[str], tuple, list]:
    """An act of the resistance on offer, done; ``won``: the four checks, ``x`` one that is made."""
    simulation = _sim(document)
    need = next(need for _, _, need in government.offers(simulation, list(present)) if need["kind"] == kind)
    made = iter(won)
    with patch("app.apps.rpg.rules.politics.acts.rolled",
               lambda purpose, label, bonus, **_kwargs: (next(made) == "x", {"label": label})):
        changes, lines, rolls, refused = government.act(simulation, need, turn_key="t1", day=law.today(simulation))
    assert not refused
    return reduce(document, changes)[0], lines, rolls, changes


# -- the sums -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("took", "after"), [
    (1, []), (2, []), (4, [3, 2]), (8, [6, 4, 2]), (10, [7, 4]), (12, [9, 6, 3])])
def test_how_many_ambushes_a_garrison_stands(took: int, after: list[int]) -> None:
    """With the resistance at 30, the bands left after each won ambush until a rising is possible."""
    row, bands, seen = {"took": took, "resistance": 30}, took, []
    while not X.possible(row, bands):
        bands = X.after_ambush(took, bands)
        seen.append(bands)
    assert seen == [*after[:len(seen)]] and seen == after
    assert X.after_ambush(took, 1) == 1  # never the last
    assert not X.possible({**row, "resistance": 29}, 0)


def test_the_chance_by_the_politics_setting() -> None:
    assert X.chance(100, hero=False, paid=0) == 150 and X.chance(100, hero=True, paid=0) == 250
    assert X.chance(100, hero=True, paid=3) == 400
    assert X.chance(150, hero=False, paid=0) == 225 and X.chance(150, hero=True, paid=2) == 525
    assert X.chance(0, hero=False, paid=5) == 0 and X.chance(0, hero=True, paid=0) == 250
    assert X.chance(150, hero=True, paid=50) == 900


# -- the jobs -----------------------------------------------------------------------------------------------------


def test_who_is_loyal() -> None:
    document = _held()
    simulation, town = _sim(document), _town(document)
    assert X.loyal(simulation, town) == [BRYN, MARTA]
    simulation["world_model"]["npcs"][BRYN]["dead"] = True
    assert X.loyal(simulation, town) == [MARTA]
    simulation["politics"]["allegiance"] = {town: {"value": 0}}
    assert allegiance.of(simulation, town)["value"] == 0 and X.loyal(simulation, town) == []


def test_jobs_raise_the_resistance_until_a_weak_garrison_can_be_risen_against() -> None:
    document = _held(influence=10)
    document, lines = _turn(document)
    [quest] = _jobs(document)
    assert quest["status"] == "available" and quest["giver_id"] == BRYN and quest["resistance"]["job"] == X.WORD
    assert lines == ['Captain Bryn asks for your help: "Word for ' + _name(document, MARTA) + '". Speak with '
                     + _name(document, MARTA) + " for Captain Bryn."]
    assert _turn(document)[1] == []  # one at a time
    document = _taken(document)
    document, _ = _turn(document, [_spoken(MARTA)])
    document, lines = _turn(document, [_spoken(BRYN)])
    assert _jobs(document)[0]["status"] == "completed" and _row(document)["resistance"] == 20
    assert any("20 of the 30" in line for line in lines)
    assert _turn(document)[1] == []  # and one a day

    document, _ = _turn(_later(document))
    food = _jobs(document)[-1]
    assert food["resistance"]["job"] == X.FOOD
    document = _taken(document)
    given = c.ItemRemoved(item_id="r1", quantity=1, to_npc=BRYN, definition_id="item:coarse-ration",
                          act="gave")
    _sim(document)["player_state"].setdefault("inventory_state", {}).setdefault("items", []).append(
        {"item_id": "r1", "definition_id": "item:coarse-ration", "qty": 1})
    document, lines = _turn(document, [given])
    assert _row(document)["resistance"] == 30 and any("may rise" in line for line in lines)
    document, lines = _turn(document)
    assert len(lines) == 1 and "asks if you would fight in it" in lines[0] and "It can fail" in lines[0]
    assert _turn(document)[1] == [] and len(_jobs(document)) == 2  # asked once, and no more work


def _name(document: dict, npc: str) -> str:
    return _sim(document)["world_model"]["npcs"][npc]["name"]


def test_a_job_nobody_took_lapses_and_the_other_kind_is_next() -> None:
    document, _ = _turn(_held())
    document, _ = _turn(_later(document))
    assert [quest["status"] for quest in _jobs(document)] == ["expired"]
    document, _ = _turn(document)
    assert [quest["resistance"]["job"] for quest in _jobs(document)] == [X.WORD, X.FOOD]


def test_no_job_without_someone_loyal_or_for_an_officer_of_the_occupier() -> None:
    assert _turn(_held(), present=("npc:tomas",))[1] == []
    document = _held()
    _sim(document)["politics"]["allegiance"] = {_town(document): {"value": -10}}
    assert _turn(document)[1] == []
    assert any("Nobody is left" in line and "no work" in line for line in X.told(_sim(document), _town(document)))
    document = _held()
    office = next(iter(_sim(document)["politics"]["polities"][HAVEN]["offices"].values()))
    office["holder"] = "hero"
    assert _turn(document)[1] == [] and X.acts(_sim(document), [BRYN]) == []


def test_a_job_ends_with_the_occupation() -> None:
    document = _taken(_turn(_held())[0])
    _sim(document)["politics"]["forces"].clear()
    document, _ = _war_day(document, _day(document) + 6)
    document, lines = _turn(document)
    assert _jobs(document)[0]["status"] == "expired" and any("occupied no longer" in line for line in lines)


@pytest.mark.parametrize("captive", [BRYN, MARTA])
def test_a_job_ends_when_somebody_it_needs_is_taken_captive(captive: str) -> None:
    """It would stay open without an end, and no other job is offered beside it."""
    document = _taken(_turn(_held())[0])
    [quest] = _jobs(document)
    assert quest["resistance"]["job"] == X.WORD and quest["giver_id"] == BRYN
    _sim(document)["politics"][X.S.CAPTIVES] = {captive: {"by": HAVEN}}
    document, lines = _turn(document, present=())
    assert [quest["status"] for quest in _jobs(document)] == ["expired"]
    assert any(f"{_name(document, captive)} has been taken captive" in line for line in lines)


# -- the ambush ---------------------------------------------------------------------------------------------------


def _ambushing(**kwargs) -> dict:
    document, _ = _turn(_held(took=12, influence=30, **kwargs))
    [quest] = _jobs(document)
    assert quest["resistance"]["job"] == X.AMBUSH and not X.acts(_sim(document), [BRYN])
    return _taken(document)


def test_a_strong_garrison_stands_in_the_way_until_three_ambushes() -> None:
    document = _held(took=12, influence=30)
    assert any("the garrison stands in the way: 120 soldiers" in line and "needs 50 or fewer" in line
               for line in X.told(_sim(document), _town(document)))
    left = []
    for _ in range(3):
        document = _taken(_turn(document)[0])
        document, lines, rolls, _ = _act(document, "ambush", won="xox" + "x")
        assert len(rolls) == 4
        left.append(_bands(document))
        assert X.acts(_sim(document), [BRYN]) == [] or left[-1] <= 5  # one a day
        document, _ = _turn(document)
        assert _jobs(document)[-1]["status"] == "completed"
        document = _later(document)
    assert left == [9, 6, 3] and X.possible(_row(document), _bands(document))


def test_a_lost_ambush_leaves_the_garrison_and_fails_the_job() -> None:
    document, _, _, changes = _act(_ambushing(), "ambush", won="xoo" + "x")
    assert _bands(document) == 12 and not any(isinstance(change, c.ActCommitted) for change in changes)
    document, lines = _turn(document)
    assert _jobs(document)[-1]["status"] == "failed" and any("has failed" in line for line in lines)


def test_an_ambush_that_is_seen_is_sabotage_under_the_occupiers_law() -> None:
    document = _ambushing()
    town = _town(document)  # the occupier's watch, as ``war._occupy`` puts it over a town that had one of its own
    _sim(document)["politics"].setdefault("watch_overlay", {})[town] = {
        "location_id": town, "group_id": HAVEN, "npc_ids": [], "occupied_by": HAVEN}
    with patch("app.apps.rpg.rules.crime.law.jails", lambda *_args: ["location:market-road:frost-haven"]):
        document, lines, _, changes = _act(document, "ambush", won="xxx" + "o")
    [offence] = [change for change in changes if isinstance(change, c.ActCommitted)]
    assert offence.kind == "sabotage" and offence.law_id == f"{law.FACTION}{HAVEN}"
    assert law_authority_of(_sim(document), town) == HAVEN
    assert _bands(document) == 9 and "You were seen at it." in lines


# -- the rising ---------------------------------------------------------------------------------------------------


def _rises(document: dict, die: int, *, hero_at: str | None = None) -> tuple[dict, list]:
    """The close of the week, with every die of the war at ``die`` in 1,000."""
    day = law.today(_sim(document))
    with patch(RNG) as rng:
        rng.return_value.randrange.return_value = die
        changes, events = W.day(_sim(document), day=day, week=WEEK, week_end=True, hero_at=hero_at)
    return reduce(document, changes)[0], events


def _promised(**kwargs) -> dict:
    document, lines, _, _ = _act(_held(influence=40, **kwargs), "promise")
    assert "it can still fail" in lines[0] and not X.acts(_sim(document), [BRYN])
    return document


@pytest.mark.parametrize("setting", [0, 100])
def test_the_heros_word_counts_when_they_are_there(setting: int) -> None:
    document = _promised(setting=setting)
    town = _town(document)
    risen, events = _rises(document, 200)
    assert {"kind": "liberated", "place": town, "hero": "yes"} in events and not occupier_of(_sim(risen), town)
    failed, events = _rises(document, 250)
    assert {"kind": "rising_failed", "place": town, "by": HAVEN, "hero": "yes"} in events
    assert _row(failed)["resistance"] == 20 and "rising" not in _sim(failed)["politics"]["hero"]
    [line] = P._war_words(_sim(failed), events)
    assert "the rising is put down" in line and "You were in it" in line


@pytest.mark.parametrize("away", ["left", "road"])
def test_the_heros_word_counts_for_nothing_when_they_have_left(away: str) -> None:
    document = _promised()
    town = _town(document)
    if away == "left":
        _sim(document)["player_state"]["location_id"] = "location:market-road:market-square"
    gone, events = _rises(document, 200, hero_at="" if away == "road" else None)
    assert [event["kind"] for event in events] == ["rising_missed", "rising_failed"] and "hero" not in events[1]
    assert occupier_of(_sim(gone), town) == HAVEN and "rising" not in _sim(gone)["politics"]["hero"]
    assert P._war_words(_sim(gone), events, on_road=away == "road")[0].startswith("The night you promised to ")


def test_calm_rolls_no_rising_without_the_hero() -> None:
    document, events = _rises(_held(influence=40, setting=0), 0)
    assert events == [] and _row(document)["resistance"] == 40


def test_a_word_given_for_one_town_is_not_asked_for_in_another() -> None:
    """The build's review: the second town's question took the place of the first promise, and the first rising was
    then missed by nobody and said by nobody."""
    document = _held(influence=40)
    town, other = _town(document), "location:market-road:old-mill"
    [war_id] = _sim(document)["politics"]["wars"]
    held = _sim(document)["politics"]["wars"][war_id]["occupied"]
    held[other] = dict(held[town])
    given = {"place": other, "week": law.today(_sim(document)) // WEEK, "day": 0, "to": MARTA, "promised": True}
    _sim(document)["politics"].setdefault("hero", {})["rising"] = dict(given)
    assert X.acts(_sim(document), [BRYN]) == []
    document, lines = _turn(document)
    assert lines == [] and _sim(document)["politics"]["hero"]["rising"] == given
    del _sim(document)["politics"]["wars"][war_id]["occupied"][other]  # freed since: the word binds nobody
    assert X.acts(_sim(document), [BRYN])
    document, lines = _turn(document)
    assert "asks if you would fight in it" in lines[0] and _sim(document)["politics"]["hero"]["rising"]["place"] == town


def test_a_promise_for_a_town_freed_since_says_nothing_of_a_rising() -> None:
    document = _promised()
    [war_id] = _sim(document)["politics"]["wars"]
    del _sim(document)["politics"]["wars"][war_id]["occupied"][_town(document)]
    after, events = _rises(document, 200)
    assert not [event for event in events if event["kind"].startswith("rising")]
    assert "rising" not in _sim(after)["politics"]["hero"]


def test_a_promised_rising_that_is_no_longer_possible_is_off() -> None:
    document = _promised()
    _row(document)["resistance"] = 20
    _, events = _rises(document, 0)
    assert events == [{"kind": "rising_off", "place": _town(document)}]


def test_the_sovereign_pays_a_week_at_a_time_while_its_treasury_can() -> None:
    document = _held(influence=0)
    simulation, town = _sim(document), _town(document)
    upkeep, treasury = W._band_upkeep(simulation) * WEEK, A.treasury_of_polity(COUNCIL)

    def hold(amount: int) -> None:
        book = simulation["world_economy"]
        simulation["world_economy"] = coin_book.transfer(book, coin_book.WORLD_START, treasury,
                                                         amount - coin_book.cash_of(book, treasury))

    hold(5 * upkeep - 1)
    assert X.payments(simulation, [town], day=9, upkeep=upkeep) == {}
    hold(5 * upkeep)
    day = law.today(simulation)
    document, _ = _rises(document, 999)
    owed = _sim(document)["politics"]["obligations"][f"resist:{town}"]
    assert (owed["payer"], owed["payee"], owed["amount"], owed["day"]) == (
        treasury, coin_book.households_of(town), upkeep, day + 1)

    _sim(document)["world_economy"]["ledger"].setdefault("obligations", {})[f"{day + 1}:resist:{town}"] = {
        "day": day + 1, "id": f"resist:{town}", "result": "paid"}
    document, _ = _war_day(document, day + 1)
    assert _row(document)["paid"] == 1 and f"resist:{town}" not in _sim(document)["politics"]["obligations"]
    _row(document)["resistance"] = 40
    document, events = _rises(document, 200)  # 15% and 5% for the week: not yet at 20%
    assert events[0]["kind"] == "rising_failed" and "paid" not in _row(document)


# -- what the hero is told ----------------------------------------------------------------------------------------


def test_what_is_asked_about_the_occupation_reaches_the_rule() -> None:
    for line in ("What can I do about the occupation?", "Is there any resistance here?",
                 "How could I weaken the garrison?", "Can we throw out the occupiers?"):
        assert told.asked_of_rule(line) and told.topic_of(line) == "war", line
    for line in ("What is your occupation?", "Is this room occupied?", "Where is the garrison?",
                 "What is my resistance to poison?", "Is the sun rising?"):
        assert not told.asked_of_rule(line), line
    document = _held()
    lines = told.war_told(_sim(document))
    assert any("too weak to rise: it stands at 0 of the 30" in line for line in lines)
    assert any("Captain Bryn is still loyal" in line for line in lines)
    assert lines[-1].endswith("or with a peace.")

"""Playthrough: what the hero can do about an occupation (docs/rpg/design/politics.md, section 14, *As designed for
play*; improvements-after-vesper-9.md, 7). Starfall Village is held in a war, once by a garrison worn down to a few bands
and once by the twelve that took it, and each is played as whole turns: the jobs, the ambushes, the promise, and the
night the week is rolled. The dice of the rising and of the ambushes are the test's; the chance itself has tests of its
own (``test_politics_resistance``)."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

GROVE, VILLAGE = "location:aurelia:arrival-grove", "location:aurelia:starfall-village"
CROWN, MARCHES = "faction:meridian-crown", "faction:free-marches"
ORIK = "npc:orik-stonewake"
# no needs and no meetings: a week in the village is a week, and only the occupation acts
CALM = {"hunger": "off", "thirst": "off", "fatigue": "off", "going_without": "off", "road_encounters": "off",
        "camp_encounters": "off", "others_fights": "off", "traveller_encounters": "off", "situation_encounters": "off",
        "special_encounters": "off"}


def _occupied(play, *, took: int, bands: int, resistance: int) -> None:
    """The village taken by the Crown's levy, as the war's own day takes it, with the garrison and the resistance the
    test asks for."""
    from app.apps.rpg.foundation.state.changes import WarMoved
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.crime import law
    from app.apps.rpg.rules.politics import resistance as X
    from app.apps.rpg.rules.politics import war as W
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    rules = simulation["campaign_rules"]
    rules["settings"] = {**(rules.get("settings") or {}), **CALM}
    day = law.today(simulation)
    session = reduce(session, W.declared(simulation, CROWN, MARCHES, "ambition", day))[0]
    forces = session["simulation_state"]["politics"]["forces"]
    [theirs] = [name for name, row in forces.items() if row["polity"] == MARCHES]
    [levy] = [name for name, row in forces.items() if row["polity"] == CROWN]
    session = reduce(session, [WarMoved(polity_id=MARCHES, day=day, forces={theirs: None},
                                        obligations_ended=[f"upkeep:{theirs}"])])[0]
    simulation = session["simulation_state"]
    simulation["politics"]["forces"][levy].update(at=VILLAGE, ready=0, strength=took)
    simulation["world_economy"].setdefault("counters", {}).setdefault(VILLAGE, {})["shortage"] = {"food": 9}
    session = reduce(session, W.day(simulation, day=day, week=7, week_end=False)[0])[0]
    simulation = session["simulation_state"]
    simulation["world_economy"]["counters"][VILLAGE].pop("shortage", None)
    simulation["politics"]["forces"][levy]["strength"] = bands
    row = X.occupations(simulation)[VILLAGE][1]
    assert row["took"] == took and row["garrison"] == levy
    row["resistance"] = resistance
    save_session(session, compact=False)


def _dice(monkeypatch, *, rising: int, ambush: str = "") -> None:
    """The rising's die, and the ambushes' checks in order (``x`` for one that is made), four to an ambush."""
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.politics import acts
    from app.apps.rpg.rules.politics import war as W

    rolled, seeded, made = acts.rolled, W._rng, iter(ambush)

    class Fixed:
        def randrange(self, _most: int) -> int:
            return rising

    def check(purpose, label, bonus, against=acts.AGAINST, **more):
        if not purpose.startswith("war:ambush:"):
            return rolled(purpose, label, bonus, against, **more)
        won = next(made) == "x"
        return won, die(label, 20 if won else 1, bonus=bonus, against=against, result="success" if won else "failure",
                        chosen=more.get("chosen", True))

    monkeypatch.setattr(acts, "rolled", check)
    monkeypatch.setattr(W, "_rng", lambda simulation, day, purpose, subject:
                        Fixed() if purpose == "war:rising" else seeded(simulation, day, purpose, subject))


def _row(play) -> dict:
    from app.apps.rpg.rules.politics import resistance as X

    return X.occupations(play.simulation())[VILLAGE][1]


def _bands(play) -> int:
    return play.simulation()["politics"]["forces"][_row(play)["garrison"]]["strength"]


def _jobs(play) -> list[dict]:
    rows = [quest for quest in play.quests().values() if quest.get("source") == "resistance"]
    return sorted(rows, key=lambda quest: quest["offered_at_minute"])


def _today(play) -> int:
    from app.apps.rpg.rules.crime.law import today

    return today(play.simulation())


def _does(play, line: str, **reading) -> str:
    """A line read as the test says, and all the turn told."""
    play.model.reads(line, {"readings": [{"confidence": 1.0, "slots": {}, **reading}]})
    return _told(play, line)


def _told(play, line: str) -> str:
    before = len(play.model.writer_payloads)
    said = str((play.turn(line).get("visible_response") or {}).get("plain_text") or "")
    return f"{said} {play.model.told()}" if len(play.model.writer_payloads) > before else said


def _next_morning(play) -> str:
    """To nine the next day, however often something wakes the hero."""
    day, said = _today(play) + 1, ""
    for _ in range(12):
        if _today(play) >= day:
            break
        said += _does(play, "I let the night go by.", family="wait", slots={"until_hour": 9})
    assert _today(play) == day
    return said


def _to(play, place: str) -> None:
    play.turn("I go to Starfall Village." if place == VILLAGE else "I go to the Arrival Grove.")
    assert play.location() == place


def _name(play, npc: str) -> str:
    return play.simulation()["world_model"]["npcs"][npc]["name"]


def _speaks(play, npc: str) -> str:
    return _told(play, f"Hello, {_name(play, npc)}. How are things here?")


def _raises_it_twice(play) -> str:
    """The two jobs that take the resistance from 10 to 30, a day each: word carried, and food brought. What the second
    is answered with."""
    _told(play, "I look around.")
    [word] = _jobs(play)
    assert word["resistance"]["job"] == "word" and word["status"] == "available"
    play.turn(f"I accept the quest {word['title']}.")
    _speaks(play, word["steps"][0]["all_of"][0]["talk"])
    assert "20 of the 30" in _speaks(play, word["giver_id"]) and _row(play)["resistance"] == 20

    _next_morning(play)
    _told(play, "I look around.")
    food = _jobs(play)[-1]
    assert food["resistance"]["job"] == "food" and food["status"] == "available"
    play.turn(f"I accept the quest {food['title']}.")
    play.turn("I buy a coarse ration.")
    said = _told(play, f"I give the coarse ration to {_name(play, food['giver_id'])}.")
    assert _row(play)["resistance"] == 30, (said, play.inventory(), food)
    return said


def _ambushes(play) -> tuple[str, dict]:
    """The day's ambush taken on and tried: what was told, and its quest."""
    _told(play, "I look around.")
    quest = _jobs(play)[-1]
    assert (quest["resistance"]["job"], quest["status"]) == ("ambush", "available"), quest
    play.turn(f"I accept the quest {quest['title']}.")
    said = _does(play, "I lie in wait for one of their patrols.", family="politics", target_id=f"politics:ambush:{VILLAGE}")
    return said, _jobs(play)[-1]


def _occupier(play) -> str:
    from app.apps.rpg.rules.politics.authority import occupier_of

    return occupier_of(play.simulation(), VILLAGE)


def _week_ends(play) -> str:
    """Morning after morning until the week has been rolled (a week is seven days, the first of them the opening's):
    what was told of its last night."""
    said = ""
    while _today(play) < 7:
        said = _next_morning(play)
    return said


@pytest.mark.parametrize(("die", "rose"), [(149, True), (150, False)])
def test_a_weak_garrison_can_be_risen_against_once_the_jobs_are_done(launch, monkeypatch, die, rose) -> None:
    """Three bands left of the eight that took the village. The hero promises nothing: the chance is 150 in 1,000."""
    play = launch("aurelia")
    _to(play, VILLAGE)
    _occupied(play, took=8, bands=3, resistance=10)
    _dice(monkeypatch, rising=die)
    told = _told(play, "What can I do about the occupation?")
    assert "10 of the 30 it needs" in told and "would have work against the Meridian Crown" in told
    assert "beaten or left, or with a peace" in told  # what else would end it

    said = _raises_it_twice(play)
    assert "Starfall Village may rise" in said and "It can fail" in said
    asked = _told(play, "I look around.")
    assert "asks if you would fight in it" in asked and _row(play)["resistance"] == 30

    night = _week_ends(play)
    if rose:
        assert _occupier(play) == "" and "Starfall Village rises and throws out" in night, night
    else:
        assert _occupier(play) == CROWN and _row(play)["resistance"] == 15 and _bands(play) == 3
        assert "rising" in night or "rose" in night, night


@pytest.mark.parametrize("stays", [True, False])
def test_a_strong_garrison_stands_in_the_way_until_its_patrols_are_broken(launch, monkeypatch, stays) -> None:
    """All twelve bands that took the village. The die of the rising, 200, wins with the hero's hundred in 1,000 and
    not without: a hero who stays is counted, and one who has gone isn't."""
    play = launch("aurelia")
    _to(play, VILLAGE)
    _occupied(play, took=12, bands=12, resistance=10)
    # lost; won, but seen at it; won twice more, unseen
    _dice(monkeypatch, rising=200, ambush="xoox" + "xxoo" + "xxxx" + "oxxx")
    assert "the garrison stands in the way: 120 soldiers, where a rising needs 50 or fewer" in _raises_it_twice(play)

    left = []
    for _ in range(4):
        _next_morning(play)
        said, quest = _ambushes(play)
        left.append((_bands(play), quest["status"]))
        offences = [row["kind"] for row in ((play.simulation().get("law") or {}).get("acts") or {}).values()]
        assert offences == (["sabotage"] if len(left) > 1 else [])  # the second alone was seen
        assert ("You were seen at it." in said) == (len(left) == 2)
    assert left == [(12, "failed"), (9, "completed"), (6, "completed"), (3, "completed")]
    assert "Starfall Village may rise tomorrow night. It can fail." in said

    word = _does(play, "I give my word.", family="politics", target_id=f"politics:promise:{VILLAGE}")
    assert "it can still fail" in word and "your word counts for nothing" in word
    if not stays:
        _to(play, GROVE)
    night = _week_ends(play)
    assert _occupier(play) == ("" if stays else CROWN), night
    assert "rising" not in play.simulation()["politics"]["hero"]  # the promise ends with the week it was for
    if not stays:
        assert _row(play)["resistance"] == 15


def test_with_nobody_loyal_left_there_is_no_work_and_the_game_says_so(launch) -> None:
    from app.apps.rpg.rules.politics import resistance as X
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    _to(play, VILLAGE)
    _occupied(play, took=8, bands=8, resistance=10)
    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    simulation["politics"]["allegiance"] = {VILLAGE: {"value": 0}}
    people = simulation["world_model"]["npcs"]
    people[ORIK]["home_location_id"] = GROVE  # here by day, and no villager
    for npc in X.loyal(simulation, VILLAGE):  # the sovereign's own are loyal whatever the village thinks
        people[npc]["dead"] = True
    assert X.loyal(simulation, VILLAGE) == []
    save_session(session, compact=False)
    told = _told(play, "What can I do about the occupation?")
    assert "Nobody is left in Starfall Village who would work against the Meridian Crown" in told
    assert _jobs(play) == []

"""``organize`` (docs/rpg/design/lives-that-change.md, section 4): three of one settlement press a shared grievance on
their polity, which weighs on that issue at its next sitting."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules.undertakings.kinds import organize, talk
from app.apps.rpg.rules.undertakings.people import never_picked, residents
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _town
from tests.unit.rpg.test_undertakings_finding_out import _steps, _talked
from app.apps.rpg.foundation.state.settlements import settlement_at as settlement_of


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _shorts(document: dict, people: list[str]) -> tuple[dict, list[dict]]:
    rows = [{"id": f"trouble:1:{npc}:short", "who": npc, "kind": "short", "about": "", "sum": 5,
             "cause": {"from": "ordinary"}, "since": 1} for npc in people]
    return reduce(document, [c.TroubleBegan(trouble=row) for row in rows])[0], rows


def test_three_short_of_coin_press_it_together_and_it_weighs_at_the_next_sitting(monkeypatch) -> None:
    monkeypatch.setattr(talk, "talks", _steps)
    document = _governed()
    town = _town(document)
    never = never_picked(_sim(document), lawless=False)  # a councillor doesn't petition the council
    people = sorted(set(residents(_sim(document))[town]) - never)[:3]
    assert organize.means(_sim(document), people[0], town) == []  # nobody shares it
    document, rows = _shorts(document, people)
    simulation = _sim(document)
    assert organize.polity_of(simulation, town) == COUNCIL
    [(issue, joined)] = organize.means(simulation, people[0], town)
    assert (issue, joined) == ("scarcity", people[1:])
    record = organize.begun(simulation, npc_id=people[0], trouble=rows[0], settlement=town, day=2,
                            trade=(issue, joined), undertaking_id="undertaking:2:0")
    assert [(step["who"], step["with"]) for step in record["steps"]] == [(people[0], one) for one in joined]
    changes = organize.settled(simulation, _talked(record), 4)
    [petitioned] = [change for change in changes if isinstance(change, c.OthersPetitioned)]
    assert (petitioned.polity_id, petitioned.issue, petitioned.who) == (COUNCIL, "scarcity", people)
    day = document["runtime_state"]["day_turned"]
    before = I.signals(simulation, COUNCIL, day).get("scarcity", 0)
    after = reduce(document, [c.UndertakingBegan(undertaking=record), *changes])[0]
    assert _sim(after)["politics"]["polities"][COUNCIL]["people_petition"]["issue"] == "scarcity"
    assert organize.means(_sim(after), people[0], town) == []  # one waits already
    assert before < I.MATTER_AT <= before + 30  # three people, half a hero's petition each, bring it to a sitting
    assert I.matter(simulation, COUNCIL, day) == {} and I.matter(_sim(after), COUNCIL, day)["issue"] == "scarcity"
    announced = reduce(after, [c.SittingAnnounced(polity_id=COUNCIL, matter={"issue": "scarcity"})])[0]
    assert "people_petition" not in _sim(announced)["politics"]["polities"][COUNCIL]


def test_a_world_without_a_government_has_nothing_to_press() -> None:
    from tests.unit.rpg.test_occupation import SQUARE
    from tests.unit.rpg.test_undertakings_law import _document

    assert organize.polity_of(_sim(_document()), SQUARE) == ""


def test_a_crowd_of_five_is_noticed_and_word_of_it_goes_round_naming_none(monkeypatch) -> None:
    monkeypatch.setattr(talk, "talks", _steps)
    document = _governed()
    town = _town(document)
    never = never_picked(_sim(document), lawless=False)
    people = sorted(set(residents(_sim(document))[town]) - never)
    if len(people) < organize.CROWD:  # the fixture town is small: bring in two more who share it
        people = sorted(residents(_sim(document))[town])[:organize.CROWD]
        monkeypatch.setattr(organize, "_grieved", lambda _s, _t, _i: people)
    document, rows = _shorts(document, people[:organize.CROWD])
    simulation = _sim(document)
    [(issue, joined)] = organize.means(simulation, people[0], town)
    assert len(joined) == organize.JOINED_MOST
    record = organize.begun(simulation, npc_id=people[0], trouble=rows[0], settlement=town, day=2,
                            trade=(issue, joined), undertaking_id="undertaking:2:0")
    changes = organize.settled(simulation, _talked(record), 4)
    [word] = [change for change in changes if isinstance(change, c.WordMade)]
    assert word.word["text"].startswith("A crowd of 5 pressed") and word.word["subjects"] == []

    from app.apps.rpg.rules.meeting_places import public_places

    assert word.word["told_at"][:1] == public_places(simulation, town)[:1]  # told at a public place in the town
    assert {settlement_of(simulation, place) for place in word.word["told_at"]} == {town}
    names = {_sim(document)["world_model"]["npcs"][npc].get("name") for npc in people}
    assert not any(name and name in str(word.word) for name in names)
    three = organize.settled(simulation, _talked({**record, "aim": {**record["aim"], "joined": joined[:2]}}), 4)
    assert not [change for change in three if isinstance(change, c.WordMade)]  # three is no crowd

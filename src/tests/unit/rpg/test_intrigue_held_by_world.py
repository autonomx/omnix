"""Those the world itself holds: its author's field and a quest's fact, what a quest's ``freed`` asks, and what the play
screen shows of anybody held (docs/rpg/design/stealth-and-intrigue.md, sections 15, 17 and 18)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.published_opening_state import _held
from app.apps.rpg.rules.consequences import effects_come, world_facts
from app.apps.rpg.rules import later
from app.apps.rpg.rules.intrigue import captives, captives_day, freeing
from app.apps.rpg.rules.intrigue.captives_card import captives_card, help_card
from app.apps.rpg.rules.quest.marks import people_named
from app.apps.rpg.rules.quest.progress import quest_progress

from tests.unit.rpg.test_crime_reach import FLAGON, _at, _sim
from tests.unit.rpg.test_intrigue_cells import _held as _held_in_the_cells
from tests.unit.rpg.test_intrigue_captives import CAVE, KAEL, MILL, MIRA, _caught, _there, _turned

TAKEN = {"when": {"gone:north": True}, "captive": {"npc": KAEL, "at": MILL, "by": ""}, "told": "Kael never came home."}


def _launched(**field: object) -> dict:
    """A campaign whose author has Kael held at the mill, as it opens."""
    doc = _at(FLAGON)
    if field:
        _sim(doc)["world_model"]["npcs"][KAEL]["captive"] = {"at": MILL, **field}
    _held(_sim(doc), minute=480)
    return doc


def _asked(doc: dict, *ways: dict) -> dict:
    """The hero's quest to free Kael."""
    quest = {"quest_id": "quest:q", "title": "Bring Him Back", "status": "active", "steps": [
        {"id": "s", "summary": "Free Kael", "any_of": [{"freed": KAEL}, *ways]}]}
    _sim(doc).setdefault("quest_state", {})["quests"] = [quest]
    doc.setdefault("state", {})["quests"] = [dict(quest)]
    return doc


def _status(doc: dict, applied: list | None = None) -> tuple[str, list[str]]:
    made, lines = quest_progress(_sim(doc), applied or [], lambda quest: ([], ""))
    after = reduce(doc, made)[0] if made else doc
    return _sim(after)["quest_state"]["quests"][0]["status"], lines


def test_the_campaign_opens_with_those_its_author_has_held() -> None:
    assert "intrigue" not in _sim(_launched())  # a world with none keeps nothing
    doc = _launched(ransom=300)
    assert _sim(doc)["intrigue"]["captives"] == {
        KAEL: {"place_id": MILL, "by": "", "since": 480, "why": "authored", "ransom": 300}}
    assert captives.held(_sim(doc))[KAEL].place_id == MILL
    assert "intrigue" not in _sim(_launched(at="location:none"))


def _come(doc: dict) -> tuple[list, list[str]]:
    sim = _sim(doc)
    sim["world_model"]["fact_effects"] = [TAKEN]
    doc = reduce(doc, [c.FactSet(fact_id="gone:north", value=True)])[0]
    sim = _sim(doc)
    return effects_come(sim, {}, after=world_facts(sim), known=lambda facts: later.known_all(sim, facts))


def test_a_fact_of_a_quest_takes_somebody() -> None:
    made, lines = _come(_at(FLAGON))
    [taken] = [change for change in made if isinstance(change, c.CaptiveTaken)]
    assert (taken.npc_id, taken.place_id, taken.why) == (KAEL, MILL, "fact") and lines == ["Kael never came home."]


def test_a_fact_takes_nobody_who_is_held_or_dead(monkeypatch) -> None:
    held = captives.Held(KAEL, CAVE, "faction:law", True, "act", known=True)
    with monkeypatch.context() as patched:  # a law keeps whom it holds, and nothing is told of it
        patched.setattr(captives, "held", lambda simulation: {KAEL: held})
        assert _come(_at(FLAGON)) == ([], [])
    dead = _at(FLAGON)
    _sim(dead)["world_model"]["npcs"][KAEL]["dead"] = True
    assert _come(dead) == ([], [])


def test_a_quest_waits_until_somebody_is_free_and_not_for_being_held_nowhere() -> None:
    doc = _asked(_launched(by="way:1"))
    assert _status(doc) == ("active", [])
    assert _status(_asked(_at(FLAGON)))[0] == "active"  # nobody was taken yet, so nobody was freed
    made, _ = freeing.freed(_sim(doc), KAEL, "secret")
    free = reduce(doc, made)[0]
    assert _sim(free)["intrigue"]["freed"] == [KAEL] and _status(free)[0] == "completed"
    again = reduce(free, [c.CaptiveTaken(npc_id=KAEL, place_id=CAVE, since=900, why="fact")])[0]
    assert "freed" not in _sim(again)["intrigue"] and _status(again)[0] == "active"
    assert people_named([{"freed": KAEL}]) == {KAEL}


def test_a_quest_for_somebody_who_died_held_fails_unless_there_is_another_way() -> None:
    doc = _asked(_launched(until_day=5, then="dead"))
    dead = _turned(doc, 4)[0]
    assert "freed" not in _sim(dead).get("intrigue", {})
    status, lines = _status(dead)
    assert status == "failed" and "Kael is dead" in lines[0]
    other = _asked(_launched(until_day=5, then="dead"), {"talk": MIRA})
    assert _status(_turned(other, 4)[0])[0] == "active"


# -- the play screen -----------------------------------------------------------------------------------------------

def test_the_screen_says_nothing_of_a_captive_nobody_spoke_of() -> None:
    doc = _launched(ransom=300)
    assert captives_card(_sim(doc)) == []
    [told] = captives_card(_sim(reduce(doc, [c.CaptiveTold(npc_id=KAEL, told_as="Old Mill")])[0]))
    assert told == {"npc_id": KAEL, "name": "Kael", "where": "Old Mill"}  # what the power named, and no more
    there = _there(doc, MILL)
    found = reduce(there, captives_day.captives_turn(_sim(there), [])[0])[0]
    [card] = captives_card(_sim(found))
    assert card["by"] == "people you don't know" and card["price"] and card["where"] and "until" not in card


def test_the_last_day_is_said_where_a_quest_asks_for_them() -> None:
    doc = _asked(_launched(until_day=5, then="dead"))
    known = reduce(doc, [c.CaptiveTold(npc_id=KAEL, place_id=MILL, known=True)])[0]
    assert captives_card(_sim(known))[0]["until"] == "They will wait until day 5."


def test_a_companion_held_is_shown_without_the_place_until_it_is_known() -> None:
    doc = _caught()
    assert captives_card(_sim(doc)) == [{"npc_id": MIRA, "name": "Mira", "companion": True}]
    known = reduce(doc, [c.CaptiveTold(npc_id=MIRA, place_id=CAVE, known=True)])[0]
    [card] = captives_card(_sim(known))
    assert card["by"] == "Robber 1" and card["price"] and card["where"]


@pytest.mark.parametrize("brings", ["key", "distraction", "coat"])
def test_who_came_by_the_cells_is_shown_while_the_hero_is_in_them(brings: str) -> None:
    came = c.HelpBrought(npc_id=MIRA, brings=brings, day=0)
    free = reduce(_at(FLAGON), [came])[0]
    assert help_card(_sim(free)) == {}
    held = reduce(_held_in_the_cells(), [came])[0]
    assert help_card(_sim(held))["name"] == "Mira" and help_card(_sim(held))["brought"]

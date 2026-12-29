"""A person is somebody the world has, however their id begins: a world made in the World Forge writes ``ent:actors:…``
where a hand-written one writes ``npc:…``. What the rules make of a trouble between two people is the same in both."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.aspirations import turns
from app.apps.rpg.rules.life_stories import bearing, opening
from app.apps.rpg.rules.undertakings.kinds import relocate, sabotage
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

RULES = Path(__file__).parents[3] / "app/apps/rpg/rules"


def _renamed(value, to: str):
    return json.loads(json.dumps(value).replace('"npc:', f'"{to}'))


@pytest.fixture(params=["npc:", "ent:actors:"])
def world(request):
    """(a day with a wrong between two people, what each id is called in it)"""
    document = _apply(_document(), [
        c.TroubleBegan(trouble={"id": "trouble:1:wrong", "who": TOMAS, "kind": "wronged", "about": ELARA, "sum": 0,
                                "since": 1, "cause": {"from": "ordinary"}}), c.TroubleBegan(trouble=DEBT)])
    return _sim(_renamed(document, request.param)), lambda npc: npc.replace("npc:", request.param)


def test_a_person_is_known_by_the_world_and_not_by_how_their_id_begins(world) -> None:
    simulation, named = world
    assert all(K.is_person(simulation, named(npc)) for npc in (ELARA, MIRI, ORIK, TOMAS))
    assert not any(K.is_person(simulation, one) for one in ("hero", "", None, "coin", named("npc:nobody"), "loc:mill"))


def test_a_wrong_between_two_people_can_be_answered_in_either(world) -> None:
    simulation, named = world
    wrong = {"who": named(TOMAS), "kind": "wronged", "about": named(ELARA), "since": 1}
    assert sabotage.takes(simulation, wrong)
    assert relocate.takes(simulation, wrong)
    assert not sabotage.takes(simulation, {**wrong, "about": "coin"})


def test_what_happened_to_them_turns_the_one_who_did_it(world, monkeypatch) -> None:
    simulation, named = world
    monkeypatch.setattr(turns, "_sorry", lambda simulation, npc_id: True)
    assert (named(ELARA), "wronged", "trouble:1:wrong:wronged",
            {"kind": "be_forgiven", "of": {"with": named(TOMAS)}}) in turns._happened(simulation, 1)


def test_a_life_story_s_people_are_found(world) -> None:
    simulation, named = world
    row = {"id": "trouble:1:wrong", "who": named(TOMAS), "kind": "wronged", "about": named(ELARA)}
    story = opening.opened(simulation, named(TOMAS), {"kind": opening.TROUBLE, "id": row["id"], "row": row}, 1, by="hero")
    assert story["concern"]["about"] == named(ELARA)
    assert bearing.people(story, simulation) == {named(TOMAS), named(ELARA)}


def test_no_rule_asks_how_an_id_begins() -> None:
    asked = [str(path.relative_to(RULES)) for path in sorted(RULES.rglob("*.py"))
             if 'startswith("npc:' in path.read_text(encoding="utf-8")]
    assert asked == []


def test_people_go_by_their_name_and_never_by_their_title() -> None:
    from app.apps.rpg.foundation.state.people import called

    assert [called(name) for name in ("Archivist Perrin Sallowmere", "Brother Hesk the Unspoken", "Warden Dall")] == [
        "Perrin", "Hesk", "Dall"]

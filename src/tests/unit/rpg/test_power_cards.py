"""What the hero's powers offer out of a fight (docs/rpg/design/powers.md, section 10): the choices on the screen, the
scene a typed line is read against, and what each says of its hours before it is made."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.powers import card
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.undertakings import played
from app.apps.rpg.session.turn.power_cards import MOST, power_cards
from app.apps.rpg.session.turn.scene import hero_abilities, scene_view
from app.apps.rpg.session.turn.suggestions import suggestions
from tests.unit.rpg.test_crime_places import HILDE, SQUARE
from tests.unit.rpg.test_power_wards import EYE, PAGE, UNSEAL, _sim, _town
from tests.unit.rpg.test_power_workings import _wild, _working


def _knowing(document: dict[str, Any], *abilities: dict[str, Any]) -> dict[str, Any]:
    document["state"].setdefault("ability_tree", {})["abilities"] = list(abilities)
    document["state"].setdefault("ability_state", {}).update(unlocked=[row["ability_id"] for row in abilities], ready_at={})
    return document


def test_a_ward_round_the_camp_is_offered_in_the_wild_with_its_hours_and_nowhere_else() -> None:
    offered, = power_cards(_knowing(_wild(), _working()))
    assert offered.label == "Salt Circle, 4 hours" and offered.command == "I use Salt Circle."
    assert (offered.action["family"], offered.action["target_id"]) == ("ability", "a:rite")
    assert offered in suggestions(_knowing(_wild(), _working()))
    assert power_cards(_knowing(_town(), _working())) == []
    assert power_cards(_knowing(_wild(supplies=0), _working())) == []  # nothing to work it with


def test_wards_in_reach_are_offered_to_what_can_open_them() -> None:
    document = _town(EYE, {**PAGE, "strength": 20}, at=SQUARE)
    act, = power_cards(_knowing(document, UNSEAL))  # one act is not enough for the stronger one
    assert act.label == "Unseal on the lidless eye (Market Square)" and act.action["second_target_id"] == "ward:eye"
    rites = power_cards(_knowing(document, _working(kind="open", opens=["magic"])))
    assert [row.action["second_target_id"] for row in rites] == ["ward:eye", "ward:page"]
    assert power_cards(_knowing(document, {**UNSEAL, "power": "psionic", "opens": ["psionic"]})) == []
    many = [{**_working(kind="open", opens=["magic"]), "ability_id": f"a:{n}"} for n in range(3)]
    assert len(power_cards(_knowing(document, *many))) == MOST


def test_a_seeking_is_only_ever_typed() -> None:
    assert power_cards(_knowing(_town(), _working(kind="seek"))) == []


def test_what_the_hero_means_to_be_at_inside_the_hours_is_said_before(monkeypatch: pytest.MonkeyPatch) -> None:
    document = _knowing(_wild(), _working())
    now = clock(_sim(document))
    monkeypatch.setattr(played, "expected_at", lambda simulation, minute: now + 3 * 60)
    offered, = power_cards(document)
    assert offered.label == "Salt Circle, 4 hours: something you mean to be at falls in those hours"
    assert card.card(document, _working())["clash"].startswith("Something you mean to be at")
    monkeypatch.setattr(played, "expected_at", lambda simulation, minute: now + 4 * 60)
    assert "clash" not in card.card(document, _working()) and ":" not in power_cards(document)[0].label


def test_a_typed_line_is_read_against_the_wards_here_and_the_workings_the_hero_has() -> None:
    document = _knowing(_town(EYE, at=SQUARE, present=(HILDE,)), UNSEAL, _working(kind="seek"))
    scene = scene_view(_sim(document), {}, hero_abilities(document))
    ward, seek = scene.entity("ward:eye"), scene.entity("a:rite")
    assert ward is not None and ward.kind == "ward" and ward.here and "the lidless eye" in ward.names
    assert seek is not None and seek.working == "seek" and scene.entity("a:unseal").working == ""  # type: ignore[union-attr]
    assert scene_view(_sim(_town())).entity("ward:eye") is None

"""Debts a world's author writes between its people (docs/rpg/design/life-stories.md, section 5): checked at publication,
hidden from the page, open when a campaign begins, and not written off by time while both live."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_checks import debt_findings
from app.apps.rpg.genesis.worlds.published_opening_state import _debts
from app.apps.rpg.rules.crime.law import meal
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.troubles import lapses, open_of, troubles
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _document, _sim

ROAD = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles/the-market-road/world.source.json"
IDS = {"npc:a", "npc:b", "npc:c", "npc:d"}


def _owing(**debts: list) -> dict:
    """The Aurelia fixture, launched again with these people's written debts."""
    simulation = dict(_sim(_document()))
    simulation.pop("undertakings", None)
    model = dict(simulation["world_model"])
    model["npcs"] = {npc: {**row, **({"owes": debts[npc]} if npc in debts else {})}
                     for npc, row in model["npcs"].items()}
    simulation["world_model"] = model
    _debts(simulation, day=3)
    return simulation


def test_a_written_debt_is_open_when_the_campaign_begins() -> None:
    simulation = _owing(**{TOMAS: [{"to": ELARA, "meals": 8}], MIRI: [{"to": TOMAS, "meals": 1}]})
    rows = open_of(simulation)
    assert sorted((row["who"], row["about"], row["sum"]) for row in rows) == sorted(
        [(TOMAS, ELARA, 8 * meal(simulation)), (MIRI, TOMAS, meal(simulation))])
    assert all(row["kind"] == "owes" and row["cause"] == {"from": "author"} and row["since"] == 3 for row in rows)


def test_a_world_with_no_written_debt_keeps_no_section_for_it() -> None:
    assert "undertakings" not in _owing()


def test_a_written_debt_is_not_written_off_while_both_live() -> None:
    simulation = _owing(**{TOMAS: [{"to": ELARA, "meals": 8}]})
    late = 3 + F.LAPSE_DAYS + 1
    assert lapses(simulation, late) == []
    (only,) = troubles(simulation)
    simulation["world_model"]["npcs"][ELARA] = {**simulation["world_model"]["npcs"][ELARA], "dead": True}
    assert [(change.trouble_id, change.how) for change in lapses(simulation, late)] == [(only, "lapsed")]


@pytest.mark.parametrize("owes", [
    [{"to": "npc:nobody", "meals": 3}], [{"to": "npc:a", "meals": 3}], [{"to": "npc:b", "meals": 0}],
    [{"to": "npc:b", "meals": 21}], [{"to": "npc:b", "meals": "3"}], [{"to": "npc:b", "meals": True}],
    [{"to": "npc:b"}], [{"to": "npc:b", "meals": 3, "coin": 9}], ["npc:b"],
    [{"to": "npc:b", "meals": 3}, {"to": "npc:b", "meals": 4}],
    [{"to": one, "meals": 3} for one in ("npc:b", "npc:c", "npc:d")]])
def test_a_debt_that_cannot_stand_is_refused(owes: list) -> None:
    assert debt_findings([{"id": "npc:a", "owes": owes}], IDS) == ["play_section_bad_debt:characters:npc:a"]


def test_a_debt_that_stands_is_accepted() -> None:
    assert debt_findings([{"id": "npc:a", "owes": [{"to": "npc:b", "meals": 20}]}, {"id": "npc:b"}], IDS) == []


def test_tomas_owes_bran_for_what_he_eats() -> None:
    canon = json.loads(ROAD.read_text(encoding="utf-8"))["revision"]["canon"]
    people = {row["id"]: row for row in lore_rows(canon, "characters")}
    assert people["npc:tomas"]["owes"] == [{"to": "npc:bran", "meals": 8}]
    assert debt_findings(list(people.values()), set(people)) == []


def test_the_page_of_a_person_does_not_tell_what_they_owe() -> None:
    from app.apps.rpg.genesis.worlds.published_canon_projection import _NOT_ON_THE_PAGE

    assert "owes" in _NOT_ON_THE_PAGE


def test_there_is_an_hour_in_which_bran_can_ask_tomas_for_it() -> None:
    """Both stand and work all day in the bundle, so that the debt could be asked for at all needs a break in Tomas's."""
    from app.apps.rpg.rules import occupation

    canon = json.loads(ROAD.read_text(encoding="utf-8"))["revision"]["canon"]
    people = {row["id"]: row for row in lore_rows(canon, "characters")}
    simulation = {"world_model": {"npcs": people}}
    free = [set(occupation.free_hours(simulation, npc)) for npc in ("npc:tomas", "npc:bran")]
    assert free[0] & free[1]

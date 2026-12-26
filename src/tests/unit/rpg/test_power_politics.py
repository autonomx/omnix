"""Politics and a source of power (docs/rpg/design/powers.md, section 9, Q-773): a polity whose author wrote which one it
distrusts may forbid it and allow it again; and the licences sold against such a law."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import ways
from app.apps.rpg.rules.crime import forbidden, law as L, licences
from app.apps.rpg.rules.economy import markets, trade
from app.apps.rpg.rules import economy_figures
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics.card import _standing
from app.apps.rpg.rules.politics.day import _policies, proposal_words
from app.apps.rpg.rules.politics.polities import authored
from app.apps.rpg.rules.word.world import sitting_line
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity

SQUARE, FLAGON = "location:market-road:market-square", "location:market-road:rusty-flagon"
LICENCE = forbidden.licence("magic", SQUARE)


def _world(distrusts: str = "magic", *, forbids: tuple[str, ...] = (), written: bool = True, licence: Any = None) -> dict[str, Any]:
    document = _governed()
    world = document["simulation_state"]["world_model"]
    world["powers"] = {"harm_kinds": [], "sources": [
        {"source": "magic", "name": "sorcery", **({"had_by": ["study"], "risk": "backlash"} if written else {})},
        {"source": "psionics", "name": "the Sight", "had_by": ["gift"]}]}
    for row in world["watch"]:
        if row["location_id"] == SQUARE:
            row["forbids"] = list(forbids)
            if licence is not None:
                row["licence"] = licence
    if distrusts:
        _polity(document)["distrusts"] = distrusts
    return document


def _passed(document: dict[str, Any], proposal: str, day: int) -> dict[str, Any]:
    simulation = document["simulation_state"]
    return reduce(document, [c.PolicyDecided(
        polity_id=COUNCIL, day=day, decision={"outcome": "passed", "issue": "order", "proposal": proposal},
        policies=_policies(simulation, COUNCIL, I.PROPOSALS[proposal], day), legitimacy=60, next_sitting=day + 7)])[0]


def test_a_polity_forbids_the_source_it_distrusts_and_allows_it_again() -> None:
    document = _world(forbids=("psionics",))
    simulation = document["simulation_state"]
    assert "forbid_power" in I.ranked(simulation, COUNCIL, "order")[:2] and "allow_power" not in I.ranked(simulation, COUNCIL, "order")
    decided = _passed(document, "forbid_power", 1)
    simulation = decided["simulation_state"]
    assert forbidden.forbids(simulation, SQUARE) == ["magic", "psionics"] and forbidden.forbids(simulation, FLAGON) == ["magic"]
    assert not set(I.OF_POWER) & set(I.ranked(simulation, COUNCIL, "order"))  # they don't take turns
    line = sitting_line(simulation, COUNCIL, {"outcome": "passed", "proposal": "forbid_power"})
    assert line.endswith("decides on forbidding sorcery.") and proposal_words(simulation, COUNCIL, "crackdown") == "a crackdown and a curfew"
    later = reduce(decided, [c.PolicyDecided(polity_id=COUNCIL, day=61, decision={"outcome": "rejected"}, legitimacy=60, next_sitting=68)])[0]
    assert [name for name in I.ranked(later["simulation_state"], COUNCIL, "order")[:2] if name in I.OF_POWER] == ["allow_power"]
    allowed = _passed(later, "allow_power", 68)["simulation_state"]
    assert forbidden.forbids(allowed, SQUARE) == ["psionics"] and forbidden.forbids(allowed, FLAGON) == []


def test_politics_lifts_a_law_written_in_the_world() -> None:
    document = _world(forbids=("magic",))
    assert I.power_places(document["simulation_state"], COUNCIL, "allow_power") == [SQUARE]
    lifted = _passed(document, "allow_power", 1)["simulation_state"]
    assert forbidden.forbids(lifted, SQUARE) == [] and L.world_of(lifted)["watch"][0].get("forbids") is not None


def test_the_hero_knows_the_law_once_its_word_reaches_them() -> None:
    from app.apps.rpg.foundation.state import word_book as word_state

    simulation = _passed(_world(), "forbid_power", 1)["simulation_state"]
    assert not forbidden.knows(simulation, SQUARE, "magic") and "forbidden_power" not in _standing(simulation, COUNCIL, SQUARE, {}).get("policies", {})
    word = simulation["politics"]["policies"][SQUARE]["forbidden_power"]["words"]["magic"]
    assert word == f"politics:sitting:{COUNCIL}:1"
    heard = copy.deepcopy(simulation)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(word_state, "heard", lambda _, key: {"at": 1} if key == word else None)
        assert forbidden.knows(heard, SQUARE, "magic")
        assert _standing(heard, COUNCIL, SQUARE, {})["policies"]["forbidden_power"] == "Sorcery"


@pytest.mark.parametrize("kit", sorted(K.KITS))
def test_it_is_one_of_the_two_brought_under_every_kit_and_nothing_changes_without_it(kit: str) -> None:
    def brought(document: dict[str, Any]) -> list[str]:
        _polity(document)["kit"] = kit
        return I.ranked(document["simulation_state"], COUNCIL, "order")

    without, with_it = brought(_world("")), brought(_world())
    assert "forbid_power" in with_it[:2] and [name for name in with_it if name != "forbid_power"] == without


def test_a_source_the_world_does_not_use_or_wrote_before_this_is_never_named() -> None:
    for document in (_world(written=False), _world("divine")):
        assert not I.distrusted(document["simulation_state"], COUNCIL)
        assert not set(I.OF_POWER) & set(I.ranked(document["simulation_state"], COUNCIL, "order"))
    assert authored({"polity": {"kit": "civic", "distrusts": "magic"}})["distrusts"] == "magic"
    assert "distrusts" not in authored({"polity": {"kit": "civic"}})


# -- licences ------------------------------------------------------------------------------------------------------------
def _office(document: dict[str, Any], *, distrusting: bool = False) -> tuple[dict[str, Any], str]:
    """The world's economy founded again with its licence offices; the office's holder id."""
    simulation = document["simulation_state"]
    world = licences.with_offices(simulation["world_model"], distrusting=distrusting)
    simulation["world_model"], _ = markets.founded(world, simulation, day=0, purse=0)
    [holder] = {key for key in simulation["world_model"]["providers"] if key.startswith(economy_figures.PERMITS_PREFIX)} or {""}
    return document, holder


def _sold(document: dict[str, Any], holder: str) -> list[dict[str, Any]]:
    return trade.offers_of(document["simulation_state"], {"provider_id": holder})


def test_a_licence_is_sold_while_the_law_is_in_force_and_is_good_for_its_own_watch() -> None:
    document, holder = _office(_world(forbids=("magic",)))
    offer, = _sold(document, holder)
    assert offer["effects"]["items_added"][0]["permit"] == LICENCE
    simulation = document["simulation_state"]
    provider = simulation["world_model"]["providers"][holder]
    simulation["player_state"]["location_id"] = provider["location_id"]
    simulation["player_state"].setdefault("inventory_state", {})["currency"] = {"gold": 50}
    before = copper_in(simulation["player_state"]["inventory_state"]["currency"])
    bought = trade.buy(simulation, offer["offer_id"], holder)
    assert bought is not None and not bought.refused, bought
    after = reduce(document, bought.changes)[0]["simulation_state"]
    assert forbidden.licensed(after, "magic", SQUARE) and not forbidden.licensed(after, "magic", FLAGON)
    assert copper_in(after["player_state"]["inventory_state"]["currency"]) < before
    assert LICENCE not in ways.held_access(after)
    lifted = _passed(document, "allow_power", 1)
    assert _sold(lifted, holder) == []


def test_a_town_whose_polity_distrusts_a_source_has_its_office_from_the_start() -> None:
    document, holder = _office(_world(licence="none"), distrusting=True)
    assert holder and _sold(document, holder) == []
    forbade = _passed(document, "forbid_power", 1)
    assert {row["effects"]["items_added"][0]["permit"] for row in _sold(forbade, holder)} == {LICENCE, forbidden.licence("magic", FLAGON)}
    assert _office(_world(""))[1] == ""


def test_an_author_may_name_a_licence_or_write_that_there_is_none() -> None:
    document, holder = _office(_world(forbids=("magic",), licence={"name": "The Reeve's leave", "price": 5000}))
    offer, = _sold(document, holder)
    plain, other = _office(_world(forbids=("magic",)))
    assert offer["label"] == "The Reeve's leave" and trade.copper(offer["price"]) > trade.copper(_sold(plain, other)[0]["price"])
    document, holder = _office(_world(forbids=("magic",), licence="none"))
    assert _sold(document, holder) == []

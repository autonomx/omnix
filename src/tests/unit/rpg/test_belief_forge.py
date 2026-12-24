"""World Forge's creeds and cultures (docs/rpg/design/belief-and-culture.md, section 13; build step 6): the cultures
and "Creeds and Beliefs" stages are told the closed blocks they may write, publication gathers them into a ``belief``
block that passes the import's checks, refuses words harming a child, and a forged theocracy keeps its creed."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.genesis.forge.world_forge_belief import (
    ForgedBeliefRefused,
    creed_contract,
    culture_contract,
    forged_belief,
)
from app.apps.rpg.genesis.forge.world_forge_contract import build_campaign_topic_graph
from app.apps.rpg.genesis.forge.world_forge_polities import forged_polities
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, polity_rows
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.politics.polities import from_factions
from tests.unit.rpg.test_travel_modes_phase3 import _forged


def _world() -> tuple[dict, dict, list[str], list[str], list[str]]:
    canon, topology, _ = deepcopy(_forged())
    regions = [row["id"] for row in lore_rows(canon, "regions")]
    places = [row["id"] for row in lore_location_rows(canon, topology)]
    cultures = sorted(key for key, row in canon["entities"].items() if row.get("kind") == "culture")
    return canon, topology, regions, places, cultures


def _faith(canon: dict, entity_id: str, block: dict, name: str = "the Ember Vigil") -> None:
    canon["entities"][entity_id] = {"id": entity_id, "kind": "religion", "name": name, "short_summary": "A vigil.",
                                    "creed": block}


def _checked(canon: dict, topology: dict) -> list[str]:
    locations = {row["id"]: row for row in lore_location_rows(canon, topology)}
    regions = {row["id"] for row in lore_rows(canon, "regions")}
    return W.checked(canon["belief"], calendar={}, locations=locations, regions=regions)[1]


def test_the_two_stages_are_told_their_blocks_and_the_rules() -> None:
    culture, creed = culture_contract(), creed_contract()
    assert (culture["field"], creed["field"]) == ("culture", "creed")
    assert all("real-world" in contract["rules"] and "child" in contract["rules"] for contract in (culture, creed))
    assert all(kind in creed["shape"]["kind"] for kind in W.KINDS)
    graph = build_campaign_topic_graph(campaign_template="classic_fantasy", genre="classic_fantasy", tone="heroic",
                                       depth="standard").node_map()
    assert graph["pantheon"].title == "Creeds and Beliefs"
    assert set(graph["pantheon"].dependencies) == {"cosmology", "cultures", "calendar"}
    assert "pantheon" in graph["factions"].dependencies


def test_a_forged_draft_is_kept_to_what_the_import_holds() -> None:
    canon, topology, regions, places, cultures = _world()
    canon["entities"][cultures[0]]["culture"] = {
        "hospitality": "guest_right", "outsiders": "frosty", "naming": "patronymic", "taboos": ["burial_disturbed", "x"],
        "funeral": {"kind": "pyre", "words": "Go to the fire."}, "festivals": [{"name": "Ember Night", "day_of_year": 400},
                                                                              {"name": "Thaw", "day_of_year": 80}],
        "regions": [regions[0], "region:nowhere"]}
    _faith(canon, "faith:ember", {
        "kind": "faith", "tenets": {"mercy": "for", "honesty": "against", "greed": "for"},
        "taboos": ["work_on_rest_day", "kill_in_sacred_place"], "rites": ["service", "confession", "dance"],
        "officiant_roles": ["Flamekeeper"],
        "penances": ["pilgrimage"], "rest_day": {"weekday": 2, "name": "Emberday"},
        "observance_places": [{"location": places[0], "primary": False, "pilgrimage": False},
                              {"location": "place:nowhere", "primary": True}],
        "held_in": {regions[0]: 900, "region:nowhere": 300}})
    _faith(canon, "faith:sect", {"kind": "cult", "heresy_of": "faith:ember", "held_in": {regions[0]: 400},
                                "observance_places": [{"location": places[0], "primary": True}]}, name="the Ash")
    forged = forged_belief(canon, topology)
    assert _checked(forged, topology) == []
    belief = forged["belief"]
    ember = next(row for row in belief["creeds"] if row["id"] == "faith:ember")
    # a taboo no no-work day triggers, a confession with no penance it can set: mended, not refused
    assert ember["taboos"] == ["kill_in_sacred_place"] and "confession" not in ember["rites"]
    assert ember["officiant_roles"] == ["Flamekeeper"]
    assert ember["observance_places"] == [{"location": places[0], "primary": True, "pilgrimage": False}]
    ash = next(row for row in belief["creeds"] if row["id"] == "faith:sect")
    assert ash["observance_places"] == [] and ash["relations"] == [{"heresy_of": "faith:ember"}]  # the place is Ember's
    assert sum(belief["places"][regions[0]]["creeds"].values()) <= 1000
    assert "region:nowhere" not in belief["places"] and belief["places"][regions[0]]["culture"] == cultures[0]
    culture = next(row for row in belief["cultures"] if row["id"] == cultures[0])
    assert [day["name"] for day in culture["festivals"]] == ["Thaw"]


def test_a_draft_harming_a_child_is_refused() -> None:
    canon, topology, regions, _places, _cultures = _world()
    _faith(canon, "faith:dark", {"kind": "cult", "held_in": {regions[0]: 100}}, name="the Children Offered")
    with pytest.raises(ForgedBeliefRefused):
        forged_belief(canon, topology)


def test_a_forged_theocracy_keeps_its_creed_and_its_devout_bloc() -> None:
    canon, topology, regions, _places, _cultures = _world()
    _faith(canon, "faith:ember", {"kind": "faith", "held_in": {regions[0]: 500}})
    faction = sorted(key for key, row in canon["entities"].items() if row.get("kind") in ("group", "faction"))[0]
    canon["entities"][faction]["polity"] = {"kit": "theocratic", "form": "ruler", "ground": [regions[0]],
                                            "creed": "faith:ember", "honours_sanctuary": True,
                                            "blocs": {"bloc:choir": {"influence": 60, "devout": True},
                                                      "bloc:laity": {"influence": 40}}}
    forged = forged_polities(forged_belief(canon, topology), topology)
    polity = from_factions(polity_rows(forged))[faction]
    assert polity["creed"] == "faith:ember" and polity.get("honours_sanctuary") is True
    assert [bid for bid, bloc in polity["blocs"].items() if bloc.get("devout")] == ["bloc:choir"]
    # a creed the world doesn't hold is dropped from the polity
    canon["entities"][faction]["polity"]["creed"] = "faith:none"
    assert "creed" not in from_factions(polity_rows(forged_polities(forged_belief(canon, topology), topology)))[faction]


def test_a_canon_with_no_blocks_is_returned_as_it_was() -> None:
    canon, topology, *_ = _world()
    assert forged_belief(canon, topology) == canon

"""World Forge's polities (docs/rpg/design/politics.md, section 23; build step 10): the faction stage is told the
polity block it may write, and publication keeps only what the forged world holds, so a forged world's polities pass
the release's checks and govern at launch."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.genesis.forge.world_forge_polities import cleaned, forged_polities, polity_contract
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, polity_rows
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics.corporate import is_corporate
from app.apps.rpg.rules.politics.polities import checks, from_factions, vassalages_from
from tests.unit.rpg.test_travel_modes_phase3 import _forged


def _factions(canon: dict) -> list[str]:
    return sorted(key for key, row in canon["entities"].items() if row.get("kind") in ("group", "faction"))


def _findings(canon: dict, topology: dict) -> list[str]:
    rows = polity_rows(canon)
    locations = {row["id"]: row.get("region_id", "") for row in lore_location_rows(canon, topology)}
    places = set(locations) | {row["id"] for row in lore_rows(canon, "regions")}
    people = {row["id"] for row in lore_rows(canon, "characters")}
    return checks(from_factions(rows), vassalages_from(rows), places=places, people=people, regions=locations)


def test_the_faction_stage_is_told_the_block_and_its_kits() -> None:
    contract = polity_contract()
    assert contract["field"] == "polity"
    assert all(kit in contract["shape"]["kit"] for kit in K.KITS)


def test_a_forged_block_is_kept_to_what_the_world_holds() -> None:
    block = {"kit": "empire-of-nonsense", "form": "junta", "ground": ["region:real", "region:invented"],
             "seat": "place:nowhere", "liege": "faction:self",
             "offices": {"office:ruler": {"kind": "ruler", "holder": "npc:ghost", "bloc": "bloc:a"}},
             "blocs": {"bloc:a": {"name": "the Old Guard", "influence": 70}, "bloc:b": {"influence": 70}}}
    out = cleaned(block, era="pre_industrial", places={"region:real"}, people=set(), polities={"faction:self"},
                  self_id="faction:self")
    assert out["kit"] == K.ERA_KITS["pre_industrial"] and out["form"] in K.KITS[out["kit"]].forms
    assert out["ground"] == ["region:real"] and "seat" not in out and "liege" not in out
    assert out["offices"]["office:ruler"]["holder"] == "" and out["offices"]["office:ruler"]["vacant"] is True
    assert sum(bloc["influence"] for bloc in out["blocs"].values()) == 100


def test_a_forged_world_with_governing_factions_passes_the_release_checks() -> None:
    canon, topology, _ = deepcopy(_forged())
    first, second, *_ = _factions(canon)
    region = lore_rows(canon, "regions")[0]["id"]
    person = lore_rows(canon, "characters")[0]["id"]
    canon["entities"][first]["polity"] = {"kit": "feudal", "form": "ruler", "ground": [region],
                                          "offices": {"office:ruler": {"kind": "ruler", "holder": person}},
                                          "blocs": {"bloc:a": {"influence": 30}, "bloc:b": {"influence": 30}}}
    canon["entities"][second]["polity"] = {"kit": "corporate", "form": "council", "ground": [region],
                                           "liege": "faction:unknown", "shares": {person: 2, "npc:nobody": 5}}
    assert _findings(canon, topology)  # as the model wrote them: blocs off 100, one region under two sovereigns
    forged = forged_polities(canon, topology)
    assert _findings(forged, topology) == []
    polities = from_factions(polity_rows(forged))
    assert set(polities) == {first, second}
    assert polities[first]["offices"]["office:ruler"]["holder"] == person
    assert "ground" not in forged["entities"][second]["polity"]  # the first by id holds the region
    assert forged["entities"][second]["polity"]["shares"] == {person: 100}


def test_a_company_nobody_wrote_shareholders_for_passes_and_plays_without_a_board_vote() -> None:
    canon, topology, _ = deepcopy(_forged())
    first, second, *_ = _factions(canon)
    canon["entities"][first]["polity"] = {"kit": "corporate", "form": "council"}
    canon["entities"][second]["polity"] = {"kit": "corporate", "form": "council", "shares": {"npc:nobody": 5}}
    forged = forged_polities(canon, topology)

    assert _findings(forged, topology) == []
    assert not any(is_corporate(row) for row in from_factions(polity_rows(forged)).values())
    forged["entities"][first]["polity"]["shares"] = {first: 40}  # shares somebody wrote still have to sum to 100
    assert _findings(forged, topology) == [f"{first}: its shares do not sum to 100"]


def test_a_canon_with_no_governing_faction_is_returned_as_it_was() -> None:
    canon, topology, _ = deepcopy(_forged())
    assert forged_polities(canon, topology) == canon


def test_the_editors_kit_list_is_the_engines() -> None:
    import re
    from pathlib import Path

    panel = Path(__file__).resolve().parents[4] / "web/src/features/rpg/RpgWorldPolitiesPanel.tsx"
    listed = re.search(r"POLITY_KITS = \[([^\]]*)\]", panel.read_text(encoding="utf-8"))
    assert listed and sorted(re.findall(r"'([a-z_]+)'", listed.group(1))) == sorted(K.KITS)

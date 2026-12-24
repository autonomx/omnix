"""The three shipped worlds' polities (politics.md, section 23) pass their checks: kits and forms, blocs and shares
summing to 100, ground that exists, no two sovereigns over one scope or one inside another's region but liege and
vassal, offices held by the world's own people, no vassalage cycle."""
from __future__ import annotations

import importlib.util
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument
from app.apps.rpg.genesis.worlds.intrigue_checks import watch_notes
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, polity_rows
from app.apps.rpg.genesis.worlds.semantic_validation import _politics_findings, play_section_release_findings
from app.apps.rpg.rules.politics.polities import from_factions

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"


def _materializer(bundle: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"{bundle}_materialize", BUNDLES / bundle / "materialize.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _market_road() -> tuple[dict[str, Any], dict[str, Any]]:
    from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, _revision

    revision = _revision(STARTER)
    canon = dict(revision.canon or {})
    return canon, dict(revision.topology or {})


def _aurelia() -> tuple[dict[str, Any], dict[str, Any]]:
    bundle = BUNDLES / "aurelia-echoes-beyond-the-gate"
    with zipfile.ZipFile(io.BytesIO(_materializer(bundle.name)._source_bundle(bundle))) as source:
        world = json.loads(source.read("world.json"))
    document = world["world_revisions"][-1]["document"]
    return document["canon"], document.get("topology") or {}


def _vesper() -> tuple[dict[str, Any], dict[str, Any]]:
    bundle = BUNDLES / "vesper-9-city-of-borrowed-minds"
    with zipfile.ZipFile(io.BytesIO(_materializer(bundle.name).build_bundle(bundle))) as source:
        world = json.loads(source.read("world.json"))
    entities = [row for topic in world["topics"] for row in topic["content"].get("entities") or ()]
    return {"entities": entities}, {}


def _findings(canon: dict[str, Any], topology: dict[str, Any]) -> tuple[str, ...]:
    places = {str(row["id"]): str(row.get("region_id") or "") for row in lore_location_rows(canon, topology)}
    regions = {str(row.get("id") or "") for row in lore_rows(canon, "regions")} - {""}
    return _politics_findings(canon, places, regions)


def test_the_market_road_has_its_council() -> None:
    canon, topology = _market_road()
    polities = from_factions(polity_rows(canon))
    assert list(polities) == ["faction:market-road:town-council"]
    council = polities["faction:market-road:town-council"]
    assert (council["kit"], council["form"]) == ("civic", "council")
    assert sum(bloc["influence"] for bloc in council["blocs"].values()) == 100
    assert _findings(canon, topology) == ()


def test_aurelia_has_its_five_polities_and_the_marches_owe_the_crown() -> None:
    canon, topology = _aurelia()
    rows = polity_rows(canon)
    polities = from_factions(rows)
    assert sorted(polities) == ["faction:ashen-remnant", "faction:free-marches", "faction:glass-synod",
                                "faction:meridian-crown", "faction:rootbound-covenant"]
    assert polities["faction:meridian-crown"]["kit"] == "feudal"
    # the Crown's regent is its leader, Seraphine
    ruler = polities["faction:meridian-crown"]["offices"]["office:ruler"]
    assert ruler["holder"] == "npc:seraphine-valecourt"
    assert _findings(canon, topology) == ()


def test_vesper_has_its_authority_and_its_corporations() -> None:
    canon, topology = _vesper()
    polities = from_factions(polity_rows(canon))
    assert polities["ent:groups:civic-continuity-authority"]["kit"] == "civic"
    assert {polities[pid]["kit"] for pid in ("ent:groups:helix-meridian", "ent:groups:kestrel-dynamics",
                                             "ent:groups:orison-cloudworks")} == {"corporate"}
    assert all(sum(polities[pid]["shares"].values()) == 100 for pid in polities if "shares" in polities[pid])
    assert _findings(canon, topology) == ()


@pytest.mark.parametrize("world", [_market_road, _aurelia, _vesper])
def test_every_court_and_jail_of_a_shipped_world_stands_where_its_law_does(world: Any) -> None:
    canon, topology = world()
    if world is _vesper:  # its sections are its author's draft, laid over the lore when it is published
        canon["watch"] = json.loads((BUNDLES / "vesper-9-city-of-borrowed-minds" / "play-sections.json").read_text("utf-8"))["watch"]
    assert canon["watch"]
    revision = WorldRevisionDocument(world_id="world:x", revision=1, title="X", canon=canon, entity_manifest={}, topology=topology)
    assert watch_notes({}, revision, canon) == []
    assert not any("watch" in row for row in play_section_release_findings(revision))
    courts = [row["court_id"] for row in canon["watch"] if row.get("court_id")]
    assert courts == {_aurelia: ["location:aurelia:starfall-village"], _vesper: ["ent:places:black-rain-station"]}.get(world, [])


def test_a_place_held_inside_another_sovereigns_region_needs_a_vassalage() -> None:
    canon, topology = _vesper()
    crown, tower = "ent:regions:crown-spires", "ent:places:meridian-stack-77"  # the Authority's region, Helix's tower
    ground = {"ent:groups:helix-meridian": lambda held: [tower],
              "ent:groups:civic-continuity-authority": lambda held: [*held, crown]}
    rows = [{**row, "polity": {**{key: value for key, value in row["polity"].items() if key != "liege"},
                               "ground": ground[row["id"]](row["polity"]["ground"])}}
            if row["id"] in ground else row for row in polity_rows(canon)]
    places = {str(row["id"]): str(row.get("region_id") or "") for row in lore_location_rows(canon, topology)}
    regions = {str(row.get("id") or "") for row in lore_rows(canon, "regions")} - {""}
    found = _politics_findings({"entities": [*canon["entities"], *()], "factions": rows}, places, regions)
    assert any("ent:places:meridian-stack-77" in line and "no vassalage" in line for line in found)

"""The worlds' new creatures, drafted for the owner's review before they go into the bundles (enemies.md, 14; Q-191,
Q-192): each plays as a world's creature does, from the closed lists, inside its region's band, with its own words."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.apps.rpg.genesis.worlds.world_play_sections import CreaturePlay

_ROOT = Path(__file__).resolve().parents[4]
_DRAFTS = _ROOT / "docs" / "rpg" / "design" / "enemies-drafts"
_COUNTS = {"the-market-road": (8, 10), "aurelia-echoes-beyond-the-gate": (7, 9), "vesper-9-city-of-borrowed-minds": (5, 7)}


def _draft(world: str) -> dict:
    return json.loads((_DRAFTS / f"{world}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("world", sorted(_COUNTS))
def test_each_drafted_creature_plays_from_the_closed_lists(world: str) -> None:
    draft = _draft(world)
    low, high = _COUNTS[world]
    assert low <= len(draft["creatures"]) <= high
    names = [row["lore"]["name"] for row in draft["creatures"]]
    assert len(set(names)) == len(names)
    for row in draft["creatures"]:
        lore, play = row["lore"], CreaturePlay.model_validate(row["play"])
        assert lore["id"] == play.id and lore["threat"] and lore["weakness"] and len(lore["traits"]) >= 2
        assert lore["description"] and play.kind and play.archetype and play.group and play.behaviour
        assert play.terrains and play.regions and play.encounter_weight and play.levels
        assert play.champion_names or play.unique  # one of a kind has no champions
        words = [lore["name"], lore["weakness"], lore["description"], *lore["traits"], *play.champion_names,
                 play.signature, play.entrance]
        assert not any(re.search(r"\d", text) for text in words), lore["name"]  # code makes every number
    for row in draft["existing"]:
        CreaturePlay.model_validate({"id": row["id"], **row["play"]})


@pytest.mark.parametrize("world", sorted(_COUNTS))
def test_each_lives_in_its_region_s_band_and_each_region_has_its_own(world: str) -> None:
    draft = _draft(world)
    regions, places = draft["regions"], {place["id"]: place for place in draft["places"]}
    masters = {row["master"]["creature"]: region for region, row in regions.items() if row.get("master")}
    plays = [CreaturePlay.model_validate(row["play"]) for row in draft["creatures"]]
    for play in plays:
        assert set(play.regions) <= set(regions), play.id
        assert play.levels is not None
        if play.id in masters:  # a master: one level, above its band, one of a kind, with its signature
            band = regions[masters[play.id]]["band"]
            assert play.levels.low == play.levels.high > band["high"] and play.unique and play.signature
            continue
        assert not play.unique, play.id
        for region in play.regions:
            band = regions[region]["band"]
            assert play.levels.low <= band["high"] and play.levels.high >= band["low"], (play.id, region)
    lived = {region for play in plays for region in play.regions}
    assert lived == set(regions)  # every region gets a creature of its own
    for creature, region in masters.items():
        lair = places[regions[region]["master"]["lair"]]
        assert lair["region_id"] == region and lair["hidden"] is True and lair["kind"] in {"lair", "tower", "cave"}
        assert creature in {play.id for play in plays} | {row["id"] for row in draft["existing"]}


def test_the_market_road_draft_names_its_own_regions_places_and_creatures() -> None:
    source = json.loads((_ROOT / "resources" / "examples" / "rpg" / "world-bundles" / "the-market-road"
                         / "world.source.json").read_text(encoding="utf-8"))["revision"]
    draft = _draft("the-market-road")
    regions = {row["id"] for row in source["canon"]["regions"]}
    places = {row["id"] for row in source["topology"]["locations"]}
    creatures = {row["id"]: row["name"] for row in source["canon"]["bestiary"]}
    assert set(draft["regions"]) <= regions
    assert all(place["near"] in places and place["id"] not in places for place in draft["places"])
    assert {row["id"] for row in draft["existing"]} <= set(creatures)
    assert not {row["lore"]["name"] for row in draft["creatures"]} & set(creatures.values())
    assert {change["quest"] for change in draft["quest_changes"]} <= {row["id"] for row in source["canon"]["quests"]}

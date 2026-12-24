"""Prices and attacks in a world's own data (docs/rpg/design/action-points.md, sections 3 and 6, build step 6): an item's,
an ability's and a creature's points from its author to the fight, the mark that says a world's things name their
prices, and what keeps such a world from publishing."""
from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, world_source
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_checks import creature_findings, gear_findings
from app.apps.rpg.genesis.worlds.play_section_publication import merge_authored_play_sections, names_prices
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, session_world_model
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    draft_findings,
    parse_play_sections,
    play_sections_document,
    with_play_sections,
)
from app.apps.rpg.rules.combat import distance, points
from app.apps.rpg.rules.combat.fighters import blow_price
from app.apps.rpg.rules.interactions import gear_items
from app.apps.rpg.rules.player import tree as growth_tree

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"
KNIFE = {"id": "item:shiv", "name": "Glass Shiv", "type": "weapon", "rarity": "common", "effect": "a shard, wrapped",
         "equipment": {"slot": "main_hand", "stats": {"damage_min": 1, "damage_max": 3}}}
DRAUGHT = {"id": "item:draught", "name": "Red Draught", "type": "potion", "rarity": "common", "effect": "restores health"}
CLOAK = {"id": "item:cloak", "name": "Grey Cloak", "type": "cloak", "rarity": "common", "effect": "warm"}


def _canon(**extra) -> dict:
    return {"items": [KNIFE, DRAUGHT, CLOAK], "bestiary": [], **extra}


def _findings(canon: dict) -> list[str]:
    sections, found = parse_play_sections(canon)
    return [*found, *gear_findings(canon, sections), *creature_findings(canon, sections)]


def _wolf(*attacks: dict, **extra) -> dict:
    return {"id": "creature:wolf", "name": "Wolf", "threat": "low", "traits": [], **extra,
            "stats": {"level": 1, "hp": 9, "defense": 11, "damage_min": 1, "damage_max": 4, "xp_value": 25},
            "levels": {"low": 1, "high": 1}, "attacks": list(attacks)}


def _bite(cost: int = 4, high: int = 2, **extra) -> dict:
    return {"name": "Bite", "points": cost, "damage_min": 1, "damage_max": high, **extra}


# -- an item's price -----------------------------------------------------------------------------------------------------
def test_an_items_price_goes_from_its_author_to_the_hand_that_holds_it() -> None:
    canon = _canon(items=[{**KNIFE, "points": 3}, {**DRAUGHT, "points": 6, "a_turn": 1}, {**CLOAK, "points": 3}])
    model = session_world_model(SimpleNamespace(canon=canon, topology={}, world_id="world:x", revision=1,
                                                entity_manifest={}), SimpleNamespace(starting_location_id=""))
    simulation = {"world_model": model}
    made = {item_id: gear_items.make(simulation, item_id).gear for item_id in ("item:shiv", "item:draught", "item:cloak")}
    assert made["item:shiv"]["points"] == 3
    assert (made["item:draught"]["points"], made["item:draught"]["a_turn"]) == (6, 1)
    shiv = gear_items.make(simulation, "item:shiv")
    simulation["player_state"] = {"inventory_state": {
        "items": [{"item_id": shiv.item_id, "name": shiv.name, "qty": 1, "definition_id": "item:shiv", "gear": shiv.gear}],
        "equipment": {"main_hand": shiv.item_id}}}
    assert blow_price(simulation) == 3  # its own price, where a knife that names none costs 2
    assert "points" not in made["item:cloak"]  # what is worn costs nothing to use
    # One that names none is the same snapshot as before, so its id is the same.
    plain = gear_items.make({"world_model": {"items": [KNIFE]}}, "item:shiv").gear
    assert "points" not in plain and "a_turn" not in plain


def test_the_lores_own_price_is_the_one_world_forge_chose() -> None:
    entity = {"id": "ent:equipment:coilgun", "kind": "equipment", "name": "Coilgun", "item_kind": "rifle", "rarity": "rare",
              "action_points": "7"}
    row = lore_rows({"entities": [entity]}, "items")[0]
    assert (row["kind"], row["points"]) == ("rifle", 7)
    assert lore_rows({"entities": [{**entity, "points": 5}]}, "items")[0]["points"] == 5  # the author's own comes first


def test_a_world_with_the_mark_publishes_no_weapon_or_thing_to_use_without_a_price() -> None:
    assert _findings(_canon()) == []  # a world from before plays at the kinds' prices
    marked = _canon(names_prices=True)
    assert _findings(marked) == ["play_section_no_price:items:item:shiv", "play_section_no_price:items:item:draught"]
    priced = _canon(names_prices=True, items=[{**KNIFE, "points": 2}, {**DRAUGHT, "points": 4}, CLOAK])
    assert _findings(priced) == []
    # One out of bounds is refused anywhere; something installed is no weapon for its name.
    assert _findings(_canon(items=[{**KNIFE, "points": 1}])) == ["play_section_bad_price:items:item:shiv"]
    arm = {"id": "ent:aug:arm", "kind": "augmentation", "name": "Monoblade Arm"}
    assert _findings({"names_prices": True, "entities": [arm]}) == []


def test_the_mark_is_set_as_a_world_is_begun_and_written_in_as_it_is_published() -> None:
    from app.apps.rpg.genesis.worlds.contracts import WorldReleaseDocument, WorldRevisionDocument
    from app.apps.rpg.genesis.worlds.world_source import compile_world

    assert names_prices({"metadata": {"names_prices": True}}) and not names_prices({"metadata": {}})
    source = copy.deepcopy(world_source(STARTER))
    source["revision"]["canon"].pop("names_prices")
    compiled = compile_world(source)
    revision = WorldRevisionDocument.model_validate(compiled["world_revisions"][0]["document"])
    release = WorldReleaseDocument.model_validate(compiled["world_releases"][0]["document"])
    assert merge_authored_play_sections(revision, release, None) == (revision, release)
    marked, _ = merge_authored_play_sections(revision, release, None, priced=True)
    assert marked.canon["names_prices"] is True
    for item in source["revision"]["canon"]["items"]:
        item.pop("points", None)
    bare = WorldRevisionDocument.model_validate(compile_world(source)["world_revisions"][0]["document"])
    with pytest.raises(ValueError, match="play_section_no_price:items:item:healing-potion"):
        merge_authored_play_sections(bare, release, None, priced=True)


# -- a creature's attacks ------------------------------------------------------------------------------------------------
def test_a_creatures_attacks_are_all_blows_or_all_shots_it_can_pay_for() -> None:
    _, found = parse_play_sections({"bestiary": [_wolf(_bite(), {**_bite(), "name": "Spit", "mode": "shot"})]})
    assert found == ("play_section_invalid:bestiary[0]:creature_attacks_mix_blows_and_shots",)
    _, found = parse_play_sections({"bestiary": [_wolf(_bite(cost=8), points=6)]})
    assert found == ("play_section_invalid:bestiary[0]:creature_attack_dearer_than_its_points",)
    _, found = draft_findings({"bestiary": [{"id": "creature:wolf", "points": 15}]})
    assert found and found[0].startswith("play_section_invalid:bestiary.0.points")


def test_a_creatures_worst_whole_turn_is_held_to_its_levels_band() -> None:
    from app.apps.rpg.rules.budgets import derived

    assert derived(1).creature.damage_max.high == 5
    assert _findings(_canon(bestiary=[_wolf(_bite())])) == []  # twice for 2: 4 at most
    over = ["play_section_turn_over_band:bestiary:creature:wolf"]
    assert _findings(_canon(bestiary=[_wolf(_bite(high=3))])) == over  # each alone is under it, both are 6
    assert _findings(_canon(bestiary=[_wolf(_bite(high=3, a_turn=1), _bite(high=2, a_turn=1))])) == []
    # What its build adds comes once a turn and is meant to lift it: not counted. A rank its author gives raises the band.
    assert _findings(_canon(bestiary=[_wolf(_bite(), archetype="striker")])) == []
    assert _findings(_canon(bestiary=[_wolf(_bite(high=3), rank="elder")])) == []  # an elder's own: up to 6
    # One that names no attacks isn't checked: a bundled alpha is written above its band.
    assert _findings(_canon(bestiary=[{**_wolf(), "stats": {**_wolf()["stats"], "damage_max": 40}}])) == []
    # At every level it can be met at: a band's numbers grow slower than a small attack's rounding.
    assert all(points.worst_turn({"attacks": [_bite(high=high)], "points": 8}) == 2 * high for high in (1, 2, 3))


def test_a_creatures_attacks_reach_the_fight_and_the_editor() -> None:
    canon = _canon(bestiary=[_wolf(_bite(a_turn=1), _bite(cost=3, high=1, name="Claw"), points=10)])
    row = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]["creature:wolf"]
    assert row["points"] == 10 and [attack["name"] for attack in row["attacks"]] == ["Bite", "Claw"]
    assert points.foes(row) == 10 and len(points.attacks_used(row, 10, shoots=False)) == 3  # a bite, then two claws
    document = play_sections_document(canon)
    assert document["bestiary"][0]["points"] == 10 and len(document["bestiary"][0]["attacks"]) == 2
    draft, found = draft_findings(document)
    assert not found and with_play_sections(canon, draft)["bestiary"][0]["attacks"][0]["a_turn"] == 1
    assert bundle_version({"canon": canon}) == 4


def test_a_creature_shoots_when_its_attacks_are_shots_whatever_its_name() -> None:
    assert distance.ranged_foe({"name": "Wolf", "attacks": [{**_bite(), "mode": "shot"}]})
    assert not distance.ranged_foe({"name": "Bandit Archer", "attacks": [{**_bite(), "mode": "blow"}]})
    assert distance.ranged_foe({"name": "Bandit Archer"})


# -- abilities -----------------------------------------------------------------------------------------------------------
def test_a_drafted_ability_that_strikes_names_its_price() -> None:
    blow = {"ability_id": "slash", "effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "target",
                                                     "amount": -8}]}
    heal = {"ability_id": "mend", "effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "self", "amount": 8}]}
    assert growth_tree.strikes(blow) and not growth_tree.strikes(heal)
    assert growth_tree.price_errors({"abilities": [blow, heal]}) == [
        "ability slash: it strikes, so it names its points (3 to 8): what using it costs in a fight"]
    assert growth_tree.price_errors({"abilities": [{**blow, "points": 5}, heal]}) == []
    tree = json.loads((BUNDLES / "the-market-road" / "progression-tree.json").read_text(encoding="utf-8"))
    tree["abilities"][0]["points"], tree["abilities"][1]["a_turn"] = 2, 9
    errors = growth_tree.validate_tree(tree)
    assert any(line.endswith("points from 3 to 8") for line in errors)
    assert any(line.endswith("a_turn from 1 to 3") for line in errors)
    kept = growth_tree.normalized_tree({"abilities": [{**blow, "points": 5, "a_turn": 2}, heal]}, source="world")
    assert (kept["abilities"][0]["points"], kept["abilities"][0]["a_turn"]) == (5, 2)
    assert "points" not in kept["abilities"][1]


# -- the shared file, and the worlds that come with the game -------------------------------------------------------------
def test_a_shared_file_has_version_4_when_anything_in_it_names_points() -> None:
    assert bundle_version({"world": {"title": "Old"}, "maps": [{"points": [[1, 2]]}]}) == 2
    for held in ({"names_prices": True}, {"items": [{"points": 4}]}, {"attacks": [{"a_turn": 1}]},
                 {"entities": {"ent:x": {"action_points": "4"}}}):
        assert bundle_version({"world": held}) == 4, held


@pytest.mark.parametrize("world", ["the-market-road", "aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds"])
def test_a_bundled_worlds_things_name_their_prices(world: str) -> None:
    tree = json.loads((BUNDLES / world / "progression-tree.json").read_text(encoding="utf-8"))
    assert growth_tree.price_errors(tree) == [] and growth_tree.validate_tree(tree) == []
    if world == "the-market-road":
        source = world_source(STARTER)
        canon = source["revision"]["canon"]
        assert source["world"]["metadata"]["names_prices"] is True and canon["names_prices"] is True
    else:
        if not (BUNDLES / f"{world}.omnix-world.zip").exists():
            pytest.skip("the bundle is materialized when it is needed")
        with zipfile.ZipFile(BUNDLES / f"{world}.omnix-world.zip") as archive:
            data, manifest = json.loads(archive.read("world.json")), json.loads(archive.read("manifest.json"))
        assert manifest["version"] == 5 and data["world"]["metadata"]["names_prices"] is True
        canon = data["world_revisions"][-1]["document"]["canon"] if data["world_revisions"] else {
            "names_prices": True, "entities": [row for topic in data["topics"] for row in topic["content"].get("entities") or ()]}
        assert canon["names_prices"] is True
    assert _findings(canon) == []


def test_a_bundled_wolf_bites_twice_for_what_its_one_blow_did() -> None:
    market = bestiary_mechanics(SimpleNamespace(canon=world_source(STARTER)["revision"]["canon"], revision=1))["creatures"]
    wolf = market["creature:market-road:icefang-wolf"]
    assert len(points.attacks_used(wolf, 8, shoots=False)) == 2 and points.worst_turn(wolf) == 14

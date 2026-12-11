"""What a creature is, how it fights, and the level it is met at (docs/rpg/design/enemies.md, step 3): kinds and
archetypes from generic words, a type's level range, the danger bands derived from the roads, ``level_for``'s
examples, the numbers at a level, a site boss's level, and the version-40 upgrade."""
from __future__ import annotations

import copy
import random
from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.rules import creature_kinds as kinds
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.exploration import _as_boss
from app.apps.rpg.session.upgrades.levels import upgrade_levels
from tests.unit.rpg.test_enemy_habitats import _BASE, WOLF, _document, _sim


def test_a_kind_and_an_archetype_come_from_generic_words_else_a_striking_beast() -> None:
    assert kinds.derived_kind("Glass Wight") == "undead"
    assert kinds.derived_kind("Rootbound Knight") == "humanoid"
    assert kinds.derived_kind("Cellar Rat") == "vermin"
    assert kinds.derived_kind("Quarry Husk", ["made of stone", "golem"]) == "construct"  # the traits, after the name
    assert kinds.derived_kind("Hollow Thing") == "beast" and kinds.matched_kind("Hollow Thing") == ""
    assert kinds.derived_archetype("Bandit Archer") == "ranged"
    assert kinds.derived_archetype("Hulking Brute") == "brute"
    assert kinds.derived_archetype("Rat", group="swarm") == "swarm"
    assert kinds.derived_archetype("Wolf") == "striker"


def test_a_type_has_a_range_of_levels_from_its_one_written_level() -> None:
    assert kinds.level_range(1) == {"low": 1, "high": 4}
    assert kinds.level_range(5) == {"low": 4, "high": 8}
    assert kinds.level_range(6, single=True) == {"low": 6, "high": 6}  # a boss, a unique creature, a master
    written = kinds.kind_fields("Wolf", level=3, levels={"low": 2, "high": 7})
    assert written["levels"] == {"low": 2, "high": 7}  # its author's range wins


def test_a_worlds_creatures_get_kind_archetype_levels_and_speech() -> None:
    canon = {"bestiary": [
        {"id": "creature:wight", "name": "Glass Wight", "threat": "high"},
        {"id": "creature:archon", "name": "Hollow Archon", "threat": "legendary"},  # no kind word: talks by its lore
        {"id": "creature:knight", "name": "Rootbound Knight", "threat": "medium", "speaks": False},  # author's word
        {"id": "creature:rat", "name": "Cellar Rat", "threat": "low", "traits": ["swarm"]},
    ]}
    rows = bestiary_mechanics(SimpleNamespace(revision=1, canon=canon))["creatures"]
    assert (rows["creature:wight"]["kind"], rows["creature:wight"]["levels"]) == ("undead", {"low": 4, "high": 8})
    assert rows["creature:wight"]["speaks"] is False  # an undead's speech is by its lore
    assert rows["creature:archon"]["kind"] == "beast" and rows["creature:archon"]["speaks"] is True
    assert rows["creature:archon"]["levels"] == {"low": 8, "high": 8}  # a boss has its one level
    assert rows["creature:knight"]["speaks"] is False
    assert (rows["creature:rat"]["group"], rows["creature:rat"]["archetype"]) == ("swarm", "swarm")


def _roads(document: dict) -> dict:
    """The fixture's regions joined by road: the vale (the opening's) to the north, the north to the marsh."""
    model = _sim(document)["world_model"]
    model["routes"] = [{"from": "loc:town", "to": "loc:waste"}, {"from": "loc:waste", "to": "loc:fen"}]
    return document


def test_danger_bands_rise_two_a_step_of_regions_from_the_opening() -> None:
    model = _sim(_roads(_document()))["world_model"]
    assert ecology.derived_bands(model) == {"region:marsh": {"low": 5, "high": 7},
                                            "region:north": {"low": 3, "high": 5},
                                            "region:vale": {"low": 1, "high": 3}}
    model["region_play"] = {"region:north": {"danger": {"low": 7, "high": 9}}}
    assert ecology.with_bands(model)["region:north"] == {"danger": {"low": 7, "high": 9}}  # an author's band is kept
    assert ecology.with_bands(model)["region:marsh"] == {"danger": {"low": 5, "high": 7}}


def test_the_opening_region_with_no_wild_place_starts_the_bands_at_its_wild_neighbour() -> None:
    document = _roads(_document())
    model = _sim(document)["world_model"]
    for place, row in model["locations"].items():  # the vale is all town: the north is the first wild region
        if row["region_id"] == "region:vale" and place != "loc:town":
            row["land"]["settlement"] = "loc:town"
    bands = ecology.derived_bands(model)
    assert bands["region:vale"] == bands["region:north"] == {"low": 1, "high": 3}
    assert bands["region:marsh"] == {"low": 3, "high": 5}


def _met_at(hero: int, band: tuple[int, int]) -> set[int]:
    document = _document()
    simulation = _sim(document)
    simulation["player_state"]["level"] = hero
    simulation["world_model"]["region_play"] = {"region:vale": {"danger": {"low": band[0], "high": band[1]}}}
    creature = {**WOLF, "levels": {"low": 2, "high": 7}}
    return {ecology.level_for(simulation, creature, "loc:wood", random.Random(seed)) for seed in range(40)}


def test_the_level_a_creature_is_met_at_follows_the_band_nudged_toward_the_hero() -> None:
    assert _met_at(1, (1, 3)) == {2} and _met_at(3, (1, 3)) == {3}  # its own lowest level wins over the band's
    assert _met_at(5, (1, 3)) == {3, 4}  # clamped to 3, nudged a seeded step toward the hero
    assert _met_at(5, (7, 9)) == {6, 7}  # a weak hero in the north
    assert _met_at(2, (1, 3)) == {2}  # inside the band: no nudge


def test_a_creatures_numbers_scale_with_its_level_and_its_archetype() -> None:
    plain = {**_BASE, "level": 3, "hp": 20, "damage_min": 2, "damage_max": 6, "defense": 12, "xp_value": 60}
    assert kinds.numbers_at(plain, 3)["hp"] == 20  # its written numbers at its written level
    higher = kinds.numbers_at(plain, 7)
    assert higher["hp"] == round(20 * (6 + 4.5 * 7) / (6 + 4.5 * 3)) and higher["xp_value"] == 140
    assert higher["damage_max"] == round(6 * 10 / 6) and higher["level"] == 7
    brute = kinds.numbers_at({**plain, "archetype": "brute"}, 3)
    assert (brute["hp"], brute["damage_max"], brute["defense"]) == (26, 7, 11)
    guardian = kinds.numbers_at({**plain, "archetype": "guardian"}, 3)
    assert guardian["armor"] == 2 and guardian["defense"] == 13


def test_a_site_boss_is_met_a_level_above_the_hero_lowered_until_it_fits() -> None:
    document = _document({**WOLF, "levels": {"low": 1, "high": 6}})
    simulation = _sim(document)
    assert _as_boss(simulation, "creature:wolf")["level"] == 2  # level 1 hero: 2, which fits
    tough = _document({**WOLF, "hp": 40, "levels": {"low": 1, "high": 6}})  # toughness 2: lowered to fit
    boss = _as_boss(_sim(tough), "creature:wolf")
    assert boss is not None and boss["level"] == 1
    huge = _document({**WOLF, "level": 9, "hp": 120, "levels": {"low": 9, "high": 9}})
    assert _as_boss(_sim(huge), "creature:wolf") is None  # never below its lowest


def test_a_creature_with_no_habitats_lives_where_its_kind_does_and_where_the_world_sends_it() -> None:
    document = _document({**_BASE, "definition_id": "creature:echo", "name": "Echo Wolf"})
    simulation = _sim(document)
    simulation["causal_world_runtime"] = {"pressure_plan": {"pressures": [
        {"pressure_id": "pressure:howls", "next_tick_delta": {"target_id": "region:marsh"},
         "levers": [{"action": "defeat:creature:echo", "effect": "lower", "amount": 5}]}]}}
    habitats = ecology.kind_habitats(simulation)["creature:echo"]
    assert {"forest", "fields", "snow"} <= set(habitats["terrains"]) and "swamp" in habitats["terrains"]
    assert habitats["site_kinds"] == ["cave", "lair"]


def test_a_creature_the_world_sends_somewhere_it_could_not_live_still_lives_there() -> None:
    # Its words say camps, and the marsh it is sent into has none: it keeps its camps and gains the marsh's ground.
    brute = {**_BASE, "definition_id": "creature:brute", "name": "Camp Brute",
             "habitats": {"terrains": [], "site_kinds": ["camp"]}}
    document = _document(brute, WOLF)
    simulation = _sim(document)
    assert not ecology.lives_in_region(simulation, brute, "region:marsh")
    simulation["causal_world_runtime"] = {"pressure_plan": {"pressures": [
        {"pressure_id": "pressure:raids", "next_tick_delta": {"target_id": "region:marsh"},
         "levers": [{"action": "defeat:creature:brute", "effect": "lower", "amount": 5}]},
        {"pressure_id": "pressure:howls", "next_tick_delta": {"target_id": "region:vale"},
         "levers": [{"action": "defeat:creature:wolf", "effect": "lower", "amount": 5}]}]}}
    placed = ecology.kind_habitats(simulation)
    assert placed["creature:brute"] == {"terrains": ["swamp"], "site_kinds": ["camp"]}
    assert "creature:wolf" not in placed  # the wolf already lives somewhere it is sent: left as it is
    assert ecology.lives_at(simulation, {**brute, "habitats": placed["creature:brute"]}, "loc:fen")


def test_a_creature_of_the_ruins_lives_in_a_ruin_site() -> None:
    wight = {**_BASE, "definition_id": "creature:wight", "name": "Wight",
             "habitats": {"terrains": ["ruin"], "site_kinds": ["crypt"]}}
    document = _document(wight)
    document["simulation_state"]["world_model"]["locations"]["loc:fallen"] = {
        "name": "Fallen Keep", "region_id": "region:vale", "region_name": "Vale",
        "land": {"kind": "site", "site": "ruin", "setting": "forest", "terrain": "temperate"}}
    simulation = _sim(document)
    assert ecology.site_kind_of(simulation, "loc:fallen") == "ruin" and ecology.terrain_of(simulation, "loc:fallen") == "forest"
    assert ecology.lives_at(simulation, wight, "loc:fallen")
    assert not ecology.lives_at(simulation, wight, "loc:wood")


def test_the_upgrade_gives_kinds_levels_and_bands_and_keeps_what_was_written() -> None:
    skeleton = {**_BASE, "definition_id": "creature:skeleton", "name": "Skeleton", "level": 3, "speaks": True}
    document = _roads(_document(WOLF, skeleton, {**_BASE, "definition_id": "creature:old", "name": "Old Bear",
                                                 "boss": True, "level": 5}))
    upgraded = upgrade_levels(copy.deepcopy(document))
    rows = _sim(upgraded)["campaign_mechanics"]["creatures"]
    assert (rows["creature:wolf"]["kind"], rows["creature:wolf"]["levels"]) == ("beast", {"low": 1, "high": 4})
    assert rows["creature:wolf"]["habitats"] == WOLF["habitats"]  # its own habitats are kept
    assert rows["creature:skeleton"]["kind"] == "undead" and rows["creature:skeleton"]["speaks"] is True
    assert rows["creature:skeleton"]["habitats"] == {"terrains": ["ruin"], "site_kinds": ["crypt"]}
    assert rows["creature:old"]["levels"] == {"low": 5, "high": 5}
    assert _sim(upgraded)["world_model"]["region_play"]["region:north"] == {"danger": {"low": 3, "high": 5}}
    assert upgrade_levels(copy.deepcopy(upgraded)) == upgraded  # once is enough


def test_accuracy_moves_a_point_each_four_levels_from_the_written_one_either_way() -> None:
    from app.apps.rpg.rules.creature_kinds import numbers_at

    written = {"level": 6, "levels": {"low": 1, "high": 12}}
    at = {level: numbers_at(written, level)["accuracy_bonus"] for level in (2, 3, 5, 6, 7, 9, 10)}
    assert at == {2: -1, 3: 0, 5: 0, 6: 0, 7: 0, 9: 0, 10: 1}


def test_a_creature_drawn_as_fitting_is_met_within_the_budget_itself() -> None:
    from app.apps.rpg.rules import ecology
    from tests.unit.rpg.test_enemy_habitats import WOLF, _document, _sim

    # An authored elder is priced as the elder it is met as, not as a young one: here it does not fit.
    elder = {**WOLF, "definition_id": "creature:elder-wolf", "name": "Elder Wolf", "rank": "elder", "level": 2,
             "levels": {"low": 1, "high": 10}}
    sim = _sim(_document(WOLF, elder))
    sim["player_state"]["level"] = 2
    budget = ecology.danger_high(sim)
    assert ecology._cheapest(sim, "creature:elder-wolf", "loc:wood") > budget
    for key in range(120):
        met = ecology.compose_encounter(sim, place="loc:wood", purpose="test", seed_key=str(key))
        assert ecology.member_cost(sim, met["members"][0]) <= budget, (key, met["members"][0])
    alone = _sim(_document(elder))  # with nothing that fits, it is the nearest, met within one rank's step
    alone["player_state"]["level"] = 2
    met = ecology.compose_encounter(alone, place="loc:wood", purpose="test", seed_key="1")
    assert budget < ecology.member_cost(alone, met["members"][0]) <= budget * ecology.RANK_STEP

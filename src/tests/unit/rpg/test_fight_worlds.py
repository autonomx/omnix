"""What a world says of how its creatures and people fight on the squares, from its author or World Forge to the fight
and back through the editor (fight-tactics.md, 13; scenarios 24, 39, 40 and 42)."""
from __future__ import annotations

import copy
import importlib.util
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.fight_checks import fight_notes
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_checks import creature_findings
from app.apps.rpg.genesis.worlds.power_checks import _untouched
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, session_world_model
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    draft_findings, parse_play_sections, play_sections_document, with_play_sections)
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.fighters import person_foe
from app.apps.rpg.rules.combat.habits import fitted, moves_of, takes_up

WORLDS = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles"
STATS = {"level": 3, "hp": 30, "defense": 11, "damage_min": 1, "damage_max": 4, "xp_value": 25}
FIELDS = {"moves": "hold", "tactics": "caster", "size": 2, "reach": 2, "pace": "slow"}
TURNS = {"moves": "surround", "tactics": "pack", "pace": "quick"}
OGRE, WOLF, RAT = "creature:ogre", "creature:wolf", "creature:rat"
ARCHER, SPITTER = "creature:archer", "creature:spitter"


def _canon(*rows: dict[str, Any]) -> dict[str, Any]:
    return {"bestiary": [{"name": row["id"].split(":")[1].title(), "threat": "low", "traits": [], **row} for row in rows]}


def _edited(canon: dict[str, Any], document: dict[str, Any] | None = None) -> dict[str, Any]:
    """The canon as it is after the editor read it, saved it (as JSON) and it was published."""
    draft, found = draft_findings(document or play_sections_document(canon))
    assert draft is not None and found == ()
    again, found = draft_findings(draft.model_dump(mode="json"))
    assert again is not None and found == ()
    return with_play_sections(canon, again)


def _in_a_fight(canon: dict[str, Any], creature_id: str) -> dict[str, Any]:
    mechanics = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))
    row = instantiate_campaign_creature({"campaign_mechanics": mechanics}, creature_id)
    assert row is not None
    return fitted(row)


def _findings(canon: dict[str, Any]) -> list[str]:
    sections, found = parse_play_sections(canon)
    return [*found, *creature_findings(canon, sections)]


# -- from an author to a fight (scenarios 24 and 39) ----------------------------------------------------------------------
def test_every_field_goes_from_a_bundle_to_a_fight_and_back_through_the_editor() -> None:
    canon = _canon({"id": OGRE, "stats": STATS, **FIELDS, "phases": [{"at": 0.5, **TURNS}]})
    for world in (canon, _edited(canon), _edited(_edited(canon))):
        row = _in_a_fight(world, OGRE)
        assert {key: row.get(key) for key in FIELDS} == FIELDS
        assert {key: row["phases"][0].get(key) for key in TURNS} == TURNS
    [creature] = play_sections_document(_edited(canon))["bestiary"]
    assert {key: creature[key] for key in FIELDS} == FIELDS


def test_a_persons_way_of_fighting_reaches_the_fight_and_never_the_player() -> None:
    from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon

    people = [{"id": "npc:gate", "name": "Oda", "role": "Clerk", "moves": "hold"},
              {"id": "npc:odd", "name": "Pell", "role": "Clerk", "moves": "sideways"}]
    model = session_world_model(SimpleNamespace(canon={"characters": people}, topology={}, world_id="world:x", revision=1,
                                                entity_manifest={}), SimpleNamespace(starting_location_id=""))
    told = model["npcs"]
    assert told["npc:gate"]["moves"] == "hold" and "moves" not in told["npc:odd"]
    assert moves_of(person_foe("npc:gate", told["npc:gate"])) == "hold"
    bible = project_published_canon({"characters": people}, campaign_id="c", canon_revision=1)
    assert bible["documents"] and "'moves'" not in repr(bible["documents"]) and "hold" not in repr(bible["documents"])


@pytest.mark.parametrize("field", [{"size": 2}, {"moves": "hold"}, {"phases": [{"at": 0.4, "damage_bonus": 1}]}])
def test_a_creature_with_only_one_of_them_is_kept(field: dict[str, Any]) -> None:
    canon = _canon({"id": OGRE}, {"id": RAT, "stats": STATS})
    document = play_sections_document(canon)
    assert [row["id"] for row in document["bestiary"]] == [RAT]
    document["bestiary"].append({"id": OGRE, **field})
    published = _edited(_edited(canon, document))
    [(key, value)] = field.items()
    row = _in_a_fight(published, OGRE)
    assert (row["phases"][0]["at"] if key == "phases" else row[key]) == (0.4 if key == "phases" else value)


# -- keeping away without a shot ------------------------------------------------------------------------------------------
def test_one_that_is_to_keep_away_has_something_to_shoot_with() -> None:
    fault = [f"play_section_creature_keeps_away_without_a_shot:bestiary:{WOLF}"]
    canon = _canon({"id": WOLF, "stats": STATS, "moves": "keep_away", "size": 2})
    assert _findings(canon) == fault and _in_a_fight(canon, WOLF)["size"] == 2
    assert moves_of(_in_a_fight(canon, WOLF)) == "press"  # played all the same, it comes on
    assert _findings(_canon({"id": WOLF, "stats": STATS, "phases": [{"at": 0.5, "moves": "keep_away"}]})) == fault
    assert _findings(_canon({"id": ARCHER, "moves": "keep_away"})) == []  # known only by its name, in the lore
    # Said to spit, and ``ranged`` by its archetype for that, with no attack of the kind: it presses.
    spitter = _in_a_fight(_canon({"id": SPITTER, "archetype": "ranged", "stats": STATS}), SPITTER)
    assert moves_of(spitter) == "press"


def test_a_phase_that_gives_only_a_habit_leaves_the_rest() -> None:
    row = _in_a_fight(_canon({"id": OGRE, "stats": STATS, **FIELDS, "phases": [{"at": 0.5, "moves": "press"}]}), OGRE)
    begun = {key: row["phases"][0].get(key) or "" for key in ("moves", "tactics", "pace")}
    takes_up(row, **begun)
    assert (moves_of(row), row["tactics"], row["pace"], row["size"]) == ("press", "caster", "slow", 2)


def test_one_too_big_for_the_only_places_it_lives_in_is_a_note() -> None:
    def notes(**row: Any) -> list[str]:
        canon = _canon({"id": OGRE, "stats": STATS, **row})
        return fight_notes(canon, parse_play_sections(canon)[0])

    note = f"play_section_creature_too_big_for_its_sites:bestiary:{OGRE}"
    assert notes(size=3, site_kinds=["cellar", "sewer"]) == [note]
    assert notes(size=2, site_kinds=["cellar"]) == notes(size=3, site_kinds=["cellar", "cave"]) == []
    assert notes(size=3, site_kinds=["cellar"], terrains=["hills"]) == notes(size=3) == []


# -- what World Forge says of them (scenario 40) --------------------------------------------------------------------------
def _threat(threat_id: str, name: str, **fields: Any) -> dict[str, Any]:
    return {"id": threat_id, "kind": "threat", "name": name, "threat_level": "medium", **fields}


FORGED = {"entities": {row["id"]: row for row in (
    _threat("thr:wolf", "Ash Wolf", creature_kind="beast", archetype="striker", company="pack", fights_by="ambushes",
            fights_from="surround", pace_word="quick"),
    _threat("thr:ogre", "Hill Ogre", creature_kind="humanoid", archetype="brute", company="solitary", build="large"),
    _threat("thr:rat", "Cellar Rat", creature_kind="vermin", archetype="swarm", company="swarm",
            fights_from="keep_away"))}}


def test_what_world_forge_said_outlives_an_author_who_changes_another_creature() -> None:
    def told(canon: dict[str, Any]) -> dict[str, tuple[Any, ...]]:
        creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]
        return {key: tuple(row.get(word) for word in ("kind", "archetype", "group", "behaviour", "moves", "size", "pace"))
                for key, row in creatures.items()}

    before = told(FORGED)
    assert before["thr:wolf"] == ("beast", "striker", "pack", "ambushes", "surround", None, "quick")
    assert before["thr:ogre"][:3] == ("humanoid", "brute", "solitary") and before["thr:ogre"][5] == 2
    assert before["thr:rat"][4] is None  # it has nothing to shoot with, so the word goes and it isn't refused
    canon = {**FORGED, "bestiary": lore_rows(FORGED, "bestiary")}
    document = {"bestiary": [{"id": "thr:rat", "loot": [{"item_id": "item:tail", "chance": 1.0}]}]}
    published = _edited(canon, document)
    after = told(published)
    assert after["thr:wolf"] == before["thr:wolf"] and after["thr:ogre"] == before["thr:ogre"]
    # A growth tree is held to the same kinds as before: what works on the living alone is nothing to a barrow's dead.
    dead = {"entities": {**FORGED["entities"], "thr:dead": _threat("thr:dead", "The Kept", creature_kind="undead")}}
    dead["bestiary"] = lore_rows(dead, "bestiary")
    tree = {"skills": [{"skill_id": "whispering", "role": "power"}],
            "paths": [{"path_id": "whisper", "skills": ["whispering"]}],
            "abilities": [{"ability_id": "dread", "path_id": "whisper", "kind": "active", "power": "magic", "harm": "mind",
                           "carried_by": "itself", "rolls_with": "whispering",
                           "effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -20}]}]}
    again = _edited(dead, document)
    assert _untouched(again, tree) == _untouched(dead, tree) == ["play_section_path_cannot_touch:progression:whisper"]
    document["bestiary"].append({"id": "thr:ogre", "size": 1})
    assert "size" not in _in_a_fight(_edited(canon, document), "thr:ogre")


# -- a bundle's version (scenario 42) --------------------------------------------------------------------------------------
LORE = [{"fights_from": "surround"}, {"build": "large"}, {"pace_word": "slow"}]


@pytest.mark.parametrize("held", [
    *({"bestiary": [{"id": OGRE, key: value}]} for key, value in FIELDS.items()),
    *({"bestiary": [{"id": OGRE, "phases": [{"at": 0.5, key: value}]}]} for key, value in TURNS.items()),
    *({"entities": {"thr:x": {"kind": "threat", **words}}} for words in LORE),
    {"characters": [{"id": "npc:oda", "moves": "hold"}]}, {"entities": {"npc:oda": {"kind": "npc", "moves": "hold"}}}])
def test_a_world_with_any_one_of_them_needs_the_newest_install(held: dict[str, Any]) -> None:
    assert bundle_version({"canon": held}) == 5
    assert bundle_version({"world": {"metadata": {"play_sections": {"document": copy.deepcopy(held)}}}}) == 5


def test_a_world_with_none_of_them_keeps_the_number_it_has() -> None:
    carried = {"creature_archetype": "brute", "creature_behaviour": "fights", "creature_kind": "beast",
               "creature_company": "pack"}
    for held in ({"bestiary": [{"id": OGRE, "size": None, "moves": "", "stats": STATS}]},
                 {"entities": {"thr:x": {"kind": "threat", **carried}}},
                 {"locations": [{"id": "loc:x", "kind": "location", "size": 2, "pace": "slow", "reach": 1}]},
                 {"characters": [{"id": "npc:oda", "size": 2, "moves": "about a good deal"}]},
                 {"items": [{"id": "item:x", "kind": "item", "size": 1, "moves": "hold"}]}):
        assert bundle_version({"canon": held}) == 2, held


# -- the shipped worlds ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("world", "creature", "said"), [
    ("the-market-road", "creature:market-road:icefang-alpha", {"moves": "press", "size": 3, "reach": 2, "pace": "quick"}),
    ("aurelia-echoes-beyond-the-gate", "creature:sky-manta", {"moves": "press", "size": 2, "pace": "quick"}),
    ("vesper-9-city-of-borrowed-minds", "ent:threats:pale-choir-drones", {"moves": "hold", "size": 2, "pace": "slow"})])
def test_a_shipped_world_says_how_its_creatures_fight(world: str, creature: str, said: dict[str, Any], tmp_path: Any) -> None:
    source = WORLDS / world
    spec = importlib.util.spec_from_file_location(f"materialize_{world.replace('-', '_')}", source / "materialize.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with zipfile.ZipFile(module.materialize_bundle(source, tmp_path / "world.zip")) as bundle:
        manifest, data = json.loads(bundle.read("manifest.json")), json.loads(bundle.read("world.json"))
    assert manifest["version"] == bundle_version(data) == 7
    if data["world_revisions"]:
        revision = data["world_revisions"][-1]
        canon = (revision.get("document") or revision)["canon"]
    else:  # a draft: its lore stands in its topics, and what it plays by waits to be published
        draft, found = draft_findings(data["world"]["metadata"]["play_sections"]["document"])
        assert draft is not None and found == ()
        lore = [row for topic in data["topics"] if topic["topic_id"] == "threats" for row in topic["content"]["entities"]]
        canon = with_play_sections({"entities": {row["id"]: row for row in lore}}, draft)
    row = _in_a_fight(canon, creature)
    assert {key: row.get(key) for key in said} == said
    assert not [code for code in _findings(canon) if "keeps_away" in code or "too_big" in code]

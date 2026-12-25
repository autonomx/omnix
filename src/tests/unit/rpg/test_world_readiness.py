"""What a world gives each game system (genesis/worlds/world_readiness.py; world-forge.md, 4a)."""
from __future__ import annotations

from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument
from app.apps.rpg.genesis.worlds.world_readiness import world_readiness


def _rows(world, canon=None):
    revision = None if canon is None else WorldRevisionDocument(world_id="world:w", revision=1, title="W", canon=canon)
    return {row["system"]: row for row in world_readiness(world, revision)}


def test_a_forged_worlds_lore_is_inferred_and_what_it_never_wrote_is_missing() -> None:
    canon = {
        "characters": [{"id": "npc:a", "name": "Ash", "profile": {"warmth": 2}},
                       {"id": "npc:b", "name": "Bran", "recruitable": "story", "personal_story": "Find the ship."},
                       {"id": "npc:c", "name": "Cole"}],
        "bestiary": [{"id": "creature:rat", "name": "Rat", "behaviour": "flees_when_hurt"}, {"id": "creature:eel", "name": "Eel"}],
    }
    rows = _rows({"metadata": {}}, canon)
    assert rows["people"] == {"system": "people", "source": "written", "written": 1, "total": 3}
    assert rows["companions"] == {"system": "companions", "source": "written", "written": 1, "total": 3}
    assert rows["bestiary"] == {"system": "bestiary", "source": "written", "written": 1, "total": 2}
    assert rows["quests"]["source"] == "missing"  # no quest anywhere in its lore
    assert {rows[name]["source"] for name in ("economy", "routines", "knowledge", "pressures", "consequences")} == {"inferred"}
    assert rows["main_story"]["source"] == "missing"
    assert (rows["ability_tree"]["source"], rows["atlas"]["source"]) == ("inferred", "inferred")  # generic tree, drawn maps


def test_people_without_profiles_are_inferred_and_the_worlds_own_story_tree_and_atlas_are_written() -> None:
    world = {"metadata": {"main_story": {"acts": [1]}, "progression_tree": {"paths": []}, "map_atlas": {"maps": []}}}
    rows = _rows(world, {"characters": [{"id": "npc:a", "name": "Ash"}]})
    assert (rows["people"]["source"], rows["companions"]["source"]) == ("inferred", "inferred")
    assert {rows[name]["source"] for name in ("main_story", "ability_tree", "atlas")} == {"written"}


def test_an_unpublished_world_has_nothing_to_play() -> None:
    rows = _rows({"metadata": {}})
    assert {rows[name]["source"] for name in ("people", "companions", "economy", "bestiary", "quests", "main_story")} == {"missing"}
    assert list(rows) == ["people", "companions", "economy", "routines", "knowledge", "pressures", "consequences",
                          "law", "politics", "belief", "brokers", "illnesses", "games", "professions", "travel",
                          "bestiary", "quests", "main_story", "ability_tree", "atlas"]


def test_a_forged_worlds_own_pressures_are_written_where_it_said_how_hard_they_press() -> None:
    canon = {"entities": [{"id": "prs:tolls", "kind": "pressure", "name": "Tolls", "intensity": "boiling"},
                          {"id": "prs:feud", "kind": "pressure", "name": "Feud"}]}
    assert _rows({"metadata": {}}, canon)["pressures"] == {"system": "pressures", "source": "written", "written": 1, "total": 2}
    old = {"entities": [{"id": "prs:feud", "kind": "pressure", "name": "Feud"}]}
    assert _rows({"metadata": {}}, old)["pressures"]["source"] == "inferred"  # read from its words alone


def test_what_a_world_has_of_its_own_is_written_and_what_every_world_has_is_not() -> None:
    plain = _rows({"metadata": {}}, {"travel": {"era": "future"}, "professions": {"trade_words": {"smith": "fitter"}}})
    assert {rows["system"]: rows["source"] for rows in plain.values() if rows["system"] in (
        "law", "politics", "belief", "brokers", "illnesses", "games", "professions", "travel")} == {
        "law": "missing", "politics": "missing", "belief": "missing", "brokers": "inferred", "illnesses": "inferred",
        "games": "inferred", "professions": "inferred", "travel": "inferred"}
    own = _rows({"metadata": {}}, {
        "factions": [{"id": "faction:a", "name": "A", "polity": {"kit": "feudal"}}],
        "belief": {"creeds": [{"id": "creed:a"}]}, "watch": [{"location_id": "place:a"}], "brokers": [{"id": "broker:a"}],
        "illnesses": {"kinds": {"fever": {"name": "Ash cough"}}}, "games": [{"id": "game:a"}],
        "professions": {"recipes": [{"id": "recipe:a"}]}, "travel": {"era": "past", "rides": [{"id": "ride:a"}]}})
    assert {own[name]["source"] for name in ("law", "politics", "belief", "brokers", "illnesses", "games",
                                             "professions", "travel")} == {"written"}
    assert (own["politics"]["written"], own["politics"]["total"]) == (1, 1)
    unpublished = _rows({"metadata": {}})
    assert {unpublished[name]["source"] for name in ("law", "brokers", "travel")} == {"missing"}

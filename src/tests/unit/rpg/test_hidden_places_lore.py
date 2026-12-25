"""A hidden place and the lore panel, the narrator's evidence and the entries a model writes (finds-and-old-stories.md, 4.4)."""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.forge.campaign_lore_location import _merge_published_world_canon, _portable_bible
from app.apps.rpg.genesis.forge.runtime_lore_materialization import scene_lore_is_told
from app.apps.rpg.genesis.worlds.hidden_lore import without_places
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon, with_what_was_found
from tests.unit.rpg.finds_world import finds_world
from tests.unit.rpg.test_finds_authoring import MILL, YARD, _revision
from tests.unit.rpg.test_hidden_places import CRYPT, CRYPT_ROW, _model

SECRET = "Marta lies in the vault below, not in the river."


def _projected(canon: dict[str, Any], topology: Any = None) -> dict[str, Any]:
    return project_published_canon(canon, campaign_id="c", canon_revision=1, topology=topology)


def _lore_canon() -> dict[str, Any]:
    canon = deepcopy(dict(_revision(**{CRYPT: {**CRYPT_ROW, "hidden_truth": SECRET}}).canon))
    page = {"document_id": "doc:crypt", "topic_id": "places", "title": "The Sorel Crypt", "full_text": "A low vault.",
            "visibility": "public", "entities": [CRYPT]}
    town = {"document_id": "doc:town", "topic_id": "places", "title": "The town", "visibility": "public",
            "full_text": "A quiet town. " + SECRET, "entities": [YARD, CRYPT]}
    return {**canon, "documents": [page, town],
            "facts": [{"id": "fact:1", "subject": CRYPT, "content": "Dry.", "entity_refs": [CRYPT]},
                      {"id": "fact:2", "subject": YARD, "content": "Paved.", "entity_refs": [YARD]}],
            "relationships": [{"id": "rel:1", "from": YARD, "to": CRYPT, "kind": "above"}],
            "retrieval_cards": [{"id": "card:fact:1", "fact_id": "fact:1", "content": "Dry."},
                                {"id": "card:fact:2", "fact_id": "fact:2", "content": "Paved."}],
            "indexes": {"card_count": 2, "lexical": {"sorel": ["card:fact:1"], "yard": ["card:fact:1", "card:fact:2"]},
                        "entities": {CRYPT: {"name": "The Sorel Crypt"}, YARD: {"name": "The Yard"}}},
            "story_threads": [{"id": "thread:1", "location_ids": [CRYPT]}],
            "discovery_state": {"pages": {"doc:crypt": "learned", "doc:town": "learned"}, "entities": {CRYPT: "learned", YARD: "learned"}}}


def test_nothing_about_a_hidden_place_is_in_the_projected_lore() -> None:
    shown = _projected(_lore_canon())
    text = json.dumps(shown)
    assert "Sorel" not in text and CRYPT not in text and "sorel" not in text and "doc:crypt" not in text
    assert [row["id"] for row in shown["facts"]] == ["fact:2"] == [row["fact_id"] for row in shown["retrieval_cards"]]
    assert shown["indexes"]["lexical"] == {"yard": ["card:fact:2"]} and shown["indexes"]["card_count"] == 1
    assert shown["story_threads"] == shown["relationships"] == []
    assert YARD in shown["entities"]


def test_a_hidden_places_secret_is_taken_out_of_the_other_pages_too() -> None:
    assert "Marta" not in json.dumps(_projected(_lore_canon()))


def test_a_secret_written_on_a_topology_row_counts_as_one() -> None:
    canon = {"summary": "A river town. " + SECRET, "regions": [{"id": "region:town", "name": "Town"}]}
    topology = {"locations": [{"id": YARD, "name": "The Yard", "region_id": "region:town"},
                              {"id": CRYPT, **CRYPT_ROW, "secrets": [SECRET]}]}
    text = json.dumps(_projected(canon, topology))
    assert "Marta" not in text and "Sorel" not in text and "river town" in text and "The Yard" in text


def test_a_world_that_hides_nothing_is_projected_as_it_was() -> None:
    bible = {"documents": [{"id": "x"}], "entities": {"a": []}, "facts": [], "indexes": {"lexical": {"w": []}}}
    assert without_places(bible, ()) == bible


def _campaign() -> dict[str, Any]:
    session = finds_world()
    model = session["simulation_state"]["world_model"]
    model["unfound"] = _model()["unfound"]
    model["locations"][YARD] = {"name": "The Yard", "exits": {}}
    model.update(texts={}, old_stories=[])
    return session


def test_the_find_brings_its_authors_page_and_entry_and_nothing_is_written_for_it() -> None:
    world = _projected(_lore_canon())
    session = _campaign()
    assert with_what_was_found(world, session) == world
    found, _ = reduce(session, [c.SiteFound(location_id=CRYPT, found_after=2)])
    before = json.dumps(world)
    lore = with_what_was_found(world, found)
    entry = lore["entities"][CRYPT]
    assert entry["description"] == CRYPT_ROW["description"] and entry["canon_source"] == "published_world"
    page = next(row for row in lore["documents"] if row.get("entity_refs") == [CRYPT])
    assert "low vault" in page["full_text"] and scene_lore_is_told(entry, lore["documents"], CRYPT)
    assert lore["discovery_state"]["entities"][CRYPT] == "learned"
    assert json.dumps(world) == before  # the projection the revision's campaigns share


def test_a_page_the_player_had_written_anew_stays() -> None:
    found, _ = reduce(_campaign(), [c.SiteFound(location_id=CRYPT, found_after=0)])
    world = with_what_was_found({}, found)
    page = next(iter(world["documents"]))
    merged = _merge_published_world_canon(world, {"documents": [{**page, "full_text": "Mine."}]}, campaign_id="c")
    assert [row["full_text"] for row in merged["documents"]] == ["Mine."]


def test_without_a_database_the_entry_is_there_too() -> None:
    session = _campaign()
    assert CRYPT not in json.dumps(_portable_bible(session))
    found, _ = reduce(session, [c.SiteFound(location_id=CRYPT, found_after=0)])
    assert _portable_bible(found)["entities"][CRYPT]["name"] == "The Sorel Crypt"
    assert MILL not in _portable_bible(found)["entities"]

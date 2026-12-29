"""What the web is sent of a world's library page is what its panels read (genesis/worlds/library_view.py)."""
from __future__ import annotations

import copy

from app.apps.rpg.genesis.worlds.library_view import library_list_view, library_view

DETAIL = {
    "ok": True, "world": {"id": "w"}, "hero_paths": [{"id": "p"}], "map_blueprints": [{"map_id": "m"}],
    "topics": [{"topic_id": "places", "provenance": {"long": 1},
                "content": {"entities": [{"id": "a"}], "facts": ["long"], "provenance": {"long": 1}}}],
    "revisions": [
        {"revision": 2, "content_hash": "h2", "creeds": [{"id": "c"}], "document": {
            "topology": {"locations": ["a"]}, "blueprint_requirements": [{"location_id": "a"}], "provenance": {"long": 1},
            "canon": {"facts": ["long"], "entities": {"a": {"name": "A", "presentation_source_fact_ids": ["f"]}}},
            "entity_manifest": {"entities": {"a": {"name": "old"}, "b": {"name": "B"}}}}},
        {"revision": 1, "content_hash": "h1", "document": {"canon": {"entities": {"a": {}}}}}],
    "releases": [{"release": 1, "document": {"certification": {"launch_ready": True, "advisory_audits": "long"},
                                             "indexes": {"lexical": "long", "starter_bubble": {"id": 1}}}}],
    "generation_runs": [{"run_id": "r", "status": "ready", "graph": {"nodes": 1}, "context": {"long": 1}, "settings": {"model": "m"},
                         "plan": {"topic_ids": ["places"], "publication": "long"},
                         "progress": {"percent": 100, "publication": "long"}}],
    "generation_topic_results": {"r": [{"candidate": "long"}]},
}


def test_the_parts_the_panels_read_are_sent_and_the_rest_is_not() -> None:
    before = copy.deepcopy(DETAIL)
    view = library_view(DETAIL)
    assert "long" not in repr(view) and DETAIL == before
    assert view["topics"] == [{"topic_id": "places", "provenance": {}, "content": {"entities": [{"id": "a"}]}}]
    newest, older = view["revisions"]
    assert newest["document"] == {
        "topology": {"locations": ["a"]}, "blueprint_requirements": [{"location_id": "a"}],
        "canon": {"entities": {"a": {"name": "A"}}}, "entity_manifest": {"entities": {"b": {"name": "B"}}}}
    assert newest["creeds"] == [{"id": "c"}] and older == {"revision": 1, "content_hash": "h1", "document": {}}
    assert view["releases"][0]["document"] == {"certification": {"launch_ready": True}, "indexes": {"starter_bubble": True}}
    assert view["generation_runs"][0]["progress"] == {"percent": 100}
    assert view["generation_runs"][0]["plan"] == {"topic_ids": ["places"]}
    assert view["hero_paths"] == DETAIL["hero_paths"] and "generation_topic_results" not in view


def test_an_empty_world_has_an_empty_page() -> None:
    view = library_view({"ok": True, "world": {}})
    assert view["topics"] == view["revisions"] == view["releases"] == view["generation_runs"] == []


def test_the_list_says_how_far_each_worlds_run_is_without_what_it_wrote() -> None:
    run = DETAIL["generation_runs"][0]
    view = library_list_view({"ok": True, "generation_runs": [run], "campaigns": [{"campaign_id": "c"}],
                              "worlds": [{"id": "w", "title": "W", "generation": run}, {"id": "bare", "generation": None}]})
    assert "long" not in repr(view) and view["campaigns"] == [{"campaign_id": "c"}]
    assert view["worlds"][0]["generation"]["progress"] == {"percent": 100} and view["worlds"][1]["generation"] is None

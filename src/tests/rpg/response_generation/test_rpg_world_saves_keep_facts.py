"""An author's save keeps a generated topic's facts saying what its entries say, or publication would refuse the world
over a copy of the field the editor never shows."""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_fact_pipeline import StructuredFactValidationError
from app.apps.rpg.genesis.forge.world_forge_fact_pipeline_publication import validate_or_compile_structured_entity_facts
from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic
from app.apps.rpg.genesis.worlds import dossier_authoring, entity_authoring, topic_authoring
from app.apps.rpg.genesis.worlds.entity_authoring import add_world_entity, update_world_entity
from app.apps.rpg.genesis.worlds.topic_authoring import edited_from, restore_world_topic, update_world_topic

EVENTS = GeneratedTopic(topic_id="history", entities=tuple(
    {"id": f"ent:history:{number}", "name": f"Event {number}"} for number in (1, 2, 3)))
NODE = CampaignTopicNode(topic_id="links", title="Links", category="lore", dependencies=("history",), metadata={
    "field_definitions": [
        {"field_id": "name", "required": True, "value_type": "string"},
        {"field_id": "cause_ids", "required": True, "value_type": "entity_ref_list", "semantic_role": "cause",
         "allowed_target_domains": ["history"]},
        {"field_id": "end_year", "required": False, "value_type": "integer"},
    ]})
LINK = {"id": "ent:links:1", "name": "A vow", "cause_ids": ["ent:history:1", "ent:history:2"], "end_year": 40}
OTHER = {"id": "ent:links:2", "name": "A debt", "cause_ids": ["ent:history:3"]}


def _publishable(content) -> GeneratedTopic:
    return validate_or_compile_structured_entity_facts(NODE, GeneratedTopic.from_dict(content), {"history": EVENTS})


def _generated() -> dict:
    topic = _publishable({"topic_id": "links", "entities": [LINK, OTHER], "facts": [
        {"id": "fact:written", "content": "Written by hand.", "entity_refs": ["ent:links:1"]}]})
    return topic.as_dict()


class _World(dict):
    work: SimpleNamespace


@pytest.fixture
def world(monkeypatch):
    """One world held in memory: its generated topic, and the run whose graph says what the topic's fields are."""
    held = _World({
        "links": {"topic_id": "links", "content": _generated(), "content_hash": "h"},
        "history": {"topic_id": "history", "content": EVENTS.as_dict(), "content_hash": "h",
                    "provenance": {"authoring": {"generation_lock": True}}}})
    record = {"id": "world:w", "draft_revision": 1}

    def put_topic(_context, *, topic_id, content, provenance, **_kept):
        held[topic_id] = {"topic_id": topic_id, "content": content, "content_hash": "h2", "provenance": provenance}
        return held[topic_id]

    work = SimpleNamespace(
        world_scenarios=SimpleNamespace(get_world=lambda *_a: record, put_topic=put_topic),
        world_library=SimpleNamespace(
            list_generation_runs=lambda *_a, **_k: [{"graph": {"nodes": [NODE.as_dict()]}}]),
        world_generation=SimpleNamespace(list_topics=lambda *_a, **_k: list(held.values())),
        connection=SimpleNamespace(execute=lambda *_a: None), commit=lambda: None)

    @contextmanager
    def unit_of_work(_database=None):
        yield work

    for module in (dossier_authoring, entity_authoring, topic_authoring):
        monkeypatch.setattr(module, "unit_of_work", unit_of_work)
        monkeypatch.setattr(module, "current_tenant", lambda: SimpleNamespace(workspace_id="w"))
        monkeypatch.setattr(module, "_assert_writable_topic", lambda *_a, topic_id, **_k: (record, held[topic_id]))
    held.work = work
    return held


AT = {"expected_draft_revision": 1, "expected_content_hash": "h"}


def _fact(content, field_id, entity="ent_links_1"):
    return next((row for row in content["facts"] if row["id"] == f"fact:{entity}:{field_id}"), None)


def test_an_entry_corrected_by_hand_still_publishes(world) -> None:
    before = world["links"]["content"]
    with pytest.raises(StructuredFactValidationError):  # what the save alone left behind
        _publishable({**before, "entities": [{**LINK, "cause_ids": ["ent:history:3"]}, OTHER]})

    update_world_entity("world:w", "links", "ent:links:1", **AT, changes={"cause_ids": ["ent:history:3"]})

    content = world["links"]["content"]
    fact = _fact(content, "cause_ids")
    assert fact["object"] == ["ent:history:3"]
    assert fact["entity_refs"] == ["ent:links:1", "ent:history:3"]
    assert fact["lookup"]["object"] == ["ent:history:3"]
    assert "ent:history:1" not in fact["content"]
    kept = [row for row in before["facts"] if row["id"] != fact["id"]]
    assert [row for row in content["facts"] if row["id"] != fact["id"]] == kept
    _publishable(content)


def test_a_field_an_author_empties_loses_its_fact(world) -> None:
    update_world_entity("world:w", "links", "ent:links:1", **AT, changes={"end_year": None})

    assert _fact(world["links"]["content"], "end_year") is None
    _publishable(world["links"]["content"])


def test_an_entry_an_author_adds_brings_its_facts(world) -> None:
    add_world_entity("world:w", "links", **AT,
                     entity={"id": "ent:links:3", "name": "A theft", "cause_ids": ["ent:history:2"]})

    assert _fact(world["links"]["content"], "cause_ids", "ent_links_3")["object"] == ["ent:history:2"]
    _publishable(world["links"]["content"])


def test_a_whole_topic_saved_by_hand_still_publishes(world) -> None:
    content = world["links"]["content"]
    update_world_topic("world:w", "links", **AT, content={**content, "entities": [{**LINK, "name": "An oath"}, OTHER]})

    assert _fact(world["links"]["content"], "name")["object"] == "An oath"
    _publishable(world["links"]["content"])


def test_a_topic_whose_facts_were_not_compiled_is_saved_as_written(world) -> None:
    written = [{"id": "fact:own", "content": "As its author wrote it."}]
    world["links"]["content"] = {"topic_id": "links", "entities": [LINK], "facts": written}

    update_world_entity("world:w", "links", "ent:links:1", **AT, changes={"name": "An oath"})

    assert world["links"]["content"]["facts"] == written
    assert "provenance" not in world["links"]["content"]


DOSSIER = {"schema_version": "rpg_world_entity_dossier_v1", "related_entity_ids": ["ent:history:1"], "sections": [
    {"id": "overview", "title": "Overview", "paragraphs": ["Two houses swore it over one grave."]}]}


def test_a_dossier_saved_by_hand_relates_entries_and_never_facts(world) -> None:
    entry = world["links"]["content"]["entities"][0]
    entry["presentation_source_fact_ids"] = ["fact:ent_links_1:name"]  # a generated entry names the facts it was read from

    dossier_authoring.update_world_entity_dossier(
        "world:w", "links", "ent:links:1", **AT, short_summary="A vow between two houses.", dossier=DOSSIER)

    saved = next(row for row in world["links"]["content"]["entities"] if row["id"] == "ent:links:1")
    assert saved["dossier"]["related_entity_ids"] == ["ent:history:1", "ent:history:2"]
    _publishable(world["links"]["content"])


@pytest.mark.parametrize("save", ["entry", "topic", "dossier", "new entry", "restore"])
def test_every_save_records_the_version_it_was_made_from(world, save) -> None:
    world["links"]["provenance"] = {"authoring": {"edited_from": ["first"]}}
    if save == "entry":
        update_world_entity("world:w", "links", "ent:links:1", **AT, changes={"name": "An oath"})
    elif save == "topic":
        update_world_topic("world:w", "links", **AT, content=world["links"]["content"])
    elif save == "dossier":
        dossier_authoring.update_world_entity_dossier(
            "world:w", "links", "ent:links:1", **AT, short_summary="A vow.", dossier=DOSSIER)
    elif save == "new entry":
        add_world_entity("world:w", "links", **AT, entity={"id": "ent:links:3", "name": "A theft"})
    else:
        older = ("ai", "ready", _generated(), {}, {}, "input", "older", {})
        world.work.connection.execute = lambda *_a: SimpleNamespace(fetchone=lambda: older)
        restore_world_topic("world:w", "links", **AT, history_sequence=1)

    assert edited_from(world["links"]) == ("first", "h")

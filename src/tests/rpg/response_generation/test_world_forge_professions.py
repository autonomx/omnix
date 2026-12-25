"""World Forge's trades from the request to the published world (docs/rpg/design/professions.md, section 11): the
generation's own provider, with a model this test plays, and the publication that makes recipes of what it wrote."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_default import ReferenceSafeWorldForgeGenerator
from app.apps.rpg.genesis.forge.world_forge_deterministic import DeterministicWorldForgeGenerator
from app.apps.rpg.genesis.forge.world_forge_dossiers import dossier_prompt_contract
from app.apps.rpg.genesis.forge.world_forge_generation import generate_campaign_topics
from app.apps.rpg.genesis.forge.world_forge_professions import FIELDS, MAKINGS_DROPPED
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _cyberpunk_profile
from app.apps.rpg.genesis.forge.world_forge_profile_graph import build_profile_topic_graph
from app.apps.rpg.genesis.worlds.generation_jobs import canonical_hash
from app.apps.rpg.genesis.worlds.generation_publication import compile_world_generation_publication
from app.apps.rpg.genesis.worlds.generation_recovering_provider import RecoveringFirstPassWorldForgeTopicGenerator
from app.apps.rpg.genesis.worlds.providers.world_forge import WorldForgeProviderConfig
from app.apps.rpg.rules.crafts.words import ERA_WORDS
from app.providers.base import BaseProvider, ChatMessage, ChatResponse, ModelInfo, ProviderConfig

TOPIC, SEED = "equipment_vehicles", 11
CONTEXT = {"world_id": "world:t", "genre": "cyberpunk", "tone": "noir"}
SECTIONS = dossier_prompt_contract(TOPIC)["entity_fields"]["dossier"]["sections"]
BLADE, HORN, BOOK, KNIFE = IDS = [f"ent:{TOPIC}:00{number}" for number in (1, 2, 3, 4)]
# What the played model says of each thing beside the topic's other fields.
SAID: dict[str, dict[str, Any]] = {
    BLADE: {"name": "Horn Blade", "item_kind": "blade", "rarity": "rare", "made_by": "smithing", "main_good": "metal",
            "second_good": "cloth", "made_with_ids": [HORN]},
    HORN: {"name": "Grey Horn", "item_kind": "material", "rarity": "common", "made_by": "usual"},
    BOOK: {"name": "Smith's Notebook", "item_kind": "book", "rarity": "uncommon", "made_by": "usual",
           "made_with_ids": [HORN], "teaches_making_ids": [BLADE]},
    KNIFE: {"name": "Dock Knife", "item_kind": "knife", "rarity": "common", "made_by": "smithing"},
}


class _Writer(BaseProvider):
    """The model: names the topic's things when it is asked for the list, and writes the ones it is given."""

    provider_name = "lmstudio"

    def __init__(self, written: Mapping[str, Mapping[str, Any]]) -> None:
        super().__init__(ProviderConfig(provider_type="lmstudio", model="played"))
        self.written = written
        self.requests: list[dict[str, Any]] = []

    def _row(self, which: str) -> dict[str, Any]:
        row = self.written[which]
        told = {one["id"]: {"paragraphs": [f"What is told of the {row['name']}: its {one['id']}."]} for one in SECTIONS}
        return {"id": which, "kind": "equipment", "short_summary": "Known by its maker's mark.",
                "dossier": {"sections": told}, **row}

    def chat_completion(self, messages: list[ChatMessage], model: str | None = None, stream: bool = False,
                        **kwargs: Any) -> ChatResponse:
        request = json.loads(messages[1].content)
        answer: dict[str, Any] = {"topic_id": TOPIC}
        if "entity_registry" in request["contract_version"]:
            answer["entities"] = [{"id": one, "name": self.written[one]["name"], "role": f"role of {one}",
                                   "distinction": f"unlike {one}"} for one in request["allocated_entity_ids"]]
        else:
            self.requests.append(request)
            given = request["required_output"]["identity_contract"]["allocated_entity_ids"]
            answer |= {"entities": [self._row(one) for one in given], "documents": [], "relationships": [],
                       "knowledge_rules": [], "story_threads": []}
        return ChatResponse(content=json.dumps(answer), model=model or "played")

    def get_models(self) -> list[ModelInfo]:
        return []

    def test_connection(self) -> bool:
        return True


@pytest.fixture(scope="module")
def forged() -> tuple[_Writer, Any]:
    """The world's other topics as the deterministic generator makes them, its things as the model writes them."""
    graph = build_profile_topic_graph(_cyberpunk_profile(), campaign_template="cyberpunk", depth="quick")
    made = generate_campaign_topics(
        graph, generator=ReferenceSafeWorldForgeGenerator(DeterministicWorldForgeGenerator()), seed=SEED,
        campaign_context=CONTEXT)
    topics = {topic.topic_id: topic for topic in made.topics}
    node = next(node for node in graph.nodes if node.topic_id == TOPIC)
    own = {row["field_id"] for row in node.metadata["field_definitions"]}
    before = [str(row["id"]) for row in topics[TOPIC].entities]
    assert len(before) == len(IDS)
    writer = _Writer({one: {**{key: value for key, value in row.items() if key in own - set(FIELDS)}, "ammunition": "usual",
                            **SAID[one]} for one, row in zip(IDS, topics[TOPIC].entities, strict=True)})
    topics[TOPIC] = RecoveringFirstPassWorldForgeTopicGenerator(writer, WorldForgeProviderConfig(
        mode="live", provider="lmstudio", model="played", max_retries=0, lmstudio_schema_fallback=False)).generate(
            node, seed=SEED, campaign_context=CONTEXT,
            dependency_topics={one: topics[one] for one in node.dependencies if one in topics})

    def content(topic: Any) -> Any:  # the other topics name the things by the ids the model's have
        text = json.dumps(topic.as_dict())
        for old, new in zip(before, IDS, strict=True):
            text = text.replace(json.dumps(old), json.dumps(new))
        return json.loads(text)

    rows = [{"topic_id": one, "status": "ready", "content": content(topic), "content_hash": canonical_hash(content(topic))}
            for one, topic in topics.items()]
    return writer, compile_world_generation_publication(
        run={"run_id": "run:1", "draft_revision": 1, "graph": graph.as_dict(), "context": {"generation_context": {}},
             "settings": {}}, world={"id": "world:t", "title": "T", "genre": "cyberpunk", "metadata": {}}, topic_rows=rows, revision=1).world_revision


def test_the_model_is_asked_how_a_thing_is_made_and_what_it_teaches(forged: tuple[_Writer, Any]) -> None:
    writer, _ = forged
    fields = {row["field_id"]: row for row in writer.requests[0]["required_output"]["profile_field_contract"]["fields"]}
    assert set(FIELDS) <= set(fields) and not any(fields[one]["required"] for one in FIELDS)
    assert {"usual", "smithing", "healing"} <= set(fields["made_by"]["enum_values"]) and "masonry" not in fields["made_by"]["enum_values"]
    assert {"usual", "metal", "cloth"} <= set(fields["main_good"]["enum_values"])
    for one in ("made_with_ids", "teaches_making_ids"):  # they name this topic's own things
        assert fields[one]["candidate_reference_ids"] == IDS


def test_what_it_wrote_is_the_published_worlds_recipes(forged: tuple[_Writer, Any]) -> None:
    _, revision = forged
    section, things = revision.canon["professions"], revision.canon["entities"]
    [recipe] = section["recipes"]
    assert recipe["makes"]["item_id"] == BLADE and recipe["trade"] == "smithing"
    assert recipe["goods"] == [{"group": "metal", "share": 700}, {"group": "cloth", "share": 300}]
    assert [one["item_id"] for one in recipe["items"]] == [HORN]
    assert section["trade_words"] == ERA_WORDS["future"]
    assert things[BOOK]["teaches_patterns"] == [{"item_id": BLADE}]
    assert not any(field in things[one] for one in IDS for field in FIELDS)  # the section is where it stands
    assert revision.provenance[MAKINGS_DROPPED] == [f"{KNIFE}:recipe_for_a_common_thing"]

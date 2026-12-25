"""What World Forge says of how a world plays, from the request to the published world (docs/rpg/design/world-forge.md):
the blocks a group, a culture and a creed carry, and the choices its people, places, regions, things and quests are
given. The generation's own provider writes each topic with a model this test plays, and publication reads them."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_default import ReferenceSafeWorldForgeGenerator
from app.apps.rpg.genesis.forge.world_forge_deterministic import DeterministicWorldForgeGenerator
from app.apps.rpg.genesis.forge.world_forge_dossiers import dossier_prompt_contract
from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic, generate_campaign_topics
from app.apps.rpg.genesis.forge.world_forge_play_blocks import TOPIC_BLOCKS
from app.apps.rpg.genesis.forge.world_forge_play_choices import CHOICES_DROPPED, FIELDS
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _cyberpunk_profile
from app.apps.rpg.genesis.forge.world_forge_profile_graph import build_profile_topic_graph
from app.apps.rpg.genesis.worlds.generation_jobs import canonical_hash
from app.apps.rpg.genesis.worlds.generation_publication import compile_world_generation_publication
from app.apps.rpg.genesis.worlds.generation_recovering_provider import RecoveringFirstPassWorldForgeTopicGenerator
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, lore_routes
from app.apps.rpg.genesis.worlds.providers.world_forge import WorldForgeProviderConfig
from app.apps.rpg.genesis.worlds.providers.world_forge_generator import _ENTITY_ID_PREFIXES
from app.providers.base import BaseProvider, ChatMessage, ChatResponse, ModelInfo, ProviderConfig

SEED = 11
CONTEXT = {"world_id": "world:t", "genre": "cyberpunk", "tone": "noir"}
PLAYED = ("regions", "places", "creeds", "groups", "cultures", "actors", "equipment_vehicles", "quests")
_LISTS = ("documents", "facts", "relationships", "knowledge_rules", "story_threads")


def _id(topic: str, number: int) -> str:
    return f"ent:{_ENTITY_ID_PREFIXES.get(topic, topic)}:00{number}"


MARA, SAL, TAM, VEE = (_id("actors", number) for number in (1, 2, 3, 4))
HARBOUR, DROWNED, STATION = (_id("places", number) for number in (1, 2, 3))
WARD, TIDEFOLK, GUARD = (_id("groups", number) for number in (1, 2, 3))
CREED, CULTURE = _id("creeds", 1), _id("cultures", 1)
OWN, INTRO, SIDE = (_id("quests", number) for number in (1, 2, 3))
COAT, STEW = _id("equipment_vehicles", 1), _id("equipment_vehicles", 2)

# What the played model says of each beside its topic's other fields.
SAID: dict[str, dict[str, Any]] = {
    _id("regions", 1): {"wilds_terrain": "swamp"},
    HARBOUR: {"region_id": _id("regions", 1), "site_of": "none", "land": "none", "floods": True},
    DROWNED: {"region_id": _id("regions", 1), "site_of": "ruin", "land": "coast"},
    STATION: {"region_id": _id("regions", 1), "region_capital": True, "site_of": "none"},
    CREED: {"creed": {"kind": "faith", "followers_called": "Lamplighters", "rites": ["service"],
                      "officiant_roles": ["lamp warden"], "tenets": {}, "held_in": {_id("regions", 1): 600}}},
    WARD: {"polity": {"kit": "corporate", "form": "ruler_and_council", "ground": [_id("regions", 1)], "seat": STATION,
                      "creed": CREED, "blocs": {"owners": {"name": "The Owners", "influence": 60},
                                                "dockers": {"name": "The Dockers", "influence": 40}}}},
    CULTURE: {"culture": {"hospitality": "guest_right", "outsiders": "cold", "naming": "given_family", "taboos": [],
                          "festivals": [{"name": "Lamp Night", "day_of_year": 40, "contest": "Tide Cards"}],
                          "regions": [_id("regions", 1)]},
              "illnesses": {"fever": {"name": "Tide fever"}},
              "games": [{"name": "Tide Cards", "kind": "skill", "attribute": "wisdom"}]},
    MARA: {"name": "Mara Voss", "occupation": "ward director", "leads_group_id": WARD, "creed_id": CREED, "devotion": "devout",
           "joins_heroes": "never", "trade": "none", "power_source": "none", "fights_like": "none",
           "close_to_ids": [SAL], "at_odds_with_ids": [TAM], "heals": False},
    SAL: {"name": "Sal Brenner", "occupation": "lamp warden", "creed_id": CREED, "devotion": "zealous", "joins_heroes": "story",
          "owes_id": MARA, "owes_meals": 6},
    TAM: {"name": "Tam Okoro", "occupation": "back-alley healer", "heals": True, "trade": "healing", "trade_level": "master", "devotion": "none",
          "works_with_ids": [VEE], "joins_heroes": "usual"},
    VEE: {"name": "Vee Lindqvist", "occupation": "dock guard", "leads_group_id": WARD, "owes_id": VEE, "owes_meals": 3, "fights_like": "hold"},
    COAT: {"covers": True, "passes_for_group_id": GUARD, "food_of": "none"},
    STEW: {"food_of": "meat"},
    OWN: {"place_in_story": "side", "story_of_id": SAL},
    INTRO: {"place_in_story": "intro"},
}


class _Writer(BaseProvider):
    """The model: names a topic's entities when it is asked for the list, and writes the ones it is given."""

    provider_name = "lmstudio"

    def __init__(self, topic: str, kind: str, written: Mapping[str, Mapping[str, Any]]) -> None:
        super().__init__(ProviderConfig(provider_type="lmstudio", model="played"))
        self.topic, self.kind, self.written = topic, kind, written
        self.sections = dossier_prompt_contract(topic)["entity_fields"]["dossier"]["sections"]
        self.requests: list[dict[str, Any]] = []

    def _row(self, which: str) -> dict[str, Any]:
        row = self.written[which]
        told = {one["id"]: {"paragraphs": [f"What is told of {row['name']}: its {one['id']}."]} for one in self.sections}
        return {"id": which, "kind": self.kind, "short_summary": f"{row['name']} is known all along the harbour by one mark.",
                "dossier": {"sections": told}, **row}

    def chat_completion(self, messages: list[ChatMessage], model: str | None = None, stream: bool = False,
                        **kwargs: Any) -> ChatResponse:
        request = json.loads(messages[1].content)
        answer: dict[str, Any] = {"topic_id": self.topic}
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
def forged() -> tuple[dict[str, dict[str, Any]], Any]:
    """The request of each played topic, and the world published of what was written for it: the other topics as the
    deterministic generator makes them, naming the played ones' entities by the ids the generation gave them."""
    graph = build_profile_topic_graph(_cyberpunk_profile(), campaign_template="cyberpunk", depth="quick")
    made = generate_campaign_topics(
        graph, generator=ReferenceSafeWorldForgeGenerator(DeterministicWorldForgeGenerator()), seed=SEED,
        campaign_context=CONTEXT)
    renamed = {json.dumps(str(row["id"])): json.dumps(_id(topic.topic_id, number)) for topic in made.topics
               if topic.topic_id in PLAYED for number, row in enumerate(topic.entities, 1)}

    def named(topic: Any) -> dict[str, Any]:
        text = json.dumps(topic.as_dict())
        for old, new in renamed.items():
            text = text.replace(old, new)
        return json.loads(text)

    contents = {topic.topic_id: named(topic) for topic in made.topics}
    topics = {one: GeneratedTopic(topic_id=one, entities=tuple(row["entities"]), provenance=row["provenance"],
                                  **{key: tuple(row[key]) for key in _LISTS}) for one, row in contents.items()}
    requests: dict[str, dict[str, Any]] = {}
    nodes = {node.topic_id: node for node in graph.nodes}
    # in an order in which each comes after what it depends on, as the generation's own does
    for one in ("regions", "places", "creeds", "groups", "cultures", "equipment_vehicles", "actors", "quests"):
        node = nodes[one]
        own = {row["field_id"] for row in node.metadata["field_definitions"]}
        rows = topics[one].entities
        writer = _Writer(one, str(rows[0]["kind"]), {
            str(row["id"]): {**{key: value for key, value in row.items() if key in own},
                             "name": f"{one.title()} {number}", **SAID.get(str(row["id"]), {})}
            for number, row in enumerate(rows, 1)})
        topics[one] = RecoveringFirstPassWorldForgeTopicGenerator(writer, WorldForgeProviderConfig(
            mode="live", provider="lmstudio", model="played", max_retries=0, lmstudio_schema_fallback=False)).generate(
                node, seed=SEED, campaign_context=CONTEXT,
                dependency_topics={key: topics[key] for key in node.dependencies if key in topics})
        requests[one] = writer.requests[0]
        contents[one] = topics[one].as_dict()
    rows = [{"topic_id": one, "status": "ready", "content": content, "content_hash": canonical_hash(content)}
            for one, content in contents.items()]
    return requests, compile_world_generation_publication(
        run={"run_id": "run:1", "draft_revision": 1, "graph": graph.as_dict(), "context": {"generation_context": {}},
             "settings": {}}, world={"id": "world:t", "title": "T", "genre": "cyberpunk", "metadata": {}},
        topic_rows=rows, revision=1).world_revision


@pytest.mark.parametrize("topic", ["groups", "cultures", "creeds"])
def test_the_model_is_told_a_topics_blocks_and_their_shape(forged: Any, topic: str) -> None:
    requests, _ = forged
    output = requests[topic]["required_output"]
    asked = {row["field_id"]: row for row in output["profile_field_contract"]["fields"]}
    for block in TOPIC_BLOCKS[topic]:
        assert block in asked and not asked[block]["required"]
        assert output[f"entity_{block}"]["field"] == block and output[f"entity_{block}"]["shape"]


@pytest.mark.parametrize("topic", sorted(FIELDS))
def test_the_model_is_asked_how_an_entity_plays(forged: Any, topic: str) -> None:
    requests, _ = forged
    asked = {row["field_id"]: row for row in requests[topic]["required_output"]["profile_field_contract"]["fields"]}
    assert set(FIELDS[topic]) <= set(asked) and not any(asked[one]["required"] for one in FIELDS[topic])
    assert all(asked[one]["description"] for one in FIELDS[topic])


def test_the_blocks_it_wrote_are_the_published_worlds(forged: Any) -> None:
    _, revision = forged
    canon = revision.canon
    [creed] = canon["belief"]["creeds"]
    assert creed["followers_called"] == "Lamplighters" and creed["officiant_roles"] == ["lamp warden"]
    assert canon["belief"]["cultures"][0]["hospitality"] == "guest_right"
    polity = canon["entities"][WARD]["polity"]
    assert polity["kit"] == "corporate" and polity["creed"] == creed["id"] and polity["seat"] == STATION
    assert "Tide fever" in json.dumps(canon["illnesses"]) and "Tide Cards" in json.dumps(canon["games"])


def test_its_people_play_as_it_said(forged: Any) -> None:
    _, revision = forged
    people = {row["id"]: row for row in lore_rows(revision.canon, "characters")}
    [creed] = revision.canon["belief"]["creeds"]
    mara, sal, tam, vee = (people[one] for one in (MARA, SAL, TAM, VEE))
    assert mara["role"] == "ward director" and mara["recruitable"] == "never" and mara["heals"] is False
    assert (mara["creed"], mara["devotion"]) == (creed["id"], "devout")
    assert mara["ties"] == [{"with": SAL, "warmth": 2}, {"with": TAM, "warmth": -2}]
    assert not {"trades", "power_user", "moves", "owes"} & set(mara)  # "none" says nothing
    assert sal["owes"] == [{"to": MARA, "meals": 6}] and sal["personal_story"] == OWN and sal["recruitable"] == "story"
    assert tam["heals"] is True and tam["trades"] == [{"trade": "healing", "level": "master"}]
    assert tam["devotion"] == "none" and "creed" not in tam and "recruitable" not in tam
    assert tam["ties"] == [{"with": VEE, "how": ["work"]}] and vee["moves"] == "hold"


def test_its_places_groups_things_and_quests_play_as_it_said(forged: Any) -> None:
    _, revision = forged
    canon = revision.canon
    groups = {row["id"]: row for row in lore_rows(canon, "groups")}
    assert groups[WARD]["leader"] == MARA
    regions = lore_rows(canon, "regions")
    assert regions[0]["capital"] == STATION and regions[0]["wilds_terrain"] == "swamp"
    places = {row["id"]: row for row in lore_location_rows(canon, revision.topology)}
    assert places[DROWNED]["site_kind"] == "ruin" and places[DROWNED]["habitat_terrain"] == "coast"
    assert places[HARBOUR]["floods"] is True and "site_kind" not in places[HARBOUR]
    assert lore_routes(places.values(), regions)
    things = {row["id"]: row for row in lore_rows(canon, "items")}
    assert things[COAT]["covers"] is True and things[COAT]["passes_for"] == GUARD and "food_of" not in things[COAT]
    assert things[STEW]["food_of"] == "meat"
    quests = {row["id"]: row for row in lore_rows(canon, "quests")}
    assert quests[INTRO]["tier"] == "intro" and "tier" not in quests[SIDE]


def test_what_the_world_cant_hold_is_left_out_and_told(forged: Any) -> None:
    _, revision = forged
    assert revision.provenance[CHOICES_DROPPED] == sorted([f"{WARD}:led_by_two", f"{VEE}:debt_to_nobody"])
    flat = {"leads_group_id", "creed_id", "trade", "close_to_ids", "owes_id", "joins_heroes", "site_of", "land",
            "region_capital", "passes_for_group_id", "place_in_story", "story_of_id"}
    assert not any(flat & set(row) for row in revision.canon["entities"].values())

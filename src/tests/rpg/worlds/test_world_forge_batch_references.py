"""A batch of one entity can reference the others of its topic the registry has named (connected places)."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.worlds.generation_contract_bundle import build_topic_contract_bundle
from app.apps.rpg.genesis.worlds.providers.single_pass import _field_contract
from app.apps.rpg.genesis.worlds.providers.world_forge_foundation import TOPIC_REGISTRY_KEY

_FIELDS = [
    {"field_id": "name", "value_type": "string", "required": True},
    {"field_id": "connected_place_ids", "value_type": "entity_ref_list", "required": True,
     "allowed_target_domains": ["places"]},
]


def _node(registry: list[dict[str, str]]) -> CampaignTopicNode:
    metadata = {"entity_kind": "place", "field_definitions": _FIELDS}
    if registry:
        metadata[TOPIC_REGISTRY_KEY] = registry
    return CampaignTopicNode(topic_id="places", title="Places", category="lore", target_count=1, metadata=metadata)


@pytest.mark.parametrize(("registry", "allowed"), [
    ([], False),  # a batch on its own could only name itself: the required list came back empty
    ([{"id": "ent:places:001", "name": "Spire Market", "role": "market"},
      {"id": "ent:places:002", "name": "Lantern Docks", "role": "docks"}], True),
])
def test_a_batch_may_name_the_places_its_registry_has(registry: list[dict[str, str]], allowed: bool) -> None:
    node = _node(registry)
    bundle = build_topic_contract_bundle(node, allocated_entity_ids=("ent:places:001",), dependencies={})

    assert ("ent:places:002" in bundle.allowed_reference_ids) is allowed
    contract = _field_contract(node, allocated_ids=("ent:places:001",), dependencies={})
    assert ("ent:places:002" in str(contract)) is allowed


def test_a_batch_may_not_name_a_place_no_registry_has() -> None:
    node = _node([{"id": "ent:places:001", "name": "Spire Market", "role": "market"}])
    bundle = build_topic_contract_bundle(node, allocated_entity_ids=("ent:places:001",), dependencies={})

    assert "ent:places:009" not in bundle.allowed_reference_ids
    with pytest.raises(ValidationError):
        bundle.authored_draft_model.model_validate({"topic_id": "places", "entities": [{
            "id": "ent:places:001", "name": "Spire Market", "connected_place_ids": ["ent:places:009"],
        }]})

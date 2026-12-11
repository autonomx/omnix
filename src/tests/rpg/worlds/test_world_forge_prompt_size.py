"""A World Forge topic call carries what its topic needs, not the whole genre profile (docs/rpg/design/world-forge.md)."""
from __future__ import annotations

import json

from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic
from app.apps.rpg.genesis.worlds.providers.world_forge_foundation import (
    _compact_dependency_topics,
    prompt_campaign_context,
)

_PROFILE = {
    "profile_id": "cyberpunk",
    "display_name": "Cyberpunk",
    "genre_tags": ["corporations"],
    "aliases": ["high tech low life"],
    "runtime_capability_defaults": {"economy": True},
    "domains": [{"domain_id": f"d{index}", "fields": [{"field_id": "name"}] * 40} for index in range(18)],
    "content_hash": "sha256:profile",
}


def test_a_call_sends_the_profile_by_identity_only() -> None:
    context = {
        "world_brief": {"title": "Cyberpunk 2099"},
        "genre": "cyberpunk",
        "approved_profile_hash": "sha256:approved",
        "genre_profile_resolution": {"profile": _PROFILE, "generated": False},
        "resolved_genre_profile": _PROFILE,
    }

    sent = prompt_campaign_context(context)

    assert "genre_profile_resolution" not in sent
    assert sent["resolved_genre_profile"] == {
        "profile_id": "cyberpunk", "display_name": "Cyberpunk", "genre_tags": ["corporations"],
        "aliases": ["high tech low life"], "runtime_capability_defaults": {"economy": True},
    }
    assert sent["world_brief"] == {"title": "Cyberpunk 2099"} and sent["approved_profile_hash"] == "sha256:approved"
    assert "resolved_genre_profile" in context and "genre_profile_resolution" in context  # the run keeps its own
    assert len(json.dumps(sent)) * 20 < len(json.dumps(context))


def test_a_dependency_keeps_every_entity_and_its_first_facts() -> None:
    topic = GeneratedTopic.from_dict({
        "topic_id": "places",
        "entities": [{"id": f"ent:places:{index:03d}", "name": f"Place {index}", "kind": "place"} for index in range(1, 31)],
        "facts": [{"id": f"fact:places:{index:03d}", "content": "x" * 500} for index in range(1, 41)],
    })

    compact = _compact_dependency_topics({"places": topic})["places"]

    assert [row["id"] for row in compact["entities"]] == [f"ent:places:{index:03d}" for index in range(1, 31)]
    assert [row["id"] for row in compact["facts"]] == [f"fact:places:{index:03d}" for index in range(1, 17)]
    assert all(len(row["content"]) <= 240 for row in compact["facts"])

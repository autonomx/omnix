"""A forged world's people each have a name of their own, settled in the registry call before any dossier."""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.worlds.generation_first_pass_provider import (
    _strict_registry_contract,
    names_people,
    shared_person_name_words,
)

_IDS = ("ent:actors:001", "ent:actors:002")


def _registry(contract, names: tuple[str, str]) -> BaseModel:
    return contract.output_model.model_validate({
        "topic_id": "actors",
        "entities": [{"id": entity_id, "name": name, "role": "fixer", "distinction": f"the {index}"}
                     for index, (entity_id, name) in enumerate(zip(_IDS, names))],
    })


def test_people_sharing_a_name_word_are_found_nicknames_and_titles_aside() -> None:
    names = {"a": "Kael 'Cipher' Rourke", "b": "Zane 'Wanderer' Kael", "c": "Captain Silas Thorne",
             "d": "Captain Mira Vale", "e": "Cipher Vance", "f": "Jean-Luc O’Neil"}
    assert shared_person_name_words(names) == {"kael": ("a", "b")}


@pytest.mark.parametrize(("people", "names", "refused"), [
    (True, ("Kael Rourke", "Zane Kael"), True),
    (True, ("Kael Rourke", "Zane Ito"), False),
    (False, ("Chrome Sprawl Market", "Chrome Sprawl Docks"), False),  # places may share words
])
def test_the_cast_registry_refuses_a_shared_name(people: bool, names: tuple[str, str], refused: bool) -> None:
    contract = _strict_registry_contract("actors", expected_entity_ids=_IDS, distinct_person_names=people)
    value = _registry(contract, names)
    if refused:
        with pytest.raises(ValueError, match="world_forge_registry_shared_person_name.*'kael' is in"):
            contract.semantic_validator(value)
    else:
        contract.semantic_validator(value)


def test_the_cast_is_the_topic_with_the_initial_actors_role() -> None:
    cast = CampaignTopicNode(topic_id="crew", title="Crew", category="lore", target_count=4,
                             metadata={"semantic_roles": ["initial_actors"]})
    places = CampaignTopicNode(topic_id="places", title="Places", category="lore", target_count=4, metadata={})
    assert names_people(cast) and not names_people(places)

"""A published world's document as a head and its parts: what is a part, and the same document back (plan section 6)."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.apps.rpg.foundation.persistence.document_parts import loads_ordered
from app.apps.rpg.foundation.persistence.world_document_parts import IN_PARTS, WorldDocumentIncomplete, divided, joined
from app.apps.rpg.foundation.safe_values import canonical_json
from app.apps.rpg.genesis.worlds.contracts import WorldReleaseDocument, WorldRevisionDocument

LONG = ["a road past quiet farms and shuttered mills"] * 400


def _stored(document: dict) -> dict:
    """The document as JSONB would give it back."""
    return loads_ordered(canonical_json(document))


def _back(document: dict) -> dict:
    head, parts = divided(document)
    return joined(loads_ordered(head), {path: loads_ordered(text) for path, (_, text) in parts.items()})


DOCUMENT = {
    "title": "A world", "revision": 3,
    "canon": {"facts": LONG, "summary": "short", "a/b~c": LONG, "indexes": {"words": {"road": LONG}, "few": {"x": ["y"]}}},
    "entity_manifest": LONG, "topology": {"links": []}, "provenance": {"made": {"from": LONG}}, "é": {"long": LONG},
}


def test_the_document_comes_back_with_its_keys_in_the_order_jsonb_keeps() -> None:
    back = _back(DOCUMENT)
    assert back == DOCUMENT
    assert json.dumps(back) == json.dumps(_stored(DOCUMENT))


def test_large_entries_are_parts_and_what_sql_looks_for_stays_in_the_head() -> None:
    head, parts = divided(DOCUMENT)
    assert set(parts) == {"/canon/facts", "/canon/a~1b~0c", "/canon/indexes/words", "/entity_manifest", "/é/long"}
    kept = json.loads(head)
    assert kept["provenance"] == DOCUMENT["provenance"] and kept["canon"]["indexes"] == {"few": {"x": ["y"]}}
    assert kept["canon"]["summary"] == "short" and "entity_manifest" not in kept


def test_equal_content_is_one_part_wherever_it_stands() -> None:
    parts = divided(DOCUMENT)[1]
    assert parts["/canon/facts"] == parts["/entity_manifest"]
    changed = divided({**DOCUMENT, "title": "Another", "topology": {"links": [1]}})[1]
    assert changed == parts  # nothing large changed, so nothing large is written


def test_a_part_with_no_place_in_the_head_is_refused() -> None:
    head, parts = divided(DOCUMENT)
    with pytest.raises(WorldDocumentIncomplete):
        joined(json.loads(head), {"/nowhere/facts": []})
    with pytest.raises(WorldDocumentIncomplete):  # the head has it already
        joined({**json.loads(head), "entity_manifest": []}, {"/entity_manifest": LONG})
    assert parts


@pytest.mark.parametrize("contract", (WorldRevisionDocument, WorldReleaseDocument))
def test_an_omnix_from_before_parts_refuses_a_head_instead_of_reading_it_as_the_whole_world(contract) -> None:
    head = json.loads(divided(DOCUMENT)[0])
    assert head[IN_PARTS] == 5 and IN_PARTS not in _back(DOCUMENT)
    with pytest.raises(ValidationError) as refused:
        contract.model_validate(head)
    assert (IN_PARTS,) in {error["loc"] for error in refused.value.errors() if error["type"] == "extra_forbidden"}


def test_a_small_document_has_no_parts() -> None:
    small = {"title": "A hamlet", "canon": {"facts": []}}
    head, parts = divided(small)
    assert parts == {} and json.loads(head) == small and _back(small) == small

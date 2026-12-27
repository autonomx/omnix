"""Keep a generated topic's structured facts in step with its entries after an author's save. Pure.

A generated topic holds each structured field twice: on the entry, and as a fact compiled from it
(``fact:<entry>:<field>``). Publication refuses a topic where the two differ
(``world_forge_fact_pipeline_publication``), so a save that changes, adds or removes an entry compiles again the
facts it made untrue. A fact that already says what its entry says is kept as it is.
"""
from __future__ import annotations

from typing import Any, Mapping

from .world_forge_canon_lookup_trusted import attach_structured_canon_lookup
from .world_forge_contract import CampaignTopicNode
from .world_forge_fact_pipeline import _entity_id, _fact_id, _field_definitions, _reference_values
from .world_forge_generation import GeneratedTopic

_SOURCE = "profile_structured_fact_compiler_v2"
_COMPILED = {"profile_structured_fact_compiler_v1", _SOURCE}


def keeps_structured_facts(content: Mapping[str, Any]) -> bool:
    """Whether this topic's facts were compiled from its entries (a hand-written world's were not)."""
    provenance = content.get("provenance")
    return isinstance(provenance, Mapping) and bool(provenance.get("structured_facts_validated"))


def _compiled_facts(node: CampaignTopicNode, entity: Mapping[str, Any]) -> list[dict[str, Any]]:
    entity_id = _entity_id(entity)
    rows: list[dict[str, Any]] = []
    for definition in _field_definitions(node):
        field_id, value_type = str(definition.get("field_id") or ""), str(definition.get("value_type") or "")
        value = entity.get(field_id)
        if value is None or value == "":
            continue
        rows.append({
            "id": _fact_id(entity_id, field_id),
            "subject": entity_id,
            "predicate": field_id,
            "object": value,
            "authority": "generated_proposal",
            "approved_authority": "objective_canon",
            "visibility": str(entity.get("visibility") or node.visibility),
            "entity_refs": list(dict.fromkeys([entity_id, *_reference_values(value, value_type)])),
            "topic_id": node.topic_id,
            "field_id": field_id,
            "value_type": value_type,
            "semantic_role": str(definition.get("semantic_role") or ""),
            "source": _SOURCE,
            "authorship_class": "machine_structured",
        })
    return rows


def refreshed_structured_facts(node: CampaignTopicNode, content: Mapping[str, Any]) -> dict[str, Any]:
    """``content`` with its compiled facts saying what its entries say now. The fact of a field its entry no longer
    has goes; facts that were not compiled, or are of no entry here, are left alone."""
    if not keeps_structured_facts(content) or not _field_definitions(node):
        return dict(content)
    entities = [row for row in content.get("entities") or () if isinstance(row, Mapping) and _entity_id(row)]
    due = {row["id"]: row for entity in entities for row in _compiled_facts(node, entity)}
    here = {_entity_id(entity) for entity in entities}
    facts: list[Any] = []
    for fact in content.get("facts") or ():
        if (not isinstance(fact, Mapping) or str(fact.get("source") or "") not in _COMPILED
                or str(fact.get("subject") or "") not in here):
            facts.append(fact)
            continue
        expected = due.pop(str(fact.get("id") or ""), None)
        if expected is None:
            continue
        same = all(fact.get(key) == value for key, value in expected.items() if key not in {"source", "authorship_class"})
        facts.append(fact if same else expected)
    facts.extend(due.values())
    if facts == list(content.get("facts") or ()):
        return dict(content)
    topic = attach_structured_canon_lookup(GeneratedTopic.from_dict({**content, "facts": facts}))
    provenance = {**dict(topic.provenance), "structured_fact_ids": sorted(
        str(fact.get("id") or "") for fact in topic.facts if str(fact.get("source") or "") == _SOURCE)}
    return {**content, "facts": [dict(fact) for fact in topic.facts], "provenance": provenance}


__all__ = ["keeps_structured_facts", "refreshed_structured_facts"]

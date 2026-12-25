"""How the world graph audits read compiled topics: a topic's rows, the candidate a row carries, every topic's
entities, and a record's fingerprint.

An audit that reads a topic differently (keeps strings, accepts one mapping as a row, fingerprints ASCII-escaped
JSON) keeps its own reader, because its report depends on that reading.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any
from app.apps.rpg.foundation.safe_values import mapping_copy as mapping


def rows(value: Any) -> tuple[dict[str, Any], ...]:
    """The mappings in a list, each copied; nothing for a string, a mapping or anything else that is not a list."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return ()
    return tuple(dict(item) for item in value if isinstance(item, Mapping))


def candidate(row: Mapping[str, Any]) -> dict[str, Any]:
    """What a topic row proposes: its ``candidate``, else its ``content``, else the row itself."""
    for key in ("candidate", "content"):
        value = row.get(key)
        if isinstance(value, Mapping):
            return dict(value)
    return dict(row)


def topic_entities(topic_rows: Sequence[Mapping[str, Any]]) -> tuple[tuple[str, int, dict[str, Any]], ...]:
    """Every topic's entities as ``(topic_id, index, entity)``; a topic without an id is ``topic:<n>``, from 1."""
    values: list[tuple[str, int, dict[str, Any]]] = []
    for topic_index, raw in enumerate(topic_rows, 1):
        topic = mapping(raw)
        proposed = candidate(topic)
        topic_id = str(topic.get("topic_id") or proposed.get("topic_id") or f"topic:{topic_index}")
        values.extend((topic_id, index, entity) for index, entity in enumerate(rows(proposed.get("entities"))))
    return tuple(values)


def entity_id(entity: Mapping[str, Any]) -> str:
    """An entity's id, under either name a topic writes it by."""
    return str(entity.get("id") or entity.get("entity_id") or "").strip()


def entity_aliases(entity: Mapping[str, Any]) -> tuple[str, ...]:
    """Every name an entity goes by, each once: its names, then its aliases."""
    values: list[str] = []
    for field in ("name", "title", "short_name", "slug"):
        rendered = str(entity.get(field) or "").strip()
        if rendered:
            values.append(rendered)
    for field in ("aliases", "alternate_names", "aka", "also_known_as"):
        value = entity.get(field)
        if isinstance(value, str) and value.strip():
            values.append(value.strip())
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            values.extend(str(item).strip() for item in value if str(item).strip())
    return tuple(dict.fromkeys(values))


def reference_values(value: Any, value_type: str) -> tuple[str, ...]:
    """The entity ids a field of a reference type holds; () for a field of any other type."""
    if value_type == "entity_ref":
        rendered = str(value or "").strip()
        return (rendered,) if rendered else ()
    if value_type == "entity_ref_list" and isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return ()


def field_definitions(node: Any) -> tuple[dict[str, Any], ...]:
    """The fields a topic's node asks for, from its metadata."""
    value = node.metadata.get("field_definitions")
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return ()
    return tuple(dict(item) for item in value if isinstance(item, Mapping))


def provider_generated(topic: Any) -> bool:
    """Whether a model wrote the topic, by its provenance (not a deterministic fixture)."""
    return str(dict(topic.provenance).get("generator") or "").startswith("structured_world_forge_provider_")


def fingerprint(value: Mapping[str, Any]) -> str:
    """``sha256:`` and the digest of ``value`` as sorted, compact JSON with its text unescaped."""
    encoded = json.dumps(dict(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


__all__ = ["candidate", "entity_aliases", "entity_id", "field_definitions", "fingerprint", "mapping",
           "provider_generated", "reference_values", "rows", "topic_entities"]

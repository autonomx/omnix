"""Deterministic serialization and revision helpers for RPG map contracts."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass, replace
import hashlib
import json
from typing import Any, Mapping, cast

from app.apps.rpg.world.map_contracts import MapDefinition


def canonical_map_json(value: object) -> str:
    """Serialize map data with stable ordering and compact separators."""

    return json.dumps(
        _canonical_value(value),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def canonical_map_bytes(value: object) -> bytes:
    return canonical_map_json(value).encode("utf-8")


def map_content_revision(value: object) -> str:
    digest = hashlib.sha256(canonical_map_bytes(value)).hexdigest()
    return f"sha256:{digest}"


def definition_revision(definition: MapDefinition) -> str:
    """Hash the definition while excluding its self-referential revision field. A definition without the code-drawn
    fields (terrain, art style, a design's pieces) hashes as it did before they existed, so its revision does not
    change."""

    content = _canonical_value(replace(definition, definition_revision=""))
    for key, empty in (("terrain", None), ("art_style", ""), ("pieces", []), ("design", ""), ("design_undo", False)):
        if content.get(key) == empty:
            content.pop(key)
    return map_content_revision(content)


def with_definition_revision(definition: MapDefinition) -> MapDefinition:
    return replace(definition, definition_revision=definition_revision(definition))


def _canonical_value(value: object) -> Any:
    if is_dataclass(value):
        return _canonical_value(asdict(cast(Any, value)))
    if isinstance(value, Mapping):
        return {
            str(key): _canonical_value(item)
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        }
    if isinstance(value, (tuple, list)):
        return [_canonical_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_canonical_value(item) for item in value), key=_stable_sort_key)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"unsupported_map_serialization_type:{type(value).__name__}")


def _stable_sort_key(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)

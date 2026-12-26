"""Who wrote a World Forge string, and which strings are lore; the check itself is generation_authorship_signing.py."""
from __future__ import annotations

import hashlib
import json
import sys
from enum import Enum
from typing import Any, Iterable, Mapping, Sequence


# ``enum.StrEnum`` was added in Python 3.11.  The RPG launcher still supports
# Python 3.10 environments, so provide its small required surface locally.
if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    class StrEnum(str, Enum):
        def __str__(self) -> str:
            return str(self.value)


class AuthorshipClass(StrEnum):
    LLM_AUTHORED = "llm_authored"
    HUMAN_AUTHORED = "human_authored"
    HUMAN_EDITED_LLM = "human_edited_llm"
    MACHINE_STRUCTURED = "machine_structured"
    LEGACY_UNKNOWN = "legacy_unknown"
    DETERMINISTIC_FIXTURE = "deterministic_fixture"
    DETERMINISTIC_FALLBACK = "deterministic_fallback"


_STRUCTURAL_KEYS = {
    "id",
    "entity_id",
    "topic_id",
    "fact_id",
    "field_id",
    "source_id",
    "target_id",
    "subject",
    "predicate",
    "kind",
    "type",
    "source",
    "authority",
    "approved_authority",
    "visibility",
    "status",
    "schema_version",
    "value_type",
    "semantic_role",
    "generator",
    "provider",
    "model",
    "prompt_version",
    "generator_version",
    "response_format",
    "finish_reason",
}
_MACHINE_CONTAINERS = {
    "provenance",
    "authorship",
    "origin_ledger",
    "generation_artifact",
    "lookup",
    "validation",
    "dependency_hashes",
    "dependency_trust",
    "quick_facts",
    "presentation",
}
_EXPLICIT_LORE_KEYS = {
    "name",
    "summary",
    "short_summary",
    "description",
    "content",
    "expanded_description",
    "display_text",
    "body",
    "text",
    "full_text",
    "summary_120",
    "summary_500",
    "paragraph",
    "paragraphs",
    "quote",
    "subtitle",
    "premise",
    "setup",
    "history",
    "backstory",
    "personality",
    "appearance",
    "atmosphere",
    "sensory_profile",
    "goal",
    "goals",
    "motive",
    "motives",
    "pressure",
    "pressures",
    "current_pressure",
    "current_state",
    "next_tick_change",
    "beliefs",
    "values",
    "customs",
    "rumour",
    "rumours",
    "hooks",
    "stakes",
    "outcomes",
    "complications",
    "objectives",
    "initial_evidence",
    "speech_style",
    "behaviour",
    "behavior",
    "distinction",
}


class AuthorshipValidationError(ValueError):
    def __init__(self, report: Mapping[str, Any]) -> None:
        self.report = dict(report)
        super().__init__(
            "world_lore_authorship_invalid:"
            + json.dumps(self.report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        )


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def content_hash(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def string_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _pointer_segment(value: Any) -> str:
    return str(value).replace("~", "~0").replace("/", "~1")


def _walk_strings(
    value: Any,
    *,
    segments: tuple[str, ...] = (),
    parent: Mapping[str, Any] | None = None,
) -> Iterable[tuple[str, str, str, Mapping[str, Any] | None, tuple[str, ...]]]:
    if isinstance(value, Mapping):
        current = dict(value)
        for key, item in current.items():
            key_text = str(key)
            yield from _walk_strings(
                item,
                segments=(*segments, key_text),
                parent=current,
            )
        return
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, item in enumerate(value):
            yield from _walk_strings(
                item,
                segments=(*segments, str(index)),
                parent=parent,
            )
        return
    if isinstance(value, str) and value.strip():
        path = "/" + "/".join(_pointer_segment(segment) for segment in segments)
        key = segments[-1] if segments else ""
        yield path, key, value, parent, segments


def _json_object_string(value: str) -> bool:
    try:
        return isinstance(json.loads(value), Mapping)
    except ValueError:
        return False


def _looks_like_identifier(value: str) -> bool:
    text = value.strip()
    if not text or any(character.isspace() for character in text):
        return False
    return ":" in text or text.startswith(("sha256:", "ent_", "fact_", "topic_"))


def is_lore_string(
    path: str,
    key: str,
    value: str,
    parent: Mapping[str, Any] | None,
    segments: tuple[str, ...],
) -> bool:
    """Return whether a string is authored lore rather than machine presentation."""

    if any(segment in _MACHINE_CONTAINERS for segment in segments[:-1]):
        return False
    if key in _STRUCTURAL_KEYS or key.endswith(("_id", "_ids", "_hash", "_version")):
        return False
    if key in {"title", "label"} and "sections" in segments and "dossier" in segments:
        return False
    if key == "content" and isinstance(parent, Mapping):
        if str(parent.get("source") or "") == "profile_structured_fact_compiler_v1":
            return not _json_object_string(value)
    if key in _EXPLICIT_LORE_KEYS:
        return True
    if _looks_like_identifier(value):
        return False
    # Unknown free-form strings are treated as authored by default. This fails closed
    # when a new lore field is added without an explicit machine policy.
    return True


def lore_string_leaves(value: Mapping[str, Any]) -> tuple[dict[str, str], ...]:
    rows: list[dict[str, str]] = []
    for path, key, text, parent, segments in _walk_strings(value):
        if is_lore_string(path, key, text, parent, segments):
            rows.append({"path": path, "value": text, "content_hash": string_hash(text)})
    return tuple(rows)


__all__ = [
    "AuthorshipClass",
    "AuthorshipValidationError",
    "content_hash",
    "lore_string_leaves",
    "string_hash",
]

"""A published world's document as a small head and its parts (after-hollowmere-plan.md, 6).

Drawing one place of a big world changes a few kilobytes of a document of twenty megabytes. So a section's large entries
(``/canon/facts``) are parts, each named by the hash of its text and stored once for a workspace however many revisions
have it; the rest stays in the head. What is a part follows from the text alone, so equal content is one part whoever
wrote it. Campaigns' documents are kept in parts too, changed in place and not shared (``document_parts.py``, whose
ordering this uses).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import canonical_json

from .document_parts import PART_MIN_BYTES, jsonb_ordered, path_token, text_hash, token_name

# What SQL looks for in a revision (what a drawn place was made from) stays in the head, as plain JSON. So does a
# release's ``certification.launch_ready``, which is never large enough to be a part.
WHOLE_SECTIONS = frozenset({"provenance"})
# In the head of every document that has parts: how many. No contract of a published world has such a field, so an Omnix
# from before parts refuses the head instead of taking it for the whole world.
IN_PARTS = "stored_in_parts"
# Opened one level further: the canon's word indexes are the release's too, one by one, and so are stored once for both.
OPENED = frozenset({"/canon/indexes"})


class WorldDocumentIncomplete(RuntimeError):
    """A stored document and its parts don't go together: nothing is returned rather than a part of it."""


def _head(value: Mapping[str, Any], path: str, parts: dict[str, tuple[str, str]]) -> dict[str, Any]:
    kept: dict[str, Any] = {}
    for key, entry in value.items():
        entry_path = f"{path}/{path_token(key)}"
        if not path and key in WHOLE_SECTIONS:
            kept[key] = entry
        elif isinstance(entry, Mapping) and (not path or entry_path in OPENED):
            kept[key] = _head(entry, entry_path, parts)
        else:
            text = canonical_json(entry)
            if len(text) < PART_MIN_BYTES:
                kept[key] = entry
            else:
                parts[entry_path] = (text_hash(text), text)
    return kept


def divided(document: Mapping[str, Any]) -> tuple[str, dict[str, tuple[str, str]]]:
    """``document`` as its head's text and its parts: path -> (hash, text)."""
    parts: dict[str, tuple[str, str]] = {}
    head = _head(document, "", parts)
    return canonical_json({**head, IN_PARTS: len(parts)} if parts else head), parts


def joined(head: Mapping[str, Any], parts: Mapping[str, Any]) -> dict[str, Any]:
    """The document of ``head`` and ``parts`` (path -> value), its keys in the order JSONB keeps them, as if stored whole."""
    document = {key: value for key, value in head.items() if key != IN_PARTS}
    holders: dict[int, dict[str, Any]] = {}
    for path, value in parts.items():
        *sections, name = (token_name(token) for token in path[1:].split("/"))
        holder: Any = document
        for section in sections:
            holder = holder.get(section) if isinstance(holder, dict) else None
        if not isinstance(holder, dict) or name in holder:
            raise WorldDocumentIncomplete(f"world_document_part_has_no_place:{path}")
        holder[name] = value
        holders[id(holder)] = holder
    for holder in holders.values():
        ordered = jsonb_ordered(list(holder.items()))
        holder.clear()
        holder.update(ordered)
    return document


__all__ = ["IN_PARTS", "OPENED", "WHOLE_SECTIONS", "WorldDocumentIncomplete", "divided", "joined"]

"""A world's lore without the places nobody has found yet (docs/rpg/design/finds-and-old-stories.md, 4.4). Pure.

Taken out only once the secrets are (``rules/secrets.public_canon``): the secrets of these places are secrets of the
whole lore, and are named by the rows that go out here."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

# The parts of a campaign's lore whose rows are about something, by naming it: one that names only a hidden place goes.
_ABOUT = ("documents", "facts", "retrieval_cards", "relationships", "story_threads")
_ROW_IDS = ("id", "document_id", "evidence_id", "fact_id", "item_id", "quest_id")
_COUNTS = (("document_count", "documents"), ("entity_count", "entities"), ("fact_count", "facts"),
           ("relationship_count", "relationships"), ("retrieval_card_count", "retrieval_cards"))


def without_places(bible: Mapping[str, Any], places: Iterable[str]) -> dict[str, Any]:
    """The lore with nothing left of ``places``: their entries, the rows about nothing else, and their ids wherever
    another row lists them."""
    gone = {place for place in places if place}
    if not gone:
        return dict(bible)
    held = dict(bible)
    while True:  # a card goes with the fact or the page it was made from
        rows = {key: [row for row in held[key] if not _about_only(row, gone)] for key in _ABOUT if isinstance(held.get(key), list)}
        more = {str(row.get(name)) for key in rows for row in held[key] if isinstance(row, Mapping) and _about_only(row, gone)
                for name in _ROW_IDS if row.get(name)} - gone
        held |= rows
        if not more:
            break
        gone |= more
    held = {key: value if key in ("schema_version", "campaign_id") else _stripped(value, gone) for key, value in held.items()}
    manifest = held.get("manifest")
    if isinstance(manifest, Mapping):
        held["manifest"] = {**manifest, **{name: len(held[key]) for name, key in _COUNTS
                                           if name in manifest and isinstance(held.get(key), (list, Mapping))}}
    index = held.get("indexes")
    if isinstance(index, Mapping) and "card_count" in index and isinstance(held.get("retrieval_cards"), list):
        held["indexes"] = {**index, "card_count": len(held["retrieval_cards"])}
    return held


def _about_only(row: Any, gone: set[str]) -> bool:
    if not isinstance(row, Mapping):
        return False
    for value in row.values():
        if isinstance(value, str) and value in gone:
            return True
        if isinstance(value, (list, tuple)) and value and all(isinstance(item, str) and item in gone for item in value):
            return True
    return False


def _stripped(value: Any, gone: set[str]) -> Any:
    if isinstance(value, Mapping):
        return {key: kept for key, item in value.items() if str(key) not in gone and not _is_one(item, gone)
                and not _emptied(item, kept := _stripped(item, gone))}
    if isinstance(value, (list, tuple)):
        return [_stripped(item, gone) for item in value if not _is_one(item, gone)]
    return value


def _is_one(item: Any, gone: set[str]) -> bool:
    """Whether an item is one of them: its id, or a row under it."""
    if isinstance(item, str):
        return item in gone
    return isinstance(item, Mapping) and any(isinstance(item.get(name), str) and item[name] in gone for name in _ROW_IDS)


def _emptied(before: Any, after: Any) -> bool:
    """A word of the index whose cards are all gone goes too: the word itself may be the place's name."""
    return isinstance(before, (list, tuple)) and bool(before) and not after


__all__ = ["without_places"]

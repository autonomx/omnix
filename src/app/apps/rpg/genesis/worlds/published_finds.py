"""A world's written words and old stories as a campaign keeps them (docs/rpg/design/finds-and-old-stories.md, 3 and 4):
the marks that let a thing be read, and the two sections, resolved so that ``rules/finds.py`` needs nothing else. Pure."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l

MARK = "thing:"  # what the key of a thing is built from, where its author gave it none


def readable(row: Mapping[str, Any]) -> dict[str, str]:
    """The marks of a thing that can be read: which text it has, and the lasting key a quest's thing has too. Nothing
    for a thing without a text, whose author may have marked it as a piece with ``clue`` alone."""
    text_id, key = clean_text(row.get("reads")), clean_text(row.get("clue"))
    if text_id and not key:
        item_id = clean_text(row.get("item_id") or row.get("id"))
        key = item_id if item_id.startswith(MARK) else MARK + item_id.removeprefix("item:")
    return {**({"reads": text_id} if text_id else {}), **({"clue": key} if key else {})}


def inscriptions(place: Mapping[str, Any]) -> list[dict[str, str]]:
    """What is written on a place: each with its id, the name anybody there sees, and which text it is."""
    rows = [{key: clean_text(_d(row).get(key)) for key in ("id", "name", "reads")} for row in _l(place.get("inscriptions"))]
    return [row for row in rows if all(row.values())]


def text_by_source(items: Iterable[Mapping[str, Any]], places: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str], str]:
    """Which text each thing (by its key) and each inscription has."""
    found: dict[tuple[str, str], str] = {}
    definitions = {clean_text(row.get("id")): row for row in items}
    for place in places:
        for thing in (_d(row) for spot in _l(place.get("spots")) for row in _l(_d(spot).get("things"))):
            marks = readable(with_marks(definitions, thing))
            if marks.get("reads"):
                found[("thing", marks["clue"])] = marks["reads"]
        found |= {("inscription", row["id"]): row["reads"] for row in inscriptions(place)}
    for row in definitions.values():
        marks = readable(row)
        if marks.get("reads"):
            found.setdefault(("thing", marks["clue"]), marks["reads"])
    return found


def with_marks(definitions: Mapping[str, Mapping[str, Any]], thing: Mapping[str, Any]) -> dict[str, Any]:
    """A thing lying in a spot with the marks of the item it is made from, where its own row has none."""
    made_from = _d(definitions.get(clean_text(thing.get("item_id") or thing.get("id"))))
    return {**{key: value for key, value in readable(made_from).items() if not clean_text(thing.get(key))}, **thing}


def world_finds(sections: Any, items: Iterable[Mapping[str, Any]], places: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The world model's ``texts`` and ``old_stories``. Every source of a piece that is a text says which one it is."""
    out: dict[str, Any] = {}
    if sections.texts:
        out["texts"] = {text_id: text.model_dump(mode="json") for text_id, text in sections.texts.items()}
    if sections.old_stories:
        written = text_by_source(items, places)
        stories = [story.model_dump(mode="json", exclude_defaults=True) for story in sections.old_stories]
        for story in stories:
            for source in (source for piece in story["pieces"] for source in piece["sources"]):
                if text_id := written.get((source["kind"], source["id"])):
                    source["reads"] = text_id
        out["old_stories"] = stories
    return out


__all__ = ["inscriptions", "readable", "text_by_source", "with_marks", "world_finds"]

"""A world's written words and old stories as a campaign keeps them (docs/rpg/design/finds-and-old-stories.md, 3 and 4):
the marks that let a thing be read, and the two sections, resolved so that ``rules/finds.py`` needs nothing else. Pure."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.finds import quests_opened, things_of
from app.apps.rpg.rules.secrets import secrets_held, without_secrets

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


def is_hidden(place: Mapping[str, Any]) -> bool:
    """Whether a world's place is one that has to be found (section 4.4): no road, list or map of the world has it."""
    return _d(place).get("hidden") is True


def without_hidden(places: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A world's places that anybody could know of. Whoever names, lists or counts them for a model or a reader asks
    for these."""
    return [dict(row) for row in places if not is_hidden(row)]


def own_roads(place: Mapping[str, Any]) -> list[dict[str, str]]:
    """Where a hidden place's roads come out, in its author's order, each with its time."""
    return [{"to": to, **({"travel_time": time} if (time := clean_text(_d(road).get("travel_time"))) else {})}
            for road in _l(place.get("roads")) if (to := clean_text(_d(road).get("to")))]


def hidden_marks(place: Mapping[str, Any]) -> dict[str, Any]:
    """What makes a place hidden, as a campaign keeps it: ``hidden``, how hard it is to find, and its own roads."""
    if not is_hidden(place):
        return {}
    difficulty = place.get("difficulty")
    held = isinstance(difficulty, int) and not isinstance(difficulty, bool)
    return {"hidden": True, **({"difficulty": difficulty} if held else {}), "roads": own_roads(place)}


def world_secrets(canon: Any, topology: Any) -> list[str]:
    """Every secret of a world: those its canon holds, and those written on a place's own row in the topology, which is
    no part of the canon."""
    return list(dict.fromkeys([*secrets_held(canon), *secrets_held(topology)]))


def cleaned(places: Iterable[Mapping[str, Any]], secrets: Iterable[str]) -> list[dict[str, Any]]:
    """The world's places with the hidden ones' names and descriptions clean of every secret, once and for all: the entry
    made at the find, the maps and the narrator all read this row."""
    secrets = list(secrets)
    return [{**row, **{key: without_secrets(clean_text(row.get(key)), secrets) for key in ("name", "description")}}
            if is_hidden(row) else dict(row) for row in places]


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


def _ordinary(canon: Mapping[str, Any]) -> set[str]:
    """The items anybody may come by: what the world's people sell, and what its creatures carry."""
    providers = [_d(row) for row in _l(_d(canon.get("economy")).get("providers"))]
    creatures = [_d(row) for row in _l(canon.get("bestiary"))]
    return {clean_text(_d(row).get("item_id")) for rows in (*(one.get("sells") for one in providers),
                                                          *(one.get("loot") for one in creatures)) for row in _l(rows)}


def found_in_play(quests: Iterable[Mapping[str, Any]], items: Iterable[Mapping[str, Any]],
                  places: Iterable[Mapping[str, Any]], canon: Mapping[str, Any]) -> set[str]:
    """The world's quests and things that its old stories lead to: no lore names them before a campaign comes to them
    (section 8). A thing there is something to read in is one of them whether a story has it or not. Where only a copy
    that lies somewhere has the mark, the item it is made from is one too, unless the world has others of it: one
    without the mark lies anywhere, somebody sells it or a creature carries it. Then the item is any lantern, and says
    nothing of this one. A name of the copy's own shows nothing: the item's may be the one that tells."""
    stories = [_d(row) for row in _l(canon.get("old_stories"))]
    keys, items = things_of(stories), list(items)
    definitions = {clean_text(row.get("id")): row for row in items}
    lying = [_d(row) for place in places for spot in _l(place.get("spots")) for row in _l(_d(spot).get("things"))]
    found = quests_opened(stories, _l(canon.get("fact_effects")), quests)

    def marked(row: Mapping[str, Any]) -> bool:
        marks = readable(with_marks(definitions, row))
        return bool(marks.get("reads")) or marks.get("clue") in keys

    found |= {clean_text(row.get("id")) for row in items if marked(row)}
    plain = _ordinary(canon) | {clean_text(row.get("item_id")) for row in lying if not marked(row)}
    found |= {clean_text(row.get("item_id") or row.get("id")) for row in lying if marked(row)} - plain
    return found - {""}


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


__all__ = ["cleaned", "found_in_play", "hidden_marks", "inscriptions", "is_hidden", "own_roads", "readable", "text_by_source", "with_marks",
           "without_hidden", "world_finds", "world_secrets"]

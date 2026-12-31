"""What a world says of its written words and its old stories, held against the world
(docs/rpg/design/finds-and-old-stories.md, section 10). Pure.

``find_findings`` refuses a release; ``uses_finds`` says whether a world has any of it, for the version of its bundle:
an older install would show a hidden place on its map, and a letter without its words. The judgements themselves are
``story_checks.py``'s.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.genesis.worlds.intrigue_checks import rows_of_data
from app.apps.rpg.rules import life_claims as claims
from app.apps.rpg.rules.quest.layer_checks import ID

from .lore_sections import _KINDS, _PLACE_KINDS, _of_kind, lore_entities, lore_rows
from .published_finds import is_hidden, own_roads
from .story_checks import World, old_story_problems, text_problems
from .story_grounds import words_of
from .world_play_sections import WorldPlaySections, group_ids_of
from app.apps.rpg.rules.unfound import with_unfound
from app.apps.rpg.rules.whose_place import owner_of

SHUT = frozenset({"private", "restricted"})
FIND_NOTES = ("play_section_left_to_nobody",)  # reported to the author; they refuse nothing
_READ_AS_FACTS = ("when", "requires", "forbids", "unless")


def _rows(canon: Mapping[str, Any], section: str) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("id")): _d(row) for row in lore_rows(canon, section) if _s(_d(row).get("id"))}


def _world_facts(value: Any) -> Iterable[str]:
    """Every fact of the world that a rule of it reads or writes, the old stories' own rows aside."""
    if isinstance(value, Mapping):
        for key, child in value.items():
            if key == "old_stories":
                continue
            if key in _READ_AS_FACTS and isinstance(child, Mapping):
                yield from map(str, child)
            elif key == "fact" and isinstance(child, str):
                yield child
            elif key == "action" and isinstance(child, str) and child.startswith("fact:"):
                yield child.removeprefix("fact:").partition("=")[0]
            elif key == "conditions" or key == "all_of":
                yield from (_s(_d(row).get("subject")) for row in _l(child) if _s(_d(row).get("kind")) == "fact")
            yield from _world_facts(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _world_facts(child)


def _destroyed(canon: Mapping[str, Any]) -> dict[str, str]:
    return {_s(move["takes"]): quest_id for quest_id, quest in _rows(canon, "quests").items()
            for layer in _l(quest.get("layers")) for who in _l(_d(layer).get("minds")) for move in _l(_d(who).get("moves"))
            if isinstance(move, Mapping) and move.get("do") == "destroy" and _s(move.get("takes"))}


def _answers(canon: Mapping[str, Any]) -> dict[str, list[str]]:
    found = {quest_id: [text for layer in map(_d, _l(quest.get("layers")))
                        for text in (_s(layer.get("answer")), *map(_s, _d(layer.get("parts")).values())) if text]
             for quest_id, quest in _rows(canon, "quests").items()}
    return {quest_id: rows for quest_id, rows in found.items() if rows}


def checked_world(canon: Mapping[str, Any], sections: WorldPlaySections, places: Iterable[Mapping[str, Any]], *,
                  barred: Collection[str] | None = None) -> World:
    """The world as the checks read it. ``barred``: the places nobody may enter uninvited, where the caller has the
    ground a launch gives them; else those whose author says so."""
    people, items = _rows(canon, "characters"), _rows(canon, "items")
    rows = {_s(place.get("id")): dict(place) for place in places if _s(place.get("id"))}
    opens: dict[str, set[str]] = {}
    for effect in sections.fact_effects:
        if effect.quest is not None and effect.quest.opens:
            for fact in (fact for fact, value in effect.when.items() if value):
                opens.setdefault(fact, set()).add(effect.quest.opens)
    for quest in sections.quests:  # one that is offered only while the fact holds is opened by it too
        for fact in (fact for fact, value in quest.requires.items() if value):
            opens.setdefault(fact, set()).add(quest.id)
    works = _d(_d(canon.get("place_works")).get("places"))
    folk = {row["id"]: row for row in lore_rows(canon, "characters") if _s(row.get("id"))}
    lost = frozenset(place_id for place_id, row in works.items() if _d(row).get("no_repair") is True)
    shut = frozenset(barred) if barred is not None else frozenset(
        place_id for place_id, place in rows.items() if _s(place.get("access")) in SHUT or _s(place.get("owner_id")))
    return World(
        people=people, places=rows, items=items,
        texts={text_id: text.model_dump(mode="json") for text_id, text in sections.texts.items()},
        knowledge={row.npc_id: {fact.fact_id: fact.text for fact in row.facts} for row in sections.knowledge},
        entries=frozenset({*people, *rows, *items, *_rows(canon, "bestiary"), *_rows(canon, "regions"), *group_ids_of(canon),
                           *(_s(entity.get("id")) for entity in lore_entities(canon))}),
        facts=frozenset(_world_facts(canon)), opens=opens, destroyed=_destroyed(canon), answers=_answers(canon),
        barred=_with_what_lies_behind(shut, lost, rows), lost=lost,
        family=_records(folk) if sections.old_stories else {}, names=_known_names(canon, rows))


def _known_names(canon: Mapping[str, Any], places: Mapping[str, Mapping[str, Any]]) -> frozenset[str]:
    """The words of every name of the world that is nobody's own: what somebody did has to be found, not the street's name."""
    named = [*places.values(), *lore_rows(canon, "regions"), *map(_d, _l(canon.get("factions"))),
             *(row for row in lore_entities(canon) if not _of_kind(_s(row.get("kind")), _KINDS["characters"]))]
    return frozenset(word for row in named if not is_hidden(row) for word in words_of(_s(row.get("name")) or _s(row.get("title"))))


def _with_what_lies_behind(shut: frozenset[str], lost: frozenset[str], rows: Mapping[str, Mapping[str, Any]]) -> frozenset[str]:
    """The barred places, with the hidden ones whose every way in comes out in one, or in a place that can be lost."""
    roads = {place_id: {road["to"] for road in own_roads(row)} for place_id, row in rows.items() if is_hidden(row)}
    found = shut
    while more := {place_id for place_id, ends in roads.items() if place_id not in found and ends and ends <= found | lost}:
        found |= more
    return found


def _records(folk: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, bool]]:
    """Who is dead, wed or a parent, by their whole name: a surname alone may be a dead relative's. Of somebody the
    world gives no kin, nothing is on record that a wedding or a child could be against."""
    kept = {_s(row.get("name")) for row in folk.values() if _l(row.get("kin"))} | {
        _s(_d(folk.get(_s(_d(tie).get("with")))).get("name")) for row in folk.values() for tie in _l(row.get("kin"))}
    return {name: row if name in kept else {**row, "wed": True, "parent": True}
            for name, row in claims.facts({"world_model": {"npcs": folk}}).items() if row.get("word") is not True}


def find_findings(canon: Mapping[str, Any], sections: WorldPlaySections, places: Iterable[Mapping[str, Any]], *,
                  barred: Collection[str] | None = None) -> list[str]:
    """What is wrong with the world's texts, with what carries them and with its old stories."""
    world = checked_world(canon, sections, places, barred=barred)
    found = [f"play_section_bad_text:texts:{problem}" for problem in text_problems(world)]
    found += [f"play_section_bad_owner:locations:{place_id}: it is said to belong to {owner}, who is nobody"
              for place_id, place in world.places.items() if (owner := _s(place.get("owner_id"))) and owner not in world.people]
    found += [f"play_section_bad_finds:place_finds:{problem}" for problem in _finds_problems(sections, world)]
    ids = [story.id for story in sections.old_stories]
    found += [f"play_section_bad_story:old_stories:{story_id}: another story has that id"
              for story_id in dict.fromkeys(ids) if ids.count(story_id) > 1]
    return found + [f"play_section_bad_story:old_stories:{story.id}: {problem}" for story in sections.old_stories
                    for problem in old_story_problems(story.model_dump(mode="json"), world)]


def _finds_problems(sections: WorldPlaySections, world: World) -> Iterable[str]:
    """What ``place_finds`` says of a place there isn't, and an id of its that something else has."""
    held = [_s(_d(row).get("id")) for place in world.places.values() for key in ("spots", "inscriptions")
            for row in _l(place.get(key))]
    lying = [_s(_d(thing).get("id") or _d(thing).get("item_id")) for place in world.places.values()
             for spot in _l(place.get("spots")) for thing in _l(_d(spot).get("things"))]
    rows = [row.id for row in sections.place_finds]
    for finds in sections.place_finds:
        if finds.id not in world.places:
            yield f"{finds.id}: there is no such place"
        elif rows.count(finds.id) > 1:
            yield f"{finds.id}: it is written twice"
        marks: list[Any] = [*finds.spots, *finds.inscriptions]
        for row in marks:
            if not ID.match(row.id):
                yield f"{row.id!r} is no id for a spot or an inscription"
            elif held.count(row.id) > 1:
                yield f"{row.id}: something else has that id"
        for thing in (thing for spot in finds.spots for thing in spot.things):
            if not ID.match(thing.id):
                yield f"{thing.id!r} is no id for a thing"
            elif lying.count(thing.id) > 1:
                yield f"{thing.id}: it lies somewhere else already"


def find_notes(world: Mapping[str, Any]) -> list[str]:
    """The rooms somebody left that are nobody's now (section 6): reported for their author to confirm, not refused.
    ``world``: the world model, on the ground a launch gives its places."""
    model = with_unfound(world)
    return [f"{FIND_NOTES[0]}:locations:{place_id}" for place_id, place in sorted(_d(model.get("locations")).items())
            if _s(_d(place).get("left_by")) and not owner_of(model, place_id)]


# -- the version of a bundle -------------------------------------------------------------------------------------------


def uses_finds(data: Any) -> bool:
    """Whether a world's exported data has anything to read, an old story, a room somebody left or a hidden place of its
    author's. It looks in the rows concerned, not for a word anywhere: lore may say "hidden"."""
    for section, row in rows_of_data(data):
        kind = _s(row.get("kind"))
        if any(isinstance(text, Mapping) and _s(text.get("text")) for text in _d(row.get("texts")).values()):
            return True
        if any(_l(_d(story).get("pieces")) for story in _l(row.get("old_stories"))) or _l(row.get("place_finds")):
            return True
        if _s(row.get("reads")) and (section in ("items", "things", "inscriptions") or _of_kind(kind, _KINDS["items"])):
            return True
        if (_l(row.get("inscriptions")) or _s(row.get("left_by")) or row.get("hidden") is True) and (
                section == "locations" or _of_kind(kind, _PLACE_KINDS)):
            return True
    return False


__all__ = ["FIND_NOTES", "SHUT", "checked_world", "find_findings", "find_notes", "uses_finds"]

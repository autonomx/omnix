"""Whether a world's written words and old stories can be found as written (docs/rpg/design/finds-and-old-stories.md,
section 10), beside ``layer_checks``, which judges the quests.

Every name is of something there is, a story can always be found in the end (its standing set, section 4.1), no single
piece tells the whole of it, and nothing says beforehand what has to be found. Whether a story is worth finding is a
person's judgement. Pure: it reads the rows and names what is wrong, "" of nothing.
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import life_claims as claims
from app.apps.rpg.rules.quest.layer_checks import _ID
from app.apps.rpg.rules.secrets import meaning_overlap, without_secrets

from .published_finds import readable, with_marks
from .story_grounds import tell_problems, told_problems

FEWEST_PIECES, MOST_PIECES = 2, 5
MOST_PLACES = 3
STAYS = frozenset({"spot", "place", "inscription"})  # where a piece lies that nobody can sell, move or take to a grave
WHOLE_TRUTH = 0.75  # a piece with this share of the truth's words of meaning leaves nothing to work out
_FACT = re.compile(r"^[a-z0-9][a-z0-9_:.-]*$")


@dataclass(frozen=True)
class World:
    """What there is for a story to name."""

    people: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    places: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    items: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    texts: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    knowledge: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # a person's facts in words, by the person
    entries: Collection[str] = frozenset()  # everything an entry of the lore can be about
    facts: Collection[str] = frozenset()  # the world's facts that something else in it reads or writes
    opens: Mapping[str, Collection[str]] = field(default_factory=dict)  # the quests a fact opens, by the fact
    destroyed: Mapping[str, str] = field(default_factory=dict)  # what somebody who minds a quest puts away: the quest
    answers: Mapping[str, Collection[str]] = field(default_factory=dict)  # the answers of a quest's layers, by the quest
    barred: Collection[str] = frozenset()  # the places nobody may enter uninvited
    lost: Collection[str] = frozenset()  # the places that once destroyed are never built up again
    family: Mapping[str, Mapping[str, bool]] = field(default_factory=dict)  # who is dead, wed, a parent (claims.facts)
    names: Collection[str] = frozenset()  # the words of the names anybody knows: its places, groups, regions and wars


def spots(world: World) -> dict[str, tuple[str, dict[str, Any]]]:
    """Each spot of the world by its id, with the place it is in."""
    return {_s(_d(spot).get("id")): (place_id, _d(spot)) for place_id, place in world.places.items()
            for spot in _l(place.get("spots")) if _s(_d(spot).get("id"))}


def inscriptions(world: World) -> dict[str, tuple[str, dict[str, Any]]]:
    return {_s(_d(row).get("id")): (place_id, _d(row)) for place_id, place in world.places.items()
            for row in _l(place.get("inscriptions")) if _s(_d(row).get("id"))}


def things(world: World) -> dict[str, dict[str, Any]]:
    """Each marked thing by its key: its ``name``, ``description`` and ``reads``, the place it lies in and the spot.
    A thing that lies nowhere (one that is sold or carried) has neither."""
    found: dict[str, dict[str, Any]] = {}
    for item in world.items.values():
        if key := readable(item).get("clue"):
            found[key] = {**item, **readable(item), "place": "", "spot": ""}
    for spot_id, (place_id, spot) in spots(world).items():
        for thing in map(_d, _l(spot.get("things"))):
            marks = readable(with_marks(world.items, thing))
            if marks.get("clue"):
                made_from = _d(world.items.get(_s(thing.get("item_id") or thing.get("id"))))
                found[marks["clue"]] = {**made_from, **thing, **marks, "place": place_id, "spot": spot_id}
    return found


# -- the texts ---------------------------------------------------------------------------------------------------------


def text_problems(world: World) -> list[str]:
    """What is wrong with the texts and with what carries them."""
    found = [f"{text_id!r} is no id for a text" for text_id in world.texts if not _ID.match(text_id)]
    for key, thing in things(world).items():
        found += _carries(world, key, thing, ("name", "summary", "description", "effect"))
    written = inscriptions(world)
    for place_id, place in world.places.items():
        for row in map(_d, _l(place.get("inscriptions"))):
            row_id = _s(row.get("id"))
            if not _ID.match(row_id) or not _s(row.get("name")) or not _s(row.get("reads")):
                found.append(f"{place_id}: an inscription needs an id, a name and the text it has")
                continue
            if written[row_id][0] != place_id or row_id in spots(world) \
                    or sum(_s(_d(other).get("id")) == row_id for other in _l(place.get("inscriptions"))) > 1:
                found.append(f"{row_id}: something else has that id")
            found += _carries(world, row_id, row, ("name",))
    return list(dict.fromkeys(found))


def _carries(world: World, key: str, row: Mapping[str, Any], seen: Iterable[str]) -> list[str]:
    text_id = _s(row.get("reads"))
    if not text_id:
        return []
    if text_id not in world.texts:
        return [f"{key}: it reads {text_id}, which is no text"]
    words = [_s(_d(world.texts[text_id]).get("text"))]
    return [f"{key}: its {what} tells what is written in it" for what in seen
            if _s(row.get(what)) and without_secrets(_s(row[what]), words) != _s(row[what])]


# -- the stories -------------------------------------------------------------------------------------------------------


def old_story_problems(story: Mapping[str, Any], world: World) -> list[str]:
    """What is wrong with one old story; [] when it can be found and told."""
    pieces = [_d(row) for row in _l(story.get("pieces"))]
    found = [] if _ID.match(_s(story.get("id"))) else [f"{_s(story.get('id'))!r} is no id for a story"]
    found += [f"it needs its {what}" for what in ("name", "truth", "told") if not _s(story.get(what))]
    found += _about_problems(story, world)
    if not FEWEST_PIECES <= len(pieces) <= MOST_PIECES:
        found.append(f"a story has {FEWEST_PIECES} to {MOST_PIECES} pieces")
    ids = [_s(piece.get("id")) for piece in pieces]
    found += [f"{piece_id!r} is no piece's id of its own" for piece_id in dict.fromkeys(ids)
              if not _ID.match(piece_id) or ids.count(piece_id) > 1]
    for piece in pieces:
        found += [f"{_s(piece.get('id'))}: {problem}" for problem in _piece_problems(story, piece, world)]
    found += _enough_problems(story, pieces, world)
    found += _where_problems(pieces, world)
    found += _answer_problems(story, pieces, world)
    found += _history_problems(story, pieces, world)
    found += _comes_problems(story, world)
    found += told_problems(story, pieces, world, _text_of) + tell_problems(story, pieces, world)
    return list(dict.fromkeys(found))


def _about_problems(story: Mapping[str, Any], world: World) -> list[str]:
    return [f"it is about {who}, which is nothing there is" for who in map(_s, _l(story.get("about")))
            if who not in world.entries]


def truth_problems(story: Mapping[str, Any], places: Collection[str], world: World, open_to_all: Collection[str]) -> list[str]:
    """What is wrong with what happened before any piece of it is written (World Forge's first call, section 10).
    ``places``: where its pieces are to lie, each of ``open_to_all``."""
    found = [f"it needs its {what}" for what in ("name", "truth", "told") if not _s(story.get(what))]
    found += _about_problems(story, world)
    found += [f"{place} is no place of the list" for place in places if place not in open_to_all]
    if not 1 <= len(places) <= MOST_PLACES:
        found.append(f"its pieces lie in one to {MOST_PLACES} places")
    if len({_region(place, world) for place in places}) > 1:
        found.append("its places lie in more than one region")
    return found + _answer_problems(story, [], world) + _history_problems(story, [], world)


def _text_of(source: Mapping[str, Any], world: World) -> str:
    """The id of the text a source is, if it is one."""
    source_id = _s(source.get("id"))
    if _s(source.get("kind")) == "inscription":
        return _s(inscriptions(world).get(source_id, ("", {}))[1].get("reads"))
    return _s(things(world).get(source_id, {}).get("reads")) if _s(source.get("kind")) == "thing" else ""


def _piece_problems(story: Mapping[str, Any], piece: Mapping[str, Any], world: World) -> list[str]:
    found = [] if _s(piece.get("log")) else ["it needs its log"]
    sources = [_d(row) for row in _l(piece.get("sources"))]
    if not sources:
        found.append("it comes from nobody and nothing")
    come = [(_s(row.get("kind")), _s(row.get("id")), _s(row.get("fact"))) for row in sources]
    found += [f"it comes from {row[1]} twice" for row in dict.fromkeys(come) if come.count(row) > 1]
    for source in sources:
        found += _source_problems(piece, source, world)
    told = [_s(piece.get("log")), _s(piece.get("line")), *(_s(source.get("line")) for source in sources),
            *(_s(_d(world.texts.get(_text_of(source, world))).get("text")) for source in sources)]
    if any(text and meaning_overlap(_s(story.get("truth")), text) >= WHOLE_TRUTH for text in told):
        found.append("it says the whole truth by itself")
    return found


def _source_problems(piece: Mapping[str, Any], source: Mapping[str, Any], world: World) -> list[str]:
    kind, source_id = _s(source.get("kind")), _s(source.get("id"))
    there: Collection[str] = {"spot": spots(world), "place": world.places, "inscription": inscriptions(world),
                              "thing": things(world), "person": world.people}.get(kind, ())
    if source_id not in there:
        return [f"it comes from {kind or 'nothing'} {source_id}, which isn't there"]
    found = []
    if kind == "person":
        if _s(source.get("fact")) not in world.knowledge.get(source_id, ()):
            found.append(f"{source_id} doesn't know {_s(source.get('fact')) or 'anything'}")
        if _d(world.people[source_id]).get("dead") is True:
            found.append(f"{source_id} is dead and tells nobody")
    if kind == "place" and not _l(world.places[source_id].get("spots")):
        found.append(f"nothing is ever noticed at {source_id}, which has no spots")
    if kind != "person" and not _text_of(source, world) and not _s(source.get("line")) and not _s(piece.get("line")):
        found.append(f"nothing says what is found at {source_id}: it needs a line")
    lies_in = _s(things(world)[source_id].get("spot")) if kind == "thing" else ""
    for gone in (source_id, lies_in):
        if gone and gone in world.destroyed:
            found.append(f"{gone} would be put away for good by somebody who minds {world.destroyed[gone]}")
    return found


def place_of(source: Mapping[str, Any], world: World) -> str:
    """Where a source lies: "" for a person, and for a thing that lies nowhere yet."""
    kind, source_id = _s(source.get("kind")), _s(source.get("id"))
    if kind == "place":
        return source_id
    if kind == "thing":
        return _s(things(world).get(source_id, {}).get("place"))
    rows = spots(world) if kind == "spot" else inscriptions(world) if kind == "inscription" else {}
    return rows.get(source_id, ("", {}))[0]


def stands(source: Mapping[str, Any], world: World) -> bool:
    """Whether a source is always there to be found, by anybody, without breaking the law (section 4.1)."""
    place_id = place_of(source, world)
    if _s(source.get("kind")) not in STAYS or not place_id or place_id in world.barred or place_id in world.lost:
        return False
    spot = spots(world).get(_s(source.get("id")), ("", {}))[1] if _s(source.get("kind")) == "spot" else {}
    return not _s(spot.get("owner")) and not _s(spot.get("with"))


def _enough_problems(story: Mapping[str, Any], pieces: list[dict[str, Any]], world: World) -> list[str]:
    rows = {_s(piece.get("id")): piece for piece in pieces}
    sets = [[_s(name) for name in _l(row)] for row in _l(story.get("enough"))]
    found = [] if sets and all(sets) else ["nothing says which of its pieces are enough"]
    for one in sets:
        found += [f"{name} is enough of it, which is no piece" for name in one if name not in rows]
        if len(set(one)) == 1:
            found.append(f"{one[0]} alone would be enough: a story is put together from two pieces or more")
        if any(set(other) < set(one) for other in sets if other):
            found.append(f"{', '.join(one)} are more than enough: fewer of them are enough already")
    standing = {name for name, piece in rows.items() if any(stands(_d(row), world) for row in _l(piece.get("sources")))}
    if sets and not any(one and set(one) <= standing for one in sets):
        found.append("it could be lost for good: one set that is enough must lie in spots, places and inscriptions that "
                     "stay, where anybody may go")
    return found


def _region(place_id: str, world: World) -> str:
    whole = place_id.removesuffix(":interior")
    return _s(_d(world.places.get(place_id)).get("region_id")) or _s(_d(world.places.get(whole)).get("region_id"))


def _where_problems(pieces: list[dict[str, Any]], world: World) -> list[str]:
    places = {place_id.removesuffix(":interior") if place_id.removesuffix(":interior") in world.places else place_id
              for piece in pieces for source in _l(piece.get("sources")) if (place_id := place_of(_d(source), world))}
    found = [f"its pieces lie in more than {MOST_PLACES} places"] if len(places) > MOST_PLACES else []
    return found + (["its pieces lie in more than one region"] if len({_region(row, world) for row in places}) > 1 else [])


def _answer_problems(story: Mapping[str, Any], pieces: list[dict[str, Any]], world: World) -> list[str]:
    """What of it would answer a quest's question (section 4.2)."""
    words = [_s(story.get(key)) for key in ("truth", "told")]
    for piece in pieces:
        words += [_s(piece.get("log")), _s(piece.get("line"))]
        for source in map(_d, _l(piece.get("sources"))):
            words += [_s(source.get("line")), _s(_d(world.texts.get(_text_of(source, world))).get("text"))]
    words += [_s(_d(row).get("line")) for row in _l(story.get("comes_of_it"))]
    return [f"it gives away the answer of {quest_id}" for quest_id, answers in world.answers.items()
            if any(text and without_secrets(text, answers) != text for text in words)]


def _history_problems(story: Mapping[str, Any], pieces: list[dict[str, Any]], world: World) -> list[str]:
    """What it says happened to the world's people against the world's own records (section 10): somebody dead who
    lives, or alive who is dead, a wedding or a child nobody has on record. A letter may lie or not know; what the
    story itself says, what the journal keeps of a piece, and what somebody says and remembers who is told, may not."""
    told = "\n".join([_s(story.get("truth")), _s(story.get("told")), *(_s(piece.get("log")) for piece in pieces),
                      *(_s(_d(row).get(key)) for row in _l(story.get("comes_of_it")) for key in ("line", "memory"))])
    found = [f"it says {claim}, which the world's own records don't" for claim in claims.claimed(told, world.family)]
    return found + [f"it says {name} is alive, who is dead" for name, held in sorted(world.family.items())
                    if held.get("dead")
                    and re.search(rf"\b{re.escape(name)}\s+(?:still\s+lives|lives\s+still|is\s+(?:still\s+)?alive)\b", told)]


# -- what comes of it --------------------------------------------------------------------------------------------------


def _comes_problems(story: Mapping[str, Any], world: World) -> list[str]:
    rows = [_d(row) for row in _l(story.get("comes_of_it"))]
    kinds = [_s(row.get("kind")) for row in rows]
    found = ["three things at most come of a story"] if len(rows) > 3 else []
    found += [f"more than one {kind} comes of it" for kind in ("fact", "recognized") if kinds.count(kind) > 1]
    told = [_s(row.get("npc")) for row in rows if _s(row.get("kind")) == "tell"]
    found += [f"{npc} is told twice" for npc in dict.fromkeys(told) if told.count(npc) > 1]
    opened: set[str] = set()
    for row in rows:
        found += _come_problems(row, world)
        opened |= set(world.opens.get(_s(row.get("fact")), ()))
    if len(opened) > 1:
        found.append(f"its facts open more than one quest: {', '.join(sorted(opened))}")
    return found


def _come_problems(row: Mapping[str, Any], world: World) -> list[str]:
    kind, npc, fact = _s(row.get("kind")), _s(row.get("npc")), _s(row.get("fact"))
    found = []
    if kind == "tell":
        if npc not in world.people:
            found.append(f"{npc or 'nobody'} is to be told of it, who is nobody")
        elif _d(world.people[npc]).get("dead") is True:
            found.append(f"{npc} is to be told of it, who is dead")
    if kind == "knows" and _s(row.get("entry")) not in world.entries:
        found.append(f"it makes {_s(row.get('entry')) or 'nothing'} known, which is nothing there is")
    if kind == "recognized" and _s(row.get("thing")) not in things(world):
        found.append(f"it recognizes {_s(row.get('thing')) or 'nothing'}, which is no marked thing")
    if fact and not _FACT.match(fact):
        found.append(f"{fact!r} is no fact")
    elif fact and fact not in world.facts:
        found.append(f"it sets {fact}, which nothing in the world reads")
    return found


__all__ = ["World", "inscriptions", "old_story_problems", "place_of", "spots", "stands", "text_problems", "things",
           "truth_problems"]

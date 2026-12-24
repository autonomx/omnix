"""Things that can be read, and old stories told in pieces (docs/rpg/design/finds-and-old-stories.md).

A world keeps its written words in ``texts`` and what happened long ago in ``old_stories``. **This is the only file that
reads either.** It gives a text's words only once the hero read them, a story's lines only as they were found, and the
words that are still kept back only to the comparisons that must refuse them (section 8). Everybody else learns no more
of a letter than that it can be read. Pure: the acts return the changes and the lines; ``foundation/state/finds_book.py``
says what they do to the campaign's record.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    EntryMet, FactSet, MemoryNoted, PieceFound, RegardChanged, StateChange, StoryKnown, StoryTold, TextRead,
    ThingRecognized)
from app.apps.rpg.foundation.state.finds_book import AT, KNOWN_AT, OPENED, PIECES, READ, STORIES, TOLD

FORMS = ("letter", "diary", "notice", "ledger", "inscription", "recording")
KNOWN_XP = 20  # knowing what happened, once, as seeing a life story end is (Q-1038)
TELL = "tell:"  # the topic of telling somebody what became of it: ``tell:<story id>``
Found = tuple[list[StateChange], list[str]]


# -- the world's words, for this file only -----------------------------------------------------------------------------


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _text(simulation: Mapping[str, Any], text_id: str) -> dict[str, Any]:
    return _d(_d(_world(simulation).get("texts")).get(text_id)) if text_id else {}


def _stories(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_world(simulation).get("old_stories")) if _s(_d(row).get("id"))]


def _pieces(story: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(story.get("pieces"))]


def _sources(piece: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(piece.get("sources"))]


# -- the campaign's record ---------------------------------------------------------------------------------------------


def _read(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.finds_of(simulation)).get(READ))


def _record(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_d(_sections.finds_of(simulation)).get(STORIES)).get(_s(story.get("id"))))


def was_read(simulation: Mapping[str, Any], text_id: str) -> bool:
    return bool(text_id) and text_id in _read(simulation)


# -- what is here to read ----------------------------------------------------------------------------------------------


def inscriptions_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What is written on the place the hero is in, each with its id, its name and the text it has."""
    from app.apps.rpg.rules import routines

    place = _d(_d(_world(simulation).get("locations")).get(routines.hero_location(simulation)))
    return [_d(row) for row in _l(place.get("inscriptions")) if _s(_d(row).get("id")) and _s(_d(row).get("reads"))]


def inscription_here(simulation: Mapping[str, Any], inscription_id: str | None) -> dict[str, Any]:
    return next((row for row in inscriptions_here(simulation) if inscription_id and _s(row.get("id")) == inscription_id),
                {})


def readable(row: Mapping[str, Any]) -> bool:
    """Whether reading a thing is a close look at it: it has a text, and it isn't a writing that teaches."""
    return bool(_s(row.get("reads"))) and not (row.get("teaches_powers") or row.get("teaches_patterns"))


def to_read_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What there is to read where the hero stands, on the place and in the open: each with its id, its name and
    whether it was read. Nothing that lies in a spot nobody has searched."""
    from app.apps.rpg.rules.quest import spots

    lying = [row for _, row in spots.within_reach(simulation) if readable(row)]
    rows = [(_s(row.get("item_id") or row.get("id")), row) for row in lying]
    rows += [(_s(row.get("id")), row) for row in inscriptions_here(simulation)]
    return [{"id": key, "name": _s(row.get("name")) or "writing", "read": was_read(simulation, _s(row.get("reads")))}
            for key, row in rows if key]


# -- reading and finding -----------------------------------------------------------------------------------------------


def pieces_at(simulation: Mapping[str, Any], kind: str, source_id: str, place_id: str, *, way: str = "",
              shown: bool = True, words: bool = False) -> Found:
    """The pieces of old stories one source gives (section 4.2). No question need be open: they are there from the first
    day. ``shown``: whether the act went well enough to show them. A piece held already gives its ``log`` again and is
    recorded once. ``words``: the source is a text being read, whose own words are the piece."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for story in _stories(simulation):
        held = _d(_record(simulation, story).get(PIECES))
        for piece in _pieces(story):
            source = next((row for row in _sources(piece) if source_id and _s(row.get("kind")) == kind
                           and _s(row.get("id")) == source_id and way in ("", _s(row.get("way")) or "notice")), None)
            if source is None:
                continue
            if _s(piece.get("id")) in held:
                lines.append(_s(piece.get("log")))
            elif shown:
                changes.append(PieceFound(story_id=_s(story.get("id")), piece_id=_s(piece.get("id")),
                                          source=source_id, place_id=place_id))
                if not words:
                    lines.append(_s(source.get("line")) or _s(piece.get("line")) or _s(piece.get("log")))
    return changes, [line for line in dict.fromkeys(lines) if line]


def read(simulation: Mapping[str, Any], text_id: str, *, kind: str, source_id: str, name: str, place_id: str) -> Found:
    """The hero reads a thing or an inscription: that they did, the first time, and the pieces it is. The words
    themselves are ``page``'s, never in a line."""
    if not _text(simulation, text_id):
        return [], []
    again = was_read(simulation, text_id)
    changes: list[StateChange] = [] if again else [
        TextRead(text_id=text_id, source=source_id, place_id=place_id, name=name[:200])]
    found, held = pieces_at(simulation, kind, source_id, place_id, words=True)
    return [*changes, *found], [f"You read: {name}.", *([] if again else held)]


def page(simulation: Mapping[str, Any], text_id: str, name: str, changes: Sequence[StateChange] = ()) -> dict[str, str]:
    """A text as the screen and the narrator get it: only one the hero has read, or reads with ``changes``."""
    text = _text(simulation, text_id)
    if not text or not (was_read(simulation, text_id)
                        or any(isinstance(change, TextRead) and change.text_id == text_id for change in changes)):
        return {}
    return {"name": name, "form": _s(text.get("form")) or FORMS[0], "text": _s(text.get("text"))}


def papers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every text the hero read, the newest first, for the journal: there also when the thing itself is gone."""
    from app.apps.rpg.foundation.state.kinship import MINUTES_PER_DAY

    places = _d(_world(simulation).get("locations"))
    rows = sorted(_read(simulation).items(), key=lambda pair: (int(_d(pair[1]).get("minute") or 0), pair[0]))
    shown = []
    for number, (text_id, held) in enumerate(rows, start=1):
        minute = int(_d(held).get("minute") or 0)
        found = page(simulation, text_id, _s(_d(held).get("name")))
        if found:
            shown.append({"key": f"paper:{number}", **found, "day": minute // MINUTES_PER_DAY + 1,
                          "place": _s(_d(places.get(_s(_d(held).get("at")))).get("name"))})
    return shown[::-1]


# -- when it is enough (section 4.3) -------------------------------------------------------------------------------------


def _told_by_people(simulation: Mapping[str, Any], story: Mapping[str, Any], held: Mapping[str, Any]) -> list[StateChange]:
    """The pieces that somebody's fact is, from the campaign's own record of what each person let the hero know: however
    it came, and in whichever turn. What they said was the piece: nothing more is told of it."""
    known = _d(_d(_sections.dialogue_of(simulation)).get("known_facts"))
    found: list[StateChange] = []
    for piece in _pieces(story):
        source = next((row for row in _sources(piece) if _s(row.get("kind")) == "person" and _s(row.get("fact"))
                       and _s(row.get("fact")) in map(str, _l(known.get(_s(row.get("id")))))), None)
        if source is not None and _s(piece.get("id")) not in held:
            found.append(PieceFound(story_id=_s(story.get("id")), piece_id=_s(piece.get("id")), source=_s(source.get("id"))))
    return found


def finds_turn(simulation: Mapping[str, Any], *, player: bool = True) -> Found:
    """Among what follows from a turn: the pieces that people's facts give, every story judged, and what comes of one
    the hero now knows. Never outside a scene (``player`` false): the next turn in the world finds what is on record."""
    stories = _stories(simulation) if player else []
    pieces: list[StateChange] = []
    known: list[dict[str, Any]] = []
    for story in stories:
        record = _record(simulation, story)
        held = _d(record.get(PIECES))
        found = _told_by_people(simulation, story, held)
        pieces += found
        have = {*held, *(change.piece_id for change in found if isinstance(change, PieceFound))}
        if KNOWN_AT not in record and any(one and set(map(_s, one)) <= have for one in map(_l, _l(story.get("enough")))):
            known.append(story)
    if not known:
        return pieces, []
    from app.apps.rpg.rules.player.progression import gain

    changes, lines, facts = list(pieces), [], dict(_d(_sections.world_facts_of(simulation)))
    entries: set[str] = set()  # two stories known in one turn may lead to the same place, which is found once
    for story in known:
        changes += [StoryKnown(story_id=_s(story.get("id")), opened=_opens(simulation, _story_fact(story), facts)),
                    *_comes_of(simulation, story, facts, entries)]
        lines.append(_s(story.get("told")))
    earned, said = gain(simulation, KNOWN_XP * len(known))
    return [*changes, *earned], [*(line for line in lines if line), *said]


def _comes(story: Mapping[str, Any], kind: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(story.get("comes_of_it")) if _s(_d(row).get("kind")) == kind]


def _story_fact(story: Mapping[str, Any]) -> str:
    return next((_s(row.get("fact")) for row in _comes(story, "fact")), "")


def _comes_of(simulation: Mapping[str, Any], story: Mapping[str, Any], facts: dict[str, Any],
              entries: set[str]) -> list[StateChange]:
    """What comes of knowing it, beside who can be told (section 5): entries heard of, a place still hidden found with
    them, a fact, and a thing known for what it is, where it is still anywhere. The story's own words say all of it.
    ``entries``: those that the turn's other stories led to already."""
    from app.apps.rpg.rules import later
    from app.apps.rpg.rules.exploration import site_found
    from app.apps.rpg.rules.unfound import still_hidden
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.quest import spots

    changes: list[StateChange] = []
    source = f"story:{_s(story.get('id'))}"
    for entry in dict.fromkeys(_s(row.get("entry")) for row in _comes(story, "knows")):
        if not entry or entry in entries:
            continue
        entries.add(entry)
        if still_hidden(simulation, entry):
            changes.append(site_found(simulation, entry))
        if entry not in known_entries(simulation):
            changes.append(EntryMet(entry_id=entry, kind="heard_of", source=source))
    if fact := _story_fact(story):
        changes += _write(later, simulation, fact, source, facts)
    for row in _comes(story, "recognized"):
        key, name = _s(row.get("thing")), _s(row.get("name"))
        if key and name and spots.thing(simulation, key)[0]:
            changes.append(ThingRecognized(key=key, name=name[:200], description=_s(row.get("description"))[:600]))
    return changes


def _write(later: Any, simulation: Mapping[str, Any], fact: str, source: str, facts: dict[str, Any]) -> list[StateChange]:
    """The story's fact, written over those the turn's other stories wrote: what it leads to follows this same turn."""
    made, _said = later.write(simulation, fact, True, source=source, facts=facts)
    if any(isinstance(change, FactSet) for change in made):
        facts[fact] = {"value": True, "known": True}
    return made


def _opens(simulation: Mapping[str, Any], fact: str, facts: Mapping[str, Any]) -> str:
    """The quest this fact opens now, through the world's own ``fact_effects``, for the journal: "" when none does, or
    the hero has that quest already."""
    from app.apps.rpg.rules.consequences import fact_effects, holds

    if not fact:
        return ""
    after = {**facts, fact: {"value": True}}
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")): _s(_d(row).get("status"))
              for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    for row in fact_effects(simulation):
        when, quest_id = _d(row.get("when")), _s(_d(row.get("quest")).get("opens"))
        if quest_id and fact in when and logged.get(quest_id, "available") == "available" \
                and holds(when, after) and not holds(when, facts):
            return quest_id
    return ""


# -- telling somebody (section 5.1) ------------------------------------------------------------------------------------


def _to_tell(simulation: Mapping[str, Any], npc_id: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """The known stories that ``npc_id`` can be told now, each with its ``tell`` row: they are here, awake, will hear
    the hero today, and weren't told it before."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.scene import awake_at
    from app.apps.rpg.rules.dialogue.disposition import conversation_ended

    rows = [(story, row) for story in _stories(simulation) for row in _comes(story, "tell")
            if npc_id and _s(row.get("npc")) == npc_id]
    rows = [(story, row) for story, row in rows if KNOWN_AT in (record := _record(simulation, story))
            and npc_id not in _d(record.get(TOLD))]
    if not rows or npc_id not in routines.present_now(simulation)[1] or conversation_ended(simulation, npc_id) \
            or not awake_at(simulation, npc_id, routines.clock(simulation)):
        return []
    return rows


def tell_topics(simulation: Mapping[str, Any], npc_id: str) -> list[tuple[str, str]]:
    """What the hero can tell ``npc_id``, as topics of talk with them (``dialogue/plan.speaker_topics``)."""
    return [(f"{TELL}{_s(story.get('id'))}", f"the hero telling them what became of it: {_s(story.get('name'))}")
            for story, _ in _to_tell(simulation, npc_id)]


def to_tell(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, str]]:
    """The same for their menu: each topic, and the story's name."""
    return [{"topic": f"{TELL}{_s(story.get('id'))}", "name": _s(story.get("name"))}
            for story, _ in _to_tell(simulation, npc_id)]


def tell(simulation: Mapping[str, Any], npc_id: str, topic: str) -> Found:
    """The hero tells ``npc_id`` what became of it: how they take it, in the author's line, and what it moves, once.
    Nothing when it can't be told them now."""
    from app.apps.rpg.rules import later, people_memory
    from app.apps.rpg.rules.settings import memory_per_person

    story, row = next(((story, row) for story, row in _to_tell(simulation, npc_id)
                       if topic == f"{TELL}{_s(story.get('id'))}"), ({}, {}))
    if not story:
        return [], []
    story_id, fact = _s(story.get("id")), _s(row.get("fact"))
    name = _s(_d(_d(_world(simulation).get("npcs")).get(npc_id)).get("name")) or "them"
    facts = dict(_d(_sections.world_facts_of(simulation)))
    today = people_memory.today(simulation)
    changes: list[StateChange] = [StoryTold(story_id=story_id, npc_id=npc_id, opened=_opens(simulation, fact, facts))]
    if regard := max(-15, min(15, int(row.get("regard") or 0))):
        changes.append(RegardChanged(npc_id=npc_id, name=name, delta=regard, reason="told_story"))
    if memory := _s(row.get("memory")):
        changes.append(MemoryNoted(
            npc_id=npc_id, day=today, kind="saw", subject=people_memory.HERO,  # told once ever, so the day names it
            memory_id=people_memory.memory_id(today, npc_id, f"told:{story_id}"),
            event=f"told_story:{story_id}", text=memory[:people_memory.MAX_TEXT], importance=4,
            keep=memory_per_person(simulation)))
    if fact:
        changes += _write(later, simulation, fact, f"story:{story_id}", facts)
    return changes, [line for line in (f"You tell {name} what became of it: {_s(story.get('name'))}.",
                                       _s(row.get("line"))) if line]


def old_stories(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The stories the hero has come upon, the newest first, for the journal: where, the pieces found with their
    ``log``, what happened once it is known, and the quest that came of it. Nothing says that something is missing
    (Q-1036)."""
    quests = {_s(_d(row).get("quest_id") or _d(row).get("id")): _s(_d(row).get("title"))
              for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    begun = []
    for story in _stories(simulation):
        record = _record(simulation, story)
        held = _d(record.get(PIECES))
        if held:
            begun.append((min(int(minute or 0) for minute in held.values()), _s(story.get("id")), story, record, held))
    shown = []
    for number, (_, _, story, record, held) in enumerate(sorted(begun, key=lambda row: row[:2]), start=1):
        logs = {_s(piece.get("id")): _s(piece.get("log")) for piece in _pieces(story)}
        shown.append({
            "key": f"story:{number}", "name": _s(story.get("name")), "place": _where(simulation, story, record),
            "pieces": [logs[piece_id] for piece_id in sorted(held, key=lambda key: (int(held[key] or 0), key))
                       if logs.get(piece_id)],
            **({"told": _s(story.get("told"))} if KNOWN_AT in record else {}),
            **({"quest": title} if (title := quests.get(_s(record.get(OPENED)), "")) else {})})
    return shown[::-1]


def _where(simulation: Mapping[str, Any], story: Mapping[str, Any], record: Mapping[str, Any]) -> str:
    """The name of the place a story is listed by: where the hero found the first piece of it that lay anywhere, else a
    place it is about that they have been to. Never another place where a piece lies: nothing says one does (Q-1036)."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    places, known = _d(_world(simulation).get("locations")), known_entries(simulation)
    return next((_s(_d(places[place_id]).get("name")) for place_id in (_s(record.get(AT)), *map(_s, _l(story.get("about"))))
                 if place_id in places and known.get(place_id) == "visited"), "")


# -- what is still kept back -------------------------------------------------------------------------------------------


def _texts_kept(simulation: Mapping[str, Any]) -> Iterator[str]:
    """The texts still compared with: one that is a piece until that piece is found, by any source; another until it is
    read (section 8)."""
    texts, read_ids = _d(_world(simulation).get("texts")), _read(simulation)
    found: set[str] = set()
    waiting: set[str] = set()
    for story in _stories(simulation):
        held = _d(_record(simulation, story).get(PIECES))
        for piece in _pieces(story):
            (found if _s(piece.get("id")) in held else waiting).update(
                _s(source.get("reads")) for source in _sources(piece) if _s(source.get("reads")))
    for text_id, text in texts.items():
        if text_id not in read_ids and (text_id in waiting or text_id not in found):
            yield _s(_d(text).get("text"))


def _stories_kept(simulation: Mapping[str, Any]) -> Iterator[str]:
    from app.apps.rpg.rules.secrets import meaning_words

    def telling(name: Any) -> bool:  # "The house on Quay Street" is how the neighbours say where they live
        return len(meaning_words(_s(name))) >= 4

    for story in _stories(simulation):
        record = _record(simulation, story)
        held = _d(record.get(PIECES))
        if not held and KNOWN_AT not in record and telling(story.get("name")):
            yield _s(story.get("name"))
        for piece in _pieces(story):
            if _s(piece.get("id")) not in held:
                yield from (_s(piece.get("log")), _s(piece.get("line")))
                yield from (_s(source.get("line")) for source in _sources(piece))
        if KNOWN_AT not in record:
            yield from (_s(story.get("truth")), _s(story.get("told")))
            for row in map(_d, _l(story.get("comes_of_it"))):
                yield from (_s(row.get("line")), _s(row.get("memory")), _s(row.get("description")))
                if telling(row.get("name")):
                    yield _s(row.get("name"))


def withheld(simulation: Mapping[str, Any]) -> list[str]:
    """What no model may say by itself yet, for the comparisons and for nothing else (section 8): each a line the hero
    hasn't come to, as a quest's is, so its short sentences count only word for word."""
    from app.apps.rpg.rules.secrets import QuestLine

    kept: Iterable[str] = (*_texts_kept(simulation), *_stories_kept(simulation))
    return [QuestLine(line) for line in dict.fromkeys(kept) if line]


def quests_opened(stories: Iterable[Any], effects: Iterable[Any], quests: Iterable[Any],
                  holding: Mapping[str, Any] | None = None) -> set[str]:
    """The quests that only what comes of an old story opens, by a fact's effect or by their own ``requires``: what they
    ask for tells the story (section 8). A world's own rows, whoever keeps them. ``holding``, a campaign's facts: only
    those that still wait for one of them."""
    facts = {_s(_d(row).get("fact")) for story in stories for row in _l(_d(story).get("comes_of_it"))} - {""}
    facts = {fact for fact in facts if _d(_d(holding).get(fact)).get("value") is not True}

    def wants(condition: Any) -> bool:
        return any(value is True and str(fact) in facts for fact, value in _d(condition).items())

    return ({_s(_d(_d(row).get("quest")).get("opens")) for row in effects if wants(_d(row).get("when"))}
            | {_s(_d(row).get("id") or _d(row).get("quest_id")) for row in quests if wants(_d(row).get("requires"))}) - {""}


def things_of(stories: Iterable[Any]) -> set[str]:
    """The keys of the things an old story is found by, or knows better."""
    sources = [_d(row) for story in stories for piece in _pieces(_d(story)) for row in _sources(piece)]
    return ({_s(row.get("id")) for row in sources if _s(row.get("kind")) == "thing"}
            | {_s(row.get("thing")) for story in stories for row in _comes(_d(story), "recognized")}) - {""}


def quests_waiting(simulation: Mapping[str, Any]) -> set[str]:
    """The world's quests that an old story opens and hasn't yet: no list for a model or a player names one, and nobody
    offers one (``consequences.quest_open``). One the hero was offered some other way waits for nothing any more."""
    world, stories = _world(simulation), _stories(simulation)
    if not stories:
        return set()
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
              if _s(_d(row).get("status")) != "held"}  # made and not offered yet: nobody has named it
    return quests_opened(stories, _l(world.get("fact_effects")), _d(world.get("quests")).values(),
                         _d(_sections.world_facts_of(simulation))) - logged


def come_across(simulation: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The quests and the things that the lore names only from here on: those of ``quests_opened`` that wait for nothing
    any more, and what there is to read or is a piece of a story that they carry or see before them."""
    from app.apps.rpg.rules.economy.trade import carried
    from app.apps.rpg.rules.quest import spots

    stories, world = _stories(simulation), _world(simulation)
    keys, rows = things_of(stories), _d(world.get("quests"))
    opened = quests_opened(stories, _l(world.get("fact_effects")), rows.values()) - quests_waiting(simulation)
    quests = [{**_d(row), "quest_id": str(quest_id)} for quest_id, row in rows.items() if quest_id in opened]
    if not keys and not _d(world.get("texts")):
        return quests, []
    near = [*carried(simulation).values(), *(row for _, row in spots.within_reach(simulation))]
    return quests, [row for row in near if _s(row.get("reads")) or _s(row.get("clue")) in keys]


__all__ = ["FORMS", "KNOWN_XP", "TELL", "come_across", "finds_turn", "inscription_here", "inscriptions_here", "old_stories", "page",
           "papers", "pieces_at", "quests_opened", "quests_waiting", "read", "readable", "tell", "tell_topics", "things_of", "to_read_here", "to_tell", "was_read",
           "withheld"]

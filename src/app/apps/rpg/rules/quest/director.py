"""Director quests: a story quest written from a director's own brief (docs/rpg/design/director-quests.md). Pure.

A player in their campaign, or a world's author in World Forge, writes a premise or a whole story (the brief) and
picks a size (Q-33); the writer (``narration/game_master/director_call.py``) has the model write every chapter, and
this module decides what of it is played. ``check_director`` checks the whole story at once, all or nothing, with the
size's limits, strictly (refused, never cut): the game master's story checks (``story.py``) for each chapter; the
reveal anywhere in the story; a story fact written by a later chapter only if no earlier chapter or beat writes it;
each ending reachable, searched over one setter of each fact it reads; no way setting a fact nothing later reads; and
every point of the brief placed in the story (Q-32). Its reward is code's, a band a chapter by size (Q-38). An author's
story may be about one of their world's secrets (Q-39): that secret is its truth, kept by the person who holds it.

``fold_director`` folds a player's accepted draft (``director_quest``): no lead, no day's limit, nothing the author's
switch for the game master's stories stops (Q-37). In play the quest is held until its giver is with the hero, then
taken (a player's) or offered (an author's); it never lapses, and ends only if its giver is gone (``held_turn``). Its
later chapters are stored on its row and folded in at a chapter's end (``next_chapter``), checked against the
campaign as it is then.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.state.reads import campaign_key
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.foundation.state.changes import (
    FactEffectsAdded,
    KnowledgeAdded,
    QuestAdded,
    QuestChapterAdded,
    QuestOffered,
    QuestStatusChanged,
    SecretAdded,
    StateChange,
)
from app.apps.rpg.rules import story_moves as moves
from app.apps.rpg.rules.quest import story as _story
from app.apps.rpg.rules.quest import story_package as _package

MAX_BRIEF, MAX_POINTS, MAX_NOTE = 4000, 24, 300
BINDING_THRESHOLD = 0.6  # provisional: the eval sets it (director-quests.md, Binding)
MAX_ENDING_FACTS = 4  # the story facts one ending may read (the ending search's bound)
SHORT_POINT = 4  # a sentence with fewer meaning words is joined to the one before
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\s*\n+\s*")
DIRECTORS = ("player", "author", "broker")  # a broker's prepared story (guilds-and-fixers.md, 7)
# Why a draft was refused, as a sealed draft's director may see it: never the checker's own words (they can name what
# the game master added).
CATEGORIES = ("brief", "size", "binding", "cannot", "secret", "story", "limit")


@dataclass(frozen=True)
class Size:
    """How large a director's quest is (Q-33): a preset's numbers, or the director's own within Epic's."""

    name: str
    chapters: int
    stages: tuple[int, int]
    ways: int
    endings: int
    people: int
    places: int
    items: int
    creatures: int
    knowledge: int
    goals: int
    beats: int
    pay: float  # where its reward sits in a chapter's band: times the level's base, a chapter (Q-38)


SIZES = {
    "short": Size("short", 1, (3, 3), 2, 2, 1, 1, 1, 0, 4, 1, 2, 0.6),
    "standard": Size("standard", 1, (4, 4), 3, 3, 3, 2, 2, 1, 8, 2, 4, 1.0),
    "long": Size("long", 2, (4, 5), 3, 3, 4, 3, 3, 1, 10, 2, 6, 1.6),
    "epic": Size("epic", 4, (5, 5), 4, 4, 5, 4, 4, 2, 14, 3, 8, 1.6),
}
_CUSTOM = ("chapters", "stages", "ways", "endings", "people", "places", "items", "creatures")


class Refused(Exception):
    """Why a director's draft is not played: a category a sealed draft shows, and the reason an open one does."""

    def __init__(self, category: str, reason: str, *, call: int = 0, hint: str = "") -> None:
        super().__init__(reason)
        self.category = category if category in CATEGORIES else "story"
        self.reason = reason
        self.call = call  # the writer's call that can mend it, when the check knows (0: read from the reason)
        self.hint = hint  # how that call mends it, for the writer's repair prompt only (never stored or shown)


def size_of(options: Mapping[str, Any]) -> Size:
    """The size a director chose: a preset by name, or ``custom`` numbers, each held within Epic's (Q-33)."""
    chosen = _d(options.get("size")) if isinstance(options.get("size"), Mapping) else {"preset": options.get("size")}
    preset = SIZES.get(_s(chosen.get("preset")) or "standard")
    if preset is not None and _s(chosen.get("preset")) != "custom":
        return preset
    epic = SIZES["epic"]

    def number(key: str, low: int, high: int, default: int) -> int:
        raw = chosen.get(key)
        return max(low, min(high, int(raw))) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else default

    chapters = number("chapters", 1, epic.chapters, 1)
    stages = number("stages", 3, 5, 4)
    return Size("custom", chapters, (stages, stages), number("ways", 2, epic.ways, 3), number("endings", 2, epic.endings, 3),
                number("people", 0, epic.people, 3), number("places", 0, epic.places, 2),
                number("items", 0, epic.items, 2), number("creatures", 0, epic.creatures, 1),
                min(epic.knowledge, 6 + 2 * chapters), min(epic.goals, 1 + (chapters + 1) // 2),
                min(epic.beats, 2 + 2 * chapters), 1.0 if chapters == 1 else 1.6)


def limits_of(size: Size) -> _story.Limits:
    return _story.Limits(people=size.people, places=size.places, items=size.items, creatures=size.creatures,
                         knowledge=size.knowledge, goals=size.goals, beats=size.beats, ways=(size.ways, size.ways),
                         endings=(size.endings, size.endings), strict=True)


def size_view(size: Size) -> dict[str, Any]:
    return {"name": size.name, "chapters": size.chapters, "stages": list(size.stages), "ways": size.ways,
            "endings": size.endings, "people": size.people, "places": size.places, "items": size.items,
            "creatures": size.creatures}


# -- the brief ----------------------------------------------------------------------------------------------------

def clean(text: Any, limit: int) -> str:
    """A director's text as a prompt may hold it: printable, its whitespace tidied, cut to ``limit``."""
    printable = "".join(char if char.isprintable() or char == "\n" else " " for char in _s(text))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", printable)).strip()[:limit]


def brief_points(brief: str) -> list[str]:
    """The brief's points: its sentences, a short one joined to the one before (Binding)."""
    from app.apps.rpg.rules.secrets import meaning_words

    points: list[str] = []
    for sentence in (part.strip() for part in _SENTENCE.split(clean(brief, MAX_BRIEF))):
        if not sentence:
            continue
        if points and len(meaning_words(sentence)) < SHORT_POINT:
            points[-1] = f"{points[-1]} {sentence}"
        else:
            points.append(sentence)
    if points and len(points) > 1 and len(meaning_words(points[0])) < SHORT_POINT:
        points[1] = f"{points[0]} {points[1]}"
        points = points[1:]
    return points[:MAX_POINTS]


def secret_points(simulation: Mapping[str, Any], points: Sequence[str], *, except_secret: str = "") -> list[int]:
    """The points (by index) that name a secret of the world's: refused before any call, and never sent."""
    from app.apps.rpg.rules.consequences import names_a_secret_here

    return [index for index, point in enumerate(points)
            if names_a_secret_here(simulation, point, except_secret=except_secret)]


def world_secrets(simulation: Mapping[str, Any]) -> list[dict[str, str]]:
    """The secrets of the world's people, by whom (an author's Stories page: a story may be about one, Q-39)."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return [{"npc_id": str(npc_id), "name": _s(_d(row).get("name")), "secret": _s(secret)}
            for npc_id, row in sorted(people.items()) for secret in _l(_d(row).get("secrets")) if _s(secret)]


# -- the reward ---------------------------------------------------------------------------------------------------

def reward_for(simulation: Mapping[str, Any], pay: float) -> dict[str, Any]:
    """A director quest's reward (Q-38): ``pay`` times the middle of the level's quest-reward band (the world's own
    budget row when it has one, ``rules/budgets.py``), a chapter's share summed."""
    from app.apps.rpg.rules.budgets import budget

    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    band = budget(simulation, level).quest_reward
    copper = round((band.copper.low + band.copper.high) / 2 * pay)
    xp = round((band.xp.low + band.xp.high) / 2 * pay)
    return {"xp": xp, "currency": Purse.of_copper(copper).model_dump()}


# -- the story's structure ----------------------------------------------------------------------------------------

def _ways(stage: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [dict(stage)] if "all_of" in stage else [_d(way) for way in _l(stage.get("any_of"))]


def _beat_writes(opposition: Sequence[Any]) -> set[str]:
    return {_s(_d(row).get("fact")) for goal in opposition for beat in _l(_d(goal.goal).get("beats"))
            for row in _l(_d(beat).get("sets"))}


def _facts_across(chapters: Sequence[Sequence[Mapping[str, Any]]], opposition: Sequence[Any]) -> None:
    """A story fact is written in one place a hero's path meets once: within a chapter by one stage's ways; a later
    chapter writes none an earlier chapter or a beat writes (its value then is not known when it is written, and a
    stored chapter that contradicts a fact held is refused in play)."""
    beats, first = _beat_writes(opposition), dict[str, int]()
    for number, stages in enumerate(chapters, start=1):
        stage_of: dict[str, int] = {}
        for index, stage in enumerate(stages):
            for way in _ways(stage):
                for row in map(_d, _l(way.get("sets"))):
                    fact, name = _s(row.get("fact")), _s(row.get("fact")).rsplit(":", 1)[-1]
                    if number > 1 and (fact in beats or first.get(fact, number) < number):
                        raise Refused("story", f"chapter {number} writes {name}, which an earlier chapter or the "
                                               "opposition writes")
                    if stage_of.setdefault(fact, index) != index:
                        raise Refused("story", f"two stages of chapter {number} write {name}")
        for fact in stage_of:
            first.setdefault(fact, number)


def _origins(stages: Sequence[Mapping[str, Any]], opposition: Sequence[Any]) -> dict[tuple[str, Any], set[Any]]:
    origins: dict[tuple[str, Any], set[Any]] = {}
    for index, stage in enumerate(stages):
        for number, way in enumerate(_ways(stage)):
            for row in map(_d, _l(way.get("sets"))):
                origins.setdefault((_s(row.get("fact")), row.get("value")), set()).add((index, number))
    for goal in opposition:
        for beat in map(_d, _l(_d(goal.goal).get("beats"))):
            for row in map(_d, _l(beat.get("sets"))):
                origins.setdefault((_s(row.get("fact")), row.get("value")), set()).add(None)
    return origins


SEARCH_STEPS = 20_000  # the ending search's bound: past it an ending is taken as reachable (never a false refusal)


def _way_reads(stages: Sequence[Mapping[str, Any]], own: str, engines: set[str]) -> dict[tuple[int, int], list[Any]]:
    """The story facts each way's own conditions read, by (stage, way)."""
    return {(index, number): [(_s(condition.get("fact")), condition.get("value"))
                              for condition in map(_d, _l(way.get("all_of")))
                              if _s(condition.get("fact")).startswith(own) and _s(condition.get("fact")) not in engines]
            for index, stage in enumerate(stages) for number, way in enumerate(_ways(stage))}


def _takeable(needs: list[Any], chosen: dict[int, int], origins: Mapping[tuple[str, Any], set[Any]],
              reads: Mapping[tuple[int, int], list[Any]], steps: list[int]) -> bool:
    """Whether every (fact, value) in ``needs`` can be set by one way a stage (or a beat), each way taken with what its
    own fact conditions read set too, no two ways of one stage."""
    steps[0] += 1
    if steps[0] > SEARCH_STEPS:
        return True
    if not needs:
        return True
    (fact, value), rest = needs[0], needs[1:]
    for origin in sorted(origins.get((fact, value), ()), key=lambda found: (-1, -1) if found is None else found):
        if origin is None:  # a beat sets it
            if _takeable(rest, chosen, origins, reads, steps):
                return True
            continue
        stage, way = origin
        if chosen.get(stage, way) != way:
            continue
        taken = stage in chosen
        if _takeable(rest if taken else [*rest, *reads.get(origin, [])], chosen if taken else {**chosen, stage: way},
                     origins, reads, steps):
            return True
    return False


def endings_reachable(quest_id: str, stages: Sequence[Mapping[str, Any]], opposition: Sequence[Any],
                      endings: Sequence[Mapping[str, Any]]) -> None:
    """Every ending but the last can be taken, across the whole story: each story fact its ``when`` reads (at most
    ``MAX_ENDING_FACTS``) is set to that value by a way or a beat, and some choice of one setter each, with what those
    ways' own fact conditions read set too, takes no two ways of one stage. The search is over setters, not paths,
    and bounded (``SEARCH_STEPS``)."""
    origins = _origins(stages, opposition)
    own = _story.story_fact(quest_id, "")
    engines = {_story.revealed_fact(quest_id), _story.ending_fact(quest_id)}
    reads = _way_reads(stages, own, engines)
    for ending in endings[:-1]:
        title = _s(ending.get("title"))
        read = [(fact, value) for fact, value in _d(ending.get("when")).items()
                if fact.startswith(own) and fact not in engines]
        if len(read) > MAX_ENDING_FACTS:
            raise Refused("story", f"ending {title!r} reads more than {MAX_ENDING_FACTS} of the story's facts")
        for fact, value in read:
            if not origins.get((fact, value)):
                raise Refused("story", f"ending {title!r} reads {fact.removeprefix(own)}, which nothing sets so")
        if not _takeable(read, {}, origins, reads, [0]):
            raise Refused("story", f"ending {title!r} needs ways the hero cannot take together")


def no_cosmetic_choice(stages: Sequence[Mapping[str, Any]], opposition: Sequence[Any],
                       endings: Sequence[Mapping[str, Any]], fail_when: Mapping[str, Any]) -> None:
    """Every fact a way sets is read later: by a later stage's ``fact`` condition, a beat's ``when``, an ending's
    ``when`` or ``fail_when`` (a choice nothing reads is the judge's commonest complaint). Read by the fact, not each
    value: a value nothing names still decides, as it opens no later way and takes another ending (the last one, at
    least). Every fact nothing reads is named at once, so one repair can mend them all."""
    always = {fact for fact in fail_when}
    always |= {fact for ending in endings for fact in _d(ending.get("when"))}
    always |= {fact for goal in opposition for beat in _l(_d(goal.goal).get("beats")) for fact in _d(_d(beat).get("when"))}
    later: list[set[str]] = [
        {_s(condition.get("fact")) for way in _ways(stage) for condition in map(_d, _l(way.get("all_of")))
         if _s(condition.get("fact"))} for stage in stages]
    unread: list[str] = []
    first = 0  # the chapter of the earliest way nothing reads
    for index, stage in enumerate(stages):
        read = always.union(*later[index + 1:]) if index + 1 < len(later) else always
        for way in _ways(stage):
            for row in map(_d, _l(way.get("sets"))):
                if _s(row.get("fact")) not in read:
                    first = first or _chapter_of(stage)
                    unread.append(f"the way {_s(way.get('label'))!r} in {_s(stage.get('id'))} sets "
                                  f"{_s(row.get('fact')).rsplit(':', 1)[-1]}")
    if unread:
        # Mended where it should be read: the chapter after the one that sets it, which a chapter's call can write
        # (the endings and beats are the first call's); in the last chapter, there, by a later stage or by setting none.
        last = max((_chapter_of(stage) for stage in stages), default=1)
        call = min(first + 1, last)
        hint = (f"Chapter {first} is kept as written: read each fact it sets that is named here in a fact condition "
                "of this chapter's ways" if call > first else
                "Read each fact named here in a fact condition of a later stage, or let the way set none")
        raise Refused("story", f"{'; '.join(dict.fromkeys(unread))}, which nothing later reads (a later way's fact "
                               "condition, an ending's when or fail_when, or an opposition beat's when must read each, "
                               "or the way sets none)", call=call, hint=hint)


def _chapter_of(stage: Mapping[str, Any]) -> int:
    found = re.match(r"c(\d+)s\d+$", _s(stage.get("id")))
    return int(found.group(1)) if found else 1

# -- binding ------------------------------------------------------------------------------------------------------

def _places(raw_title: str, row: Mapping[str, Any], chapters: Sequence[Sequence[Mapping[str, Any]]],
            opposition: Sequence[Any], entries: Sequence[Any], knowledge: Mapping[str, Sequence[Any]],
            endings: Sequence[Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    """Where a point may land, as (where, "every" or "one" path, its text)."""
    found = [("title", "every", raw_title), ("premise", "every", _s(row.get("premise"))),
             ("stakes", "every", _s(row.get("stakes"))), ("truth", "every", _s(row.get("truth")))]
    for number, stages in enumerate(chapters, start=1):
        for index, stage in enumerate(stages, start=1):
            found.append((f"chapter {number}, stage {index}", "every", _s(stage.get("summary"))))
            for way in _ways(stage):
                found.append((f"chapter {number}, stage {index}: {_s(way.get('label'))}", "one",
                              f"{_s(way.get('label'))} {_s(way.get('told'))}"))
    for goal in opposition:
        beats = " ".join(_s(_d(beat).get("rumour")) for beat in _l(_d(goal.goal).get("beats")))
        found.append(("the opposition", "every", f"{_s(_d(goal.goal).get('summary'))} {beats}"))
    for change in entries:
        found.append((f"{change.family}: {change.name}", "every", f"{change.name} {_s(_d(change.row).get('description'))}"))
    for facts in knowledge.values():
        for fact in facts:
            found.append(("what someone knows", "one", _s(_d(fact).get("text"))))
    for ending in endings:
        found.append((f"ending: {_s(ending.get('title'))}", "one", f"{_s(ending.get('title'))} {_s(ending.get('told'))}"))
    return [place for place in found if place[2].strip()]


def bind(points: Sequence[str], places: Sequence[tuple[str, str, str]], *,
         threshold: float = BINDING_THRESHOLD) -> list[dict[str, Any]]:
    """Each point where it is in the story, every path first (Q-32): refused when one is in none. The model's map is
    not trusted; code reads the text."""
    from app.apps.rpg.rules.secrets import meaning_overlap

    placed = []
    for index, point in enumerate(points):
        scored = [(meaning_overlap(point, text), path == "every", where, path) for where, path, text in places]
        held = [row for row in scored if row[0] >= threshold]
        if not held:
            # The nearest place, so a repair can carry the point there whole rather than spread over several.
            nearest = max(scored, key=lambda row: row[0], default=None)
            near = f" (nearest: {nearest[2]}, which holds too little of it)" if nearest and nearest[0] > 0 else ""
            raise Refused("binding", f"point {index + 1} is not in the story: {point}{near}. Put the whole point in one "
                                     "place (the premise, the stakes, the truth or one stage's summary), in its own words")
        score, _, where, path = max(held, key=lambda row: (row[1], row[0]))
        placed.append({"point": point, "where": where, "path": path, "score": round(score, 2)})
    return placed


# -- the whole check ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Checked:
    quest_id: str
    changes: list[StateChange]
    row: dict[str, Any]
    placed: list[dict[str, Any]]


def quest_id_of(document: Mapping[str, Any], director: str, draft_id: str) -> str:
    """A player's ``gm:<campaign>:director-<draft>``; an author's story ``gm:<campaign>:story-<its key>``; a broker's
    story ``broker:<opportunity id>``, its draft id the opportunity's (guilds-and-fixers.md, 8)."""
    if director == "broker":
        return f"broker:{draft_id}"
    return f"gm:{campaign_key(document)}:{'director' if director == 'player' else 'story'}-{_package.slug(draft_id)}"


def _chapters(raw: Mapping[str, Any]) -> list[list[Any]]:
    return [_l(_d(chapter).get("stages")) for chapter in _l(raw.get("chapters"))]


def check_director(document: Mapping[str, Any], draft: Mapping[str, Any], *,
                   threshold: float = BINDING_THRESHOLD) -> Checked:
    """A director's whole story, checked against the campaign and itself, all or nothing (``Refused`` says why)."""
    try:
        return _checked(document, draft, threshold)
    except _package.Refused as exc:
        raise Refused("story", str(exc)) from exc
    except (TypeError, ValueError, ArithmeticError) as exc:  # a number no story holds (1e999, Infinity)
        raise Refused("story", f"unreadable: {type(exc).__name__}") from exc


def _checked(document: Mapping[str, Any], draft: Mapping[str, Any], threshold: float) -> Checked:
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    director, draft_id = _s(draft.get("director")) or "player", _s(draft.get("draft_id"))
    if director not in DIRECTORS or not draft_id:
        raise Refused("brief", "a draft names its director and its id")
    options, raw = _d(draft.get("options")), _d(draft.get("package"))
    size = size_of(options)
    points = [clean(point, MAX_BRIEF) for point in _l(draft.get("points")) if _s(point).strip()] \
        or brief_points(_s(draft.get("brief")))
    if not points:
        raise Refused("brief", "the brief is empty")
    secret = _d(draft.get("secret")) if director == "author" else {}
    held_secret = _s(secret.get("secret"))
    if held_secret and held_secret not in [row["secret"] for row in world_secrets(simulation)
                                           if row["npc_id"] == _s(secret.get("npc_id"))]:
        raise Refused("secret", "the story's secret is no secret its person keeps")
    named = secret_points(simulation, points, except_secret=held_secret)
    if named:
        raise Refused("secret", f"point {named[0] + 1} names a secret of the world's")
    title = _package.text_of(raw.get("title"), 120)
    if not title:
        raise Refused("story", "a story has a title")
    quest_id = quest_id_of(document, director, draft_id)
    quests = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    if any(quest_id in (_s(row.get("quest_id")), _s(row.get("id"))) for row in quests):
        raise Refused("story", f"{title!r} is already in the log")
    chapters_raw = _chapters(raw)
    if len(chapters_raw) != size.chapters:
        raise Refused("size", f"the story has {size.chapters} chapter(s)")
    low, high = size.stages
    if any(not low <= len(stages) <= high for stages in chapters_raw):
        raise Refused("size", f"each chapter has {low} to {high} stages")
    truth = held_secret or _package.text_of(raw.get("truth"))
    if not truth:
        raise Refused("story", "a story has a hidden truth")
    package = _package.Package(document, quest_id, limits_of(size), exempt_secret=held_secret)
    if title.casefold() in {_s(row.get("title")).casefold() for row in package.entries.values() if _s(row.get("title"))}:
        raise Refused("story", f"{title!r} clashes with an entry the world has")
    entries = _package.checked_entries(package, raw)
    keeper = _s(secret.get("npc_id")) if held_secret else package.ref(raw.get("keeper"), "person")
    giver = package.ref(_s(options.get("giver")) or raw.get("giver"), "person")
    chapters = [_package.checked_stages(package, rows, chapter=number) for number, rows in enumerate(chapters_raw, start=1)]
    stages = [stage for chapter in chapters for stage in chapter]
    reveal = int(raw.get("reveal_stage") if raw.get("reveal_stage") is not None else -1)
    if not 0 <= reveal < len(stages):
        raise Refused("story", "a story names the stage that reveals its truth")
    opposition = _package.checked_opposition(package, _l(raw.get("opposition")))
    if not opposition:
        raise Refused("story", "someone works against the hero")
    knowledge = _package.checked_knowledge(package, _l(raw.get("knowledge")), truth)
    endings, effects = _package.checked_endings(package, _l(raw.get("endings")))
    fail_when = package.when(raw.get("fail_when")) if _d(raw.get("fail_when")) else {}
    _facts_across(chapters, opposition)
    endings_reachable(quest_id, stages, opposition, endings)
    no_cosmetic_choice(stages, opposition, endings, fail_when)
    # The truth is told only from its reveal on: the reveal stage's ways, any later stage, and the keeper's secret.
    reveal_tells = {_s(way.get("told")) for way in _ways(stages[reveal])}
    # A world's secret first, the whole text at once: its refusal does not say where, as a player may read the draft.
    # Then the truth, part by part, so its refusal says where (a stage's id sends the repair to its chapter).
    before = [("the premise", [_package.text_of(raw.get("premise"))]), ("the stakes", [_package.text_of(raw.get("stakes"))]),
              ("the title", [title]),
              ("the new cast", [text for change in entries for text in _package.texts_of([change.row, change.play])]),
              *((f"stage {_s(stage.get('id'))}", [text for text in _package.texts_of(stage)
                                                   if index != reveal or text not in reveal_tells])
                for index, stage in enumerate(stages[:reveal + 1])),
              ("the opposition", _package.texts_of([goal.goal for goal in opposition])),
              ("the knowledge", _package.texts_of(knowledge)), ("the endings", _package.texts_of(endings))]
    _package.refuse_secrets(package, [text for _, texts in before for text in texts])
    for where, texts in before:
        try:
            _package.refuse_secrets(package, texts, truth=truth)
        except _package.Refused as exc:
            raise _package.Refused(f"{exc}, in {where}") from exc
    _package.refuse_secrets(package, [*reveal_tells, *_package.texts_of(stages[reveal + 1:]), *([] if held_secret else [truth])])
    story_row = {"premise": _package.text_of(raw.get("premise")), "stakes": _package.text_of(raw.get("stakes")), "truth": truth}
    placed = bind(points, _places(title, story_row, chapters, opposition, entries, knowledge, endings),
                  threshold=threshold)
    now = clock(simulation)
    places = list(dict.fromkeys([*(_s(condition.get("reach")) for stage in stages for way in _ways(stage)
                                   for condition in map(_d, _l(way.get("all_of"))) if _s(condition.get("reach"))),
                                 *(change.entry_id for change in entries if change.family == "place")]))
    names = {entry_id: _s(package.entries.get(entry_id, {}).get("name")) for entry_id in places}
    pay = size.pay * size.chapters
    row = {"title": title, "objective": chapters[0][0]["summary"], "description": story_row["premise"],
           **story_row, "giver_id": giver, "giver_name": _s(package.entries.get(giver, {}).get("name")),
           "tier": "side", "story": True, "director": director, "draft_id": draft_id,
           "sealed": director == "player" and options.get("sealed") is True, "size": size.name,
           "brief": placed, "added_at_minute": now, "chapter": 1, "chapters": size.chapters, "steps": chapters[0],
           "stored_chapters": chapters[1:], "reveal_stage": reveal, "keeper_id": keeper, "endings": endings,
           **({"fail_when": fail_when} if fail_when else {}), "locations": places,
           "place_names": {entry_id: name for entry_id, name in names.items() if name}, "pay": pay,
           # An author's story is paid at the hero's level when it is offered (held_turn), not at a campaign's start.
           **({"reward": reward_for(simulation, pay)} if director == "player" else {})}
    from app.apps.rpg.rules.direction import needed_by

    if why := moves.of_package(simulation, "written", moves.moved_by(opposition, effects), needed=needed_by(row)):
        raise Refused("story", why)
    changes: list[StateChange] = []
    for change in entries:
        if change.family == "person" and change.entry_id == keeper:  # a new keeper's row carries the secret
            change = change.model_copy(update={"row": {**change.row, "secrets": [truth]}})
        changes.append(change)
    if not held_secret and not any(change.entry_id == keeper for change in entries):
        changes.append(SecretAdded(npc_id=keeper, secret=truth, quest_id=quest_id))
    changes += opposition
    changes += [KnowledgeAdded(npc_id=npc_id, facts=facts) for npc_id, facts in knowledge.items()]
    if effects:
        changes.append(FactEffectsAdded(quest_id=quest_id, effects=effects))
    changes.append(QuestAdded(quest_id=quest_id, quest=row))
    return Checked(quest_id=quest_id, changes=changes, row=row, placed=placed)


# -- in play ------------------------------------------------------------------------------------------------------

def director_quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [row for row in _story.story_quests(simulation) if _s(row.get("director"))]


def under_way(row: Mapping[str, Any]) -> bool:
    """A story counted against the stories under way: active, waiting for a chapter it will resume active from (its
    next chapter brings it back active), or a director's held one (it is taken already). A member's own story
    counts toward none (party.md, 7)."""
    status = _s(row.get("status"))
    return row.get("story") is True and not _s(row.get("personal_of")) and (
        status == "active"
        or status == "awaiting_chapter" and _s(row.get("resumes_as")) != "inactive"
        or status == "held" and _s(row.get("director")) == "player")


def fold_director(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A player's accepted draft (``director_quest``), checked whole and folded in, held until its giver is with the
    hero; refused when it is folded already, or two stories are under way."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES

    simulation = _d(_sections.simulation_state_of(document))
    quests = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    draft_id = _s(payload.get("draft_id"))
    if any(_s(row.get("draft_id")) == draft_id and row.get("director") for row in quests):
        return refused("story: the draft is in the log already")
    if sum(under_way(row) for row in quests) >= MAX_ACTIVE_STORIES:
        return refused(f"limit: {MAX_ACTIVE_STORIES} stories are under way")
    try:
        return Folded(check_director(document, {**dict(payload), "director": "player"}).changes)
    except Refused as exc:
        return refused(f"{exc.category}: {exc.reason}")


def _exists(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.hero_knowledge import world_entries

    row = world_entries(simulation).get(npc_id)
    return row is not None and row.get("family") == "person" and row.get("hidden") is not True


def held_turn(simulation: Mapping[str, Any], quest: Mapping[str, Any], present: set[str] | frozenset[str],
              facts: Mapping[str, Mapping[str, Any]], whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """A held or offered director quest this turn: ended (``expired``) when its giver is gone, else, held, taken up
    (a player's: they asked for it) or offered (an author's) once its giver is with the hero and knows them. It never lapses."""
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.intrigue.quests import takes_for_another
    from app.apps.rpg.rules.quest.progress import QuestNotice

    quest_id, status, giver = _s(quest.get("quest_id")), _s(quest.get("status")), _s(quest.get("giver_id"))
    title, name = _s(quest.get("title")), _s(quest.get("giver_name")) or "Its giver"
    if status not in {"held", "available"}:
        return [], []
    if not _exists(simulation, giver):
        return [QuestStatusChanged(quest_id=quest_id, status="expired")], \
            [QuestNotice(f"{title} cannot begin: {name} is gone.")]
    if status != "held" or giver not in present:
        return [], []
    if _story._facts_hold(_d(quest.get("fail_when")), facts):
        return [QuestStatusChanged(quest_id=quest_id, status="expired")], \
            [QuestNotice(f"{title} cannot begin: the chance for it is gone.")]
    if takes_for_another(simulation, giver, whom):
        return [], []  # it was written for the hero (stealth-and-intrigue.md, 7)
    first = show_first(simulation, giver, whom)
    if _s(quest.get("director")) == "player":
        return [*first, QuestStatusChanged(quest_id=quest_id, status="active")], \
            [QuestNotice(f"{name} is here: {title} begins. {_s(quest.get('objective'))}".strip())]
    reward = reward_for(simulation, float(quest.get("pay") or 1.0))
    return [*first, QuestStatusChanged(quest_id=quest_id, status="available"),
            QuestOffered(quest_id=quest_id, npc_id=giver, reward=reward)], \
        [QuestNotice(f"{name} has a request: {title}.")]


def _refs(stages: Sequence[Mapping[str, Any]]) -> set[str]:
    keys = ("reach", "talk", "regard", "hold", "give", "defeat", "companion", "target")
    return {_s(condition.get(key)) for stage in stages for way in _ways(stage)
            for condition in map(_d, _l(way.get("all_of"))) for key in keys if _s(condition.get(key))} - {"anyone"}


def people_needed(quest: Mapping[str, Any]) -> set[str]:
    """The people a director quest's stored chapters need (protected from the game master, ``direction.protected``)."""
    keys = ("talk", "companion", "regard", "target")
    return {_s(condition.get(key)) for chapter in _l(quest.get("stored_chapters")) for stage in map(_d, _l(chapter))
            for way in _ways(stage) for condition in map(_d, _l(way.get("all_of"))) for key in keys
            if _s(condition.get(key))} - {"anyone"}


def next_chapter(simulation: Mapping[str, Any], quest: Mapping[str, Any],
                 facts: Mapping[str, Mapping[str, Any]]) -> QuestChapterAdded | None:
    """The next stored chapter, folded at a chapter's end; ``None`` when it no longer fits the campaign (someone or
    somewhere it needs is gone or hidden, or a fact it writes holds otherwise): the story then ends by its facts."""
    from app.apps.rpg.rules.hero_knowledge import world_entries

    stored = [list(map(_d, _l(chapter))) for chapter in _l(quest.get("stored_chapters"))]
    if not stored or not stored[0]:
        return None
    stages, entries = stored[0], world_entries(simulation)
    for entry_id in _refs(stages):
        row = entries.get(entry_id)
        if row is None or row.get("hidden") is True or row.get("secret") is True:
            return None
    for stage in stages:
        for way in _ways(stage):
            for row in map(_d, _l(way.get("sets"))):
                held = facts.get(_s(row.get("fact")))
                if held is not None and held.get("value") != row.get("value", True):
                    return None
    return QuestChapterAdded(quest_id=_s(quest.get("quest_id")), chapter=int(quest.get("chapter") or 1) + 1,
                             steps=stages)


def held_row(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """A player's held quest as its log shows it: waiting for its giver. An author's held story is not shown, as a
    game master's is not: the hero meets it when its giver offers it."""
    if _s(row.get("director")) != "player":
        return None
    shown = {key: row[key] for key in ("quest_id", "id", "title", "premise", "status", "giver_id", "giver_name",
                                       "story", "director", "sealed", "archived", "reward", "chapters") if key in row}
    return {**shown, "waiting_for": _s(row.get("giver_name")) or _s(row.get("giver_id"))}


def whole_story(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """An open director quest as its director may read it (Q-31): the whole story, the chapters to come included,
    and where each of their points landed; ``None`` for a sealed one, or one that is no director's."""
    if _s(row.get("director")) != "player" or row.get("sealed") is True:  # an author's story is never shown whole
        return None
    played: dict[str, list[Any]] = {}  # the steps so far hold every chapter folded: grouped by their ids' chapter
    for step in _l(row.get("steps")):
        played.setdefault(_s(_d(step).get("id")).split("s", 1)[0], []).append(step)
    chapters = [*played.values(), *(_l(chapter) for chapter in _l(row.get("stored_chapters")))]
    return {"title": _s(row.get("title")), "premise": _s(row.get("premise")), "stakes": _s(row.get("stakes")),
            "truth": _s(row.get("truth")), "reveal_stage": row.get("reveal_stage"),
            "chapters": [[{"summary": _s(_d(stage).get("summary")),
                           "ways": [{"label": _s(way.get("label")), "told": _s(way.get("told"))}
                                    for way in _ways(_d(stage))]} for stage in chapter] for chapter in chapters],
            "endings": [{"title": _s(_d(ending).get("title")), "told": _s(_d(ending).get("told"))}
                        for ending in _l(row.get("endings"))],
            "brief": [{key: _d(point).get(key) for key in ("point", "where", "path")} for point in _l(row.get("brief"))]}


__all__ = ["BINDING_THRESHOLD", "CATEGORIES", "Checked", "MAX_BRIEF", "MAX_ENDING_FACTS", "MAX_NOTE", "MAX_POINTS",
           "Refused", "SIZES", "Size", "bind", "brief_points", "check_director", "clean", "director_quests",
           "endings_reachable", "fold_director", "held_row", "held_turn", "limits_of", "next_chapter",
           "no_cosmetic_choice", "people_needed", "quest_id_of", "reward_for", "secret_points", "size_of",
           "size_view", "under_way", "whole_story", "world_secrets"]

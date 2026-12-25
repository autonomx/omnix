"""An old story written by World Forge from what a world has already (docs/rpg/design/finds-and-old-stories.md,
section 10): the truth and its people first, then the pieces it is found by, in two calls.

The model writes words; this names things. It builds every id, puts each piece into the place the model chose, and holds
the whole against the world with the checks a release runs. What they refuse goes back to the writer, at most
``REPAIRS`` times a call. So does what its readers find (``old_story_reader``): somebody who isn't told which kind of
story was asked for says of which it is; each claim it makes is held against each set of pieces that is enough; and a
reader who isn't told the truth has to work it out. A story that never fits, or that no reader can follow, is dropped.

Each story is asked for as one of the ``KINDS``, another each time, so that a world's old stories aren't all alike.

The writer sees only what a player may read of the world: its hidden places, its people's secrets and the answers of
its quests are not in what is sent. Pure but for the calls.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ValidationError

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.finds import FORMS
from app.apps.rpg.rules.secrets import without_secrets

from .contracts import WorldRevisionDocument
from .find_checks import checked_world
from .forged_old_stories import with_forged
from .hidden_checks import KEPT_FROM_PLAYERS
from .lore_sections import lore_entities, lore_rows
from .old_story_prompts import KINDS, Ask, Conversation, OldStoryUnavailable, ask_model, opening
from .old_story_reader import missed_by_reader, not_its_kind, ungrounded
from .play_sections_finds import OldStory, PlaceFinds, WrittenText
from .published_finds import is_hidden, world_secrets
from .published_world_setup import published_locations
from .semantic_validation import barred_places, play_section_release_findings
from .story_checks import World, truth_problems
from .world_play_sections import parse_play_sections

REPAIRS = 2  # of each of the two calls
MOST_CALLS = 18  # for one story, its readers' among them
_PEOPLE, _PLACES, _QUESTS, _SAID = 60, 60, 30, 300
_SPOT_CHECK, _THING_CHECK = 10, 13  # how hard a spot is to search: with something to see, with a thing in it
_WRITTEN = {"thing": "letter", "writing": "inscription"}  # the form of words whose writer named none


class _Refused(ValueError):
    """The story was dropped; ``by`` says by whom: the world's checks, or the reader."""

    def __init__(self, by: str, why: str) -> None:
        super().__init__(why)
        self.by = by


# -- the world as the writer sees it -----------------------------------------------------------------------------------


def places_of(revision: WorldRevisionDocument) -> list[dict[str, Any]]:
    return published_locations(dict(revision.canon), dict(revision.topology or {}),
                               dict(revision.entity_manifest or {}).get("locations") or ())


def world_of(revision: WorldRevisionDocument, world: Mapping[str, Any]) -> World:
    return checked_world(revision.canon, parse_play_sections(revision.canon)[0], places_of(revision),
                         barred=barred_places(revision, world))


def open_places(held: World) -> dict[str, dict[str, Any]]:
    """Where a piece may lie: the places anybody knows and may walk into, and that stand."""
    return {place_id: _d(row) for place_id, row in held.places.items()
            if place_id not in held.barred and place_id not in held.lost and not is_hidden(row)}


def story_digest(revision: WorldRevisionDocument, world: Mapping[str, Any], held: World, overview: str) -> dict[str, Any]:
    """What the writer is shown: the world's own words that a player may read, with every secret and every answer of its
    quests taken out."""
    canon = revision.canon
    kept = [*world_secrets(canon, revision.topology or {}), *(answer for rows in held.answers.values() for answer in rows)]

    def said(text: Any, most: int = _SAID) -> str:
        return " ".join(without_secrets(clean_text(text), kept).split())[:most]

    unseen = {clean_text(row.get("id")) for row in (*lore_entities(canon), *lore_rows(canon, "characters"), *lore_rows(canon, "quests"),
                                                    *held.places.values()) if clean_text(row.get("visibility")) in KEPT_FROM_PLAYERS}
    shown = {person: row for person, row in held.people.items() if person not in unseen}
    names = {person: said(row.get("name")) for person, row in shown.items()}
    opened = {quest for quests in held.opens.values() for quest in quests}  # found out by a fact, never listed before it
    people = [{"id": person, "name": names[person], "role": said(row.get("role")), "about": said(row.get("biography")),
               **({"dead": True} if row.get("dead") is True else {}),
               "kin": [f"{clean_text(_d(tie).get('tie'))}: {names[clean_text(_d(tie).get('with'))]}"
                       for tie in _l(row.get("kin")) if names.get(clean_text(_d(tie).get("with")))]}
              for person, row in shown.items() if names[person]]
    regions = {clean_text(row.get("id")): said(row.get("name")) for row in lore_rows(canon, "regions")}
    return {
        "world": {"title": said(world.get("title")), "genre": said(world.get("genre")), "tone": said(world.get("tone")),
                  "overview": said(overview, 1500)},
        "people": people[:_PEOPLE],
        "places": [{"id": place, "name": said(row.get("name")), "region": regions.get(clean_text(row.get("region_id")), ""),
                    "about": said(row.get("description"))} for place, row in open_places(held).items() if place not in unseen][:_PLACES],
        "quests": [said(row.get("name") or row.get("title")) for row in lore_rows(canon, "quests")
                   if clean_text(row.get("id")) not in opened | unseen][:_QUESTS],
        "old_stories": [said(_d(row).get("name")) for row in _l(canon.get("old_stories"))],
    }


# -- what the writer's words are in the world --------------------------------------------------------------------------


def _slug(name: str, truth: str) -> str:
    """A name for the story's own things that nothing else in any world has."""
    words = "-".join(re.findall(r"[a-z0-9]+", name.lower()))[:30].strip("-").replace("clue", "note") or "story"
    return f"{words}-{hashlib.sha256(truth.encode()).hexdigest()[:6]}"


def built(truth: Mapping[str, Any], answer: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The writer's truth and pieces as a world holds them, ``{"story", "texts", "place_finds"}``, and what of them is
    in no shape to be held against it."""
    slug = _slug(clean_text(truth.get("name")), clean_text(truth.get("truth")))
    chosen, wrong = list(_l(truth.get("places"))), []
    texts: dict[str, Any] = {}
    finds: dict[str, dict[str, Any]] = {}
    spots: dict[tuple[str, str], dict[str, Any]] = {}
    pieces = []
    for number, row in enumerate(map(_d, _l(answer.get("pieces"))), 1):
        place, kind, where = (clean_text(row.get(key)) for key in ("place", "kind", "where"))
        words, form = clean_text(row.get("words")), clean_text(row.get("form"))
        if place not in chosen:
            wrong.append(f"piece {number}: {place or 'nowhere'} is none of the story's places")
        if kind not in ("spot", "writing", "thing"):
            wrong.append(f"piece {number}: {kind or 'nothing'} is no kind of piece")
        if not where or not words:
            wrong.append(f"piece {number}: it needs its where and its words")
        there = finds.setdefault(place, {"id": place, "spots": [], "inscriptions": []})
        own, text_id = f"{slug}:{number}", f"text:{slug}:{number}"
        if kind in _WRITTEN:
            texts[text_id] = {"form": form if form in FORMS else _WRITTEN[kind], "text": words}
        if kind == "writing":
            there["inscriptions"].append({"id": f"inscription:{own}", "name": where, "reads": text_id})
            source = {"kind": "inscription", "id": f"inscription:{own}"}
        else:
            spot = spots.get((place, where.casefold()))
            if spot is None:
                spot = spots[place, where.casefold()] = {"id": f"spot:{own}", "name": where, "check_difficulty": _SPOT_CHECK}
                there["spots"].append(spot)
            source = {"kind": "spot", "id": spot["id"], "line": words}
            if kind == "thing":
                spot.setdefault("things", []).append({
                    "id": f"item:{own}", "name": clean_text(row.get("thing")), "reads": text_id,
                    "description": clean_text(row.get("description"))})
                spot["check_difficulty"] = _THING_CHECK
                source = {"kind": "thing", "id": f"thing:{own}"}
        pieces.append({"id": f"piece-{number}", "sources": [source], "log": clean_text(row.get("log"))})
    tell = _d(answer.get("tell"))
    story = {
        "id": f"story:{slug}", **{key: clean_text(truth.get(key)) for key in ("name", "truth")},
        "told": clean_text(answer.get("told")) or clean_text(truth.get("told")),  # as it was written to fit the pieces
        "about": list(dict.fromkeys(clean_text(row) for row in _l(truth.get("about")) if clean_text(row)))[:6],
        "pieces": pieces,
        "enough": [[f"piece-{clean_text(number)}" for number in _l(one)] for one in _l(answer.get("enough")) if _l(one)],
        **({"comes_of_it": [{"kind": "tell", "regard": 5, **{key: clean_text(tell.get(key)) for key in ("npc", "line", "memory")
                                                             if clean_text(tell.get(key))}}]} if clean_text(tell.get("npc")) else {}),
    }
    forged = {"story": story, "texts": texts, "place_finds": list(finds.values())}
    return (forged, wrong) if wrong else _checked_shape(forged)


def _checked_shape(forged: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The three as the world's own rows, defaults and all, or what is too long, missing or of no such kind."""
    wrong: list[str] = []

    def row(kind: type[BaseModel], value: Mapping[str, Any]) -> dict[str, Any]:
        try:
            return kind.model_validate(value).model_dump(mode="json", exclude_none=True)
        except ValidationError as exc:
            wrong.extend(f"{' '.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()[:5])
            return dict(value)

    return {"story": row(OldStory, forged["story"]),
            "texts": {text_id: row(WrittenText, text) for text_id, text in forged["texts"].items()},
            "place_finds": [row(PlaceFinds, finds) for finds in forged["place_finds"]]}, wrong


def new_findings(revision: WorldRevisionDocument, world: Mapping[str, Any], forged: Mapping[str, Any]) -> list[str]:
    """What a release of the world would refuse with the story in it that it doesn't refuse without."""
    before = set(play_section_release_findings(revision, world))
    after = revision.model_copy(update={"canon": with_forged(revision.canon, forged)})
    return [row for row in dict.fromkeys(play_section_release_findings(after, world)) if row not in before]


# -- the two calls -----------------------------------------------------------------------------------------------------


def _written(call: str, shown: Mapping[str, Any], ask: Ask, judged: Callable[[Mapping[str, Any]], tuple[Any, str, str]]) -> Any:
    """One call's answer as soon as nothing is wrong with it. ``judged``: what the answer is, who refuses it and why."""
    conversation: Conversation = opening(call, json.dumps(shown, ensure_ascii=False, sort_keys=True))
    for attempt in range(1 + REPAIRS):
        answer = dict(ask(call, conversation))
        made, by, why = judged(answer)
        if not why:
            return made
        if attempt == REPAIRS:
            raise _Refused(by, why)
        conversation += [{"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
                         {"role": "user", "content": f"It does not hold yet: {why} Answer the whole corrected JSON object, "
                                                     "naming only ids you were shown."}]


def _in_words(problems: Iterable[str]) -> str:
    """What the checks found, without their own codes in front."""
    return "; ".join(re.sub(r"^play_section_\w+:\w+:", "", row) for row in list(problems)[:6]) + "."


def draft_old_story(revision: WorldRevisionDocument, world: Mapping[str, Any], ask: Ask, overview: str, kind: str) -> dict[str, Any]:
    """One old story that fits the world and that a reader could work out; ``_Refused`` when there is none. ``kind``:
    which of the ``KINDS`` is asked for."""
    held = world_of(revision, world)
    digest = {**story_digest(revision, world, held, overview), "kind": KINDS[kind]}
    shown_places = {row["id"]: row for row in digest["places"]}
    names = {place: row["name"] for place, row in shown_places.items()}
    people = {row["id"]: row for row in digest["people"]}
    if not shown_places:
        raise _Refused("rules", "the world has no place that anybody may walk into")

    def truth(answer: Mapping[str, Any]) -> tuple[dict[str, Any], str, str]:
        made = {**{key: clean_text(answer.get(key)) for key in ("name", "truth", "told")},
                **{key: [clean_text(row) for row in _l(answer.get(key))] for key in ("about", "places")}}
        problems = truth_problems(made, made["places"], held, shown_places)
        if problems:
            return made, "rules", _in_words(problems)
        return made, "reader", not_its_kind(made, kind, ask)

    agreed = _written("truth", digest, ask, truth)

    def pieces(answer: Mapping[str, Any]) -> tuple[dict[str, Any], str, str]:
        forged, problems = built(agreed, answer)
        problems = problems or new_findings(revision, world, forged)
        if problems:
            return forged, "rules", _in_words(problems)
        return forged, "reader", ungrounded(forged, names, people, ask) or missed_by_reader(forged, names, ask)

    living = [row for row in digest["people"] if not row.get("dead")]
    return _written("pieces", {
        **{key: agreed[key] for key in ("truth", "told", "name")}, "places": [shown_places[place] for place in agreed["places"]],
        "people": [row for row in living if row["id"] in agreed["about"]] or living[:12]}, ask, pieces)


def draft_old_stories(revision: WorldRevisionDocument, world: Mapping[str, Any], *, count: int, overview: str = "",
                      ask: Ask | None = None, kinds: Collection[str] = (),
                      choose: Callable[[Sequence[str]], str] = random.choice) -> dict[str, Any]:
    """Up to ``count`` old stories of the world, each written knowing of the ones before it: ``{"stories", "refused":
    [{"by", "why"}], "route", "kinds"}``. ``OldStoryUnavailable`` when no model answers and none was written.

    ``kinds``: the kinds of story the world was asked for already; what comes back has the ones asked for now after
    them. None is asked for twice before every other has been."""
    stories: list[dict[str, Any]] = []
    refused: list[dict[str, str]] = []
    route: dict[str, Any] = {}
    asked = ask or ask_model
    tried = [kind for kind in kinds if kind in KINDS]
    for _ in range(count):
        calls = 0
        times = min(tried.count(kind) for kind in KINDS)
        tried.append(choose([kind for kind in KINDS if tried.count(kind) == times]))

        def counted(call: str, conversation: Conversation) -> Mapping[str, Any]:
            nonlocal calls
            calls += 1
            if calls > MOST_CALLS:
                raise _Refused("reader", "it took too many tries")
            answer = dict(asked(call, conversation))
            route.update(_d(answer.pop("_route", None)))
            return answer

        try:
            stories.append(draft_old_story(revision, world, counted, overview, tried[-1]))
        except _Refused as exc:
            refused.append({"by": exc.by, "why": str(exc)[:400]})
        except OldStoryUnavailable as exc:
            if not stories and not refused:
                raise
            refused.append({"by": "model", "why": str(exc)[:400]})
            break
        else:
            revision = revision.model_copy(update={"canon": with_forged(revision.canon, stories[-1])})
    return {"stories": stories, "refused": refused, "route": route, "kinds": tried}


__all__ = ["MOST_CALLS", "REPAIRS", "built", "draft_old_stories", "draft_old_story", "new_findings", "open_places",
           "story_digest", "world_of"]

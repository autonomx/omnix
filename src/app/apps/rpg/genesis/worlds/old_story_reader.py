"""The tests of an old story World Forge wrote (docs/rpg/design/finds-and-old-stories.md, section 10).

Its kind: whether it is the sort of story that was asked for, by somebody who isn't told which that was. Its grounds:
each claim of what the hero is told is held against each set of pieces that is said to be enough, by itself, and code
decides from that whether every set supports every claim; and whoever can be told of it speaks only of what the world
gives them. Then the reader's: somebody who isn't told
the truth is given one such set, and says what happened.

What the reader is sent is built here, from that set alone: where each piece lay, its words, and the journal's line of
it. The story's name, its truth and what the hero is told once they know it are nowhere in it. Whether the account has
the truth is judged in a call of its own. They can only refuse a story: they never make a bad one good.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l, safe_str as _s

from .old_story_prompts import HIDDEN_KINDS, KINDS, Ask, opening

_HOLDS = frozenset({"shown", "follows"})
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"”’']*\s+(?=[A-Z\"“‘'])")


def found_by_reader(forged: Mapping[str, Any], pieces: Iterable[str], places: Mapping[str, str], source: int = 0) -> list[dict[str, str]]:
    """What somebody has who found these pieces of a story. ``places``: the places' names by their ids. ``source``: which
    of the sources of each piece they had it from, or its last when it has fewer: each gives the piece by itself."""
    lying = _lying(forged, places)
    rows = {_s(_d(row).get("id")): _d(row) for row in _l(_d(forged.get("story")).get("pieces"))}
    found = []
    for piece in (rows[name] for name in pieces if name in rows):
        sources = _l(piece.get("sources")) or [{}]
        come = _d(sources[min(source, len(sources) - 1)])
        row = {**lying.get(_s(come.get("id")), {}), "note": _s(piece.get("log"))}
        if _s(come.get("kind")) == "person":
            row.update(_d(_d(forged.get("said")).get(_s(come.get("fact")))))
        elif _s(come.get("line")):
            row["seen"] = _s(come["line"])
        found.append(row)
    return found


def _lying(forged: Mapping[str, Any], places: Mapping[str, str]) -> dict[str, dict[str, str]]:
    """What a finder sees of each spot, writing and thing of the story, by the id a piece names it by."""
    texts = _d(forged.get("texts"))
    found: dict[str, dict[str, str]] = {}

    def words(row: Mapping[str, Any]) -> dict[str, str]:
        text = _d(texts.get(_s(row.get("reads"))))
        return {"form": _s(text.get("form")), "words": _s(text.get("text"))} if text else {}

    for finds in map(_d, _l(forged.get("place_finds"))):
        place = places.get(_s(finds.get("id")), "")
        for writing in map(_d, _l(finds.get("inscriptions"))):
            found[_s(writing.get("id"))] = {"place": place, "where": _s(writing.get("name")), **words(writing)}
        for spot in map(_d, _l(finds.get("spots"))):
            found[_s(spot.get("id"))] = {"place": place, "where": _s(spot.get("name"))}
            for thing in map(_d, _l(spot.get("things"))):
                key = "thing:" + _s(thing.get("id")).removeprefix("item:")
                found[key] = {"place": place, "where": _s(spot.get("name")), "thing": _s(thing.get("name")),
                              "looks": _s(thing.get("description")), **words(thing)}
    return found


def ungrounded(forged: Mapping[str, Any], places: Mapping[str, str], people: Mapping[str, Mapping[str, Any]], ask: Ask,
               source: int = 0) -> str:
    """What to tell the writer of what the story tells and doesn't show; "" when it is sound. ``people``: who somebody
    is, as the world has them, by their id."""
    story = _d(forged.get("story"))
    order = [_s(_d(row).get("id")) for row in _l(story.get("pieces"))]
    sets = [[order.index(name) + 1 for name in order if name in _l(one)] for one in _l(story.get("enough"))]

    def found(numbers: Iterable[int]) -> list[dict[str, Any]]:
        return [{"find": at, **row} for at in numbers for row in found_by_reader(forged, [order[at - 1]], places, source)]

    sentences = _sentences(_s(story.get("told")))
    tell = next((_d(row) for row in _l(story.get("comes_of_it")) if _d(row).get("kind") == "tell"), {})
    shown = {"told": [{"sentence": at, "text": text} for at, text in enumerate(sentences, start=1)],
             "finds": found(range(1, len(order) + 1)),
             "sets": [{"set": at, "all_found_together": found(numbers)} for at, numbers in enumerate(sets, start=1)],
             "tell": {"who": _d(people.get(_s(tell.get("npc")))), **{key: _s(tell.get(key)) for key in ("line", "memory")}}
             if tell else None}
    answer = ask("grounds", opening("grounds", _json(shown)))
    faults = unshown_claims(answer, sentences, sets) + [text for text in map(clean_text, _l(answer.get("faults"))) if text]
    return "somebody who held it against its pieces found: " + " ".join(faults[:6]) if faults else ""


def unshown_claims(answer: Mapping[str, Any], sentences: Sequence[str], sets: Sequence[Sequence[int]]) -> list[str]:
    """What ``told`` claims beyond what each set of finds shows, from the model's reading of each claim against each set:
    the claims of a story are all to be among those that every set supports. A claim holds for a set that shows it, or from
    which it plainly follows, by at least one find of that set; one that wasn't held against a set isn't held."""
    claims = [_d(row) for row in _l(answer.get("claims"))]
    found = []
    for row in claims:
        said = clean_text(row.get("claim")) or "a claim without words"
        read = {_whole(one.get("set")): one for one in map(_d, _l(row.get("sets")))}
        for at, numbers in enumerate(sets, start=1):
            held = _d(read.get(at))
            by = {_whole(number) for number in _l(held.get("finds"))} & set(numbers)
            if clean_text(held.get("how")).lower() in _HOLDS and by:
                continue
            lacks = clean_text(held.get("lacks"))
            found.append(f"told says: {said.rstrip('.')}. Pieces {', '.join(map(str, numbers))} by themselves don't show it"
                         f"{': ' + lacks.rstrip('.') if lacks else ''}.")
    judged = {_whole(row.get("sentence")) for row in claims}
    return found + [f"nobody could say what shows this: {text}" for at, text in enumerate(sentences, start=1) if at not in judged]


def _whole(value: Any) -> int:
    return int(value) if isinstance(value, (int, str)) and str(value).strip().isdigit() else 0


def _sentences(text: str) -> list[str]:
    return [row for row in (part.strip() for part in _SENTENCE_END.split(text)) if row]


def not_its_kind(made: Mapping[str, Any], kind: str, ask: Ask) -> str:
    """What to tell the writer whose story isn't of the kind it was asked for, or that turns on something hidden when that
    kind doesn't; "" when it is. Whoever says so isn't told which kind was asked for."""
    answer = ask("kind", opening("kind", _json({"kinds": dict(KINDS), "story": {key: _s(made.get(key)) for key in ("name", "truth", "told")}})))
    if kind not in map(clean_text, _l(answer.get("kinds"))[:3]):
        return f"somebody who read it didn't take it for the kind of story that was asked for, in which {KINDS[kind]}."
    if answer.get("hidden") is True and kind not in HIDDEN_KINDS:
        return ("what comes out in it is that somebody hid the truth, and this kind of story isn't about that: let it be "
                "forgotten, lost or misunderstood instead.")
    return ""


def missed_by_reader(forged: Mapping[str, Any], places: Mapping[str, str], ask: Ask) -> str:
    """What to tell the writer of the first set that is said to be enough and isn't; "" when each explains the story."""
    story = _d(forged.get("story"))
    order = [_s(_d(row).get("id")) for row in _l(story.get("pieces"))]
    for one in _l(story.get("enough")):
        names = [name for name in order if name in _l(one)]
        shown = found_by_reader(forged, names, places)
        account = clean_text(ask("reader", opening("reader", _json({"found": shown}))).get("happened"))
        verdict = ask("judge", opening("judge", _json({"truth": _s(story.get("truth")), "account": account}))) \
            if account else {}
        if verdict.get("explained") is not True:
            missed = clean_text(verdict.get("missed")) or "what happened"
            numbers = ", ".join(str(order.index(name) + 1) for name in names)
            return (f"a reader who had only pieces {numbers} and wasn't told the truth said: {account or 'nothing'} "
                    f"They missed: {missed}")
    return ""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


__all__ = ["found_by_reader", "missed_by_reader", "not_its_kind", "ungrounded", "unshown_claims"]

"""The reader's test of an old story World Forge wrote (docs/rpg/design/finds-and-old-stories.md, section 10): somebody
who isn't told the truth is given one set of pieces that is said to be enough, and says what happened.

What the reader is sent is built here, from that set alone: where each piece lay, its words, and the journal's line of
it. The story's name, its truth and what the hero is told once they know it are nowhere in it. Whether the account has
the truth is judged in a call of its own. A reader can only refuse a story: they never make a bad one good.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l, safe_str as _s

from .old_story_prompts import Ask, opening


def found_by_reader(forged: Mapping[str, Any], pieces: Iterable[str], places: Mapping[str, str]) -> list[dict[str, str]]:
    """What somebody has who found these pieces of a forged story. ``places``: the places' names by their ids."""
    lying = _lying(forged, places)
    rows = {_s(_d(row).get("id")): _d(row) for row in _l(_d(forged.get("story")).get("pieces"))}
    found = []
    for piece in (rows[name] for name in pieces if name in rows):
        source = _d((_l(piece.get("sources")) or [{}])[0])
        row = {**lying.get(_s(source.get("id")), {}), "note": _s(piece.get("log"))}
        if _s(source.get("line")):
            row["seen"] = _s(source["line"])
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


__all__ = ["found_by_reader", "missed_by_reader"]

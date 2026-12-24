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
from app.apps.rpg.foundation.state.changes import PieceFound, StateChange, TextRead
from app.apps.rpg.foundation.state.finds_book import KNOWN_AT, PIECES, READ, STORIES

FORMS = ("letter", "diary", "notice", "ledger", "inscription", "recording")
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


__all__ = ["FORMS", "inscription_here", "inscriptions_here", "page", "papers", "pieces_at", "read", "readable",
           "to_read_here", "was_read", "withheld"]

"""Rumours: what the people of a place tell when asked for news (EV-4), a reader over word
(docs/rpg/design/news-and-reputation.md, sections 6 and 10). Pure.

Word itself (what happened, where it is told, how it travels) is ``rules/word``'s: every source calls its one maker.
This module keeps what the dialogue step and paid information ask: the word that has reached a place whose telling
there is better than the best the hero has heard, the most notable first, then the newest, ``TOLD_AT_ONCE`` at a time
(``news_here``), and the hearing of it (``tell``). It also folds the game master's rumour in as word (``fold_rumour``).
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, word_book as S
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.consequences import names_a_secret_here
from app.apps.rpg.rules.direction import allows, counted
from app.apps.rpg.rules.word import records as R, telling as Tl, travel as T

NEWS = "news"  # the topic a line asks a person for what is going about
TOLD_AT_ONCE = 2  # the words one answer or one purchase tells
GM_WEIGHT_MOST = 3  # the most a game master's rumour may weigh (section 10)


def rumours(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The words going about, oldest first."""
    return sorted(S.words(simulation).values(), key=lambda row: (int(row.get("day") or 0), _s(row.get("id"))))


def news_here(simulation: Mapping[str, Any], place_id: str) -> list[dict[str, Any]]:
    """What someone of ``place_id`` tells when asked for news: the word that has reached their settlement (a place in
    none shares the nearest's) whose telling there is better than the best the hero has heard, in band or in naming,
    the most notable first, then the newest, at most ``TOLD_AT_ONCE``. Each row is the word with ``settlement``."""
    world = T.world_of(simulation)
    settlement = settlement_of(world, place_id) or T.nearest_settlement(simulation, place_id)[0]
    if not settlement:
        return []
    day = R.day_of(simulation)
    out = []
    for word_id, row in S.words(simulation).items():
        if S.about_hero(row):
            continue  # the hero's own deeds and tales, and the word of their lies, aren't news to them
        told = Tl.telling(row, settlement, day)
        if not told:
            continue
        before = S.heard(simulation, word_id)
        if before and not Tl.better(told["band"], _s(before.get("band"))) and not (
                told["named"] and before.get("named") is not True and _s(row.get("actor"))):  # no actor: no name
            continue
        out.append({**row, "settlement": settlement, "_weight": told["weight"]})
    out.sort(key=lambda row: (-int(row["_weight"]), -int(row.get("day") or 0), _s(row.get("id"))))
    return [{key: value for key, value in row.items() if key != "_weight"} for row in out[:TOLD_AT_ONCE]]


def told_here(simulation: Mapping[str, Any], place_id: str) -> list[dict[str, Any]]:
    """Every word told where ``place_id`` is, the hero's own aside, heard by them or not: ``{"id", "line"}`` with the
    line as people there say it. What somebody asked of one thing going about answers from."""
    settlement = settlement_of(T.world_of(simulation), place_id) or T.nearest_settlement(simulation, place_id)[0]
    day = R.day_of(simulation)
    return [{"id": word_id, "line": Tl.line(simulation, row, told, settlement=settlement, day=day)}
            for word_id, row in S.words(simulation).items()
            if settlement and not S.about_hero(row) and (told := Tl.telling(row, settlement, day))]


_OF_NEWS = re.compile(r"\b(?:what(?:'s|\u2019s)?|any|is there|heard?)\b.{0,30}\b(?:news|rumou?rs?|gossip|(?:the )?word (?:going|about|on the|around)|"
                      r"going (?:a)?round|being said)\b"
                      r"|\bwhat(?:'s|\u2019s| has| have| all| else)?(?: \w+)? (?:happened|happening|changed|went on|gone on)\b.{0,20}"
                      r"\b(?:while|since) (?:i|we)\b|\bwhat (?:did|have) (?:i|we) miss(?:ed)?\b", re.IGNORECASE | re.DOTALL)
HEARD_TOLD = 5  # the words heard a question asked of no one brings back


def asked_of_news(text: str) -> bool:
    """Whether a question is of what is going about ("What news is going round?", "What happened while I slept?")."""
    return bool(text.rstrip(" \"\u201d").endswith("?") and _OF_NEWS.search(text))


def news_told(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero has heard, the newest first, asked of no one, and who here could tell more: news itself is had by
    asking somebody."""
    day, heard = R.day_of(simulation), []
    for word_id, row in S.words(simulation).items():
        got = S.heard(simulation, word_id)
        if got and not S.about_hero(row):
            line = Tl.line(simulation, row, got, settlement=_s(got.get("settlement")), day=day)
            heard.append((-int(got.get("day") or 0), word_id, line[:1].upper() + line[1:]))
    lines = [f"What you have heard: {' '.join(line if line.endswith(('.', '!', '?')) else line + '.' for _, _, line in sorted(heard)[:HEARD_TOLD])}"
             ] if heard else ["You have heard no news yet."]
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    beside = set(routines.with_hero(simulation))
    names = [_s(_d(people.get(npc)).get("name")) for npc in routines.present_now(simulation)[1] if npc not in beside]
    ask = next((name for name in names if name), "")
    return lines + ([f"{ask} is here to be asked for more."] if ask else ["There is nobody here to ask for more."])


def tell(simulation: Mapping[str, Any], rows: Iterable[Mapping[str, Any]], *,
         source: str) -> tuple[list[StateChange], list[str]]:
    """The hero hears each of ``rows`` (``news_here``'s) at its settlement: a better telling heard, the facts its band
    carries known; and its words. ``source`` is how: ``paid`` for information bought, ``overheard`` for talk around
    the hero (ambient-talk.md, 4), else asked."""
    day = R.day_of(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    heard: dict[str, dict[str, Any]] = {}
    for row in rows:
        settlement = _s(row.get("settlement"))
        if not settlement:
            continue
        made, said = R.hear(simulation, row, settlement=settlement, day=day,
                            how=source if source in ("paid", "overheard") else "asked", heard=heard)
        changes += made
        if said:
            lines.append(said)
    return changes, lines


def fold_rumour(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """Word the game master sends about (EV-0; section 10): its line, at one of the world's places, at weight 1 or the
    weight it gives (at most 3); it names no secret; within the day's limit."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    place, text = _s(payload.get("location_id")), _s(payload.get("told"))
    if place not in _d(_d(_sections.world_model_of(simulation)).get("locations")):
        return refused("no such place in this world")
    if not text or len(text) > 600 or names_a_secret_here(simulation, text):
        return refused("a rumour needs a line, and names no secret")
    if any(_s(row.get("text")) == text for row in rumours(simulation)):
        return refused("that word is already about")
    limit = allows(simulation, "rumour", answering=_s(payload.get("direction")))
    if limit:
        return refused(limit)
    raw = payload.get("weight")
    weight = max(1, min(GM_WEIGHT_MOST, raw)) if isinstance(raw, int) and not isinstance(raw, bool) else 1
    day = R.day_of(simulation)
    stem = hashlib.sha256(f"{place}\n{text}".encode("utf-8")).hexdigest()[:12]  # never one another rumour has
    made, _ = R.told(simulation, f"gm:{stem}:{day}", text, [place], source="game_master", weight=weight)
    if not made:
        return refused("that word is already about")
    return Folded([*made, counted(simulation, "rumour", answering=_s(payload.get("direction")))])


__all__ = ["GM_WEIGHT_MOST", "NEWS", "TOLD_AT_ONCE", "asked_of_news", "fold_rumour", "news_here", "news_told", "rumours", "tell", "told_here"]

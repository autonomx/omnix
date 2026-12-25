"""The cards of the life stories, in the Quests tab, and whom the player may follow (docs/rpg/design/life-stories.md,
sections 2 and 4). Pure.

A card has the person's name and the chapters so far, with no objective and no count of steps: what each says was
written from what the hero had learned (``chapters.told_of``), and nothing else of the record is in it. Under the open
one stand the moves the hero could make now, each with what it costs, as its own rule offers them. A chapter without
its text yet is only said to be ``writing``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import chapters as C
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import opening, plain
from app.apps.rpg.rules.life_stories.turns import book_of, on

GOES_ON = "This goes on without you too. Staying out of it is a choice like any other."
NO_NEWS = "Nothing has changed since, as far as you know."
PART_OF_IT = "You can also give or lend part of it: say how much."
WOULD_KNOW = "{name} would know what brought it about."


def told(row: Mapping[str, Any]) -> dict[str, Any]:
    """A chapter as it is read."""
    text = _s(row.get("text"))
    return {"n": int(row.get("n") or 0), "day": int(row.get("day") or 0), "title": _s(row.get("title")) if text else "",
            "text": text, **({} if text else {"writing": True})}


def _plans(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The plans under way that the hero knows of and that are part of it as far as they can see: they know it is for
    what the story is about, or the person is in it and what it is for they don't know. Each with its moves."""
    from app.apps.rpg.rules.undertakings.card import card
    from app.apps.rpg.rules.undertakings.finding import known

    npc, ids, out = _s(story.get("npc_id")), set(_l(story.get("ids"))), []
    for undertaking_id, row in known(simulation).items():
        plan = E.undertaking_of(simulation, undertaking_id)
        facts = [_d(fact) for fact in _l(_d(row).get("facts"))]
        theirs = any(fact.get("fact") == "who" and fact.get("value") == npc for fact in facts)
        why = any(fact.get("fact") == "why" for fact in facts)
        if not plan or plan.get("end"):
            continue
        if not (theirs and not why or {undertaking_id, *(E.why_ids(plan) if why else ())} & ids):
            continue
        shown = card(simulation, undertaking_id, row)
        out.append({key: shown[key] for key in ("id", "title", "due", "part", "moves") if shown.get(key)})
    return out


def _coin(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero could do for it beside a plan: the coin they could give or lend toward what is still needed, all of
    it at the press of a button, and whoever they could name or ask for what is wanted, or come between."""
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.undertakings import beside, giving, peacing, wishing

    had, ids = purse(simulation), set(_l(story.get("ids")))
    coin = [{"move": row["move"], "trouble_id": row["trouble"], "target": row["target"], "money": "all of it",
             "label": row["label"], "cost": row["cost"]}
            for row in giving.offers(simulation) if row["trouble"] in ids and row["needed"] <= had]
    return coin + [beside.button(row) for row in (*wishing.offers(simulation), *peacing.offers(simulation))
                   if ids & set(row["wishes"])]


def ways(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> list[str]:
    """The moves the card offers, in a line each with what it costs: for whoever writes the chapter they stand under."""
    moves = [*(_d(move) for plan in _plans(simulation, story) for move in _l(plan.get("moves"))), *_coin(simulation, story)]
    return list(dict.fromkeys(f"{_s(move.get('label'))}: {_s(move.get('cost'))}" if move.get("cost") else
                              _s(move.get("label")) for move in moves if move.get("label")))


def _would_know(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> str:
    """Who could tell the hero what brought about something of the latest chapter that nobody has told them: only
    somebody they have met and know was part of it."""
    from app.apps.rpg.rules.aspirations.kinds import met
    from app.apps.rpg.rules.life_stories.learning import cause_known

    return next((plain.named(simulation, npc) for event in map(_d, _l(story.get("untold")))
                 if not cause_known(event, simulation) for npc in map(_s, _l(event.get("asks")))
                 if K.alive(simulation, npc) and met(simulation, npc)), "")


def _open(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.undertakings import giving

    chapters, ids = _l(story.get("chapters")), set(_l(story.get("ids")))
    notes = [GOES_ON] if len(chapters) == 1 else []
    waiting = any(C.news(_d(event)) for event in _l(story.get("events")))
    if int(_d(chapters[-1]).get("day") or 0) < K.today(simulation) and (
            not waiting or C.waits(simulation, _s(story.get("npc_id")))):
        notes.append(NO_NEWS)
    if any(row["trouble"] in ids for row in giving.offers(simulation)):
        notes.append(PART_OF_IT)
    if name := _would_know(simulation, story):
        notes.append(WOULD_KNOW.format(name=name))
    return {"notes": notes, "plans": _plans(simulation, story), "moves": _coin(simulation, story)}


def _card(simulation: Mapping[str, Any], story: Mapping[str, Any], state: str) -> dict[str, Any]:
    npc = _s(story.get("npc_id"))
    rows = [_d(row) for row in _l(story.get("chapters"))] or [row for row in [_d(story.get("last"))] if row]
    return {"id": _s(story.get("id")), "life": {"who": npc, "name": plain.named(simulation, npc)}, "state": state,
            "chapters": [told(row) for row in rows]}


def can_follow(simulation: Mapping[str, Any]) -> list[str]:
    """Those the player could follow now, by id: a story could open on them, or theirs was put aside."""
    if not on(simulation):
        return []
    book, day = book_of(simulation), K.today(simulation)
    followed, aside = _s(book[B.OPEN].get("npc_id")), {_s(row.get("npc_id")) for row in book[B.ASIDE]}
    out = set(aside)
    for npc in opening.may(simulation) - aside - {followed}:
        about = opening.concern(simulation, npc)
        if about and opening.allowed(book[B.OVER], npc, about["id"], day):
            out.add(npc)
    return sorted(out)


def cards(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """``{"stories", "can_follow"}``: the one followed, those put aside, then those that are over, the newest first;
    {} when there is nothing of either."""
    book = book_of(simulation)
    stories = [{**_card(simulation, story, "open"), **_open(simulation, story)} for story in [book[B.OPEN]] if story]
    stories += [_card(simulation, story, "aside") for story in reversed(book[B.ASIDE])]
    stories += [card for story in reversed(book[B.OVER]) if (card := _card(simulation, story, "over"))["chapters"]]
    may = can_follow(simulation)
    return {"stories": stories, "can_follow": may} if stories or may else {}


__all__ = ["GOES_ON", "NO_NEWS", "PART_OF_IT", "WOULD_KNOW", "can_follow", "cards", "told", "ways"]

"""When a chapter comes, what it tells and what is open after it (docs/rpg/design/life-stories.md, section 4). Pure.

A chapter needs news: something of the story the hero has learned and no chapter has told. It tells what the hero knows
of one group of events, those that share a cause, and leaves the rest for later. The first is told from how things
stood when the story opened. ``ending`` says why a story is over, and its last chapter leaves nothing untold that the
hero has learned.

A chapter: ``{"n", "day", "kind", "told", "open", "title", "text"}``, with ``end`` on the last. ``told`` are the events
as the hero knows them, ``open`` up to three things that are true and open for the person now, the first in the lead.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import opening, ties, who

FIRST, NEWS, CLOSING = "first", "news", "closing"
KEPT_BACK = ("ids", "led", "promised", "because", "why", "known_who", "named")  # code's own, never a chapter's
APART_DAYS = 2
HELD_DAYS = 30  # locked up for longer, and the story is over
QUIET_DAYS = 30  # nothing of it open, and the hero never heard how it came out
OPEN_MOST = 3
MOVED, DIED, HELD, SETTLED, FIFTH, QUIET, ROOM = "moved", "died", "held", "settled", "fifth", "quiet", "room"


def news(event: Mapping[str, Any]) -> bool:
    """Whether the hero knows of it and it can bring a chapter: coin toward a need can't by itself."""
    if not event.get("learned"):
        return False
    return event.get("kind") != E.COIN and not (
        event.get("kind") == E.FOLD and all(_d(one).get("kind") == E.COIN for one in _l(event.get("parts"))))


def waits(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether something else has them for now, a quest that needs them above all: the story stands still."""
    return K.alive(simulation, npc_id) and npc_id not in E.held(simulation) and npc_id not in who.reached(simulation)


def open_things(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What of it is open now, whether the hero knows it or not: troubles tied to it or between its people, debts with
    the hero and what the person wants. Each ``{"what", "id", "known", …}``, by id."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.undertakings import troubles as T
    from app.apps.rpg.rules.undertakings.need import known, still_needed

    npc, ids, people = _s(story.get("npc_id")), set(_l(story.get("ids"))), set(_l(story.get("people")))
    if not K.alive(simulation, npc):
        return []
    heard, day, out = known(simulation), K.today(simulation), []
    for row in T.open_of(simulation):
        pair = {_s(row.get("who")), _s(row.get("about"))}
        if row["id"] in ids and pair & {npc, *people} or npc in pair and pair & (people - {npc}):
            out.append({"what": opening.TROUBLE, "id": row["id"], "kind": _s(row.get("kind")), "who": _s(row.get("who")),
                        "about": _s(row.get("about")), "sum": still_needed(simulation, row),
                        "tried": sorted(T.tried(row, day)), "known": row["id"] in heard})
    out += [{"what": opening.DEBT, "id": row["id"], "by": E.HERO if _s(row.get("lender")) == E.HERO else npc,
             "sum": int(row.get("owed") or 0), "due": int(row.get("due") or 0), "known": True}
            for row in opening.debts(simulation, npc) if row["id"] in ids]
    wish = aspiration_of(simulation, npc)
    if _s(wish.get("id")) in ids and _s(wish.get("state")) not in opening.WISH_OVER:
        out.append({"what": opening.WISH, "id": _s(wish.get("id")), "wants": _s(wish.get("wants")),
                    "state": _s(wish.get("state")), "known": bool(who.wish_known(simulation, npc))})
    return out


def _turns_on(story: Mapping[str, Any], simulation: Mapping[str, Any], told: Sequence[Mapping[str, Any]]
              ) -> list[dict[str, Any]]:
    """What the chapter may turn on, of what the hero knows: what has just come of it, then the trouble it began with
    and those like it, then what they want next. That the road is behind one is there only where somebody has told the
    hero of it."""
    from app.apps.rpg.rules.life_stories.learning import said_of
    from app.apps.rpg.rules.social.telling import OVER, roads as telling_roads

    fresh = {one for event in told if event.get("kind") in (E.NEW, E.LOAN) for one in [_s(event.get("of"))]}
    began = _s(_d(story.get("opened")).get("id"))
    order = {opening.TROUBLE: 2, opening.DEBT: 3, opening.WISH: 4}
    found = [one for one in open_things(story, simulation) if one["known"]]
    roads = telling_roads(simulation)
    cell = _s(E.held(simulation).get(_s(story.get("npc_id"))))
    if cell and any(event.get("kind") == E.CELL for event in told):
        found.append({"what": E.CELL, "id": cell, "known": True})
    found.sort(key=lambda one: (0 if one["id"] in fresh or one["what"] == E.CELL else 1 if one["id"] == began
                                else order[one["what"]], one["id"]))
    seen = {_s(event.get("what")) for source in (told, *(_l(row.get("told")) for row in _l(story.get("chapters"))))
            for event in source if event.get("kind") == E.PLAN and "what" in _l(event.get("knows"))}
    return [{**{key: value for key, value in one.items() if key != "known"}, **({
        "about": _whom(one.get("kind"), one.get("about")), "tried": [way for way in one["tried"] if way in seen],
        **({"road": True} if one["id"] in roads and said_of(simulation, one["id"]) - {OVER} else {})}
        if one["what"] == opening.TROUBLE else {})} for one in found][:OPEN_MOST]


def _whom(kind: Any, about: Any) -> str:
    """The other one in a trouble the hero knows of, as they know it: who did somebody a wrong is never said."""
    return _s(about) if about == E.HERO or kind != "wronged" else ""


def told_of(event: Mapping[str, Any]) -> dict[str, Any]:
    """An event as the hero knows it, and nothing else of it: all that is written of a chapter is written from this. A
    cause they haven't learned is only ``untold``; a plan has the people they know are in it and the facts they have."""
    out = {key: value for key, value in event.items() if key not in KEPT_BACK}
    kind = event.get("kind")
    if kind != E.COIN and event.get("cause") and not event.get("cause_known"):  # their own coin they know of
        out.update(cause={}, untold=True)
    if kind == E.PLAN:
        knows = _l(event.get("knows"))
        out["who"] = [one for one in _l(event.get("who")) if one in _l(event.get("known_who"))]
        if "what" not in knows:
            out["what"] = ""
        if "why" not in knows:
            out["end"] = {key: value for key, value in _d(event.get("end")).items() if key != "need_answered"}
    elif kind in (E.NEW, E.OVER, E.WISH) and not event.get("named"):
        out.update(what="", **({"to": {}} if kind == E.WISH else {"about": ""}), who=_l(event.get("who"))[:1])
    elif kind in (E.NEW, E.OVER):
        out["about"] = _whom(event.get("what"), event.get("about"))
        out["who"] = [one for one in _l(event.get("who")) if one != event.get("about") or out["about"]]
    elif kind == E.HOME:  # that they are gone from here is all there is to see
        out.pop("to", None)
    elif kind == E.FOLD:
        out["parts"] = [told_of(_d(one)) for one in _l(event.get("parts"))]
        out["who"] = list(dict.fromkeys(one for row in out["parts"] for one in _l(row.get("who"))))
    return out


def chapter(story: Mapping[str, Any], simulation: Mapping[str, Any], told: Sequence[Mapping[str, Any]], day: int,
            kind: str, end: str = "") -> dict[str, Any]:
    """The story with one more chapter, which has used up ``told`` and nothing else. Until it is written it keeps those
    events as they were, for a story that takes this one up before then."""
    gone = {event["id"] for event in told}
    left = [dict(event) for event in _l(story.get("events")) if event["id"] not in gone]
    asked = {_s(_d(event.get("cause")).get("id")) for event in told if not event.get("cause_known")} - {""}
    for event in left:  # the chapter says there is a reason nobody has told them: it is kept until it is told
        if not event.get("learned") and asked & set(_l(event.get("ids"))):
            event["promised"] = True
    grown = {**ties.based(story, told), "events": left}
    turns_on = [] if end in (MOVED, DIED) else _turns_on(story, simulation, told)
    row = {"n": len(_l(story.get("chapters"))) + 1, "day": day, "kind": kind,
           "told": [told_of(event) for event in told], "open": turns_on, "title": "", "text": "",
           **({"events": [dict(event) for event in told]} if told else {}), **({"end": end} if end else {})}
    return {**grown, "chapters": [*_l(story.get("chapters")), row]}


def ending(story: Mapping[str, Any], simulation: Mapping[str, Any], day: int) -> str:
    """Why it is over with what the hero has learned: the person has gone, is dead, or has long been locked up."""
    npc = _s(story.get("npc_id"))
    learned = {(event["kind"], event["how"]) for event in _l(story.get("events"))
               if event.get("learned") and _s(event.get("of")) == npc}
    if (E.DEATH, "died") in learned:
        return DIED
    if (E.HOME, "moved") in learned:
        return MOVED
    # Of the cells, their latest turn: the hero may know of an earlier time and not of this one.
    cells = [event for source in (*(_l(row.get("told")) for row in _l(story.get("chapters"))), _l(story.get("events")))
             for event in source if event.get("kind") == E.CELL and _s(event.get("of")) == npc]
    last = max(enumerate(cells), key=lambda one: (int(one[1].get("day") or 0), one[0]))[1] if cells else {}
    held = last.get("how") == "in" and last.get("learned") and npc in E.held(simulation)
    return HELD if held and day - int(last.get("day") or 0) > HELD_DAYS else ""


def closed(story: Mapping[str, Any], simulation: Mapping[str, Any], day: int, end: str) -> dict[str, Any]:
    """The story with its last chapter: everything the hero has learned that none has told, whatever it was."""
    told = [event for event in _l(story.get("events")) if event.get("learned")]
    return chapter(story, simulation, told, day, NEWS if any(news(event) for event in told) else CLOSING, end)


def next_chapter(story: Mapping[str, Any], simulation: Mapping[str, Any], day: int) -> tuple[dict[str, Any], str]:
    """The story after this turn, with a chapter more when there is news for one, and why it is over, or ""."""
    kept = _l(story.get("events"))
    chapters = _l(story.get("chapters"))
    still = open_things(story, simulation)
    if still:
        story = {key: value for key, value in story.items() if key != "quiet"}
    elif "quiet" not in story:
        story = {**story, "quiet": day}
    if chapters and day - int(chapters[-1].get("day") or 0) < APART_DAYS:
        return dict(story), ""
    if end := ending(story, simulation, day):
        return closed(story, simulation, day, end), end
    groups = [rows for rows in ties.groups(kept) if any(news(event) for event in rows)]
    if groups:
        if waits(simulation, _s(story.get("npc_id"))):
            return dict(story), ""
        told = [event for event in groups[0] if event.get("learned")]
        left = [event for event in kept if event not in told]
        end = SETTLED if not still and not left else FIFTH if len(chapters) + 1 >= B.CHAPTERS_MOST else ""
        return (closed(story, simulation, day, end) if end else chapter(story, simulation, told, day, NEWS)), end
    if not still and (not kept or day - int(story.get("quiet") or day) >= QUIET_DAYS):
        return closed(story, simulation, day, QUIET if kept else SETTLED), QUIET if kept else SETTLED
    return dict(story), ""


def concern_open(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> bool:
    """Whether the trouble, wish or debt it began with is open still."""
    began = _s(_d(story.get("opened")).get("id"))
    return any(one["id"] == began for one in open_things({**story, "ids": [began]}, simulation))


__all__ = ["APART_DAYS", "CLOSING", "FIFTH", "FIRST", "HELD_DAYS", "NEWS", "QUIET", "QUIET_DAYS", "ROOM", "SETTLED",
           "chapter", "closed", "concern_open", "ending", "news", "next_chapter", "open_things", "told_of", "waits"]

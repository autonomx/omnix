"""When a chapter comes, what it tells and what is open after it (docs/rpg/design/life-stories.md, section 4). Pure.

A chapter needs news: something of the story the hero has learned and no chapter has told. It tells what the hero knows
of one group of events, those that share a cause, and leaves the rest for later. The first is told from how things
stood when the story opened. ``ending`` says why a story is over, and its last chapter leaves nothing untold that the
hero has learned.

A chapter: ``{"n", "day", "kind", "about", "told", "open", "title", "text"}``, with ``end`` on the last and ``now``, how
things stand with the person then. ``about`` is what the story is about as far as the hero knows, ``told`` are the events
as they know them, and ``open`` is what is true and open for the person now, the first in the lead.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import opening, picture, ties, who
from app.apps.rpg.rules.life_stories.learning import CARD
from app.apps.rpg.rules.life_stories.picture import whom

FIRST, NEWS, CLOSING = "first", "news", "closing"
KEPT_BACK = ("ids", "promised", "because", "why", "known_who", "named", "needs", "fact", "clear", "left",
             "left_known", "n", "plan", "by_known")  # code's own, never a chapter's
APART_DAYS = 2
HELD_DAYS = 30  # locked up for longer, and the story is over
QUIET_DAYS = 30  # nothing of it open that the hero knows of, and they never heard how it came out
BLIND = ("wronged", "missing")  # whose it is doesn't know what brought it about either
STILL_DAYS = 30  # after the fourth chapter: nothing that means anything for it, and nobody doing anything about it
LONG_DAYS = 90  # after the fourth chapter, whatever is under way
OPEN_MOST = 3
MOVED, DIED, HELD, SETTLED, FIFTH, QUIET, ROOM = "moved", "died", "held", "settled", "fifth", "quiet", "room"
UNSAID = "unsaid"  # it is over, and what it may have left behind nobody has told the hero


def tells(event: Mapping[str, Any]) -> bool:
    """Whether the hero knows of it, and enough to see what it means for the story: only then can a chapter tell it."""
    return bool(event.get("learned") and event.get("clear"))


def news(event: Mapping[str, Any]) -> bool:
    """Whether it can bring a chapter: coin toward a need can't by itself."""
    kinds = [_d(one).get("kind") for one in _l(event.get("parts"))] if event.get("kind") == E.FOLD else [event.get("kind")]
    return tells(event) and any(kind != E.COIN for kind in kinds)


def waits(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether something else has them for now, a quest that needs them above all: the story stands still."""
    return K.alive(simulation, npc_id) and npc_id not in E.held(simulation) and npc_id not in who.reached(simulation)


def open_things(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What it is about, while that is open, whether the hero knows it or not: ``{"what", "id", "known", …}``."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.undertakings import troubles as T
    from app.apps.rpg.rules.undertakings.need import known, still_needed

    npc, concern = _s(story.get("npc_id")), _d(story.get("concern"))
    if not K.alive(simulation, npc):
        return []
    ids = M.open_ids(concern, npc, simulation)
    if not ids:
        return []
    if concern["kind"] == M.WISH:
        wish = aspiration_of(simulation, npc)
        return [{"what": M.WISH, "id": concern["id"], "wants": _s(wish.get("wants")), "state": _s(wish.get("state")),
                 **({"of": dict(wish["of"])} if wish.get("of") else {}),
                 "known": bool(who.wish_known(simulation, npc))}]
    if concern["kind"] == M.DEBT:
        return [{"what": M.DEBT, "id": row["id"], "by": E.HERO if _s(row.get("lender")) == E.HERO else npc,
                 "sum": int(row.get("owed") or 0), "due": int(row.get("due") or 0), "known": True}
                for row in opening.debts(simulation, npc) if row["id"] in ids]
    heard, day = known(simulation), K.today(simulation)
    return [{"what": M.TROUBLE, "id": row["id"], "kind": _s(row.get("kind")), "who": _s(row.get("who")),
             "about": _s(row.get("about")), "sum": still_needed(simulation, row), "tried": sorted(T.tried(row, day)),
             "known": row["id"] in heard} for row in T.open_of(simulation) if row["id"] in ids]


def _turns_on(story: Mapping[str, Any], simulation: Mapping[str, Any], told: Sequence[Mapping[str, Any]]
              ) -> list[dict[str, Any]]:
    """What the chapter may turn on, of what the hero knows: that they are held, if this chapter tells it, and what the
    story is about. That the road is behind it is there only where somebody has told the hero of it."""
    from app.apps.rpg.rules.life_stories.learning import said_of
    from app.apps.rpg.rules.social.telling import OVER, roads as telling_roads

    found = [one for one in open_things(story, simulation) if one["known"]]
    roads = telling_roads(simulation)
    cell = _s(E.held(simulation).get(_s(story.get("npc_id"))))
    if cell and any(event.get("kind") == E.CELL for event in told):
        found.append({"what": E.CELL, "id": cell, "known": True})
    main = _s(_d(story.get("concern")).get("id"))
    found.sort(key=lambda one: (0 if one["what"] == E.CELL else 1 if one["id"] == main else 2, one["id"]))
    seen = {_s(event.get("what")) for source in (told, *(_l(row.get("told")) for row in _l(story.get("chapters"))))
            for event in source if event.get("kind") == E.PLAN and "what" in _l(event.get("knows"))}
    return [{**{key: value for key, value in one.items() if key != "known"}, **({
        "about": whom(one.get("kind"), one.get("about")), "tried": [way for way in one["tried"] if way in seen],
        **({"road": True} if one["id"] in roads and said_of(simulation, one["id"]) - {OVER} else {})}
        if one["what"] == M.TROUBLE else {})} for one in found][:OPEN_MOST]


def told_of(event: Mapping[str, Any]) -> dict[str, Any]:
    """An event as the hero knows it, and nothing else of it: all that is written of a chapter is written from this. A
    cause they haven't learned is only ``untold``; a plan has the people they know are in it and the facts they have."""
    out = {key: value for key, value in event.items() if key not in KEPT_BACK}
    kind = event.get("kind")
    if event.get("means") == M.CHANGES and event.get("left") and not event.get("left_known"):
        out["means"] = M.SO_FAR
    if kind != E.COIN and event.get("cause") and not event.get("cause_known"):  # their own coin they know of
        out.update(cause={}, untold=True)
    if kind == E.OVER and not event.get("by_known"):  # who made the peace
        out.pop("by", None)
    if kind == E.PLAN:
        knows = _l(event.get("knows"))
        out["who"] = [one for one in _l(event.get("who")) if one in _l(event.get("known_who"))]
        if "what" not in knows:
            out["what"] = ""
        if "why" not in knows:
            out["end"] = {key: value for key, value in _d(event.get("end")).items() if key != "need_answered"}
    elif kind in (E.NEW, E.OVER, E.WISH) and not event.get("named"):
        out.update(what="", **({"to": {}, "with": "", "trouble": ""} if kind == E.WISH else {"about": ""}),
                   who=_l(event.get("who"))[:1])
    elif kind == E.WISH:  # through a plan they know of, they know of the other one only what they learned of that
        if _d(event.get("learned")).get("how") == CARD and _s(event.get("with")) not in _l(event.get("known_who")):
            out.update({"with": ""}, who=_l(event.get("who"))[:1])
    elif kind in (E.NEW, E.OVER):
        out["about"] = whom(event.get("what"), event.get("about"))
        out["who"] = [one for one in _l(event.get("who")) if one != event.get("about") or out["about"]]
    elif kind == E.HOME:  # that they are gone from here is all there is to see
        out.pop("to", None)
    elif kind == E.FOLD:
        out["parts"] = [told_of(_d(one)) for one in _l(event.get("parts")) if _d(one).get("clear")]
        out["who"] = list(dict.fromkeys(one for row in out["parts"] for one in _l(row.get("who"))))
    return out


def _about(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What the story is about as far as the hero knows: what it has passed on to only once they have heard of that."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.undertakings.need import known

    concern, npc = _d(story.get("concern")), _s(story.get("npc_id"))
    row = {"what": concern.get("kind"), "id": concern.get("id")}
    before = _d(_d((_l(story.get("chapters")) or [{}])[-1]).get("about"))
    if before.get("id") == row["id"]:
        return before
    if concern.get("kind") == M.TROUBLE:
        if before and concern.get("id") not in known(simulation):
            return before
        return {**row, "kind": concern.get("what"), "who": npc, "about": whom(concern.get("what"), concern.get("about"))}
    if concern.get("kind") == M.DEBT:
        loan = next((one for one in opening.debts(simulation, npc) if one["id"] == concern.get("id")), {})
        return {**row, "by": E.HERO if _s(loan.get("lender")) == E.HERO else npc}
    wish = aspiration_of(simulation, npc)
    return {**row, "wants": concern.get("what"), **({"of": dict(wish["of"])} if wish.get("of") else {})}


def _untold(told: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What a chapter says nobody has told the hero the cause of, with whom they could ask (``asks``): of those they
    know it was about, whoever was part of what brought it."""
    out = []
    for event in told:
        row = told_of(event)
        asks = [one for one in _l(row.get("who")) if one != E.HERO]
        if row.get("untold") and asks and not (event.get("kind") == E.NEW and event.get("what") in BLIND):
            out.append({**{key: event[key] for key in ("kind", "of", "how", "day", "what", "about", "who", "cause")
                           if event.get(key)}, "asks": asks})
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
    grown = {**story, "events": left}
    turns_on = [] if end in (MOVED, DIED) else _turns_on(story, simulation, told)
    row = {"n": len(_l(story.get("chapters"))) + 1, "day": day, "kind": kind, "about": _about(story, simulation),
           "told": [told_of(event) for event in told], "open": turns_on, "title": "", "text": "",
           **({"events": [dict(event) for event in told]} if told else {}), **({"end": end} if end else {})}
    untold = _untold(told)
    return {**{key: value for key, value in grown.items() if key != "untold"}, **({"untold": untold} if untold else {}),
            "chapters": [*_l(story.get("chapters")), row]}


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
    """The story with its last chapter: everything the hero can tell of it that no chapter has, and how things stand with
    the person now (``now``), as ``closing`` holds it against how they stood."""
    told = [event for event in _l(story.get("events")) if tells(event)]
    out = chapter(story, simulation, told, day, NEWS if any(news(event) for event in told) else CLOSING, end)
    out["chapters"][-1]["now"] = {**picture.taken(simulation, _s(story.get("npc_id")), day),
                                  **({"did": [dict(one) for one in _l(story.get("did"))]} if story.get("did") else {})}
    return out


def meant(chapters: Sequence[Any], kept: Sequence[Mapping[str, Any]] = (), *, all_of_them: bool = False
          ) -> list[dict[str, Any]]:
    """What ``chapters`` have told that means something for the story, and what of ``kept`` the hero can tell of, by the
    day: each as they know it. ``all_of_them`` for those that mean nothing for it too."""
    rows = [_d(event) for row in chapters for event in _l(_d(row).get("told"))]
    rows += [told_of(event) for event in kept if tells(event)]
    rows = [one for row in rows for one in ([{"day": row.get("day"), **_d(part)} for part in _l(row.get("parts"))]
                                            if row.get("kind") == E.FOLD else [row])]
    return sorted((row for row in rows if all_of_them or row.get("means")), key=lambda row: int(row.get("day") or 0))


def known_over(known: Sequence[Mapping[str, Any]]) -> str:
    """How the hero knows it to be over: that it ended, or ended and may have left something; "" when they don't."""
    last = next((row["means"] for row in reversed(known) if row.get("means") in (M.ENDS, M.CHANGES, M.SO_FAR)), "")
    return {M.ENDS: SETTLED, M.SO_FAR: UNSAID}.get(last, "")


def _may_pass_on(story: Mapping[str, Any], day: int) -> bool:
    """Whether what they were short of ended only today: what it leaves behind is there by tomorrow, and its end isn't
    told before that is known."""
    return M.about_coin(_d(story.get("concern"))) and any(
        event.get("means") == M.ENDS and event.get("day") == day and tells(event) for event in _l(story.get("events")))


def _spent(story: Mapping[str, Any], day: int) -> bool:
    """Whether a story with all its chapters but the last has nothing more to wait for."""
    days = [int(_d(row).get("day") or 0) for row in _l(story.get("chapters"))]
    return day - max(int(story.get("stirred") or 0), days[-1]) >= STILL_DAYS or day - days[B.CHAPTERS_MOST - 2] >= LONG_DAYS


def next_chapter(story: Mapping[str, Any], simulation: Mapping[str, Any], day: int) -> tuple[dict[str, Any], str]:
    """The story after this turn, with a chapter more when there is one to tell, and why it is over, or ""."""
    chapters = _l(story.get("chapters"))
    still = any(one["known"] for one in open_things(story, simulation))
    if still:
        story = {key: value for key, value in story.items() if key != "quiet"}
    elif "quiet" not in story:
        story = {**story, "quiet": day}
    if chapters and day - int(chapters[-1].get("day") or 0) < APART_DAYS:
        return dict(story), ""
    end = ending(story, simulation, day)
    if not end and (_may_pass_on(story, day) or waits(simulation, _s(story.get("npc_id")))):
        return dict(story), ""
    if not end and not still:
        over = known_over(meant(chapters, _l(story.get("events"))))
        end = over if over == SETTLED else (over or QUIET) if day - int(story.get("quiet") or day) >= QUIET_DAYS else ""
    if not end and len(chapters) >= B.CHAPTERS_MOST - 1:
        if not _spent(story, day):
            return dict(story), ""
        end = FIFTH
    if end:
        return closed(story, simulation, day, end), end
    fresh = next((rows for rows in ties.groups(_l(story.get("events"))) if any(news(event) for event in rows)), [])
    told = [event for event in fresh if tells(event)]
    return (chapter(story, simulation, told, day, NEWS) if told else dict(story)), ""


def concern_open(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> bool:
    """Whether what it was about last is open still."""
    return bool(open_things(story, simulation))


__all__ = ["APART_DAYS", "CLOSING", "FIFTH", "FIRST", "HELD_DAYS", "LONG_DAYS", "NEWS", "QUIET", "QUIET_DAYS", "ROOM",
           "SETTLED", "STILL_DAYS", "UNSAID", "chapter", "closed", "concern_open", "ending", "known_over", "meant", "news",
           "next_chapter", "open_things", "tells", "told_of", "waits"]

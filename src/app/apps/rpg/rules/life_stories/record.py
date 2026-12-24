"""The life stories' record after a turn (docs/rpg/design/life-stories.md, section 4). Pure.

``kept_after`` reads what a turn has changed and gives the record as it is then: the hero's part noted, a story opened,
put aside or ended, the turning points kept with whether the hero knows of them, and a chapter when there is news.
Everything is read; nothing here moves a person, begins a plan or settles a trouble.

**What the hero has learned, or did, is told before it goes.** What they haven't heard of is kept as its first and its
latest for each thing it is about (Q-1006).
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.aspirations_book import WORDS
from app.apps.rpg.foundation.state.changes import ChangesSeen, StateChange
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import chapters as C
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import learning as L
from app.apps.rpg.rules.life_stories import opening, part

_WAITED = ("quiet", "stirred")  # the days it lay aside don't count: taken up again, it has a month to hear more
DID_MOST = 8  # the hero's other deeds for somebody, kept for the last chapter


class _After:
    """What is asked of the campaign once a turn, however many stories and events ask it."""

    def __init__(self, before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int
                 ) -> None:
        self.simulation, self.changes, self.day = simulation, changes, day
        self.scene = M.Scene(before, simulation, changes)
        self._heard: frozenset[str] | None = None

    @property
    def heard(self) -> frozenset[str]:
        if self._heard is None:
            from app.apps.rpg.rules.undertakings.need import known

            self._heard = frozenset(known(self.simulation))
        return self._heard

    def looked_at(self, event: Mapping[str, Any]) -> dict[str, Any]:
        """The event with what the hero knows of it by now."""
        out = dict(event)
        if not out.get("learned") and (how := L.learned(out, self.simulation, self.changes, self.heard)):
            out["learned"] = {"day": self.day, "how": how}
        if out.get("cause") and not out.get("cause_known") and L.cause_known(out, self.simulation):
            out["cause_known"] = True
        if out.get("kind") == E.OVER and out.get("by") and not out.get("by_known") and L.maker_known(out, self.simulation):
            out["by_known"] = True
        if not out.get("named") and L.named(out, self.simulation, self.heard):
            out["named"] = True
        if out.get("kind") == E.PLAN:  # what is known of a plan is kept: the game lets go of an ended one
            why = {"why"} if L.reason_known(out, self.simulation, self.heard) else set()
            knows = sorted({*_l(out.get("knows")), *why, *L.facts(self.simulation, _s(out.get("of")))})
            people = {*_l(out.get("known_who")), *L.people_known(out, self.simulation, self.heard)}
            out.update({**({"knows": knows} if knows else {}), **({"known_who": sorted(people)} if people else {})})
        elif out.get("plan") and (people := {*_l(out.get("known_who")),
                                             *L.people_known(out, self.simulation, self.heard)}):
            out["known_who"] = sorted(people)
        if out.get("left") and not out.get("left_known") and M.left_known(out, self.heard, self.simulation):
            out["left_known"] = True
        if out.get("learned") and not out.get("clear") and M.clear(out, self.heard):
            out["clear"] = True
        return out


def _key(event: Mapping[str, Any]) -> tuple[str, str]:
    kind = _s(event.get("kind"))
    return (kind if kind in (E.HOME, E.WORK, E.CELL, E.HOURS) else ""), _s(event.get("of"))


def _thinned(events: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Of each thing the hero can't tell of yet, how it began and where it stands."""
    out = [dict(event) for event in events]
    for key in dict.fromkeys(_key(event) for event in out if not C.tells(event)):
        rows = [event for event in out if not C.tells(event) and _key(event) == key]
        between = [row for row in rows[1:-1] if not row.get("promised")]
        out = [event for event in out if not any(event is one for one in between)]
    unheard = [event for event in out if not C.tells(event) and not event.get("promised")]
    gone = {event["id"] for event in unheard[:-B.UNHEARD_MOST]}
    return [event for event in out if event["id"] not in gone]


def _part(event: Mapping[str, Any]) -> list[dict[str, Any]]:
    if event.get("kind") == E.FOLD:
        return [dict(_d(one)) for one in _l(event.get("parts"))]
    hero = _d(event.get("hero"))
    return [{**{key: event[key] for key in (
        "kind", "of", "how", "what", "about", "who", "sum", "by", "to", "ids", "knows", "known_who", "named", "means", "left",
        "left_known", "clear", "with", "need", "trouble", "reason", "plan", "n", "by_known")
        if event.get(key)},
             **({"hero": dict(hero)} if hero else {}),
             **({"cause": dict(_d(event["cause"])), "cause_known": True} if event.get("cause") and event.get("cause_known")
                and (hero.get("caused") or event.get("kind") == E.OVER and event.get("what") == "quarrel") else {})}]


def _where_they_are(events: Sequence[Mapping[str, Any]], npc_id: str) -> set[str]:
    """The latest word of the person's own home, cell and death, by id: what may end the story is asked of them."""
    return set({event["kind"]: event["id"] for event in events
                if event.get("kind") in (E.HOME, E.CELL, E.DEATH) and _s(event.get("of")) == npc_id}.values())


def folded(events: Sequence[Mapping[str, Any]], story_id: str, npc_id: str = "") -> list[dict[str, Any]]:
    """With more than the latest few the hero has learned, the older ones as one entry: what each was and how it came
    out, what the hero did in it, any cause that names them and who made a peace. Where the person lives, whether they
    are held and that they are dead stay as they are: a story ends by them."""
    learned = [event for event in events if C.tells(event)]
    fold = [event for event in learned if event.get("kind") == E.FOLD]
    single = [event for event in learned if event.get("kind") != E.FOLD]
    whole = _where_they_are(single, npc_id)
    old = [event for event in single[:-B.UNTOLD_ASIDE] if event["id"] not in whole]
    if not old and len(fold) < 2:
        return [dict(event) for event in events]
    rows = sorted([*fold, *old], key=lambda row: int(row.get("day") or 0))
    last = rows[-1]
    entry = {"id": f"{E.FOLD}:{story_id}", "kind": E.FOLD, "how": "", "of": story_id, "day": last.get("day"),
             "who": list(dict.fromkeys(one for row in rows for one in _l(row.get("who")))),
             "ids": list(dict.fromkeys(one for row in rows for one in _l(row.get("ids")))), "cause": {}, "hero": {},
             "parts": [one for row in rows for one in _part(row)], "learned": dict(last["learned"]), "clear": True}
    gone = {row["id"] for row in rows}  # several folds become one: those of one story share an id, not their parts
    return [entry, *(dict(event) for event in events if event["id"] not in gone)]


def _told_before(story: Mapping[str, Any], kind: str, how: str, of: str, since: int) -> bool:
    """Whether the story has it already, told or not. A death is one, however it is dated."""
    chapters = [event for row in [*_l(story.get("chapters")), _d(story.get("last"))] for event in _l(_d(row).get("told"))]
    parts = [one for event in _l(story.get("events")) for one in _l(event.get("parts"))]
    return any(event.get("kind") == kind and event.get("how") == how and event.get("of") == of
               and (kind == E.DEATH or "day" not in event or int(event.get("day") or 0) == since)
               for event in [*_l(story.get("events")), *chapters, *parts])


def _seen(story: Mapping[str, Any], kind: str, how: str, after: _After) -> str:
    """What something the hero saw of the person, coming back, is to the story."""
    if kind == E.WORK:  # that they have work of their own now is the end of a wish for it, and of nothing else
        concern = _d(story.get("concern"))
        ends = concern.get("what") in ("own_place", "better_work") and not C.concern_open(story, after.simulation)
        return M.ENDS if ends else ""
    return M.OUT if (kind, how) == (E.CELL, "out") else M.GONE if kind in (E.HOME, E.CELL, E.DEATH) else ""


def _come_back(story: Mapping[str, Any], after: _After) -> list[dict[str, Any]]:
    """What the hero saw of the person coming back that the story has let go: learned that day, as what they were told
    and no more."""
    out = []
    for change in after.changes:
        for row in change.seen if isinstance(change, ChangesSeen) else ():
            kind, how = L.SEEN_AS.get(_s(row.get("what")), ("", ""))
            npc, since = _s(row.get("npc_id")), int(row.get("since") or 0)
            if npc == _s(story.get("npc_id")) and (means := _seen(story, kind, how, after)) \
                    and not _told_before(story, kind, how, npc, since):
                out.append({**E.event(kind, npc, how, since, [npc], [], {}), "means": means, "clear": True,
                            "learned": {"day": after.day, "how": L.SAW}})
    return out


def _with(kept: Sequence[Mapping[str, Any]], events: Sequence[Mapping[str, Any]], told: Collection[str]
          ) -> list[dict[str, Any]]:
    """The turn's events after those the story keeps, each once. The hero's coin toward one thing on one day is one
    event with all of it; what they put in after a chapter has told that day's is another."""
    out = [dict(event) for event in kept]
    for event in events:
        event = dict(event)
        if event.get("kind") == E.COIN:
            first, n = event["id"], 2
            while event["id"] in told:
                event["id"], n = f"{first}:{n}", n + 1
        same = next((one for one in out if one["id"] == event["id"]), None)
        if same is None and event["id"] not in told:
            out.append(event)
        elif same is not None and event.get("kind") == E.COIN:
            coins = int(same.get("sum") or 0) + int(event.get("sum") or 0)
            same.update(sum=coins, hero={**_d(same.get("hero")), "coins": coins})
    return out


def _followed_on(story: Mapping[str, Any], events: Sequence[Mapping[str, Any]], after: _After, *, waiting: bool
                 ) -> dict[str, Any]:
    """A story, open, aside or over, with the turn's events that are its own, within its limits, and with what it is
    about now."""
    story, own = M.followed(story, events, after.scene)
    told = {_s(event.get("id")) for row in [*_l(story.get("chapters")), _d(story.get("last"))]
            for event in _l(_d(row).get("told"))}
    kept = [after.looked_at(event) for event in _with(_l(story.get("events")), own, told)]
    kept = _thinned([*kept, *_come_back({**story, "events": kept}, after)])
    if waiting:
        kept = folded(kept, _s(story.get("id")), _s(story.get("npc_id")))
    out = {**story, "events": kept}
    if len(_l(story.get("chapters"))) >= B.CHAPTERS_MOST - 1 and (own or M.under_way(story, after.simulation)):
        out["stirred"] = after.day
    return out


def _did(story: Mapping[str, Any], did: Sequence[tuple[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """The story with what the hero has just done for the person, or against them, that no turning point of it tells:
    the last chapter does (Q-1022)."""
    rows = {_s(one.get("id")): dict(one) for one in _l(story.get("did"))}
    for whose, row in did:
        about = set(_l(row.get("ids"))) & set(_l(story.get("ids")))
        if whose != _s(story.get("npc_id")) or about and row.get("move") not in (*WORDS, *opening.SIDING):
            continue
        coins = int(_d(rows.get(row["id"])).get("coins") or 0) + int(row.get("coins") or 0)
        rows[row["id"]] = {**row, **({"coins": coins} if coins else {})}
    return {**story, "did": list(rows.values())[-DID_MOST:]} if rows else dict(story)


def _looked_back(row: Mapping[str, Any], events: Sequence[Mapping[str, Any]], after: _After) -> dict[str, Any]:
    """One that is over: only whether the hero has learned something new about it, and the latest they haven't."""
    out = _followed_on(row, events, after, waiting=True)
    if any(C.news(event) for event in out["events"]):
        out["again"] = True
    unheard = [event["id"] for event in out["events"] if not C.tells(event)][:-B.UNHEARD_OVER]
    return {**out, "events": [event for event in out["events"] if event["id"] not in unheard]}


def _over(story: Mapping[str, Any], day: int, end: str) -> dict[str, Any]:
    """A story as it is kept once it is over. The chapters before the last go when the last is written, which may be a
    turn or two later (``earlier``)."""
    chapters = _l(story.get("chapters"))
    waits = bool(chapters) and not _s(_d(chapters[-1]).get("text"))
    return {**{key: story[key] for key in ("id", "npc_id", "since", "opened", "concern", "ids", "goal", "events")},
            **({"did": _l(story["did"])} if story.get("did") else {}),
            "wording": _l(story.get("wording"))[-1:], "day": day, "end": end, "chapters_told": len(chapters),
            "sides": part.sided(story),
            "last": dict(chapters[-1]) if chapters else {}, **({"closed": True} if end == C.ROOM else {}),
            **({"earlier": [dict(row) for row in chapters[:-1]]} if waits and chapters[:-1] else {})}


def _unread(story: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What one that is over knows and no text has told yet: the events of its unwritten chapters, then the rest."""
    rows = [_d(row) for row in (*_l(story.get("earlier")), story.get("last"))]
    return [dict(event) for row in (*rows, story) for event in _l(row.get("events"))]


def _with_over(over: Sequence[Mapping[str, Any]], row: Mapping[str, Any], simulation: Mapping[str, Any]
               ) -> list[dict[str, Any]]:
    """The oldest goes, but never one whose concern is still open: nothing else keeps that story from being told
    again."""
    rows = [dict(one) for one in over] + [dict(row)]
    while len(rows) > B.OVER_MOST:
        place = next((at for at, one in enumerate(rows) if one.get("closed") or not C.concern_open(one, simulation)), None)
        if place is None:
            break
        del rows[place]
    return rows


def _put_aside(book: dict[str, Any], simulation: Mapping[str, Any], day: int) -> None:
    """The open story, put aside. The one left longest makes room, and gets no last chapter for that."""
    if not book[B.OPEN]:
        return
    story = {**book[B.OPEN], "left": day}
    story["events"] = folded(story["events"], _s(story.get("id")), _s(story.get("npc_id")))
    book[B.OPEN], book[B.ASIDE] = {}, [*book[B.ASIDE], story]
    while len(book[B.ASIDE]) > B.ASIDE_MOST:
        oldest, *book[B.ASIDE] = book[B.ASIDE]
        book[B.OVER] = _with_over(book[B.OVER], _over(oldest, day, C.ROOM), simulation)


def _begin(book: dict[str, Any], after: _After, npc_id: str, events: Sequence[Mapping[str, Any]], *, by: str,
           ids: Collection[str] | None = None) -> bool:
    """Opens a story on somebody, or takes theirs up where it stood; False when there is nothing to open one on."""
    simulation, day = after.simulation, after.day
    left = next((row for row in book[B.ASIDE] if _s(row.get("npc_id")) == npc_id), None)
    if left is not None:
        # The quiet days it lay aside don't count: taken up again, it has a month to hear how things came out.
        story, end = C.next_chapter({key: value for key, value in left.items() if key not in _WAITED}, simulation, day)
        if end:  # it came to its end meanwhile: this is its last chapter, and the open one stays
            book[B.ASIDE] = [row for row in book[B.ASIDE] if row is not left]
            book[B.OVER] = _with_over(book[B.OVER], _over(story, day, end), simulation)
            return True
        _put_aside_but(book, simulation, day, left)
        return True
    if npc_id not in opening.may(simulation):
        return False
    about = opening.concern(simulation, npc_id, ids)
    if not about or not opening.allowed(book[B.OVER], npc_id, about["id"], day):
        return False
    _put_aside(book, simulation, day)
    story = opening.opened(simulation, npc_id, about, day, by=by, done=_l(book[B.DEEDS].get(npc_id)))
    past = [row for row in book[B.OVER] if _s(row.get("npc_id")) == npc_id and about["id"] in _l(row.get("ids"))]
    book[B.OVER] = [row for row in book[B.OVER] if not any(row is one for one in past)]
    # What those have noticed is the new one's, each once and the older folded as in any that waited, with this turn's
    # events, which they have taken in already.
    noticed: dict[str, dict[str, Any]] = {}
    unread = sorted((one for row in past for one in _unread(row) if one.get("means") != M.ENDS),  # it is open again
                    key=lambda one: int(one.get("day") or 0))
    folds = [event for event in unread if event.get("kind") == E.FOLD]
    for event in (one for one in unread if one.get("kind") != E.FOLD):
        if event["id"] not in noticed or event.get("learned") and not noticed[event["id"]].get("learned"):
            noticed[event["id"]] = event
    story["events"] = folded([*folds, *noticed.values()], _s(story.get("id")), npc_id)
    if past:
        story["before"] = [_s(row.get("id")) for row in past]
    taken = {event["id"] for row in past for event in _l(row.get("events"))}
    story = _followed_on(story, [event for event in events if event["id"] not in taken], after, waiting=False)
    told = [event for event in story["events"] if C.tells(event)]
    book[B.OPEN] = C.chapter(story, simulation, told, day, C.FIRST)
    return True


def _put_aside_but(book: dict[str, Any], simulation: Mapping[str, Any], day: int, story: Mapping[str, Any]) -> None:
    """The open story aside, and ``story`` taken up again in its place."""
    book[B.ASIDE] = [row for row in book[B.ASIDE] if row is not story]
    _put_aside(book, simulation, day)
    book[B.OPEN] = {key: value for key, value in story.items() if key not in ("left", *_WAITED)}


def kept_after(raw: Any, before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange], *,
               day: int, follow: str = "", stop: bool = False, opens: bool = True) -> dict[str, Any]:
    """The record as it is once a turn is done. ``follow`` is whom the player has chosen to follow, ``stop`` that they
    follow nobody, and ``opens`` whether a story may open at all."""
    book, now = B.part_of(raw), _After(before, after, changes, day)
    rows = [*B.stories(book), *book[B.OVER]]
    did = opening.deeds(before, after, changes, day)
    events = E.made(before, after, changes, {one for row in rows for one in M.people(row, before)}) \
        if rows or did or follow else []
    if book[B.OPEN]:
        waiting = C.waits(after, _s(book[B.OPEN]["npc_id"])) if book[B.OPEN]["events"] or events else False
        book[B.OPEN] = _did(_followed_on(book[B.OPEN], events, now, waiting=waiting), did)
    book[B.ASIDE] = [_did(_followed_on(row, events, now, waiting=True), did) for row in book[B.ASIDE]]
    book[B.OVER] = [_looked_back(row, events, now) for row in book[B.OVER]]
    if did:
        book[B.DEEDS] = opening.noted(book[B.DEEDS], did)
    if stop:
        _put_aside(book, after, day)
    if opens and follow and _s(book[B.OPEN].get("npc_id")) != follow:
        _begin(book, now, follow, events, by="follow")
    elif opens and not book[B.OPEN] and not stop:
        for npc_id, row in reversed(did):  # the one they did something for or against last
            if row["side"] and _begin(book, now, npc_id, events, by="deed", ids=set(row["ids"])):
                break
    if book[B.OPEN] and int(book[B.OPEN]["chapters"][-1]["day"]) != day:
        story, end = C.next_chapter(book[B.OPEN], after, day)
        book[B.OPEN] = {} if end else story
        if end:
            book[B.OVER] = _with_over(book[B.OVER], _over(story, day, end), after)
    return book


__all__ = ["folded", "kept_after"]

"""How the hero learns what happened to somebody (docs/rpg/design/life-stories.md, section 4; Q-998). Pure.

**An event is known only when something in the game has told the hero of that event**, and this reads the ways there
are; it adds none. ``learned`` says how the hero came to know one by the end of a turn, or "". ``way`` sorts one the
hero hasn't: ``waiting`` for them to come back, one they ``could`` have heard of, or with no way at all (``none``).
``cause_known`` is whether they know what lies behind it, which knowing the thing itself never says.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ChangesSeen, StateChange
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.foundation.state.social_book import heard_by

DID, CARD, HEARD, SAW, TOLD, NOTICED = "did", "card", "heard", "saw", "told", "noticed"
SEEN_AS = {"own_place": (E.WORK, "stall"), "other_work": (E.WORK, "hand"), "gone": (E.DEATH, "died"),
           "moved": (E.HOME, "moved")}
WAITING, COULD, NONE = "waiting", "could", "none"


def facts(simulation: Mapping[str, Any], undertaking_id: str) -> list[str]:
    """Which facts of a plan the hero has, by name."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return sorted({_s(fact.get("fact")) for fact in known_facts(simulation, undertaking_id)})


def named(event: Mapping[str, Any], after: Mapping[str, Any], heard: frozenset[str]) -> bool:
    """Whether the hero knows which trouble or wish it is about, or what a plan was: how something ended doesn't say."""
    kind, of = _s(event.get("kind")), _s(event.get("of"))
    if kind in (E.NEW, E.OVER, E.COIN):
        return of in heard or _d(event.get("hero")).get("caused") == "answered"
    if kind == E.HOURS:  # a shut counter doesn't say what it is shut for
        return _s(event.get("trouble")) in heard
    if kind == E.WISH:
        from app.apps.rpg.rules.aspirations.view import told_row

        return _s(told_row(after, _s((_l(event.get("who")) or [""])[0])).get("aspiration")) == of
    return True


def reason_known(event: Mapping[str, Any], after: Mapping[str, Any], heard: frozenset[str]) -> bool:
    """Whether the hero knows what a plan was for without having found it out: they had a hand in it and know the
    trouble it answered, or they know what it was and the wish it was for."""
    from app.apps.rpg.rules.aspirations.view import told_row

    ids = {one for one in _l(event.get("ids")) if one}
    if _d(event.get("hero")).get("sides") and ids & heard:
        return True
    wish = _s(told_row(after, _s((_l(event.get("who")) or [""])[0])).get("aspiration"))
    return wish in ids and (bool(_d(event.get("hero")).get("sides")) or "what" in facts(after, _s(event.get("of"))))


def people_known(event: Mapping[str, Any], after: Mapping[str, Any], heard: frozenset[str]) -> list[str]:
    """Of those a plan was about, whom the hero knows of: those they learned are in it, and whose trouble they know it
    answers."""
    from app.apps.rpg.rules.undertakings.finding import known_facts
    from app.apps.rpg.rules.undertakings.troubles import troubles

    uid = _s(event.get("plan") or event.get("of"))
    found = {_s(row.get("value")) for row in known_facts(after, uid) if _s(row.get("fact")) == "who"}
    if "why" in facts(after, uid):
        found |= {_s(row.get("who")) for key, row in troubles(after).items() if key in _l(event.get("ids")) and key in heard}
    return [one for one in _l(event.get("who")) if one in found]


def _through(event: Mapping[str, Any], after: Mapping[str, Any], undertaking_id: str) -> bool:
    """Whether the plan that ended somebody's trouble, or brought their wish, says so to the hero: they know what it was
    for, or that it was theirs."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    rows = known_facts(after, undertaking_id)
    whose = _s((_l(event.get("who")) or [""])[0])
    return any(_s(row.get("fact")) == "why" or _s(row.get("fact")) == "who" and _s(row.get("value")) == whose
               for row in rows)


def _records(simulation: Mapping[str, Any]) -> Mapping[str, Any]:
    from app.apps.rpg.foundation.state.word_book import records

    return records(simulation)


def _word_of(simulation: Mapping[str, Any], npc_id: str, acts: Sequence[str], start: str, day: int) -> bool:
    """Whether word of this has reached the hero: a death, or somebody taken up by the law."""
    from app.apps.rpg.foundation.state import word_book as W

    for word_id, row in W.words(simulation).items():
        if npc_id in _l(row.get("subjects")) and (_s(row.get("act")) in acts or word_id.startswith(start)) \
                and int(row.get("day") or day) >= day and W.heard(simulation, word_id):
            return True
    return False


def _said_over(simulation: Mapping[str, Any], event: Mapping[str, Any]) -> bool:
    """Whether whose trouble it was has told the hero that it is behind them (``undertakings/confiding``). A quarrel is
    behind two: either says it, of whichever side's was on record."""
    from app.apps.rpg.foundation.state import social_book as B
    from app.apps.rpg.rules.social import telling
    from app.apps.rpg.rules.undertakings.troubles import between

    if telling.OVER in said_of(simulation, _s(event.get("of"))):
        return True
    if event.get("what") != "quarrel" or not event.get("about"):
        return False
    of = {_s(row.get("id")) for row in between(simulation, B.key(_s(_l(event.get("who"))[0]), _s(event["about"])))}
    return any(row.get("what") == telling.OVER and _s(row.get("about")) in of
               and int(row.get("day") or 0) >= int(event.get("day") or 0) for row in heard_by(simulation, B.HERO))


def maker_known(event: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether the hero knows who made the peace that ended a quarrel (``by``): one of the two has told them that it is
    over, or they know that person had a part in the plan for it."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    if _said_over(after, event):
        return True
    return any(_s(row.get("fact")) == "who" and _s(row.get("value")) == event.get("by")
               for row in known_facts(after, _s(_d(event.get("cause")).get("id"))))


def said_of(simulation: Mapping[str, Any], trouble_id: str) -> set[str]:
    """What the hero has heard said of a trouble: that they have it, that it is over."""
    from app.apps.rpg.foundation.state import social_book as B

    return {_s(row.get("what")) for row in heard_by(simulation, B.HERO) if _s(row.get("about")) == trouble_id}


def _shown(event: Mapping[str, Any], changes: Sequence[StateChange]) -> bool:
    """Whether coming back showed this very event: the work they do now, a death, or that they left this town."""
    for change in changes:
        if not isinstance(change, ChangesSeen):
            continue
        for row in change.seen:
            kind, how = SEEN_AS.get(_s(row.get("what")), ("", ""))
            if _s(row.get("npc_id")) != event.get("of") or kind != event.get("kind") or how != event.get("how"):
                continue
            if kind == E.DEATH or int(row.get("since") or 0) == event.get("day"):
                return True
    return False


def _noticed(event: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether the hero has spoken with them since this very change, having known them before it. The game keeps the
    last few, and only those say whether there was anything to notice."""
    from app.apps.rpg.foundation.state import character_book as B

    part, of = _d(_sections.characters_of(after)), _s(event.get("of"))
    row, noticed = _d(_d(part.get(B.CHANGED)).get(of)), _d(_d(part.get(B.NOTICED)).get(of))
    if not noticed or int(noticed.get("day") or 0) < int(event.get("day") or 0):
        return False
    since = int(row.get("times") or 0) - int(noticed.get("times") or 0)  # how often they have changed after that
    for place, one in enumerate(_d(one) for one in _l(row.get("last"))):
        if (one.get("what"), one.get("day")) == (event.get("how"), event.get("day")) \
                and all((one.get(key) or "") == (event.get(key) or "") for key in ("was", "now")):
            return place >= since and one.get("spoken") is True
    return False


def _wish_learned(event: Mapping[str, Any], after: Mapping[str, Any]) -> str:
    """A turn of a wish: the person told of it, the hero had a hand in it, or they know the plan it came from. A step
    of one the hero doesn't know of is never learned."""
    from app.apps.rpg.rules.aspirations.view import told_row

    told = told_row(after, _s((_l(event.get("who")) or [""])[0]))
    knows, n = _s(told.get("aspiration")) == event.get("of"), int(event.get("n") or 0)
    if event.get("how") == "held_up":
        from app.apps.rpg.rules.undertakings.need import known

        knows = knows and _s(event.get("trouble")) in known(after)  # what it waits for is said with it
    if knows and (event.get("how") == "changed" or n and int(told.get("step") or 0) >= n):
        return TOLD
    if knows and _d(event.get("hero")).get("sides"):
        return DID
    cause = _d(event.get("cause"))
    plan = _s(event.get("plan")) or (_s(cause.get("id")) if cause.get("kind") == causes.PLAN else "")
    ends = event.get("how") in E.WISH_ENDS or event.get("how") == "set_aside"
    return CARD if plan and (knows or ends) and _through(event, after, plan) else ""


def _stands_at(event: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether the hero is where a counter shuts early now, and its keeper lives by their own day: its hours are there to
    see. Of one who travels with the hero, or is held somewhere, nobody sees it."""
    from app.apps.rpg.rules.economy.early import closing
    from app.apps.rpg.rules.routines import clock, days_of, hero_location, step_at, whereabouts, with_hero

    of = _s(event.get("of"))
    row = _d(closing(after).get(of))
    if not row or row["trouble"] != event.get("trouble") or row["place"] != hero_location(after) or of in with_hero(after):
        return False
    now, at = step_at(days_of(after).get(of) or [], clock(after)), whereabouts(after, clock(after)).get(of)
    return at is not None and at.activity == _s(now.get("activity"))


def learned(event: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange] = (),
            heard: frozenset[str] | None = None) -> str:
    """How the hero knows of it by now, or "". ``heard`` are the troubles they know of, when the caller has them."""
    kind, of, cause = _s(event.get("kind")), _s(event.get("of")), _d(event.get("cause"))
    if kind == E.WISH:
        return _wish_learned(event, after)
    if kind in (E.LOAN, E.COIN, E.PEACE) or _d(event.get("hero")).get("caused") in (
            "turned", "answered", "stopped", "absent", "there"):
        return DID
    if kind == E.PLAN:
        return CARD if facts(after, of) or _d(event.get("hero")).get("sides") else ""
    if kind == E.OVER and _said_over(after, event):
        return TOLD
    if kind == E.OVER and cause.get("kind") == causes.PLAN:
        return CARD if _through(event, after, _s(cause.get("id"))) else ""
    if kind == E.NEW:
        if event.get("about") == E.HERO and _d(event.get("hero")).get("sides"):
            return DID
        from app.apps.rpg.rules.undertakings.need import known

        return HEARD if of in (known(after) if heard is None else heard) else ""
    if kind in (E.HOME, E.WORK, E.DEATH) and _shown(event, changes):
        return SAW
    if kind == E.DEATH and f"death:{of}" in _records(after):
        return SAW  # a death the hero had a hand in, or stood by at
    if kind == E.DEATH and _word_of(after, of, ("died", "finished"), "death:", int(event.get("day") or 0)):
        return HEARD
    if kind == E.CELL and event.get("how") == "in" and _word_of(after, of, (), "crime:held:", int(event.get("day") or 0)):
        return HEARD
    if kind == E.CHARACTER:
        return NOTICED if _noticed(event, after) else ""
    if kind == E.HOURS:
        return SAW if _stands_at(event, after) else ""
    return ""


def way(event: Mapping[str, Any]) -> str:
    """For one the hero hasn't learned: how they may yet, or that nothing in the game would tell them."""
    kind, cause = _s(event.get("kind")), _d(event.get("cause"))
    if event.get("learned"):
        return "learned"
    if kind in (E.HOME, E.DEATH) or kind == E.WORK and event.get("how") in ("stall", "hand"):
        return WAITING
    if kind in (E.PLAN, E.NEW, E.OVER, E.CHARACTER, E.HOURS) or kind == E.CELL and event.get("how") == "in":
        return COULD
    if kind == E.WISH and (event.get("n") or event.get("how") == "changed" or cause.get("kind") == causes.PLAN):
        return COULD
    return NONE


def cause_known(event: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether the hero knows what brought it about: their own coin, a plan they know of, or an earlier
    trouble they know of. The road is said with the trouble it brought, or the end it brought, by whoever tells of it, and
    who made the peace by whoever tells that the quarrel is over."""
    cause = _d(event.get("cause"))
    if cause.get("kind") in (causes.GIFT, causes.LOAN, causes.PEACE):
        return bool(_d(event.get("hero")).get("caused"))
    if cause.get("kind") == causes.ROAD:
        from app.apps.rpg.rules.social.telling import OVER

        said = said_of(after, _s(event.get("of")))
        return OVER in said if event.get("kind") == E.OVER else bool(said - {OVER})
    if cause.get("kind") == causes.TROUBLE:
        from app.apps.rpg.rules.undertakings.need import known

        return _s(cause.get("id")) in known(after)
    if event.get("kind") == E.OVER and event.get("what") == "quarrel" and cause.get("kind") in (
            causes.PLAN, causes.MEETING) and _said_over(after, event):
        return True
    return cause.get("kind") == causes.PLAN and bool(facts(after, _s(cause.get("id"))))


__all__ = ["CARD", "COULD", "DID", "HEARD", "NONE", "NOTICED", "SAW", "TOLD", "WAITING", "cause_known", "facts",
           "learned", "maker_known", "named", "people_known", "reason_known", "said_of", "way"]

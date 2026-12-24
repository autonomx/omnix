"""What people tell each other (docs/rpg/design/social-life.md, section 6). Pure.

**Public events keep travelling as word does; private things pass from person to person** (``told``), one at a
meeting: someone's open trouble, a step of a plan someone saw done, a quarrel (those two have fallen out), and what
somebody told them. Kept in ``social.heard`` as rows ``{"id", "about", "what", "subject", "from", "first", "sure",
"day", "knows"}``: the truth stays with what it is ``about``; the row is only who knows what of it.

- **Who tells whom:** someone friendly or closer (1), or anyone at all when the teller's candour is 4 or more; a
  cautious teller (4 or more) waits for a friend (2).
- **What is never told:** an author's written knowledge and secrets (nothing here reads them); what the hero confided;
  what would harm the teller, their kin or a close friend; anything about a child. An author's trouble carries its
  ``shares``: ``freely`` is told as any is, ``when_trusted`` only to a friend, ``for_price`` and ``never`` to nobody;
  without one a trouble is ``when_trusted``, or ``freely`` from a candour of 4 or more.
- **It weakens on the way:** what one saw, the next was told, and from the third on "they say"; each time after the
  first a detail may drop out of ``knows`` (the hour, then the place, then the name). It never turns untrue by itself.
- **It ends** (``forgotten``): after ``KEPT_DAYS``, or once the matter is settled or no longer on record. The hero keeps
  a trouble that has settled for as many days, since whose it was may yet say it is over (``undertakings/confiding``):
  that two have fallen out as well, by their quarrel and not by how warm they are to each other. With no room,
  what goes first is a settled matter, then the oldest ``they_say``, the oldest ``told``, then ``saw``; never one about
  a plan under way, an unsolved crime or an open trouble while anything else can go, and if all are such the new one
  isn't taken in.

The hero hears them too, overheard in ambient talk (``statement``, social-life.md, section 8). What reads it: the
person's card (``rules/social/view.py``), the watch (``leads``, where "they say" is never evidence and only says whom to ask next).
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import PrivateHeard, StateChange
from app.apps.rpg.foundation.state.quest_layers import ASKED
from app.apps.rpg.rules.social import ties

KEPT_DAYS = 30
DETAILS = ("hour", "place", "name")  # the order they drop out in
CANDID = 4
CAUTIOUS = 4
WEAKER = {"saw": "told", "told": "they_say", "they_say": "they_say"}
EVICT = {"they_say": 1, "told": 2, "saw": 3}
OVER = "over"  # what a hero's row is, told by whose trouble it was that it is behind them; gone the next day


def heard_by(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    part = _d(_sections.social_of(simulation))
    rows = _l(part.get(B.HERO_HEARD)) if npc_id == B.HERO else _l(_d(part.get(B.HEARD)).get(npc_id))
    return [_d(row) for row in rows]


def _character(simulation: Mapping[str, Any], npc_id: str) -> Any:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id)


def tells_to(simulation: Mapping[str, Any], teller: str, listener: str) -> int:
    """How freely ``teller`` would tell ``listener`` anything: 0 nothing, 1 what anyone may hear, 2 what a friend may."""
    character = _character(simulation, teller)
    warm = ties.warmth(simulation, teller, listener)
    if warm >= 2:
        return 2
    if character.trait("caution") >= CAUTIOUS:
        return 0
    return 1 if warm >= 1 or character.trait("candour") >= CANDID else 0


# -- what each knows worth telling -----------------------------------------------------------------------------------

def shares(simulation: Mapping[str, Any], trouble: Mapping[str, Any], owner: str) -> int:
    """How close a listener a trouble needs: 1 freely, 2 a friend, 3 nobody."""
    written = _s(_d(trouble.get("cause")).get("shares")) or _s(trouble.get("shares"))
    if written:
        return {"freely": 1, "when_trusted": 2}.get(written, 3)
    return 1 if _character(simulation, owner).trait("candour") >= CANDID else 2


def _harms(simulation: Mapping[str, Any], teller: str, subject: str) -> bool:
    """Telling it would harm the teller, their kin or a close friend."""
    return subject == teller or subject in K.close_kin(simulation, teller) or ties.warmth(simulation, teller,
                                                                                          subject) >= 3


def _own(simulation: Mapping[str, Any], teller: str, day: int) -> list[dict[str, Any]]:
    """What ``teller`` knows first-hand: their own open troubles, a quarrel they are in, a step they saw done."""
    from app.apps.rpg.rules.undertakings.steps import live
    from app.apps.rpg.rules.undertakings.troubles import open_of

    found = []
    for row in open_of(simulation, teller):
        about = _s(row.get("about"))
        if row.get("kind") == "quarrel" and about and about != B.HERO:
            found.append({"about": B.key(teller, about), "what": "fallen_out", "subject": about, "need": 2,
                          "knows": ["name"], "sure": "saw"})
        elif about != B.HERO:
            found.append({"about": _s(row.get("id")), "what": _s(row.get("kind")), "subject": teller, "with": about,
                          "need": shares(simulation, row, teller), "knows": ["name"], "sure": "saw", "own": True})
    for undertaking_id, row in live(simulation).items():
        if any(_s(_d(member).get("npc_id")) == teller for member in _l(row.get("members"))):
            continue  # a plan of their own is not theirs to tell
        for step in map(_d, _l(row.get("steps"))):
            if teller in map(_s, _l(step.get("seen_by"))) and _s(step.get("who")):
                found.append({"about": f"{undertaking_id}:{_s(step.get('step'))}", "what": "seen",
                              "subject": _s(step.get("who")), "need": 1, "knows": list(DETAILS), "sure": "saw",
                              "place": _s(step.get("at")), "hour": int(step.get("from") or 0)})
    from app.apps.rpg.rules.quest.minding import words

    return found + words(simulation, teller)


def _passed_on(simulation: Mapping[str, Any], teller: str, day: int) -> list[dict[str, Any]]:
    return [{**row, "need": 2 if _s(row.get("what")) not in ("seen", "fallen_out") else 1} for row in
            heard_by(simulation, teller) if day - int(row.get("day") or 0) < KEPT_DAYS]


def _weakened(row: Mapping[str, Any], teller: str, key: str) -> dict[str, Any]:
    sure = _s(row.get("sure"))
    knows = [detail for detail in DETAILS if detail in _l(row.get("knows"))]
    if sure != "saw" and knows and stable_sub_index(f"social:drop:{key}") % 2 == 0:
        knows = knows[1:]
    return {"sure": WEAKER.get(sure, "they_say"), "knows": knows, "from": teller,
            "first": _s(row.get("first")) or teller}


def involved(record: Mapping[str, Any], item: Mapping[str, Any]) -> set[str]:
    """Whose matter a thing known is: its subject, the other in it, both sides of a quarrel, the one a trouble is
    against (read from the trouble in ``record``, so a second telling keeps them out of it too)."""
    about = _s(item.get("about"))
    found = {_s(item.get("subject")), _s(item.get("with"))}
    if _s(item.get("what")) == "fallen_out":
        found |= set(about.partition("|")[::2])
    trouble = _d(record.get(about))
    found |= {_s(trouble.get("who")), _s(trouble.get("about"))}
    return found - {""}


def worth(simulation: Mapping[str, Any], teller: str, listener: str, day: int) -> list[dict[str, Any]]:
    """What ``teller`` would tell ``listener`` now, best first: never about the listener, a child, or anyone telling it
    would harm; never more than the teller's openness allows; nothing the listener already has as surely."""
    from app.apps.rpg.rules.undertakings.troubles import troubles

    openness = tells_to(simulation, teller, listener)
    if not openness or listener in K.minors(simulation) or teller in K.minors(simulation):
        return []
    have = {(_s(row.get("about")), _s(row.get("what"))): _s(row.get("sure")) for row in heard_by(simulation, listener)}
    minors = K.minors(simulation)
    record = troubles(simulation)
    out = []
    for item in [*_own(simulation, teller, day), *_passed_on(simulation, teller, day)]:
        subject = _s(item.get("subject"))
        if listener in involved(record, item) or subject in minors or item["need"] > openness:
            continue
        if not item.get("own") and _harms(simulation, teller, subject):
            continue
        mark = (_s(item.get("about")), _s(item.get("what")))
        if mark in have:
            continue
        out.append(item)
    return sorted(out, key=lambda item: (EVICT.get(_s(item.get("sure")), 3) * -1, -int(item.get("day") or day),
                                         _s(item.get("about"))))


# -- one thing told --------------------------------------------------------------------------------------------------

def _open_matter(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """About a plan under way, an unsolved crime or an open trouble."""
    from app.apps.rpg.rules.crime.others import acts
    from app.apps.rpg.rules.undertakings.steps import live
    from app.apps.rpg.rules.undertakings.troubles import troubles

    about = _s(row.get("about"))
    if about.startswith("undertaking:"):
        return ":".join(about.split(":")[:3]) in live(simulation)
    if about.startswith("act:"):
        return _s(_d(acts(simulation).get(about)).get("state")) not in ("closed", "")
    trouble = troubles(simulation).get(about)
    return bool(trouble) and _s(_d(trouble).get("state")) == "open"


def settled(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """The matter is settled or no longer on record."""
    from app.apps.rpg.rules.crime.others import acts
    from app.apps.rpg.rules.undertakings.steps import live
    from app.apps.rpg.rules.undertakings.troubles import troubles

    about, what = _s(row.get("about")), _s(row.get("what"))
    if what == "fallen_out":
        one, _, other = about.partition("|")
        return ties.warmth(simulation, one, other) > -2 and ties.warmth(simulation, other, one) > -2
    if about.startswith("undertaking:"):
        return ":".join(about.split(":")[:3]) not in live(simulation)
    if about.startswith(ASKED):  # the hero asking a question somebody minds (deep-quests.md, 2)
        from app.apps.rpg.rules.quest.minding import word_stands

        return not word_stands(simulation, about)
    if about.startswith("act:"):
        return _s(_d(acts(simulation).get(about)).get("state")) in ("closed", "")
    trouble = troubles(simulation).get(about)
    return not trouble or _s(_d(trouble).get("state")) != "open"


def _room(simulation: Mapping[str, Any], listener: str, new_id: str) -> tuple[bool, list[str]]:
    """(room, what goes to make it)."""
    mine = [row for row in heard_by(simulation, listener) if _s(row.get("id")) != new_id]
    most = B.HERO_HEARD_MOST if listener == B.HERO else B.HEARD_MOST
    total = sum(len(_l(rows)) for rows in _d(_d(_sections.social_of(simulation)).get(B.HEARD)).values())
    if len(mine) < most and (listener == B.HERO or total < B.ALL_HEARD_MOST):
        return True, []
    if not mine:
        return False, []  # the world is full and this listener has nothing to give up
    order = sorted(mine, key=lambda row: (not settled(simulation, row), EVICT.get(_s(row.get("sure")), 3),
                                          int(row.get("day") or 0), _s(row.get("id"))))
    free = [row for row in order if settled(simulation, row) or not _open_matter(simulation, row)]
    if not free:
        return False, []
    return True, [_s(free[0].get("id"))]


def room_for_hero(simulation: Mapping[str, Any], row_id: str) -> bool:
    """Whether the hero would keep a private thing they overheard."""
    return _room(simulation, B.HERO, row_id)[0]


def told(simulation: Mapping[str, Any], teller: str, listener: str, day: int, key: str) -> list[StateChange]:
    """The one thing ``teller`` tells ``listener`` at a meeting, or nothing."""
    items = worth(simulation, teller, listener, day)
    return heard(simulation, teller, listener, items[0], day, key) if items else []


def heard(simulation: Mapping[str, Any], teller: str, listener: str, item: Mapping[str, Any], day: int, key: str, *,
          overheard: bool = False, in_full: bool = False) -> list[StateChange]:
    """``listener`` comes to know ``item`` from ``teller``, one step weaker (told, or overheard by the hero), or
    nothing when they keep no room for it. ``in_full``: overheard from hiding, as surely as the teller has it."""
    row_id = f"heard:{item['about']}:{item['what']}"
    ok, dropped = _room(simulation, listener, row_id)
    if not ok:
        return []
    weakened = _weakened(item, teller, key)
    if in_full:
        weakened = {**weakened, "sure": _s(item.get("sure")) or weakened["sure"],
                    "knows": [detail for detail in DETAILS if detail in _l(item.get("knows"))]}
    if item.get("own"):
        weakened["first"] = teller
    heard = {"id": row_id, "about": item["about"], "what": item["what"], "subject": item.get("subject", ""),
             **weakened, "day": day, **({"overheard": True} if overheard else {})}
    return [PrivateHeard(npc_id=listener, heard=heard, dropped=dropped, day=day)]


STATEMENTS = {"short": "{subject} is short of coin", "owes": "{subject} owes money",
              "wants_out": "{subject} wants out of their work", "wronged": "{subject} holds a wrong against someone"}


OWN_STATEMENTS = {"short": "I am short of coin", "owes": "I owe money", "wants_out": "I want out of my work",
                  "wronged": "someone has done me wrong"}


ROAD_BEHIND = ", now that the roads choke trade"  # life-stories.md, section 5: whoever tells of it can say why


def roads(simulation: Mapping[str, Any]) -> set[str]:
    """The troubles the road is behind."""
    from app.apps.rpg.rules.life_stories.road import brought
    from app.apps.rpg.rules.undertakings.troubles import troubles

    return {key for key, row in troubles(simulation).items() if brought(row)}


def statement(item: Mapping[str, Any], names: Mapping[str, str], by: str = "",
              roads: Collection[str] = frozenset()) -> str:
    """What a private thing is, as one person says it to another: '' for what isn't said aloud this way (a step of a
    plan, which is undertakings' talk) or when the name has dropped out of what is known. Their own, said ``by`` them,
    is in the first person. ``roads`` are the troubles the road is behind, and it is said of them."""
    what, about = _s(item.get("what")), _s(item.get("about"))
    if "name" not in _l(item.get("knows")):
        return ""
    if what == "fallen_out":
        one, _, other = about.partition("|")
        if one == B.HERO or other == B.HERO or not names.get(one) or not names.get(other):
            return ""
        if by in (one, other):
            return f"{names[other if by == one else one]} and I have fallen out"
        return f"{names[one]} and {names[other]} have fallen out"
    why = ROAD_BEHIND if about in roads and what == "short" else ""
    if by and by == _s(item.get("subject")):
        return f"{OWN_STATEMENTS[what]}{why}" if what in OWN_STATEMENTS else ""
    subject = names.get(_s(item.get("subject")), "")
    text = STATEMENTS.get(what, "")
    return f"{text.format(subject=subject)}{why}" if text and subject else ""


def quarrel_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The two a row heard says have fallen out, by one name; '' for a row about anything else."""
    from app.apps.rpg.rules.undertakings import troubles as T

    about, what = _s(row.get("about")), _s(row.get("what"))
    if what == "fallen_out" and "|" in about:
        return B.key(*about.split("|", 1))
    return T.pair_of(_d(T.troubles(simulation).get(about))) if what == "quarrel" else ""


def _lately_over(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> bool:
    """Of a trouble settled these last ``KEPT_DAYS``, while it is on record; of two who fell out, while a quarrel of
    theirs is open, or the last of them ended in that time."""
    from app.apps.rpg.rules.undertakings import troubles as T

    trouble = _d(T.troubles(simulation).get(_s(row.get("about"))))
    pair = quarrel_of(simulation, row)
    if pair:
        rows = T.between(simulation, pair)
        ended = _d(T.made_up(simulation, pair).get("settled"))
        return any(_s(one.get("state")) == "open" for one in rows) or \
            bool(ended) and day - int(ended.get("day") or 0) < KEPT_DAYS
    ended = _d(trouble.get("settled"))
    return bool(ended) and _s(row.get("what")) == _s(trouble.get("kind")) and day - int(ended.get("day") or 0) < KEPT_DAYS


def forgotten(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What people stop keeping today: older than ``KEPT_DAYS``, or the matter settled (the hero's last as long as the
    matter does, and a trouble's ``KEPT_DAYS`` more)."""
    part = _d(_sections.social_of(simulation))
    out: list[StateChange] = []
    for npc, rows in sorted(_d(part.get(B.HEARD)).items()):
        gone = [_s(_d(row).get("id")) for row in _l(rows)
                if day - int(_d(row).get("day") or 0) >= KEPT_DAYS or settled(simulation, _d(row))]
        if gone:
            out.append(PrivateHeard(npc_id=_s(npc), dropped=gone, day=day))
    hero = [_s(_d(row).get("id")) for row in _l(part.get(B.HERO_HEARD))
            if settled(simulation, _d(row)) and not _lately_over(simulation, _d(row), day)]
    if hero:
        out.append(PrivateHeard(npc_id=B.HERO, dropped=hero, day=day))
    return out


# -- what reads it ---------------------------------------------------------------------------------------------------

def knowers(simulation: Mapping[str, Any], about_prefix: str) -> dict[str, dict[str, Any]]:
    """Who has heard of something about ``about_prefix`` (a plan, a step), by person: their row."""
    found: dict[str, dict[str, Any]] = {}
    for npc, rows in sorted(_d(_d(_sections.social_of(simulation)).get(B.HEARD)).items()):
        for row in map(_d, _l(rows)):
            if _s(row.get("about")).startswith(about_prefix):
                found.setdefault(_s(npc), row)
    return found


def leads(simulation: Mapping[str, Any], about_prefix: str, asked: Sequence[str]) -> list[dict[str, Any]]:
    """What the watch can ask about a plan behind a crime: each who has heard of it and isn't asked yet, a ``hearsay``
    piece that names no one (it is never evidence) and says who told them (``next``), those whose teller was asked
    already first, so the watch goes back along the way the word came."""
    asked_set = set(asked)
    rows = [(npc, row) for npc, row in knowers(simulation, about_prefix).items() if npc not in asked_set]
    rows.sort(key=lambda pair: (_s(pair[1].get("from")) not in asked_set, pair[0]))
    return [{"kind": "hearsay", "source": npc, "points": {}, "next": _s(row.get("from"))} for npc, row in rows]


__all__ = ["OVER", "OWN_STATEMENTS", "ROAD_BEHIND", "STATEMENTS", "heard", "roads", "shares", "statement", "DETAILS", "KEPT_DAYS", "forgotten", "heard_by", "knowers", "involved", "leads", "quarrel_of", "room_for_hero", "settled", "tells_to", "told",
           "worth"]

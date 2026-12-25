"""The ``social`` part of the simulation (docs/rpg/design/social-life.md, section 11): written by its changes alone.

- ``ties``: a row for two people only once something moved how they feel or made one of the *kept* ways they know each
  other, keyed ``"<lower id>|<higher id>"``: ``{"pair": [lower, higher], "kept": {word: day}, "sides": {npc id:
  {"warmth", "start", "why", "day"}}, "last": day}``. A side with no entry is where it started. The row goes when both
  sides are back where they started and it keeps no word. At most ``TIES_MOST`` in all and ``PERSON_TIES_MOST`` a
  person; a change that needs room names the row it ``replaces``.
- ``today``: the day's meetings, ``{"day", "meetings": [...]}`` (``MeetingsPlanned``).
- ``heard``: the private things each person has been told, ``HEARD_MOST`` a person and ``ALL_HEARD_MOST`` in all;
  the hero's apart in ``hero_heard`` (``HERO_HEARD_MOST``), by ``PrivateHeard``.
- ``peace``: what the hero has done between two people at odds (life-stories-next.md, section 4), keyed as ``ties``
  are and there only while something of it counts: ``{"pair": [lower, higher], "try": {"for", "to", "from", "until",
  "homes": {npc id: settlement}, "meeting"?: {"at", "from", "to", "way"}, "held"?: undertaking id, "since"?: day},
  "again"?: day, "sided"?: {"day", "with", "over": [...]}, "passed"?: [...], "said"?: {"by", "to", "day"}}``. ``try``
  is the attempt under way, ``again`` the day another may be made, ``over`` the quarrels a side was taken in,
  ``passed`` the tellings passed on, and ``said`` the last of them while it may still come out. By ``PeaceMoved``, at
  most ``PEACE_MOST`` pairs.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

TIES = "ties"
TODAY = "today"
HEARD = "heard"
HERO_HEARD = "hero_heard"
PEACE = "peace"
PEACE_MOST = 40
PEACE_KEYS = ("try", "again", "sided", "passed", "said")
TIES_MOST = 200
PERSON_TIES_MOST = 8
KEPT = ("teaching", "business", "outside_the_law", "courting")
WARMTH_MOST = 3


class SocialRefused(ValueError):
    """A change the part can't take."""


def key(one: str, other: str) -> str:
    low, high = sorted((one, other))
    return f"{low}|{high}"


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    peace = {_s(name): dict(_d(row)) for name, row in _d(raw.get(PEACE)).items()}
    return {**({PEACE: peace} if peace else {}),
            TIES: {_s(name): dict(_d(row)) for name, row in _d(raw.get(TIES)).items()},
            TODAY: dict(_d(raw.get(TODAY))),
            HEARD: {_s(name): [dict(_d(row)) for row in _l(rows)] for name, rows in _d(raw.get(HEARD)).items()},
            HERO_HEARD: [dict(_d(row)) for row in _l(raw.get(HERO_HEARD))]}


def rows_of(ties: Mapping[str, Any], npc_id: str) -> list[str]:
    return [name for name, row in ties.items() if npc_id in _l(_d(row).get("pair"))]


def _settled(row: Mapping[str, Any]) -> bool:
    """Both sides back where they started, and no word kept."""
    sides = _d(row.get("sides"))
    return not _d(row.get("kept")) and all(int(_d(side).get("warmth") or 0) == int(_d(side).get("start") or 0)
                                           for side in sides.values())


def _tie(ties: dict[str, dict[str, Any]], change: Any) -> dict[str, dict[str, Any]]:
    one, other = change.npc_id, change.other_id
    if one == other:
        raise SocialRefused("a tie is between two people")
    name = key(one, other)
    out = dict(ties)
    if change.replaces:
        if change.replaces not in out or change.replaces == name:
            raise SocialRefused(f"no tie to make room from: {change.replaces}")
        del out[change.replaces]
    row = dict(out.get(name) or {"pair": sorted((one, other)), "kept": {}, "sides": {}})
    if name not in out:
        if len(out) >= TIES_MOST or any(len(rows_of(out, npc)) >= PERSON_TIES_MOST for npc in (one, other)):
            raise SocialRefused("no room for another tie")
    kept = dict(_d(row.get("kept")))
    if change.kept:
        if change.kept not in KEPT:
            raise SocialRefused(f"not a kept word: {change.kept}")
        kept[change.kept] = change.day
    if change.unkept:
        kept.pop(change.unkept, None)
    sides = {npc: dict(_d(side)) for npc, side in _d(row.get("sides")).items()}
    if change.warmth is not None:
        before = _d(sides.get(one))
        start = int(before.get("start")) if "start" in before else change.start
        sides[one] = {"warmth": change.warmth, "start": start, "why": change.why, "day": change.day}
    renewed = change.kept or (change.warmth is not None and change.why != "faded")  # fading renews nothing
    row.update({"kept": kept, "sides": sides,
                "last": max(int(row.get("last") or 0), change.day) if renewed else int(row.get("last") or 0)})
    if _settled(row):
        out.pop(name, None)
    else:
        out[name] = row
    return out


MEETINGS_MOST = 20
REASONS = ("drink", "meal", "call", "errand", "company")


def _meetings(change: Any) -> dict[str, Any]:
    if len(change.meetings) > MEETINGS_MOST:
        raise SocialRefused(f"at most {MEETINGS_MOST} meetings a day")
    rows = []
    for raw in change.meetings:
        row = dict(_d(raw))
        who = [_s(npc) for npc in _l(row.get("who")) if _s(npc)]
        if (not _s(row.get("id")) or _s(row.get("reason")) not in REASONS or not 2 <= len(set(who)) <= 4
                or not _s(row.get("at")) or not int(row.get("from") or 0) < int(row.get("to") or 0)):
            raise SocialRefused("a meeting has an id, a reason, two to four people, a place and its hours")
        rows.append({**row, "who": sorted(set(who))})
    if len(change.away) > AWAY_MOST:
        raise SocialRefused(f"at most {AWAY_MOST} people keeping away a day")
    away = []
    for raw in change.away:
        row = dict(_d(raw))
        who = [_s(npc) for npc in _l(row.get("who")) if _s(npc)]
        if (not _s(row.get("id")) or len(who) != 1 or not _s(row.get("at"))
                or not int(row.get("from") or 0) < int(row.get("to") or 0)):
            raise SocialRefused("keeping away has an id, one person, a place and its hours")
        away.append({**row, "who": who})
    return {"day": change.day, **({"away": away} if away else {}), "meetings": rows}


AWAY_MOST = 20
HEARD_MOST = 6
HERO_HEARD_MOST = 40
ALL_HEARD_MOST = 300
SURE = ("saw", "told", "they_say")
HERO = "hero"


def _heard(out: dict[str, Any], change: Any) -> None:
    mine = list(out[HERO_HEARD]) if change.npc_id == HERO else list(out[HEARD].get(change.npc_id) or [])
    gone = set(change.dropped)
    mine = [row for row in mine if _s(row.get("id")) not in gone]
    if change.heard:
        row = dict(change.heard)
        if not _s(row.get("id")) or not _s(row.get("about")) or _s(row.get("sure")) not in SURE:
            raise SocialRefused("a private thing has an id, what it is about and how sure")
        mine = [old for old in mine if _s(old.get("id")) != row["id"]] + [row]
    most = HERO_HEARD_MOST if change.npc_id == HERO else HEARD_MOST
    if len(mine) > most:
        raise SocialRefused(f"at most {most} private things a person: name the one that goes")
    if change.npc_id == HERO:
        out[HERO_HEARD] = mine
        return
    heard = {**out[HEARD], change.npc_id: mine}
    if not mine:
        heard.pop(change.npc_id, None)
    if sum(len(rows) for rows in heard.values()) > ALL_HEARD_MOST:
        raise SocialRefused(f"at most {ALL_HEARD_MOST} private things in all")
    out[HEARD] = heard


def _peace(out: dict[str, Any], change: Any) -> None:
    one, other = change.npc_id, change.other_id
    if one == other or HERO in (one, other):
        raise SocialRefused("the hero makes peace between two other people")
    name, kept, row = key(one, other), dict(_d(out.get(PEACE))), dict(change.row)
    if set(row) - {"pair", *PEACE_KEYS}:
        raise SocialRefused("not what is kept of a peace being made")
    if any(row.get(field) for field in PEACE_KEYS):
        attempt = _d(row.get("try"))
        if attempt and {_s(attempt.get("for")), _s(attempt.get("to"))} != {one, other}:
            raise SocialRefused("peace is made between the two it is for")
        if name not in kept and len(kept) >= PEACE_MOST:
            raise SocialRefused(f"at most {PEACE_MOST} pairs the hero has come between")
        kept[name] = {**row, "pair": sorted((one, other))}
    else:
        kept.pop(name, None)
    out.pop(PEACE, None)
    if kept:
        out[PEACE] = kept


def people_in(rows: Any) -> set[str]:
    return {_s(npc) for row in _l(rows) for npc in _l(_d(row).get("who"))}


def apply(part: Any, change: Any) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.changes import (
        MeetingsPlanned,
        PeaceMoved,
        PrivateHeard,
        TieMoved,
    )

    out = part_of(part)
    if isinstance(change, TieMoved):
        out[TIES] = _tie(out[TIES], change)
    elif isinstance(change, MeetingsPlanned):
        out[TODAY] = _meetings(change)
    elif isinstance(change, PrivateHeard):
        _heard(out, change)
    elif isinstance(change, PeaceMoved):
        _peace(out, change)
    else:
        raise SocialRefused(f"not a social change: {type(change).__name__}")
    return out


def heard_by(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    part = _d(_sections.social_of(simulation))
    rows = _l(part.get(HERO_HEARD)) if npc_id == HERO else _l(_d(part.get(HEARD)).get(npc_id))
    return [_d(row) for row in rows]


def knowers(simulation: Mapping[str, Any], about_prefix: str) -> dict[str, dict[str, Any]]:
    """Who has heard of something about ``about_prefix`` (a plan, a step), by person: their row."""
    found: dict[str, dict[str, Any]] = {}
    for npc, rows in sorted(_d(_d(_sections.social_of(simulation)).get(HEARD)).items()):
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


__all__ = ["ALL_HEARD_MOST", "HEARD", "HEARD_MOST", "HERO", "HERO_HEARD", "HERO_HEARD_MOST", "KEPT",
           "MEETINGS_MOST", "PEACE", "PEACE_MOST", "PERSON_TIES_MOST", "REASONS", "SURE", "TIES", "TIES_MOST",
           "TODAY", "WARMTH_MOST", "apply", "heard_by", "key", "knowers", "leads", "part_of", "people_in",
           "rows_of", "SocialRefused"]

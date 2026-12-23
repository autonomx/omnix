"""The ``aspirations`` part of the simulation (docs/rpg/design/npc-lives.md, section 10): written by its changes alone.

- ``people``: one row a person, only once their aspiration was acted on or told, ``{"id", "wants", "of", "because",
  "since", "state", "until", "tried", "worked", "past"}``, and ``paused`` while its person leads a settled life: the
  day its clocks stopped. A new aspiration takes the row under a new id and the old
  one goes into ``past`` (``PAST_MOST``, or one for someone the hero hasn't met). At most ``PEOPLE_MOST``; a change
  that needs room names the dead person's row it ``replaces``.
- ``trades``: what someone can do now that changed, ``{npc: {trade: {"level", "since", "why"}}}``, at most
  ``PERSON_TRADES_MOST`` a person and ``TRADES_MOST`` in all. What they came with is read from the world.
- ``lessons``: arrangements to teach, ``{id: {"teacher", "pupil", "trade", "at", "hour", "weekdays", "since",
  "undertaking", "days", "last"}}``, ``LESSONS_MOST``; a teacher has fewer than ``PUPILS_MOST`` pupils and a pupil one
  teacher.
- ``turned``: each settlement's last day a life turned there (section 5).
- ``known``: what the hero was told (``told``, by person, with the hero's last ``word`` on it) and the day and minute
  they last left each settlement (``left``, the last ``LEFT_MOST``, with the tick), and what they saw had changed
  coming back (``seen``, by person, ``{"what", "since", "settlement", "day"}``, the last ``SEEN_MOST``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

PEOPLE = "people"
TRADES = "trades"
LESSONS = "lessons"
TURNED = "turned"
KNOWN = "known"
KINDS = ("learn_trade", "better_work", "own_place", "pass_it_on", "make_peace", "be_forgiven", "mastery")
STATES = ("pursued", "set_aside", "reached", "given_up", "unfulfilled")
ENDED = ("reached", "given_up", "unfulfilled")
TURNS = ("taken", "acting", "changed", "set_aside", "resumed", "reached", "given_up", "unfulfilled", "tried", "worked",
         "paused", "unpaused")
TRADE_LIST = ("shopkeeping", "smithing", "weaving", "carpentry", "masonry", "husbandry", "cooking", "healing",
              "fine_work", "guarding")
LEVELS = ("learning", "able", "master")
PEOPLE_MOST = 250
TRADES_MOST = 300
PERSON_TRADES_MOST = 3
LESSONS_MOST = 40
PUPILS_MOST = 2
PAST_MOST = 6
TRIED_MOST = 6
LEFT_MOST = 12
SEEN_AT_ONCE = 3  # coming back, three things at most (section 8)
SEEN_MOST = 6  # what the hero saw of one person, the last six
SHARES = ("freely", "when_trusted", "never")
WORDS = ("encouraged", "discouraged")  # the hero's word, kept on the told row


class AspirationsRefused(ValueError):
    """A change the part can't take."""


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    known = _d(raw.get(KNOWN))
    return {KNOWN: {"left": {_s(key): dict(_d(row)) for key, row in _d(known.get("left")).items()},
                    "seen": {_s(key): [dict(_d(one)) for one in _l(rows)] for key, rows in _d(known.get("seen")).items()},
                    "told": {_s(key): dict(_d(row)) for key, row in _d(known.get("told")).items()}},
            PEOPLE: {_s(key): dict(_d(row)) for key, row in _d(raw.get(PEOPLE)).items()},
            TRADES: {_s(key): {_s(trade): dict(_d(row)) for trade, row in _d(rows).items()}
                     for key, rows in _d(raw.get(TRADES)).items()},
            TURNED: {_s(key): int(value or 0) for key, value in _d(raw.get(TURNED)).items()},
            LESSONS: {_s(key): dict(_d(row)) for key, row in _d(raw.get(LESSONS)).items()}}


def _paused(row: dict[str, Any], change: Any) -> dict[str, Any]:
    """The row with its clocks stopped today, or set going again: the three that count in days are moved on by the days
    between, so it stands where it stood (life-stories.md, Q-1002)."""
    if not row or _s(row.get("id")) != change.id or ("paused" in row) == (change.turn == "paused"):
        raise AspirationsRefused("a wish is paused once, and goes on from there")
    if change.turn == "paused":
        return {**row, "paused": change.day}
    row = dict(row)
    days = max(0, change.day - int(row.pop("paused") or 0))
    row["since"] = int(row.get("since") or 0) + days
    if row.get("until") is not None:
        row["until"] = int(row["until"]) + days
    row["tried"] = [{**dict(_d(one)), "day": int(_d(one).get("day") or 0) + days} for one in _l(row.get("tried"))]
    return row


def _moved(out: dict[str, Any], change: Any) -> None:
    people = out[PEOPLE]
    if change.wants not in KINDS or change.state not in STATES or change.turn not in TURNS:
        raise AspirationsRefused("an aspiration of the closed list, in a known state")
    if change.turn in ("paused", "unpaused"):
        people[change.npc_id] = _paused(dict(_d(people.get(change.npc_id))), change)
        return
    if change.replaces:
        people.pop(change.replaces, None)
    row = people.get(change.npc_id)
    if row is None and len(people) >= PEOPLE_MOST:
        raise AspirationsRefused("the aspirations are full")
    row = dict(row or {})
    past = [dict(_d(one)) for one in _l(row.get("past"))]
    tried = [dict(_d(one)) for one in _l(row.get("tried"))]  # a way that failed isn't asked again for a new one either
    if row and _s(row.get("id")) != change.id:  # another aspiration takes the row; the old one goes into the past
        if _s(row.get("state")) not in ENDED:
            past.append({"id": _s(row.get("id")), "wants": _s(row.get("wants")), "of": dict(_d(row.get("of"))),
                         "became": "changed", "day": change.day, "cause": dict(change.cause)})
        row = {}
    if not row:
        row = {"id": change.id, "of": dict(change.of), "past": past, "since": change.day, "tried": tried,
               "wants": change.wants, "worked": 0, "because": dict(change.because)}
    row["state"] = change.state
    if change.until is not None:
        row["until"] = change.until
    else:
        row.pop("until", None)
    if change.tried:
        row["tried"] = [*_l(row.get("tried")), dict(change.tried)][-TRIED_MOST:]
    if change.worked is not None:
        row["worked"] = change.worked
    if change.turn in ("reached", "given_up", "unfulfilled", "changed", "set_aside", "resumed", "taken"):
        row["past"] = [*_l(row.get("past")), {"id": change.id, "wants": change.wants, "of": dict(change.of),
                                              "became": change.turn, "day": change.day,
                                              "cause": dict(change.cause)}]
    row["past"] = _l(row.get("past"))[-max(1, min(PAST_MOST, change.keep_past)):]
    people[change.npc_id] = row
    if change.settlement:
        out[TURNED][change.settlement] = change.day


def _level(out: dict[str, Any], change: Any) -> None:
    if change.trade not in TRADE_LIST or (change.level is not None and change.level not in LEVELS):
        raise AspirationsRefused("a trade of the closed list, at a known level")
    trades = out[TRADES]
    rows = dict(trades.get(change.npc_id) or {})
    if change.level is None:
        rows.pop(change.trade, None)
    else:
        if change.trade not in rows and (len(rows) >= PERSON_TRADES_MOST
                                         or sum(len(one) for one in trades.values()) >= TRADES_MOST):
            raise AspirationsRefused("no room for another trade")
        rows[change.trade] = {"level": change.level, "since": change.day, "why": dict(change.why)}
    if rows:
        trades[change.npc_id] = rows
    else:
        trades.pop(change.npc_id, None)


def _agreed(out: dict[str, Any], change: Any) -> None:
    lesson = dict(change.lesson)
    lessons = out[LESSONS]
    lesson_id, teacher, pupil = _s(lesson.get("id")), _s(lesson.get("teacher")), _s(lesson.get("pupil"))
    weekdays = sorted({int(day) for day in _l(lesson.get("weekdays"))})
    if not lesson_id or not teacher or not pupil or teacher == pupil or _s(lesson.get("trade")) not in TRADE_LIST:
        raise AspirationsRefused("a lesson is a teacher, a pupil and a trade")
    if not 3 <= len(weekdays) <= 6 or not all(0 <= day < 7 for day in weekdays):
        raise AspirationsRefused("a lesson keeps three to six days of the week")
    if lesson_id in lessons or len(lessons) >= LESSONS_MOST:
        raise AspirationsRefused("no room for another lesson")
    if any(_s(row.get("pupil")) == pupil for row in lessons.values()):
        raise AspirationsRefused("a pupil has one teacher")
    if sum(1 for row in lessons.values() if _s(row.get("teacher")) == teacher) >= PUPILS_MOST:
        raise AspirationsRefused("a teacher has two pupils at most")
    lessons[lesson_id] = {**lesson, "weekdays": weekdays, "days": int(lesson.get("days") or 0),
                          "last": int(lesson.get("since") or 0)}


def apply(part: Any, change: Any) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.changes import (
        AspirationLearned,
        AspirationMoved,
        LessonsAgreed,
        LessonsCounted,
        LessonsEnded,
        ChangesSeen,
        SettlementLeft,
        TradeLevelMoved,
    )

    out = part_of(part)
    if isinstance(change, AspirationMoved):
        _moved(out, change)
    elif isinstance(change, TradeLevelMoved):
        _level(out, change)
    elif isinstance(change, LessonsAgreed):
        _agreed(out, change)
    elif isinstance(change, LessonsCounted):
        for lesson_id in change.lessons:
            row = out[LESSONS].get(lesson_id)
            if row is None:
                raise AspirationsRefused(f"no lesson {lesson_id}")
            if int(row.get("last") or 0) >= change.day and int(row.get("days") or 0):
                raise AspirationsRefused("a lesson is counted once a day")
            row["days"], row["last"] = int(row.get("days") or 0) + 1, change.day
    elif isinstance(change, LessonsEnded):
        if out[LESSONS].pop(change.lesson_id, None) is None:
            raise AspirationsRefused(f"no lesson {change.lesson_id}")
    elif isinstance(change, AspirationLearned):
        told = out[KNOWN]["told"]
        if change.how in WORDS:  # the hero's word on it: kept beside what they learned, once a season
            told[change.npc_id] = {**dict(_d(told.get(change.npc_id))), "word": {"how": change.how, "day": change.day}}
        else:
            told[change.npc_id] = {"aspiration": change.aspiration_id, "how": change.how, "source": change.source,
                                   "day": change.day}
    elif isinstance(change, SettlementLeft):
        left = out[KNOWN]["left"]
        left.pop(change.settlement, None)
        left[change.settlement] = {"day": change.day, "minute": change.minute, "tick": change.tick}
        while len(left) > LEFT_MOST:
            left.pop(min(left, key=lambda key: (int(_d(left[key]).get("minute") or 0), key)))
    elif isinstance(change, ChangesSeen):
        seen = out[KNOWN]["seen"]
        if len(change.seen) > SEEN_AT_ONCE:
            raise AspirationsRefused("three things seen at most")
        for row in change.seen:
            npc = _s(_d(row).get("npc_id"))
            if npc not in seen and len(seen) >= PEOPLE_MOST:
                raise AspirationsRefused("the seen changes are full")
            mine = [one for one in _l(seen.get(npc)) if _d(one).get("what") != _d(row).get("what")
                    or _d(one).get("since") != _d(row).get("since")]
            seen[npc] = [*mine, {"what": _s(_d(row).get("what")), "since": int(_d(row).get("since") or 0),
                                 "settlement": change.settlement, "day": change.day}][-SEEN_MOST:]
    else:
        raise AspirationsRefused(f"not an aspirations change: {type(change).__name__}")
    return out


def lesson_of(part: Mapping[str, Any], pupil: str) -> dict[str, Any]:
    return next((dict(_d(row)) for row in _d(_d(part).get(LESSONS)).values() if _s(_d(row).get("pupil")) == pupil), {})


__all__ = ["ENDED", "KINDS", "KNOWN", "LEFT_MOST", "LESSONS", "LESSONS_MOST", "LEVELS", "PAST_MOST", "PEOPLE",
           "PEOPLE_MOST", "PERSON_TRADES_MOST", "PUPILS_MOST", "SEEN_AT_ONCE", "SEEN_MOST", "SHARES", "STATES", "TRADES",
           "TRADES_MOST", "TRADE_LIST", "TRIED_MOST", "TURNED", "TURNS", "WORDS", "AspirationsRefused", "apply",
           "lesson_of", "part_of"]

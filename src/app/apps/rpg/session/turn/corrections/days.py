"""Corrections of lines that let days pass (docs/rpg/design/after-hollowmere-plan.md, section 2): the model knows no slot
for them, and reads "I let three days pass" as a wait of three."""
from __future__ import annotations

import re
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.environment.calendar import SEASON_ORDER, season_label
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.session.turn.intent_line import Line, correction

_NUMBERS = {"a": 1, "an": 1, "one": 1, "another": 1, "a couple of": 2, "a couple": 2, "two": 2, "three": 3, "a few": 3, "some": 3,
            "a good few": 4, "four": 4, "several": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "twelve": 12, "fourteen": 14, "twenty": 20, "thirty": 30}
_LONG = {"day": 1, "night": 1, "week": 7, "fortnight": 14, "month": 30}
_COUNT = "|".join(sorted((*_NUMBERS, r"\d+"), key=len, reverse=True))
_ELSE = "".join(rf"(?<!\b{word} )" for word in ("half", "in", "within", "every", "once", "after", "past", "last", "these", "those"))
_DAYS = re.compile(rf"{_ELSE}\b({_COUNT})\s+(?:(?:more|full|whole|quiet)\s+)*"
                   r"(day|night|week|fortnight|month)s?\b(?!\s+(?:ago|old|late|before|earlier|later|away|or so ago|\w+\s+ago)|['’-])",
                   re.IGNORECASE)
_HOURS = re.compile(r"\b(\d+|twenty-four|thirty-six|forty-eight)\s+hours\b", re.IGNORECASE)
_HOURS_SAID = {"twenty-four": 24, "thirty-six": 36, "forty-eight": 48}
_AFTER_TOMORROW = re.compile(r"\buntil the day after tomorrow\b", re.IGNORECASE)
_UNTIL = re.compile(r"\b(?:until|till|til)\s+(?!(?:.*\b(?:ends|over|finishe[sd])\b))(.+)", re.IGNORECASE)
_AWAITED = (
    ("hearing", re.compile(r"^(?:the|my|our)\s+(?:court\s+)?(?:hearing|trial|court day|day in court)\b", re.IGNORECASE)),
    ("contest", re.compile(r"^(?:the|my|our)\s+(?:\w+\s+)?(?:contest|tournament|tourney)\b", re.IGNORECASE)),
    ("meeting", re.compile(r"^(?:the|my|our)\s+(?:\w+\s+)?(?:meeting|moot)\b", re.IGNORECASE)),
    ("birth", re.compile(r"^(?:the\s+birth\b|(?:the|my|our)\s+(?:child|baby|little one)(?:'s birth\b|\s+(?:is|arrives|comes)\b))",
                         re.IGNORECASE)),
    ("undertaking", re.compile(r"^(?:what\s+(?:i|we)(?:'ve|\s+have)?\s+(?:set going|started|begun|arranged)|(?:my|our)\s+"
                               r"(?:undertaking|scheme|plan)s?)\b", re.IGNORECASE)),
)
_NOT = r"(?:not|never|without|don't|won't|refuse to)\s+(?:\w+\s+)?"
_PAYS = re.compile(rf"(?<!\w)({_NOT})?\b(?:pay|paying|settle|settling)\b[^.!?;]*\b(?:rents?|debts?|loans?|dues|bills?|what(?:ever)?\s+"
                   r"(?:i|we)\s+owe|what(?:ever)?\s+(?:falls|comes)\s+due)\b", re.IGNORECASE)


@correction("I let three days pass", "rest", "wait")
def days_said(line: Line) -> list[IntentCandidate]:
    """Days let pass were half an hour's wait; so were those "until my hearing", and a week's rest was one night's."""
    asks = None if line.is_question else _asked(line)
    if asks is None:
        return line.readings
    first, pays = line.readings[0], _PAYS.search(line.text)
    paid = pays is not None and not pays[1]
    slots = first.slots.model_copy(update={"quantity": None, "wait_minutes": None, "until_hour": None, **asks,
                                           **({"dues": "pay"} if paid else {})})
    changed = line.first_with(slots=slots)
    return [changed[0], *(row for row in changed[1:] if not (paid and _only_pays(row)))]


@correction("I pay Iven for another two weeks of the room", "own")
def weeks_rented(line: Line) -> list[IntentCandidate] | None:
    """One week was paid and nothing said of the second. A count of anything but time ("two rooms") is none of weeks."""
    slots = line.readings[0].slots
    if slots.holding != "rent_room":
        return None
    said = _DAYS.search(line.text)
    days = (_NUMBERS.get(said[1].casefold()) or int(said[1])) * _LONG[said[2].casefold()] if said else 0
    return line.first_with(slots=slots.model_copy(update={"quantity": min(52, -(-days // 7)) or None}))


def _asked(line: Line) -> dict[str, Any] | None:
    """The days the line names, or what it waits for; None where it names neither."""
    text, slots = line.text, line.readings[0].slots
    if until := _UNTIL.search(text):
        if _AFTER_TOMORROW.search(text):
            return {"days": 2}
        what = _awaited(line, until[1].strip())
        if what:
            return {"days_until": what}
    if (said := _DAYS.search(text)) and not (until and until.start() < said.start()):
        many = _NUMBERS.get(said[1].casefold()) or int(said[1])
        if said[2].casefold() == "night" and many == 1:
            return None  # a night is a night's rest
        return {"days": max(1, min(366, many * _LONG[said[2].casefold()]))}
    if said := _HOURS.search(text):
        many = _HOURS_SAID.get(said[1].casefold()) or int(said[1])
        return {"days": min(366, round(many / 24))} if many >= 24 else None
    if (slots.wait_minutes or 0) >= 1440 and slots.until_hour is None:
        return {"days": min(366, round((slots.wait_minutes or 0) / 1440))}
    return None


def _awaited(line: Line, words: str) -> str:
    for kind, named in _AWAITED:
        if named.search(words):
            return kind
    calendar = _d(_d(_sections.environment_of(line.simulation)).get("calendar"))
    said = " ".join(re.sub(r"^(?:the\s+)?(?:start of |first day of |coming of |next )?(?:the\s+)?", "", words.casefold()).split())
    for season in SEASON_ORDER:
        if any(re.match(rf"{re.escape(name.casefold().removeprefix('the '))}\b", said) for name in (season_label(season, calendar), season)):
            return season
    return ""


def _only_pays(row: IntentCandidate) -> bool:
    """Whether a second reading is the payment the days already carry."""
    return row.family in {"own", "pay"} or (row.family == "lend" and row.slots.finance in {"give", "repay"})


__all__ = ["days_said"]

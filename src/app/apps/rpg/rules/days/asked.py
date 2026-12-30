"""How long the hero asks to let pass (docs/rpg/design/after-hollowmere-plan.md, section 2).

At most seven days at once, or thirty "until" something the hero knows of: the hearing they are called to, a contest or a
meeting they put their name to, the birth they await, the end of what they set going, a season. What is further off, or
isn't known, is said before any time passes. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, whole as _int
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.environment.calendar import SEASON_ORDER, derive_calendar_state, season_label
from app.apps.rpg.rules.rest_hours import clock_time

DAY = 24 * 60
MOST_DAYS, MOST_UNTIL = 7, 30
AS_FAR_AS_MAY_BE = "far"  # the card that lets the longest stretch pass towards something further off than that
BIRTH = "birth"
UNTIL = {"hearing": "your hearing", "contest": "the contest", "meeting": "the meeting",
         "undertaking": "what you set going is done", BIRTH: "the birth"}
_NONE = {"hearing": "No court has called you to a hearing.", "contest": "You have put your name to no contest.",
         "meeting": "You are expected at no meeting.", "undertaking": "You have set nothing going that you could wait for.",
         BIRTH: "No child of yours is on the way."}
_COUNTED = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_A_YEAR = 400  # days a season is looked for ahead


@dataclass(frozen=True)
class Asked:
    """Until which minute the days are to pass, and how that was ``said``; or why they can't (``refusal``), with how many
    days ``most`` may pass instead as one press (0 for none)."""

    end: int = 0
    said: str = ""
    refusal: str = ""
    most: int = 0
    kind: str = ""  # what is waited for, "" for a number of days


def days_said(minutes: int) -> str:
    """"four days", "a day"; a part of a day is counted by the nights it holds elsewhere."""
    days = max(1, round(minutes / DAY))
    return "a day" if days == 1 else f"{counted(days)} days"


def counted(number: int) -> str:
    return _COUNTED[number] if 0 <= number < len(_COUNTED) else str(number)


def birth_due(simulation: Mapping[str, Any]) -> int | None:
    """The end of the day the hero's next child is due, None where none is awaited. It is born by then."""
    due = [_int(row.get("due"), 0) for row in map(_d, _d(K.family_of(simulation).get("expecting")).values())
           if K.HERO in _l(row.get("parents"))]
    return (min(due) + 1) * DAY if due else None


def asked(simulation: Mapping[str, Any], slots: Any, now: int, awaited: Mapping[str, int]) -> Asked:
    """What the line or the card asked for. ``awaited`` is when each thing the hero waits for is, by its kind."""
    if slots.pass_to is not None:
        return _until_minute(slots.pass_to, now)
    if slots.days_until == AS_FAR_AS_MAY_BE:
        return Asked(end=now + MOST_UNTIL * DAY, said=days_said(MOST_UNTIL * DAY))
    if slots.days_until:
        return _until(simulation, slots.days_until, now, awaited)
    days = slots.days or 1
    if days > MOST_DAYS:
        return Asked(refusal=f"{counted(days).capitalize()} days is too long to let pass at once, with nothing you are "
                             f"waiting for: {counted(MOST_DAYS)} is the most.", most=MOST_DAYS)
    return Asked(end=now + days * DAY, said=days_said(days * DAY))


def _until_minute(minute: int, now: int) -> Asked:
    if minute <= now:
        return Asked(refusal="That time has come already.")
    end = min(minute, now + MOST_UNTIL * DAY)
    return Asked(end=end, said=days_said(end - now) if end - now >= DAY else f"the time until {clock_time(end % DAY)}")


def _until(simulation: Mapping[str, Any], what: str, now: int, awaited: Mapping[str, int]) -> Asked:
    if what in SEASON_ORDER:
        return _until_season(simulation, what, now)
    at = birth_due(simulation) if what == BIRTH else awaited.get(what)
    said = UNTIL.get(what, what)
    if at is not None and at <= now:
        return Asked(refusal="That is now: see to it, and let the days pass after.", kind=what)
    if at is None:
        return Asked(refusal=_NONE.get(what, "You wait for nothing of the kind."), kind=what)
    return _no_further(at, now, said, what)


def _until_season(simulation: Mapping[str, Any], season: str, now: int) -> Asked:
    calendar = _d(_d(_sections.environment_of(simulation)).get("calendar"))
    name = season_label(season, calendar)
    if derive_calendar_state(now, calendar)["season_id"] == season:
        return Asked(refusal=f"It is {name} now.", kind=season)
    today = now // DAY
    day = next((day for day in range(today + 1, today + _A_YEAR)
                if derive_calendar_state(day * DAY, calendar)["season_id"] == season), None)
    if day is None:
        return Asked(refusal=f"There is no {name} in this world's year.", kind=season)
    return _no_further(day * DAY, now, name, season)


def _no_further(at: int, now: int, said: str, kind: str) -> Asked:
    if at - now > MOST_UNTIL * DAY:
        return Asked(refusal=f"It is {days_said(at - now)} until {said}, and no more than {MOST_UNTIL} can pass at once.",
                     most=MOST_UNTIL, kind=kind)
    return Asked(end=at, said=f"until {said}", kind=kind)


__all__ = ["AS_FAR_AS_MAY_BE", "BIRTH", "DAY", "MOST_DAYS", "MOST_UNTIL", "UNTIL", "Asked", "asked", "birth_due", "counted",
           "days_said"]

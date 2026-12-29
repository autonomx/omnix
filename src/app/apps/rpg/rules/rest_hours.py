"""A sleep or a rest to an hour that can't be kept (docs/rpg/design/time.md): said before any time passes, with what
can be done instead. Pure: it reads the clock and the rest's own bounds, and changes nothing.

Three ways an hour is missed. It is too far off (nobody sleeps longer than eighteen hours), too near (a night's sleep
takes its hours), or the hero only rests, which ends after six hours. What is offered is only what the rest would allow
then: the hero's room is settled before the hour is asked about.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.apps.rpg.rules.waiting import said as said_length

WAKE_MINUTE = 8 * 60  # a night's sleep lasts until morning (time.md)
LONGEST_NIGHT = 12 * 60
DARK_MINUTE = 21 * 60  # a sleep over by then was no night's
LIGHT_MINUTE = 5 * 60  # and one begun from then on
SHORT_REST = 6 * 60  # a rest named shorter than this is a while of that length, wherever it is taken
NIGHT = 8 * 60  # the fewest hours a night's sleep takes
LONGEST_ASKED = 18 * 60  # the longest sleep to an hour the player names


@dataclass(frozen=True)
class RestOffer:
    """What the hero may do instead: ``act`` is ``sleep``, ``camp``, ``while`` or ``wait``; for ``minutes`` when that is
    said, until ``until_hour`` when that is; ``ends`` is the minute of the day it is over."""

    act: str
    ends: int
    minutes: int | None = None
    until_hour: int | None = None


def ahead(now: int, hour: int) -> int:
    """The minutes to the next ``hour`` of the day; a whole day when it is that hour now."""
    return (hour * 60 - now) % 1440 or 1440


def night_length(now: int, least: int) -> int:
    """How long a sleep to no named hour lasts: until morning when that is within a night, else until first light when
    that is, and never less than ``least``."""
    for wakes in (WAKE_MINUTE, LIGHT_MINUTE):
        to_it = (wakes - now) % 1440 or 1440
        if to_it <= LONGEST_NIGHT:
            return max(least, to_it)
    return least


def clock_time(minute: int) -> str:
    minute %= 1440
    return f"{minute // 60:02d}:{minute % 60:02d}"


def unkept(kind: str, now: int, hour: int, least: int) -> tuple[str, tuple[RestOffer, ...]] | None:
    """Why a rest of ``kind`` begun at ``now`` can't end at ``hour``, and what is offered instead; ``None`` when it can.
    ``least``: the fewest minutes a night's sleep of this kind takes."""
    asked, at = ahead(now, hour), f"{hour % 24:02d}:00"
    if kind == "while":
        if asked <= SHORT_REST:
            return None
        ends = now + SHORT_REST
        rough = (RestOffer("camp", hour * 60 % 1440, until_hour=hour),) if NIGHT <= asked <= LONGEST_ASKED else ()
        return (f"{at} is {said_length(asked)} away, and a rest ends after {said_length(SHORT_REST)}: you have not lain "
                f"down yet. You can rest until {clock_time(ends)}"
                + (f", or sleep rough until {at}." if rough else "."),
                (*rough, RestOffer("while", ends % 1440, minutes=SHORT_REST)))
    act = "camp" if kind == "camp" else "sleep"
    if 0 < least - asked < 60:
        return None  # the hour is what was read of "until 11:44": the night takes its hours, and ends within it
    if asked < least:
        ends = now + least
        short = (RestOffer("while", hour * 60 % 1440, minutes=asked),) if asked < SHORT_REST else ()
        return (f"{at} is only {said_length(asked)} away, and a night's sleep takes {said_length(least)}: you have not "
                f"slept yet. You can sleep and wake at {clock_time(ends)}"
                + (f", or only rest until {at}." if short else "."),
                (RestOffer(act, ends % 1440, minutes=least), *short))
    if asked <= LONGEST_ASKED:
        return None
    ends = now + night_length(now, least)
    offers, waits = [RestOffer(act, ends % 1440)], ""
    until_dark = ahead(now, DARK_MINUTE // 60)
    if until_dark < asked and least <= asked - until_dark <= LONGEST_ASKED:
        offers.append(RestOffer("wait", DARK_MINUTE, until_hour=DARK_MINUTE // 60))
        waits = f", or wait until {clock_time(DARK_MINUTE)} and sleep until {at} from then"
    return (f"{at} is {said_length(asked)} away, and you can sleep no longer than {said_length(LONGEST_ASKED)} at once: "
            f"you have not slept yet. You can sleep now and wake at {clock_time(ends)}{waits}.", tuple(offers))


__all__ = ["DARK_MINUTE", "LIGHT_MINUTE", "LONGEST_ASKED", "LONGEST_NIGHT", "RestOffer", "SHORT_REST", "WAKE_MINUTE",
           "ahead", "clock_time", "night_length", "unkept"]

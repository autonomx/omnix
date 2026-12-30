"""How the days that passed are told (docs/rpg/design/after-hollowmere-plan.md, section 2, "How it is told").

First every reason they stopped for, always. Then what else happened, at most eight things for the narrator, those nearest
to the hero first: their own household, their own quests, the settlement, the wider world. The journal holds the rest.
What happened again and again is told once with how often, and coin is added up. Pure.
"""
from __future__ import annotations

import re
from collections import Counter as Tally
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange
from app.apps.rpg.foundation.state.reads import place_name, quest_rows
from app.apps.rpg.foundation.state.settlements import settlement_at, settlement_here
from app.apps.rpg.rules.days.asked import DAY, counted, days_said
from app.apps.rpg.rules.days.stops import Stop, near, reasons
from app.apps.rpg.rules.dialogue.asks import PAY_REASON
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.party.upkeep import WAGE_REASON
from app.apps.rpg.rules.routines import Movement
from app.apps.rpg.rules.wording import listed, sentence

MOST_TOLD = 8  # things told beside the reasons to stop; the journal has them all
MOST_SUMS = 3  # what the coin went for, by name
HOUSEHOLD, QUESTS, SETTLEMENT, WORLD = range(4)
_ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh",
             "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth",
             "twentieth")
_TIMES = {2: "twice", 3: "three times"}
_KINDS = ((WAGE_REASON, "companions' pay"), (PAY_REASON, "what people asked of you"), ("rent: ", "rent"),
          ("upkeep: ", "upkeep"), ("rented ", "rent"), ("repaid by ", "loans paid back"), ("repaid ", "debts"))


@dataclass
class Lived:
    """What the days brought so far, stretch by stretch. ``lines`` keep what each is (a cause, a quest's notice), with
    whether it is the quests' own; ``standing``: how the bodies are, as the last stretch left them."""

    began: int
    where: str = ""  # the place's name, where the days began
    lines: list[tuple[Any, bool]] = field(default_factory=list)
    standing: list[str] = field(default_factory=list)
    coin: dict[str, int] = field(default_factory=dict)  # by what it was for: what came in, less what went out

    def add(self, lines: Iterable[str], quest_lines: Iterable[str], standing: Sequence[str],
            changes: Iterable[StateChange]) -> None:
        """One stretch: how the bodies stand is told as the last one left them, not day by day."""
        self.lines += [(line, False) for line in lines if line not in standing and not isinstance(line, Movement)]
        self.lines += [(line, True) for line in quest_lines]
        self.standing = list(standing)
        for change in changes:
            if isinstance(change, PurseChanged) and change.delta_copper:
                word = _what_for(change.reason)
                self.coin[word] = self.coin.get(word, 0) + change.delta_copper


@dataclass(frozen=True)
class Page:
    """``told``: what the narrator and the player get. ``record``: the journal's, with everything."""

    told: list[str]
    record: list[str]


def page(simulation: Mapping[str, Any], lived: Lived, stops: Sequence[Stop], *, now: int, early: str) -> Page:
    """The days from ``lived.began`` to ``now`` told. ``early``: how the player had said it, when they stopped sooner."""
    first = [_opening(lived, now, early), *reasons(stops)]
    coin = _sums(simulation, lived.coin)
    others = _by_nearness(simulation, _added_up(lived.lines))
    more = [line for line in others if not any(str(line) in why for why in first)]
    left = MOST_TOLD - len(coin) - len(lived.standing)
    return Page([*first, *lived.standing, *more[:max(0, left)], *coin], [*first, *lived.standing, *more, *coin])


def day_of(began: int, minute: int) -> int:
    """Which of the days that pass ``minute`` lies in, from one; a midnight ends its day."""
    return max(1, -(-(minute - began) // DAY))


def ordinal(number: int) -> str:
    return _ORDINALS[number - 1] if number <= len(_ORDINALS) else f"{number}th" if number % 10 > 3 or number % 10 == 0 \
        else f"{number}{('st', 'nd', 'rd')[number % 10 - 1]}"


def _opening(lived: Lived, now: int, early: str) -> str:
    at = f" at {lived.where}" if lived.where else ""
    gone = now - lived.began
    passed = f"{sentence(days_said(gone))} {'pass' if round(gone / DAY) > 1 else 'passes'}{at}" if gone >= DAY - 60 else \
        f"{sentence(_hours(gone))} pass{at}"
    if not early:
        return f"{passed}."
    if early == days_said(gone):  # some hours short of it: the count is right already
        return f"{passed}, all but the last hours. On the {ordinal(day_of(lived.began, now))} day something stops them."
    meant = f"you had meant to wait {early}" if early.startswith("until") else f"you had meant to let {early} go by"
    return f"{passed}, though {meant}. On the {ordinal(day_of(lived.began, now))} day something stops them."


def _hours(minutes: int) -> str:
    hours = max(2, round(minutes / 60))
    return f"{counted(hours)} hours"


def _added_up(lines: Sequence[tuple[Any, bool]]) -> list[tuple[Any, bool]]:
    """Each line once, where it was first said, with how often. A cause or a quest's notice stays what it is."""
    often = Tally(str(line) for line, _quest in lines)
    out: dict[str, tuple[Any, bool]] = {}
    for line, quest in lines:
        if str(line) not in out:
            times = often[str(line)]
            out[str(line)] = (line if times == 1 or type(line) is not str else _so_often(line, times), quest)
    return list(out.values())


def _so_often(line: str, times: int) -> str:
    said = _TIMES.get(times) or f"{counted(times)} times"
    end = line[-1:] if line[-1:] in ".!?" else ""
    return f"{line[:len(line) - len(end)]} ({said}){end}"


def _by_nearness(simulation: Mapping[str, Any], lines: Sequence[tuple[Any, bool]]) -> list[Any]:
    """The lines by how near what they tell of is to the hero, else as they came."""
    theirs = _names(near(simulation).values())
    quests = _names(_s(row.get("title")) for row in quest_rows(simulation) if _s(row.get("status")) == "active")
    here = settlement_here(simulation)
    places = _names([place_name(simulation, here), *(_s(_d(row).get("name")) for place, row in
                    _d(_d(_sections.world_model_of(simulation)).get("locations")).items()
                    if here and settlement_at(simulation, place) == here)])

    def nearness(line: Any, quest: bool) -> int:
        text = str(line)
        if theirs.search(text) or re.match(r"(You|Your)\b", text):
            return HOUSEHOLD
        if quest or quests.search(text):
            return QUESTS
        return SETTLEMENT if places.search(text) else WORLD

    return [line for line, quest in sorted(lines, key=lambda row: nearness(*row))]


def _names(names: Iterable[str]) -> re.Pattern[str]:
    """Any of these names in a line, a person's by their first name too; nothing for none."""
    known = {word for name in names if name for word in (name, name.split()[0]) if len(word) > 3 or word == name}
    known -= {"The", "the"}
    return re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, known), key=len, reverse=True)) + r")\b") if known \
        else re.compile(r"(?!)")


def _what_for(reason: str) -> str:
    """What coin was for, as the sum says it."""
    for begins, word in _KINDS:
        if reason.startswith(begins):
            return word
    return reason.removeprefix("bought ").removeprefix("sold ")


def _sums(simulation: Mapping[str, Any], coin: Mapping[str, int]) -> list[str]:
    """What came in and what went out, each a line, with the most of what for."""
    out = []
    for word, rows in (("came in", {key: value for key, value in coin.items() if value > 0}),
                       ("went out", {key: -value for key, value in coin.items() if value < 0})):
        if not rows:
            continue
        most = sorted(rows.items(), key=lambda row: (-row[1], row[0]))
        named = [key if len(most) == 1 else f"{coins(copper, simulation)} for {key}" for key, copper in most[:MOST_SUMS]]
        rest = sum(copper for _key, copper in most[MOST_SUMS:])
        named += [f"{coins(rest, simulation)} for other things"] if rest else []
        out.append(f"In all {coins(sum(rows.values()), simulation)} {word}: {listed(named)}.")
    return out


def left(now: int, end: int) -> str:
    """The card's word for the days that are left: "the other three days"."""
    if end - now < DAY - 60:
        return "the rest of the day"
    days = max(1, round((end - now) / DAY))
    return "the other day" if days == 1 else f"the other {counted(days)} days"


__all__ = ["DAY", "Lived", "MOST_TOLD", "Page", "day_of", "left", "ordinal", "page"]

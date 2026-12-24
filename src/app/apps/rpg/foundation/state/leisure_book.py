"""The ``leisure`` part (docs/rpg/design/leisure.md, section 3): games, wagers and contests. Written through the reducer
alone; what a change does to the part is here. Pure.

- ``winnings``: by market, ``day`` and ``net``, what the hero is ahead there that day;
- ``sittings``: by person, ``day``, ``count`` and ``cheated``;
- ``purses``: by person, ``day``, ``had`` and ``left``: what they brought to lose, and what is left of it;
- ``last_win``: ``who``, ``market``, ``day``, ``amount``, ``minute``: the stake that can be given back;
- ``goodwill``: by person, ``since`` and ``given``: the regard of these seven days;
- ``barred``: by person, the day until which they don't play with the hero;
- ``contests``: by id, the contests the hero entered or watched. Never dropped: a contest is decided once.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_str as _s

WINNINGS, SITTINGS, PURSES, LAST_WIN = "winnings", "sittings", "purses", "last_win"
GOODWILL, BARRED, CONTESTS = "goodwill", "barred", "contests"
WEEK = 7
GOODWILL_MOST = 2


class LeisureRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def part_of(part: Mapping[str, Any] | None) -> dict[str, Any]:
    """The part with every key it may have, copied one level down."""
    raw = _d(part)
    return {key: dict(_d(raw.get(key))) for key in
            (WINNINGS, SITTINGS, PURSES, LAST_WIN, GOODWILL, BARRED, CONTESTS)}


def of_day(rows: Any, key: str, day: int) -> dict[str, Any]:
    """The row of ``key`` when it is that day's; an older one counts for nothing."""
    row = _d(_d(rows).get(key))
    return row if row and _i(row.get("day")) == day else {}


def net(part: Mapping[str, Any] | None, market: str, day: int) -> int:
    return _i(of_day(_d(part).get(WINNINGS), market, day).get("net"))


def _won(out: dict[str, Any], market: str, day: int, delta: int) -> None:
    """The day's net winnings in a market moved; an older day is not opened again once a later one is written."""
    if not market or not delta or _i(_d(out[WINNINGS].get(market)).get("day"), -1) > day:
        return
    out[WINNINGS][market] = {"day": day, "net": net(out, market, day) + delta}


def _goodwill(out: dict[str, Any], who: str, day: int, given: int, *, begins: bool) -> None:
    row = _d(out[GOODWILL].get(who))
    if row and day < _i(row.get("since")) + WEEK:
        row = {**row, "given": _i(row.get("given")) + given}
    elif begins or given:
        row = {"since": day, "given": given}
    if _i(row.get("given")) > GOODWILL_MOST:
        raise LeisureRefused(f"{who} has given all the regard of this week")
    if row:
        out[GOODWILL][who] = row


def _played(out: dict[str, Any], change: Any) -> None:
    who, day = change.who, change.day
    seat = of_day(out[SITTINGS], who, day)
    if change.cheat and seat.get("cheated") is True:
        raise LeisureRefused(f"the hero has cheated {who} already that day")
    out[SITTINGS][who] = {"day": day, "count": _i(seat.get("count")) + 1,
                          "cheated": bool(change.cheat) or seat.get("cheated") is True}
    purse = of_day(out[PURSES], who, day) or (
        {"day": day, "had": change.brought, "left": change.brought} if change.brought is not None else {})
    out[LAST_WIN] = {}
    if change.stake and change.result in {"won", "lost"}:
        won, left, had = change.result == "won", _i(purse.get("left")), _i(purse.get("had"))
        if won and left < change.stake:
            raise LeisureRefused(f"{who} has no {change.stake} left to lose")
        purse = {"day": day, "had": had, "left": left - change.stake if won else min(had, left + change.stake)}
        _won(out, change.market, day, change.stake if won else -change.stake)
        if won:
            out[LAST_WIN] = {"who": who, "market": change.market, "day": day, "amount": change.stake,
                             "minute": change.minute}
    if purse:
        out[PURSES][who] = purse
    _goodwill(out, who, day, change.goodwill, begins=change.result != "void")
    out[BARRED] = {one: until for one, until in out[BARRED].items() if _i(until) > day}
    for one in change.barred:
        out[BARRED][one] = max(change.barred_until, _i(out[BARRED].get(one)))


def _returned(out: dict[str, Any], change: Any) -> None:
    last = out[LAST_WIN]
    if _s(last.get("who")) != change.who or _i(last.get("amount")) != change.amount:
        raise LeisureRefused("there is no such stake to give back")
    day, market = _i(last.get("day")), _s(last.get("market"))
    _won(out, market, day, -change.amount)
    if purse := of_day(out[PURSES], change.who, day):
        out[PURSES][change.who] = {**purse, "left": min(_i(purse.get("had")), _i(purse.get("left")) + change.amount)}
    _goodwill(out, change.who, day, change.goodwill, begins=False)
    out[LAST_WIN] = {}


def _entered(out: dict[str, Any], change: Any) -> None:
    if change.contest_id in out[CONTESTS]:
        raise LeisureRefused(f"{change.contest_id} was entered already")
    out[CONTESTS][change.contest_id] = {
        "settlement": change.settlement, "market": change.market, "day": change.day, "festival": change.festival,
        "game": change.game, "name": change.name, "fee": change.fee, "entered": True}
    _won(out, change.market, change.day, -change.fee)


def _resolved(out: dict[str, Any], change: Any) -> None:
    row = _d(out[CONTESTS].get(change.contest_id))
    if row.get("result"):
        raise LeisureRefused(f"{change.contest_id} was decided already")
    out[CONTESTS][change.contest_id] = {
        "settlement": change.settlement, "market": change.market, "day": change.day, "festival": change.festival,
        "game": change.game, "name": change.name, "fee": _i(row.get("fee")), "entered": row.get("entered") is True,
        "result": "cancelled" if change.cancelled else "decided", "minute": change.minute,
        **({} if change.cancelled else {
            "entrants": list(change.entrants), "winner": change.winner, "second": change.second,
            "first_prize": change.first_prize, "second_prize": change.second_prize, "short": change.short,
            "thing": change.thing, "bouts": [bout.model_dump(mode="json") for bout in change.bouts]}),
        "paid": change.paid}
    _won(out, change.market, change.day, change.paid)


_APPLIES = {"game_played": _played, "stake_returned": _returned, "contest_entered": _entered,
            "contest_resolved": _resolved}


def apply(part: Mapping[str, Any] | None, change: Any) -> dict[str, Any]:
    """The part after one change, without its empty keys."""
    out = part_of(part)
    _APPLIES[change.type](out, change)
    return {key: value for key, value in out.items() if value}


__all__ = ["BARRED", "CONTESTS", "GOODWILL", "GOODWILL_MOST", "LAST_WIN", "LeisureRefused", "PURSES", "SITTINGS", "WEEK",
           "WINNINGS", "apply", "net", "of_day", "part_of"]

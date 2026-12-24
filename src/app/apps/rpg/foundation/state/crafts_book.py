"""The ``crafts`` part (docs/rpg/design/professions.md, section 10): the hero's trades. Absent until first used, which
reads as nobody's apprentice. Written through the reducer alone; what a change does to the part is here. Pure.

- ``trades``: by trade, ``level``, ``practice``, ``master_met``, ``masterpiece``; at most ``TRADES_MOST``;
- ``days``: by trade, kept or given up: ``day``, ``points`` (that day's) and ``repeat_day``;
- ``left``: the trades given up and not begun again;
- ``lesson_day``: the day of the last lesson, in any trade;
- ``hours``: ``day`` and ``minutes``, what the hero's hands have done that day;
- ``patterns``: by definition, ``how``, ``from``, ``at``;
- ``made``: by definition, how many counted, 0 to ``MADE_MOST``; ``apart``: how many were taken apart, up to two;
- ``stands``: by place, by good, ``left`` (sixtieths of a unit) and ``day``; ``finds``: those found that are there once;
- ``favours``: by person, the quest a pattern was given for, or nothing for a friend's;
- ``orders``: by settlement, the day of the last ``offer`` and of the last ``broken`` one;
- ``untold``: a campaign from before the trades, until its first turn has said what has changed.

Nothing of it is cut short: each row keeps a rule ("the first time", "once"), and every key is something the world has.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s

TRADES, DAYS, LEFT, LESSON_DAY, HOURS = "trades", "days", "left", "lesson_day", "hours"
PATTERNS, MADE, APART, STANDS, FINDS = "patterns", "made", "apart", "stands", "finds"
FAVOURS, ORDERS, UNTOLD = "favours", "orders", "untold"
LEARNING, ABLE, MASTER = "learning", "able", "master"
TRADES_MOST = 3
MADE_MOST = 5
APART_MOST = 2
STAND_PARTS = 60  # a stand counts sixtieths of a unit


class CraftsRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def part_of(part: Mapping[str, Any] | None) -> dict[str, Any]:
    """The part with every key it may have, copied one level down."""
    raw = _d(part)
    out: dict[str, Any] = {key: dict(_d(raw.get(key))) for key in
                           (TRADES, DAYS, HOURS, PATTERNS, MADE, APART, STANDS, FAVOURS, ORDERS)}
    out[LEFT] = [_s(trade) for trade in _l(raw.get(LEFT))]
    out[FINDS] = [_s(found) for found in _l(raw.get(FINDS))]
    if raw.get(LESSON_DAY) is not None:
        out[LESSON_DAY] = _i(raw.get(LESSON_DAY))
    if raw.get(UNTOLD) is True:
        out[UNTOLD] = True
    return out


def _trade(out: dict[str, Any], change: Any) -> None:
    row = dict(_d(out[TRADES].get(change.trade)))
    if not row and len(out[TRADES]) >= TRADES_MOST:
        raise CraftsRefused(f"no more than {TRADES_MOST} trades at once")
    for key in ("master_met", "masterpiece"):
        named = getattr(change, key)
        if named and row.get(key):
            raise CraftsRefused(f"{change.trade} has its {key} already")
        if named:
            row[key] = named
    out[TRADES][change.trade] = {**row, "level": change.level, "practice": change.practice}
    day = {"day": change.day, "points": change.day_points}
    repeat = change.repeat_day if change.repeat_day is not None else _d(out[DAYS].get(change.trade)).get("repeat_day")
    out[DAYS][change.trade] = {**day, **({"repeat_day": repeat} if repeat is not None else {})}
    if change.lesson_day is not None:
        out[LESSON_DAY] = change.lesson_day
    out[LEFT] = [trade for trade in out[LEFT] if trade != change.trade]


def _leave(out: dict[str, Any], change: Any) -> None:
    if change.trade not in out[TRADES]:
        raise CraftsRefused(f"{change.trade} is no trade of the hero's")
    del out[TRADES][change.trade]
    out[LEFT] = sorted({*out[LEFT], change.trade})
    for definition_id in change.definitions:
        if definition_id in out[MADE]:
            out[MADE][definition_id] = 0
        out[APART].pop(definition_id, None)


def _stand(out: dict[str, Any], change: Any) -> None:
    kept = {good: row for good, row in _d(out[STANDS].get(change.place_id)).items() if good not in change.full}
    out[STANDS][change.place_id] = {**kept,
                                    change.good: {"left": change.left, "day": change.day}}
    if change.found:
        if change.found in out[FINDS]:
            raise CraftsRefused(f"{change.found} was found already")
        out[FINDS] = sorted([*out[FINDS], change.found])


def apply(part: Mapping[str, Any] | None, change: Any) -> dict[str, Any]:  # noqa: C901 - one branch per change type
    out = part_of(part)
    kind = change.type
    if kind == "trade_changed":
        _trade(out, change)
    elif kind == "hands_used":
        hours = out[HOURS]
        before = _i(hours.get("minutes")) if hours and _i(hours.get("day"), -1) == change.day else 0
        out[HOURS] = {"day": change.day, "minutes": before + change.minutes}
    elif kind == "trade_left":
        _leave(out, change)
    elif kind == "pattern_learned":
        if change.definition_id in out[PATTERNS]:
            raise CraftsRefused(f"the pattern of {change.definition_id} is known already")
        out[PATTERNS][change.definition_id] = {"how": change.how, "from": change.source, "at": change.at}
        if change.how == "favour":
            if change.source in out[FAVOURS]:
                raise CraftsRefused(f"{change.source} gave a pattern for a favour already")
            out[FAVOURS][change.source] = change.quest
    elif kind == "piece_made":
        out[MADE][change.definition_id] = min(MADE_MOST, _i(out[MADE].get(change.definition_id)) + int(change.counted))
    elif kind == "piece_taken_apart":
        out[APART][change.definition_id] = min(APART_MOST, _i(out[APART].get(change.definition_id)) + 1)
    elif kind == "stand_worked":
        _stand(out, change)
    elif kind == "order_marked":
        out[ORDERS][change.settlement] = {**_d(out[ORDERS].get(change.settlement)),
                                          ("broken" if change.broken else "offer"): change.day}
    elif kind == "trades_told":
        out.pop(UNTOLD, None)
    else:  # pragma: no cover - the reducer sends its own changes only
        raise CraftsRefused(f"{kind} is no change of crafts")
    return {key: value for key, value in out.items() if value or key == LESSON_DAY}


__all__ = ["ABLE", "APART", "CraftsRefused", "DAYS", "FAVOURS", "FINDS", "HOURS", "LEARNING", "LEFT", "LESSON_DAY",
           "MADE", "MASTER", "ORDERS", "PATTERNS", "STANDS", "STAND_PARTS", "TRADES", "TRADES_MOST", "UNTOLD",
           "apply", "part_of"]

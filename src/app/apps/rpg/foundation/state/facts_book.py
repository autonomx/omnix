"""The world's facts and the ones that wait (docs/rpg/design/delayed-consequences.md, sections 3 and 7): what a write,
a claim, a word heard and a landing leave on a fact's row, and the ``later_facts`` part. Written by its changes alone,
through the reducer. Pure.

A fact's row: ``{"value", "source", "known", "told", "tick"}``, and since document version 68 ``order`` (the last deed
about it), ``value_order`` (the deed that made the value what it is), ``because`` when it has a cause, and ``heard``
while the hero knows something of the fact but not what is so: ``{"value", "told", "because", "value_order"}`` as they
last knew it. A row from before has no numbers and counts as 0.

``later_facts``: ``{"made": [ids], "order": the last number given, "rows": {id: row}}``. ``made`` keeps the address of
each counted deed (``deed:<id>``) beside the rows' ids (``<address>#<id>``): both are made once in a campaign.

The game master's rows (section 6) are named here, ``game_master:<order>``, and are not kept in ``made``: an order is
never given twice. What it had dropped stays in ``dropped`` for ``DROPPED_DAYS``, ``[{"fact", "told", "day"}]``, so
that it is not proposed again at once; there while there is one. It is cleaned as each one is added, and since at most
three wait at a time, each for two days or more, it never holds more than 45.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    DeedCounted,
    FactClaimed,
    FactLearned,
    FactSet,
    LaterFactSet,
    LaterFactSettled,
)

MADE, ORDER, ROWS, DROPPED = "made", "order", "rows", "dropped"
GAME_MASTER = "game_master"  # the source of every fact the game master proposed
DROPPED_DAYS = 30
_TOLD_BY = ("value", "told", "because")  # what a word carries of a fact, and what the hero keeps of one


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


class FactsRefused(ValueError):
    """A change the facts refuse; the reducer turns it into ``ChangeRejected``."""


def same_value(one: Any, other: Any) -> bool:
    """Whether two fact values are one: ``True`` is not ``1``."""
    return isinstance(one, bool) == isinstance(other, bool) and one == other


def holds_already(row: Any, value: Any) -> bool:
    return isinstance(row, Mapping) and "value" in row and same_value(row["value"], value)


def words_alike(text: Any) -> str:
    """A name or a line as it is compared (section 6): without case, punctuation or spaces. "" for one with none but
    those, which is like no other."""
    folded = unicodedata.normalize("NFKC", _s(text)).casefold()
    return "".join(char for char in folded if unicodedata.category(char)[0] not in "PZC")


def known_as_it_is(row: Any) -> bool:
    """Whether the hero knows a fact as it is, not only as it once was."""
    return isinstance(row, Mapping) and row.get("known") is True and not row.get("heard")


def facts_as_known(facts: Any) -> dict[str, dict[str, Any]]:
    """The hero's view of the world's facts, by id: each fact they know something of, with the value, the line and the
    cause as they know them. All that shows or tells what the hero knows reads this."""
    view: dict[str, dict[str, Any]] = {}
    for fact, row in sorted(_d(facts).items()):
        held = _d(row)
        if held.get("known") is True:
            known = _d(held.get("heard")) or held
            view[_s(fact)] = {"value": known.get("value"), "told": _s(known.get("told")),
                              "because": _s(known.get("because"))}
    return view


def line_and_cause(row: Mapping[str, Any]) -> str:
    """A fact's line for the hero's own record: what is told, then why."""
    return " ".join(part for part in (_s(row.get("told")), _s(row.get("because"))) if part)


def journal_lines(facts: Any) -> list[str]:
    """"What has changed": the line of each fact the hero knows, and its cause."""
    return [line_and_cause(row) for row in facts_as_known(facts).values() if row["told"]]


def written(held: Any, change: FactSet | FactClaimed, *, order: int, tick: int) -> dict[str, Any]:
    """A fact's row after a write. The value it has already makes the write a claim, whichever change brought it: the
    number rises, and the value's number, source, line and cause stay with the deed that made it so."""
    row = _d(held)
    if holds_already(held, change.value):
        out = {**row, "order": max(order, _int(row.get("order"))), "value_order": _int(row.get("value_order"))}
        if change.told and not row.get("told"):
            out["told"] = change.told
            if change.because:
                out["because"] = change.because
        if change.known:
            out["known"] = True
            out.pop("heard", None)
        return out
    out = {"value": change.value, "source": change.source, "known": change.known, "told": change.told, "tick": tick,
           "order": order, "value_order": order}
    if change.because:
        out["because"] = change.because
    if not change.known and row.get("known") is True:
        out.update(known=True, heard=_d(row.get("heard")) or _as_told(row, _int(row.get("value_order"))))
    return out


def _as_told(row: Mapping[str, Any], number: int) -> dict[str, Any]:
    return {"value": row.get("value"), "told": _s(row.get("told")), "because": _s(row.get("because")),
            "value_order": number}


def learned(held: Any, change: FactLearned, word: Any) -> dict[str, Any]:
    """A fact's row after the hero learned of it. Without a word they learn what is so; a word teaches what it tells:
    the fact as it is while its value has held ever since, else what was so then, if that is newer than what they
    knew. Orders are compared, never values."""
    if not isinstance(held, Mapping):
        raise FactsRefused(f"no fact {change.fact_id} holds")
    row = dict(held)
    as_it_is = {**{key: value for key, value in row.items() if key != "heard"}, "known": True}
    if not change.word_id:
        return as_it_is
    told = next((_d(entry) for entry in _l(_d(word).get("facts")) if _s(_d(entry).get("fact")) == change.fact_id), {})
    value_order = _int(row.get("value_order"))
    if "fact_order_at_creation" not in told:  # a word from before the numbers
        return as_it_is if not value_order else row
    number = _int(told["fact_order_at_creation"])
    if number >= value_order:
        return as_it_is
    if row.get("known") is not True or number > _int(_d(row.get("heard")).get("value_order")
                                                     if row.get("heard") else value_order):
        return {**row, "known": True, "heard": _as_told(told, number)}
    return row


def carried(word: Mapping[str, Any], facts: Any) -> dict[str, Any]:
    """A word as it is made, each of its facts with what it tells: the fact's value, line, cause and order as they
    stand now. Nothing of a fact with no row. In the document only: the change, and so the turn's report, goes
    without them."""
    rows = _d(facts)
    entries = []
    for entry in _l(word.get("facts")):
        kept = _d(entry)
        row = rows.get(_s(kept.get("fact")))
        if isinstance(row, Mapping):
            kept = {**kept, **{key: row[key] for key in _TOLD_BY if key in row},
                    "fact_order_at_creation": _int(row.get("order"))}
        entries.append(kept)
    return {**word, "facts": entries} if entries else dict(word)


def part_of(part: Any) -> dict[str, Any]:
    raw = _d(part)
    return {MADE: [_s(row) for row in _l(raw.get(MADE))], ORDER: _int(raw.get(ORDER)),
            ROWS: {_s(key): dict(_d(row)) for key, row in sorted(_d(raw.get(ROWS)).items())},
            **({DROPPED: [dict(_d(row)) for row in _l(raw[DROPPED])]} if raw.get(DROPPED) else {})}


def dropped_lately(part: Any, day: int) -> list[dict[str, Any]]:
    """What the game master had dropped in the ``DROPPED_DAYS`` before ``day``."""
    return [_d(row) for row in _l(_d(part).get(DROPPED)) if day - _int(_d(row).get("day")) < DROPPED_DAYS]


def next_order(part: Any) -> int:
    return _int(_d(part).get(ORDER)) + 1


def apply(part: Any, change: LaterFactSet | LaterFactSettled | DeedCounted) -> dict[str, Any]:
    """The part after a row is written down or settled, or a deed counted. An id already made is left out, and takes no
    number."""
    out = part_of(part)
    if isinstance(change, DeedCounted):
        if change.source not in out[MADE]:
            out[MADE].append(change.source)
        return out
    if isinstance(change, LaterFactSettled):
        if change.row_id not in out[ROWS]:
            raise FactsRefused(f"no later fact {change.row_id} waits")
        row = out[ROWS].pop(change.row_id)
        if row.get("source") == GAME_MASTER and change.outcome == "dropped":
            out[DROPPED] = [*dropped_lately(out, change.day),
                            {"fact": _s(row.get("fact")), "told": _s(row.get("told")), "day": change.day}]
        return out
    if bool(change.row_id) == (change.source == GAME_MASTER):
        raise FactsRefused("a later fact is named by its author, and the game master's by its order")
    if change.row_id in out[MADE]:
        return out
    out[ORDER] += 1
    identity = change.row_id or f"{GAME_MASTER}:{out[ORDER]}"
    if change.row_id:
        out[MADE].append(change.row_id)
    out[ROWS][identity] = {
        "source": change.source, "fact": change.fact_id, "value": change.value, "due": change.due,
        "told": change.told, "because": change.because, "told_at": change.told_at, "silent": change.silent,
        "unless": dict(change.unless), "needs_alive": change.needs_alive, "order": out[ORDER]}
    out[ROWS] = dict(sorted(out[ROWS].items()))
    return out


def waiting(rows: Any) -> Iterable[tuple[str, dict[str, Any]]]:
    """The rows that wait, the newest deed first."""
    return sorted(((_s(key), _d(row)) for key, row in _d(rows).items()),
                  key=lambda pair: (-_int(pair[1].get("order")), pair[0]))

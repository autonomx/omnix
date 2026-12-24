"""Other people's acts, as the law section keeps them (docs/rpg/design/undertakings.md, sections 7 and 14). Pure.

The part ``law.others``: ``acts`` by id, and ``past``, each law's own count of acts folded away. It is apart from the
hero's acts and cases, whose count of the past tells a first offence from a second: nobody else's may enter it.

An act's row: its id, kind, law, place, the account robbed and the one that filled it, the coin taken, the minute and
the day, the undertaking it came from; ``seen`` (who noticed, what each decided, when it is due, and whether it has been
carried out); ``evidence`` found (each with its kind, source, day, whom it points to and how: ``name`` or ``face``);
the case's ``state`` (``unknown``, ``reported``, ``settled``, ``closed``); and its ``doers``, **each with a state of
their own**, since one may be caught while the other runs: ``free``, ``charged``, ``held`` (where, until a day),
``sought`` (where they hide, the reward in meals, since when, and whether it was paid), ``dropped``, ``served``,
``dead``.

At most ``MOST`` acts are kept. A settled or closed one is folded first into its law's count, never one with a doer
still held or sought. ``hero_saw`` marks an act the hero saw done, who may then speak at its doer's hearing: a held
doer's row has the day of it (``hearing``), what the hero ``spoke`` there and what it ``found``
(stealth-and-intrigue.md, section 13).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

OTHERS = "others"
ACTS = "acts"
PAST = "past"
MOST = 60
CASE_STATES = ("unknown", "reported", "settled", "closed")
DOER_STATES = ("free", "charged", "held", "sought", "dropped", "served", "acquitted", "dead")
OUT = frozenset({"held", "sought"})  # a doer the law still has, or is still after
EVIDENCE = ("witness", "seen_before", "tool", "told")


class OthersRefused(ValueError):
    """A change ``others`` cannot take."""


def _d(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _s(value: Any) -> str:
    return value if isinstance(value, str) else ""


def part(section: Mapping[str, Any]) -> dict[str, Any]:
    raw = _d(section.get(OTHERS))
    return {ACTS: {key: _d(row) for key, row in _d(raw.get(ACTS)).items()}, PAST: _d(raw.get(PAST))}


def _act(raw: Mapping[str, Any]) -> dict[str, Any]:
    act_id, place = _s(raw.get("id")), _s(raw.get("place_id"))
    doers = [_s(npc) for npc in raw.get("doers") or () if _s(npc)] if not isinstance(raw.get("doers"), Mapping) \
        else sorted(_d(raw.get("doers")))
    if not act_id or not place or not doers:
        raise OthersRefused("another person's act has an id, a place and its doers")
    if "hero" in doers:
        raise OthersRefused("the hero's acts are the hero's record")
    state = _s(raw.get("state")) or "unknown"
    if state not in CASE_STATES:
        raise OthersRefused(f"no such state of a case: {state}")
    row = {key: raw[key] for key in ("kind", "law_id", "account", "from", "undertaking", "victim", "band",
                                     "looks_at", "cover", "hero_saw") if raw.get(key) not in (None, "", 0)}
    row.update({"id": act_id, "place_id": place, "coins": max(0, int(raw.get("coins") or 0)),
                "minute": int(raw.get("minute") or 0), "day": int(raw.get("day") or 0),
                "seen": [{**_d(seen), "done": _s(_d(seen).get("done"))} for seen in raw.get("seen") or ()],
                "evidence": [_d(piece) for piece in raw.get("evidence") or ()], "state": state,
                "doers": {npc: {"state": "free"} for npc in doers}})
    return row


def _folded(acts: dict[str, dict[str, Any]], past: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Over ``MOST`` acts, the oldest settled or closed ones with no doer held or sought go into their law's count."""
    spare = len(acts) - MOST
    if spare <= 0:
        return acts, past
    done = sorted((row for row in acts.values() if row.get("state") in ("settled", "closed")
                   and not any(_d(doer).get("state") in OUT for doer in _d(row.get("doers")).values())),
                  key=lambda row: (int(row.get("minute") or 0), _s(row.get("id"))))
    past = dict(past)
    for row in done[:spare]:
        acts.pop(_s(row.get("id")), None)
        law = _s(row.get("law_id")) or "none"
        past[law] = int(past.get(law) or 0) + 1
    return acts, dict(sorted(past.items()))


def apply(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """The law section after one of other people's changes."""
    kept = part(section)
    acts, past = kept[ACTS], kept[PAST]
    kind = change.type
    if kind == "other_act_committed":
        row = _act(change.act)
        if row["id"] in acts:
            raise OthersRefused(f"act {row['id']} is already kept")
        acts[row["id"]] = row
        acts, past = _folded(acts, past)
    elif kind == "other_act_moved":
        row = acts.get(change.act_id)
        if row is None:
            raise OthersRefused(f"no act {change.act_id}")
        if change.state:
            row["state"] = change.state
        row["evidence"] = [*row.get("evidence", []), *(_d(piece) for piece in change.evidence)]
        seen = [dict(item) for item in row.get("seen", [])]
        for item in seen:
            if _s(item.get("npc_id")) in change.done and not item.get("done"):
                item["done"] = change.done[_s(item.get("npc_id"))]
        row["seen"] = seen
        if change.lost:
            if row.get("lost"):
                raise OthersRefused("a watch loses a piece of a case once")
            row["lost"] = True
        if change.day:
            row["looked"] = change.day
        acts, past = _folded(acts, past)
    elif kind == "other_doer_moved":
        row = acts.get(change.act_id)
        if row is None or change.npc_id not in _d(row.get("doers")):
            raise OthersRefused(f"{change.npc_id} did not do {change.act_id}")
        doer: dict[str, Any] = {"state": change.state, "since": change.day}
        if change.state in ("held", "sought"):
            doer["place_id"] = change.place_id
        if change.state == "held":
            doer["until"] = change.until
            doer.update({key: value for key in ("hearing", "spoke", "found") if (value := getattr(change, key))})
        if change.state == "sought":
            doer["wanted"] = {"reward": change.reward, "since": change.day, "paid": False}
        row["doers"] = dict(sorted({**_d(row.get("doers")), change.npc_id: doer}.items()))
    elif kind == "person_delivered":
        found = False
        for row in acts.values():
            doer = _d(_d(row.get("doers")).get(change.npc_id))
            if not doer or doer.get("state") not in ("free", "charged", "sought"):
                continue
            wanted = {**_d(doer.get("wanted")), "paid": True} if doer.get("wanted") else None
            row["doers"] = {**_d(row.get("doers")), change.npc_id: {
                "state": "held", "since": doer.get("since", 0), "place_id": change.place_id, "until": change.until,
                **({"wanted": wanted} if wanted else {}), **({"hearing": change.hearing} if change.hearing else {})}}
            found = True
        if not found:
            raise OthersRefused(f"{change.npc_id} is wanted for no act of theirs")
    else:  # pragma: no cover - the law book sends only these
        raise OthersRefused(f"not another person's change: {kind}")
    return {**section, OTHERS: {ACTS: dict(sorted(acts.items())), PAST: past}}


def acts_of(section: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return part(section)[ACTS]


__all__ = ["ACTS", "CASE_STATES", "DOER_STATES", "EVIDENCE", "MOST", "OTHERS", "OUT", "OthersRefused", "PAST",
           "acts_of", "apply", "part"]

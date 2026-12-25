"""The ``undertakings`` part's reductions (docs/rpg/design/undertakings.md, sections 3, 4 and 14), called only by the
reducer.

The part is ``{"troubles", "live", "ended", "rested", "bents", "places", "made", "known", "roads"}``:

- ``troubles``: by id, each ``{"id", "who", "kind", "about", "sum", "cause", "since", "state", "counted_from",
  "answering", "tried", "again", "found", "road_open", "settled"}`` (``again``: by a way tried, the day it was only talked
  out of or put off; ``found``: the coin given or lent for it so far; ``road_open``: the day the trade a road trouble
  waits for came back; each only once it is so; life-stories.md, section 5); at most ``TROUBLES_OPEN`` open, and the last ``TROUBLES_SETTLED_KEPT`` settled
  without their counting (``collect`` and talk read how one was settled);
- ``live``: by id, each undertaking's record (section 3), at most ``LIVE_MOST``;
- ``ended``: the last ``ENDED_KEPT``, oldest first, each only its ``ENDED_FIELDS`` and the day it ended;
- ``rested``: each person's last day in one, for ``REST_KEPT_DAYS``;
- ``bents``: whose bent is who they are (section 4), by id;
- ``places``: each active settlement's ``{"since", "ended": {kind: day}}``;
- ``roads``: by keeper, the day their last road trouble ended, for ``ROAD_KEPT_DAYS``; only while any is kept;
- ``made``: how many troubles and undertakings were ever made, so an id is never used twice;
- ``known``: what the hero knows (section 8), by undertaking, ``{"since", "facts": [{"fact", "value", "how", "source",
  "day", "state"}]}``, each fact apart because some will be wrong: ``heard``, ``confirmed`` by a second source or their
  own eyes, ``contradicted`` when two disagree; at most ``KNOWN_MOST``, the oldest that has ended dropped first.

A live undertaking also keeps the hero's side of it (section 10): ``hero``, ``{"part", "by", "since", "did"}``, the
hero's part and the last ``HERO_DID_MOST`` things they did in it; and ``doubts``, by member, ``{"held": [{"what",
"event", "source", "seen_by", "weight", "day", "answered"}], "acted": {"level", "day"}}``. A member acts one level
further at most once a day, and only past the level before (``DoubtActed``): the rule of warning, kept here.

``apply`` takes the part and returns it after the change; what the part can't take raises ``UndertakingsRefused``,
which the reducer turns into ``ChangeRejected``. The pot's coin is the coin book's, moved by the reducer beside it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

from .changes import (
    CharacterKept,
    DoubtActed,
    DoubtAnswered,
    DoubtRaised,
    HeroPartChanged,
    MemberChanged,
    PlanChanged,
    RoadWatched,
    SettlementWoke,
    StepPlanned,
    StepTaken,
    TroubleBegan,
    TroubleEased,
    TroubleSettled,
    UndertakingBegan,
    UndertakingEnded,
    UndertakingLearned,
    UndertakingSettled,
    WindowOpened,
)

TROUBLES = "troubles"
LIVE = "live"
ENDED = "ended"
RESTED = "rested"
BENTS = "bents"
PLACES = "places"
MADE = "made"
KNOWN = "known"
ROADS = "roads"  # by keeper, the day their last trouble the road brought ended (only while any is kept)

TROUBLES_OPEN = 60
TROUBLES_SETTLED_KEPT = 10
LIVE_MOST = 12
ENDED_KEPT = 20
BENTS_MOST = 200  # whose character is kept; then only the known or kept begin one (rules/undertakings/choose.py)
KNOWN_MOST = 20  # undertakings the hero knows of, kept; the oldest ended go first
FACTS_MOST = 12  # facts kept of one
HERO_DID_MOST = 16  # what the hero did in one, kept (coin they put in it besides)
HELD_MOST = 12  # doubts kept of one member
ROAD_KEPT_DAYS = 60  # and how long that day is kept (``rules/life_stories/road.py``: not again before)
REST_KEPT_DAYS = 30  # a rest older than this is over (``rules/undertakings/figures.REST_DAYS``)
ENDED_FIELDS = ("id", "kind", "settlement", "members", "why", "end", "chain", "hero")

TROUBLE_KINDS = ("owes", "short", "wronged", "missing", "quarrel", "wants_out")
KINDS = ("venture", "burgle", "revenge", "raise_coin", "employment", "collect", "learn", "help", "make_peace", "search",
         "investigate", "sabotage", "blackmail", "courtship", "organize", "rob", "relocate", "fence", "smuggle")
# the closed list as built so far; the rest of section 5 joins it a group at a time
STAGES = ("idea", "getting_ready", "doing", "follows")
ROLES = ("leader", "partner", "hand")
DOES = ("recruit", "look_over", "get_tool", "get_paper", "raise_sum", "find_place", "ask_about", "bring_thing")
STEP_STATES = ("planned", "under_way", "done", "failed", "missed", "spoiled")
FINDINGS = ("hours", "lock", "way_in", "tool", "sum", "pitch", "goods", "person", "lead")


class UndertakingsRefused(ValueError):
    """A change the part can't take."""


def _part(part: Mapping[str, Any]) -> dict[str, Any]:
    raw = _d(part)
    return {TROUBLES: {_s(key): dict(_d(row)) for key, row in _d(raw.get(TROUBLES)).items()},
            LIVE: {_s(key): dict(_d(row)) for key, row in _d(raw.get(LIVE)).items()},
            ENDED: [dict(_d(row)) for row in _l(raw.get(ENDED))],
            RESTED: {_s(key): int(value or 0) for key, value in _d(raw.get(RESTED)).items()},
            BENTS: [_s(npc) for npc in _l(raw.get(BENTS)) if _s(npc)],
            PLACES: {_s(key): dict(_d(row)) for key, row in _d(raw.get(PLACES)).items()},
            MADE: int(raw.get(MADE) or 0),
            KNOWN: {_s(key): dict(_d(row)) for key, row in _d(raw.get(KNOWN)).items()},
            **({ROADS: {_s(key): int(value or 0) for key, value in _d(raw.get(ROADS)).items()}}
               if raw.get(ROADS) else {})}


def _set(row: Mapping[str, Any], *keep: str) -> dict[str, Any]:
    """A row with only what is set (and ``keep`` always): readers take a missing field as empty."""
    return {key: value for key, value in row.items() if key in keep or value not in ("", [], {}, None)}


def _open(part: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [row for row in _d(part.get(TROUBLES)).values() if _s(_d(row).get("state")) == "open"]


def _trouble(raw: Mapping[str, Any]) -> dict[str, Any]:
    if _s(raw.get("kind")) not in TROUBLE_KINDS:
        raise UndertakingsRefused(f"no such trouble: {_s(raw.get('kind')) or '?'}")
    if not _s(raw.get("id")) or not _s(raw.get("who")):
        raise UndertakingsRefused("a trouble has an id and someone it is theirs")
    if not _s(_d(raw.get("cause")).get("from")):
        raise UndertakingsRefused("a trouble says what it came from")
    since = int(raw.get("since") or 0)
    return _set({"id": _s(raw.get("id")), "who": _s(raw.get("who")), "kind": _s(raw.get("kind")),
                 "about": _s(raw.get("about")), "sum": max(0, int(raw.get("sum") or 0)),
                 "cause": dict(_d(raw.get("cause"))), "since": since, "state": "open", "counted_from": since},
                "since", "counted_from")


def _pruned(troubles: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The open troubles and the last settled ones, in the order they were made."""
    settled = sorted((row for row in troubles.values() if row.get("state") != "open"),
                     key=lambda row: (int(_d(row.get("settled")).get("day") or 0), _s(row.get("id"))))
    dropped = {_s(row.get("id")) for row in settled[:max(0, len(settled) - TROUBLES_SETTLED_KEPT)]}
    return {key: row for key, row in troubles.items() if key not in dropped}


def _undertaking(raw: Mapping[str, Any], day: int) -> dict[str, Any]:
    if _s(raw.get("kind")) not in KINDS:
        raise UndertakingsRefused(f"no such undertaking: {_s(raw.get('kind')) or '?'}")
    members = [_d(row) for row in _l(raw.get("members"))]
    if not _s(raw.get("id")) or not members or any(_s(row.get("role")) not in ROLES or not _s(row.get("npc_id"))
                                                   for row in members):
        raise UndertakingsRefused("an undertaking has an id and its members, each with a role")
    if any(_s(row.get("npc_id")) == "hero" for row in members):
        raise UndertakingsRefused("the hero's part is kept in ``hero``, never among the members")
    why = _d(raw.get("why"))
    if not (_s(why.get("trouble")) or _s(why.get("aspiration")) or _s(why.get("life"))):
        raise UndertakingsRefused("an undertaking says why it began")
    steps = [_step(row) for row in _l(raw.get("steps"))]
    return _set({"id": _s(raw.get("id")), "kind": _s(raw.get("kind")), "settlement": _s(raw.get("settlement")),
            "members": [{"npc_id": _s(row.get("npc_id")), "role": _s(row.get("role")),
                         "since": int(row.get("since") or day), "in": row.get("in") is not False} for row in members],
            "affected": [_s(npc) for npc in _l(raw.get("affected")) if _s(npc)], "aim": dict(_d(raw.get("aim"))),
            "why": dict(why), "steps": steps, "stage": _s(raw.get("stage")) or "getting_ready",
            "since": int(raw.get("since") or day), "window": dict(_d(raw.get("window"))), "pot": _s(raw.get("pot")),
            "chain": dict(_d(raw.get("chain")))}, "since")


def _step(raw: Mapping[str, Any]) -> dict[str, Any]:
    if not _s(raw.get("step")) or _s(raw.get("does")) not in DOES or not _s(raw.get("who")):
        raise UndertakingsRefused("a step has an id, what it does and who does it")
    if _s(raw.get("state") or "planned") not in STEP_STATES:
        raise UndertakingsRefused(f"no such state of a step: {_s(raw.get('state'))}")
    start, end = int(raw.get("from") or 0), int(raw.get("to") or 0)
    if end < start:
        raise UndertakingsRefused("a step ends after it starts")
    tries = int(raw.get("tries") or 1)
    return _set({"step": _s(raw.get("step")), "does": _s(raw.get("does")), "who": _s(raw.get("who")),
                 "with": _s(raw.get("with")), "at": _s(raw.get("at")), "from": start, "to": end,
                 "needs": dict(_d(raw.get("needs"))), "state": _s(raw.get("state")) or "planned",
                 "gave": dict(_d(raw.get("gave"))), "seen_by": [_s(npc) for npc in _l(raw.get("seen_by")) if _s(npc)],
                 "hero_saw": True if raw.get("hero_saw") is True else None,
                 "by_hero": True if raw.get("by_hero") is True else None,
                 "tries": tries if tries > 1 else None,
                 "way": {key: int(value) for key, value in _d(raw.get("way")).items() if int(value or 0)}},
                "from", "to")


def _live(part: dict[str, Any], undertaking_id: str) -> dict[str, Any]:
    row = part[LIVE].get(undertaking_id)
    if row is None:
        raise UndertakingsRefused(f"no undertaking {undertaking_id} under way")
    return row


def apply(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    out = _part(part)
    if isinstance(change, TroubleBegan):
        row = _trouble(change.trouble)
        if row["id"] in out[TROUBLES]:
            raise UndertakingsRefused(f"trouble {row['id']} is already kept")
        if len(_open(out)) >= TROUBLES_OPEN:
            raise UndertakingsRefused("the record of troubles is full")
        out[TROUBLES][row["id"]] = row
        out[MADE] += 1
    elif isinstance(change, TroubleSettled):
        row = out[TROUBLES].get(change.trouble_id)
        if row is None or row.get("state") != "open":
            raise UndertakingsRefused(f"no open trouble {change.trouble_id}")
        out[TROUBLES][change.trouble_id] = {**{key: value for key, value in row.items()
                                               if key not in ("answering", "counted_from")},
                                            "state": "settled",
                                            "settled": _set({"how": change.how, "day": change.day,
                                                             "cause": dict(change.cause)}, "how", "day")}
        out[TROUBLES] = _pruned(out[TROUBLES])
        if _s(_d(row.get("cause")).get("from")) == "road":
            out[ROADS] = {npc: day for npc, day in sorted({**_d(out.get(ROADS)), _s(row.get("who")): change.day}.items())
                          if change.day - day < ROAD_KEPT_DAYS}
    elif isinstance(change, TroubleEased):
        row = out[TROUBLES].get(change.trouble_id)
        if row is None or row.get("state") != "open" or not int(row.get("sum") or 0):
            raise UndertakingsRefused(f"no open sum {change.trouble_id} to find coin for")
        out[TROUBLES][change.trouble_id] = {**row, "found": min(int(row["sum"]),
                                                                int(row.get("found") or 0) + change.coins)}
    elif isinstance(change, RoadWatched):
        row = out[TROUBLES].get(change.trouble_id)
        if row is None or row.get("state") != "open" or _s(_d(row.get("cause")).get("from")) != "road":
            raise UndertakingsRefused(f"no open trouble {change.trouble_id} the road brought")
        out[TROUBLES][change.trouble_id] = {**{key: value for key, value in row.items() if key != "road_open"},
                                            **({} if change.day is None else {"road_open": change.day})}
    elif isinstance(change, UndertakingBegan):
        day = int(change.undertaking.get("since") or 0)
        row = _undertaking(change.undertaking, day)
        if row["id"] in out[LIVE] or any(_s(old.get("id")) == row["id"] for old in out[ENDED]):
            raise UndertakingsRefused(f"undertaking {row['id']} was already made")
        if len(out[LIVE]) >= LIVE_MOST:
            raise UndertakingsRefused("as many undertakings are under way as the world holds")
        busy = {_s(member.get("npc_id")) for live in out[LIVE].values() for member in _l(live.get("members"))
                if _d(member).get("in") is not False}
        if any(member["npc_id"] in busy for member in row["members"]):
            raise UndertakingsRefused("one undertaking a person at a time")
        trouble = _s(row["why"].get("trouble"))
        if trouble:
            kept = out[TROUBLES].get(trouble)
            if kept is None or kept.get("state") != "open" or _s(kept.get("answering")):
                raise UndertakingsRefused(f"trouble {trouble} is not open to be answered")
            out[TROUBLES][trouble] = {**kept, "answering": row["id"]}  # what answers it, while it does
        out[LIVE][row["id"]] = row
        out[MADE] += 1
    elif isinstance(change, StepPlanned):
        row = _live(out, change.undertaking_id)
        step = _step(change.step)
        steps = [old for old in _l(row.get("steps")) if _s(_d(old).get("step")) != step["step"]]
        row["steps"] = sorted([*steps, step], key=lambda one: _s(one.get("step")))
    elif isinstance(change, StepTaken):
        row = _live(out, change.undertaking_id)
        steps = [dict(_d(old)) for old in _l(row.get("steps"))]
        found = next((old for old in steps if _s(old.get("step")) == change.step_id), None)
        if found is None:
            raise UndertakingsRefused(f"no step {change.step_id} in {change.undertaking_id}")
        if found.get("state") in ("done", "failed", "spoiled"):
            raise UndertakingsRefused(f"step {change.step_id} is already settled")
        found.update({"state": change.state, "gave": {**_d(found.get("gave")), **dict(change.gave)},
                      "seen_by": sorted({*_l(found.get("seen_by")), *change.seen_by}), "taken": change.minute,
                      **({"hero_saw": True} if change.hero_saw else {}),
                      **({"by_hero": True} if change.by_hero else {})})
        row["steps"] = [_set(step, "from", "to") for step in steps]
    elif isinstance(change, UndertakingSettled):
        row = _live(out, change.undertaking_id)
        if row.get("end"):
            raise UndertakingsRefused(f"{change.undertaking_id} is already settled")
        row.update({"stage": "follows", "end": {"result": change.result, "cause": dict(change.cause),
                                               "day": change.day}})
    elif isinstance(change, UndertakingEnded):
        row = out[LIVE].pop(change.undertaking_id, None)
        if row is None:
            raise UndertakingsRefused(f"no undertaking {change.undertaking_id} under way")
        if not row.get("end"):
            raise UndertakingsRefused(f"{change.undertaking_id} ends only once it is settled, with its cause")
        for member in _l(row.get("members")):
            out[RESTED][_s(_d(member).get("npc_id"))] = change.day
        place = _s(row.get("settlement"))
        if place:
            kept = out[PLACES].setdefault(place, {"since": change.day, "ended": {}})
            kept["ended"] = {**_d(kept.get("ended")), _s(row.get("kind")): change.day}
        trouble = _s(_d(row.get("why")).get("trouble"))
        if trouble in out[TROUBLES] and out[TROUBLES][trouble].get("state") == "open":
            kept = out[TROUBLES][trouble]
            cause, kind = _d(_d(row.get("end")).get("cause")), _s(row.get("kind"))
            dropped = "settled_life" in cause  # not a way that failed: it wasn't let run
            tried = sorted({*_l(kept.get("tried")), *([] if dropped else [kind])})
            # a way only talked out of, or put off, may be tried again in time (``troubles.tried``): its day is kept
            again = {key: value for key, value in _d(kept.get("again")).items() if key != kind}
            if "turned" in cause or "more_time" in cause:
                again[kind] = change.day
            # its days begin again, so it isn't gone before its person can try another way (section 4)
            out[TROUBLES][trouble] = {**{key: value for key, value in kept.items() if key not in ("answering", "again")},
                                      "tried": tried, "counted_from": change.day, **({"again": again} if again else {})}
        # what an ended one leaves: who, what and how it came out, never its steps (section 14: under 60 KB)
        kept_row = {key: row[key] for key in ENDED_FIELDS if key in row}
        kept_row["members"] = [_s(_d(member).get("npc_id")) for member in _l(row.get("members"))]
        out[ENDED] = [*out[ENDED], {**kept_row, "ended": change.day}][-ENDED_KEPT:]
        out[RESTED] = {npc: day for npc, day in sorted(out[RESTED].items()) if change.day - day < REST_KEPT_DAYS}
    elif isinstance(change, PlanChanged):
        row = _live(out, change.undertaking_id)
        if row.get("end"):
            raise UndertakingsRefused(f"{change.undertaking_id} is settled: its plan is what it was")
        window = dict(change.window)
        if window and (not _s(window.get("at")) or int(window.get("to") or 0) <= int(window.get("from") or 0)):
            raise UndertakingsRefused("a window has a place, and ends after it starts")
        if window:
            row["window"] = window
        elif not change.aim:  # a change of aim alone leaves the window as it was
            row.pop("window", None)
        if change.aim:
            row["aim"] = dict(change.aim)
    elif isinstance(change, WindowOpened):
        row = _live(out, change.undertaking_id)
        window = _d(row.get("window"))
        if row.get("end") or not window or window.get("open"):
            raise UndertakingsRefused(f"{change.undertaking_id} has no window left to open")
        if not int(window.get("from") or 0) <= change.minute < int(window.get("to") or 0):
            raise UndertakingsRefused("a window opens inside its own hours")
        row["window"] = {**window, "open": {"how": change.how, "at": change.minute}}
    elif isinstance(change, MemberChanged):
        row = _live(out, change.undertaking_id)
        members = [dict(_d(member)) for member in _l(row.get("members"))]
        found = next((member for member in members if _s(member.get("npc_id")) == change.npc_id), None)
        if change.joined:
            if change.npc_id == "hero":
                raise UndertakingsRefused("the hero's part is kept in ``hero``, never among the members")
            busy = {_s(_d(member).get("npc_id")) for key, live in out[LIVE].items() if key != change.undertaking_id
                    for member in _l(live.get("members")) if _d(member).get("in") is not False}
            if change.npc_id in busy or (found and found.get("in") is not False):
                raise UndertakingsRefused("one undertaking a person at a time")
            if found:
                found.update({"in": True, "role": change.role})
            else:
                members.append({"npc_id": change.npc_id, "role": change.role, "since": change.day, "in": True})
        else:
            if found is None or found.get("in") is False:
                raise UndertakingsRefused(f"{change.npc_id} isn't in {change.undertaking_id}")
            found["in"] = False
        row["members"] = members
    elif isinstance(change, SettlementWoke):
        if change.settlement in out[PLACES]:
            raise UndertakingsRefused(f"{change.settlement} is already active")
        out[PLACES][change.settlement] = {"since": change.day, "ended": {}}
    elif isinstance(change, CharacterKept):
        kept = sorted({*out[BENTS], *change.npc_ids})
        if len(kept) > BENTS_MOST:
            raise UndertakingsRefused("the record of characters kept is full")
        out[BENTS] = kept
    elif isinstance(change, UndertakingLearned):
        out[KNOWN] = _learned(out, change)
    elif isinstance(change, HeroPartChanged):
        row = _live(out, change.undertaking_id)
        hero = dict(_d(row.get("hero")))
        moved = _s(hero.get("part")) != change.part
        did = [dict(_d(one)) for one in _l(hero.get("did"))]
        if change.did:
            did = _did(did, {**dict(change.did), "day": change.day})
        row["hero"] = _set({"part": change.part, "by": change.by or _s(hero.get("by")),
                            "since": change.day if moved else int(hero.get("since") or change.day), "did": did},
                           "part", "since")
    elif isinstance(change, (DoubtRaised, DoubtAnswered, DoubtActed)):
        row = _live(out, change.undertaking_id)
        row["doubts"] = _doubts(row, change)
    else:  # pragma: no cover - the reducer sends only these
        raise UndertakingsRefused(f"not an undertaking's change: {getattr(change, 'type', change)}")
    return out


def _gift(one: Mapping[str, Any]) -> bool:
    return _s(one.get("move")) == "help" and int(one.get("coins") or 0) > 0


def _did(did: list[dict[str, Any]], one: dict[str, Any]) -> list[dict[str, Any]]:
    """What the hero did in one, with ``one`` more. Coin they put toward its sum is never dropped, since it is theirs
    again if the sum isn't raised: a day's gifts are one entry, where the first of them stood. Of the rest the last
    ``HERO_DID_MOST`` stay (life-stories.md, section 4)."""
    if _gift(one):
        first = next((n for n, old in enumerate(did) if _gift(old) and old.get("day") == one["day"]), None)
        if first is not None:
            merged = {**did[first], "coins": int(did[first]["coins"]) + int(one["coins"])}
            return [*did[:first], merged, *did[first + 1:]]
    did = [*did, one]
    spare = sum(not _gift(old) for old in did) - HERO_DID_MOST
    kept = []
    for old in did:
        if spare > 0 and not _gift(old):
            spare -= 1
            continue
        kept.append(old)
    return kept


def _learned(part: Mapping[str, Any], change: UndertakingLearned) -> dict[str, dict[str, Any]]:
    """The hero's facts after one more: the same again from another source confirms it; another value for a fact that
    has one (any but ``who``) contradicts both; the same from the same source is nothing new."""
    known = {key: dict(row) for key, row in _d(part.get(KNOWN)).items()}
    if change.undertaking_id not in part[LIVE] and change.undertaking_id not in known and not any(
            _s(old.get("id")) == change.undertaking_id for old in part[ENDED]):
        raise UndertakingsRefused(f"no undertaking {change.undertaking_id} to know of")
    row = known.get(change.undertaking_id) or {"since": change.day, "facts": []}
    facts = [dict(_d(fact)) for fact in _l(row.get("facts"))]
    same = [fact for fact in facts if fact.get("fact") == change.fact
            and (change.fact != "who" or fact.get("value") == change.value)]
    if any(fact.get("value") == change.value and (fact.get("source"), fact.get("how")) == (change.source, change.how)
           for fact in same):
        return known
    agreeing = [fact for fact in same if fact.get("value") == change.value]
    if agreeing:
        for fact in agreeing:
            if fact.get("state") != "contradicted":
                fact["state"] = "confirmed"
    else:
        for fact in same:
            fact["state"] = "contradicted"
        facts = [*facts, _set({"fact": change.fact, "value": change.value, "how": change.how, "source": change.source,
                               "day": change.day, "state": "contradicted" if same else "heard"}, "day")][-FACTS_MOST:]
    known[change.undertaking_id] = {**row, "facts": facts}
    if len(known) > KNOWN_MOST:  # the oldest that has ended goes first, then the oldest
        ended = [key for key in known if key not in part[LIVE]]
        known.pop(min(ended or list(known), key=lambda key: (int(known[key].get("since") or 0), key)))
    return known


def _member(row: Mapping[str, Any], npc_id: str) -> bool:
    return any(_s(_d(member).get("npc_id")) == npc_id and _d(member).get("in") is not False
               for member in _l(row.get("members")))


def _doubts(row: Mapping[str, Any], change: Any) -> dict[str, dict[str, Any]]:
    """A member's doubts after one more, one answered, or one acted on (section 10)."""
    doubts = {_s(key): dict(_d(value)) for key, value in _d(row.get("doubts")).items()}
    if not _member(row, change.npc_id):
        raise UndertakingsRefused(f"{change.npc_id} is not in {change.undertaking_id}")
    mine = doubts.get(change.npc_id) or {}
    held = [dict(_d(one)) for one in _l(mine.get("held"))]
    if isinstance(change, DoubtRaised):
        if any(_s(one.get("event")) == change.event for one in held):
            return doubts  # they hold it already: told twice is told once
        held = [*held, _set({"what": change.what, "event": change.event, "source": change.source,
                             "seen_by": list(change.seen_by), "weight": change.weight, "day": change.day},
                            "weight", "day")][-HELD_MOST:]
    elif isinstance(change, DoubtAnswered):
        found = next((one for one in held if _s(one.get("event")) == change.event and not one.get("answered")), None)
        if found is None:
            raise UndertakingsRefused(f"{change.npc_id} holds no doubt {change.event} unanswered")
        found["answered"] = {"how": change.how, "day": change.day}
    else:
        acted = _d(mine.get("acted"))
        if change.level != int(acted.get("level") or 0) + 1 or (acted and change.day <= int(acted.get("day") or 0)):
            raise UndertakingsRefused("a member acts one step further, on a later day than the step before")
        mine = {**mine, "acted": {"level": change.level, "act": change.act, "day": change.day}}
    doubts[change.npc_id] = _set({**mine, "held": held}, "held")
    return doubts


def pot_of(undertaking_id: str) -> str:
    return f"pot:{undertaking_id}"


def live(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The undertakings under way, by id."""
    return {_s(key): _d(row) for key, row in
            sorted(_d(_d(_sections.undertakings_of(simulation)).get("live")).items())}


def busy(simulation: Mapping[str, Any]) -> set[str]:
    """Who is in an undertaking now, or asked into one (a meeting planned to recruit them)."""
    rows = list(live(simulation).values())
    return ({_s(_d(member).get("npc_id")) for row in rows for member in _l(row.get("members"))
             if _d(member).get("in") is not False}
            | {_s(_d(step).get("with")) for row in rows for step in _l(row.get("steps"))
               if _s(_d(step).get("with")) and _s(_d(step).get("state")) == "planned"})


def stake_of(undertaking: Mapping[str, Any]) -> int:
    """What the hero put toward its sum (``moves.help``): theirs again if it ends without a stall, or when the stall
    is taken down (section 6)."""
    return sum(int(_d(one).get("coins") or 0) for one in _l(_d(undertaking.get("hero")).get("did"))
               if _s(_d(one).get("move")) == "help")


__all__ = ["BENTS", "BENTS_MOST", "DOES", "ENDED", "ENDED_FIELDS", "ENDED_KEPT", "FACTS_MOST", "FINDINGS",
           "HELD_MOST", "HERO_DID_MOST", "KINDS", "KNOWN", "KNOWN_MOST", "LIVE", "LIVE_MOST", "MADE", "PLACES",
           "RESTED", "REST_KEPT_DAYS", "ROLES", "STAGES", "STEP_STATES", "TROUBLES", "TROUBLES_OPEN",
           "TROUBLES_SETTLED_KEPT", "TROUBLE_KINDS", "UndertakingsRefused", "apply", "busy", "live", "pot_of",
           "stake_of"]

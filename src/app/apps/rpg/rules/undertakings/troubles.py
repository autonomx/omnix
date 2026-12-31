"""Troubles: who owes whom, who is short, who wants out of their work (docs/rpg/design/undertakings.md, section 4).
Pure.

Goals are written by the world, but nothing kept who owes whom; a trouble is that record, and it is one before anyone
acts on it. They come from what happened, from what is already recorded, from the author and from ordinary life. This
step builds the last (Q-693): a seeded roll, at most one a week in an active settlement, gives someone a small debt to a
named neighbour, a sum they need, or enough of their work. It begins that day; nothing claims it had been going on.

A trouble nobody acts on is settled by time: after ``LAPSE_DAYS`` a debt is written off, a sum no longer wanted,
someone at peace with their work; after ``WRONG_DAYS`` a wrong is let go. A missing person never lapses. The days
aren't counted while an undertaking answers it, and begin again when one ends without settling it. A debt the world's
author wrote (life-stories.md, section 5) isn't written off while both of them live: it is part of who they are.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K, social_book as B
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.foundation.state.undertakings_book import TROUBLES_OPEN
from app.apps.rpg.rules import undertaking_figures as F
from app.apps.rpg.foundation.state.reads import seed_of as _seed
from app.apps.rpg.rules.crime.law import meal
from app.apps.rpg.rules.economy.market_trade import week
from app.apps.rpg.rules.undertakings.settled_life import ORDINARY

AUTHOR = "author"  # what a debt written in the world came from


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.undertakings_of(simulation))


def troubles(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in _d(section(simulation).get("troubles")).items()}


def open_of(simulation: Mapping[str, Any], npc_id: str = "") -> list[dict[str, Any]]:
    """The open troubles (``npc_id``'s, when given), by id."""
    return [row for key, row in sorted(troubles(simulation).items())
            if row.get("state") == "open" and (not npc_id or _s(row.get("who")) == npc_id)]


def pair_of(trouble: Mapping[str, Any]) -> str:
    """The two a quarrel is between, by one name whichever of them has it; '' for any other trouble."""
    who, about = _s(trouble.get("who")), _s(trouble.get("about"))
    return B.key(who, about) if _s(trouble.get("kind")) == "quarrel" and who and about else ""


def between(simulation: Mapping[str, Any], pair: str) -> list[dict[str, Any]]:
    """Every quarrel on record between the two of ``pair``, open or over, by id."""
    return [row for row in troubles(simulation).values() if pair and pair_of(row) == pair]


def made_up(simulation: Mapping[str, Any], pair: str) -> dict[str, Any]:
    """The quarrel between the two that ended last, when none is open; {} otherwise."""
    rows = between(simulation, pair)
    if not rows or any(_s(row.get("state")) == "open" for row in rows):
        return {}
    return max(rows, key=lambda row: (int(_d(row.get("settled")).get("day") or 0), _s(row.get("id"))))


def meal_price(simulation: Mapping[str, Any]) -> int:
    return max(1, int(meal(simulation) or 1))


def week_days(simulation: Mapping[str, Any]) -> int:
    return max(1, int(week(simulation) or 7))


def ordinary(simulation: Mapping[str, Any], day: int, settlement: str, people: list[str], *,
             fit: set[str], settled: frozenset[str] | set[str] = frozenset()) -> list[StateChange]:
    """Ordinary life's trouble for ``settlement`` on ``day``: at most one a week, on the week's turn, by a roll seeded by
    the campaign, the settlement and the week. ``fit`` are the adults it may fall to; a debt names another of them.
    ``settled`` lead a settled life: a debt or a sum short may be theirs, and a debt owed to them, and nothing else."""
    if day % week_days(simulation) or not (fit or settled):
        return []
    rng = rng_for(_seed(simulation), day, "undertakings:trouble", stable_sub_index(settlement))
    if rng.randrange(100) >= F.ORDINARY_IN:
        return []
    kind = rng.choices([name for name, _ in F.ORDINARY_KINDS], weights=[weight for _, weight in F.ORDINARY_KINDS])[0]
    if kind in ORDINARY:  # the kind first, then the person: if nobody may have it, none falls this week
        fit = fit | settled
    busy = {_s(row.get("who")) for row in open_of(simulation)}
    candidates = sorted(npc for npc in people if npc in fit and npc not in busy)
    if not candidates:
        return []
    who = _whom(simulation, rng, candidates, kind, settlement, day)
    if not who:  # nobody has a way out of their work
        kind, who = "short", rng.choice(sorted(npc for npc in people if npc in fit | settled and npc not in busy))
    about = ""
    if kind == "owes":
        others = sorted(npc for npc in people if npc in fit and npc != who)
        if not others:
            kind = "short"
        else:
            about = rng.choice(others)
    meals = rng.randint(*F.SUM_MEALS)
    made = int(section(simulation).get("made") or 0)
    trouble = {"id": f"trouble:{day}:{who}:{made}", "who": who, "kind": kind, "about": about,
               "sum": meals * meal_price(simulation) if kind in ("owes", "short") else 0,
               "cause": {"from": "ordinary"}, "since": day}
    return [TroubleBegan(trouble=trouble)]


def _whom(simulation: Mapping[str, Any], rng: Any, candidates: list[str], kind: str, settlement: str, day: int) -> str:
    """Whom it falls to. Only somebody who could do something about it comes to want out of their work
    (life-stories.md, section 4): for anybody else it would be sixty days of nothing."""
    if kind != "wants_out":
        return rng.choice(candidates)
    from app.apps.rpg.rules.undertakings.choose import way_out

    wanting = {"id": "trouble:tried", "kind": kind, "about": "", "sum": 0, "cause": {"from": "ordinary"}, "since": day,
               "state": "open"}
    return next((npc for npc in rng.sample(candidates, len(candidates))
                 if way_out(simulation, npc, {**wanting, "who": npc}, settlement, day)), "")


def written(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The debts the world's author wrote for its people (their ``owes``: to whom, and how many meals' worth), as the
    troubles a campaign begins with."""
    out: list[StateChange] = []
    for who, person in sorted(K.people(simulation).items()):
        for row in _l(_d(person).get("owes")):
            to, meals = _s(_d(row).get("to")), int(_d(row).get("meals") or 0)
            if meals > 0 and to != who and K.alive(simulation, to) and K.alive(simulation, who):
                out.append(TroubleBegan(trouble={
                    "id": f"trouble:{day}:{who}:{len(out)}", "who": who, "kind": "owes", "about": to,
                    "sum": meals * meal_price(simulation), "cause": {"from": AUTHOR}, "since": day}))
    return out


def _stays(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether time leaves it be: somebody missing, and a debt the author wrote while both of them live."""
    return row.get("kind") == "missing" or (
        _s(_d(row.get("cause")).get("from")) == AUTHOR
        and all(K.alive(simulation, _s(row.get(one))) for one in ("who", "about")))


def lapses(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The open troubles time settles today, by id: none while an undertaking answers one, nor one that stays."""
    out: list[StateChange] = []
    for row in open_of(simulation):
        if _s(row.get("answering")) or _stays(simulation, row):
            continue
        days = F.WRONG_DAYS if row.get("kind") == "wronged" else F.LAPSE_DAYS
        if day - int(row.get("counted_from") or row.get("since") or 0) >= days:
            out.append(TroubleSettled(trouble_id=_s(row.get("id")), how="lapsed", day=day))
    return out


def depth(row: Mapping[str, Any]) -> int:
    """How far down a chain of harms a trouble is: an ordinary one 0, a wrong done in answer to one 1, and so on."""
    return int(_d(row.get("cause")).get("depth") or 0)


def grudge(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], npc_id: str, *, why: str, day: int,
           key: str, amount: int = 0, pending: int = 0) -> list[StateChange]:
    """``npc_id`` holds a wrong against the hero, done in ``undertaking`` (section 11): a ``wronged`` trouble about the
    hero, one deeper in its chain than the trouble that undertaking answers. None past ``CHAIN_MOST`` (one harm
    answering another goes at most two deep), nor when the record has no room (``pending`` of it already being made)."""
    deeper = depth(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))) or {}) + 1
    if deeper > F.CHAIN_MOST or len(open_of(simulation)) + pending >= TROUBLES_OPEN:
        return []
    return [TroubleBegan(trouble={"id": f"trouble:{day}:{npc_id}:{why}:{key}", "who": npc_id, "kind": "wronged",
                                  "about": "hero", "sum": max(0, amount),
                                  "cause": {"from": why, "undertaking": _s(undertaking.get("id")), "depth": deeper},
                                  "since": day})]


def tried(row: Mapping[str, Any], day: int | None = None) -> set[str]:
    """The ways crossed off for it. One its person was only talked out of, or that was only put off, may be tried again
    ``AGAIN_DAYS`` later, by anybody (life-stories.md, Q-1007), when ``day`` is given."""
    again = _d(row.get("again")) if day is not None else {}
    return {_s(kind) for kind in _l(row.get("tried"))
            if day is None or _s(kind) not in again or day - int(again[_s(kind)] or 0) < F.AGAIN_DAYS}


__all__ = ["between", "lapses", "made_up", "open_of", "ordinary", "pair_of", "section", "tried", "troubles"]

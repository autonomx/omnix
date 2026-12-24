"""``blackmail``: coin for keeping quiet (docs/rpg/design/undertakings.md, section 5; more crime, step 6). Pure.

It answers its leader's ``owes`` or ``short``, for whom ``burgle`` is fit, when they really know something: they saw
another person's act, knew the doer by name and kept quiet, and the doer is free. One talk with the doer, then the
doer's character and purse decide: **paid** (what is owed or short, as far as the doer's purse holds, from the doer's
account to the leader's; nothing moves when both are of one household), **refused**, or **reported** (the candid or
the hot-tempered go to the watch: a ``threat`` the leader did, told by the doer, which the watch works as any case).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    MarketGoodsMoved,
    OtherActCommitted,
    StateChange,
    TroubleSettled,
)
from app.apps.rpg.rules.undertakings.kinds import burgle as B
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "blackmail"
ANSWERS = ("owes", "short")
LAWLESS = True
fit = B.fit
REPORTS = 4  # candour or temper this high: they go to the watch


def weight(character: Any) -> int:
    return character.trait("greed") * 2 if fit(character) else 0


def known_of(simulation: Mapping[str, Any], npc_id: str) -> list[tuple[str, str]]:
    """(act, doer) for each act they saw, knew a doer of by name and kept quiet about, the doer still free."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.crime.others import SILENT, acts

    found = []
    for act_id, row in sorted(acts(simulation).items()):
        for seen in map(_d, _l(row.get("seen"))):
            if _s(seen.get("npc_id")) != npc_id or _s(seen.get("decision")) not in (*SILENT, "quiet"):
                continue
            for doer, how in sorted(_d(seen.get("knows")).items()):
                if how == "name" and doer != npc_id and K.is_person(simulation, doer) \
                        and _s(_d(_d(row.get("doers")).get(doer)).get("state")) == "free":
                    found.append((act_id, doer))
    return found


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    from app.apps.rpg.rules.settings import crime_among_people

    if not crime_among_people(simulation):
        return []
    return [(act_id, [doer]) for act_id, doer in known_of(simulation, npc_id)]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    act_id, doers = trade
    if not doers:
        return None
    doer = doers[0]
    steps = T.talks(simulation, [(npc_id, doer, T.place_for(simulation, doer, settlement))], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"act": act_id, "from": doer, "sum": int(trouble.get("sum") or 0)}, steps=steps)


raised = T.nothing
follows = T.follows


def _paid(simulation: Mapping[str, Any], leader: str, doer: str, want: int) -> tuple[list[StateChange], int]:
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade

    book = market_trade.book_of(simulation)
    source = market_trade.household_of_person(simulation, doer, "")
    to = market_trade.household_of_person(simulation, leader, "")
    amount = min(max(0, want), _book.cash_of(book, source)) if source else 0
    if not amount or source == to or not to:
        return [], 0  # nothing moved, so nothing is paid: one household's coin is one account
    return [MarketGoodsMoved(transfers=[{"from": source, "to": to, "amount": amount, "why": "paid to keep quiet"}])], \
        amount


def _reported(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], leader: str, doer: str, today: int
              ) -> list[StateChange]:
    from app.apps.rpg.rules.crime import law as L

    step = _d(next(iter(_l(undertaking.get("steps"))), {}))
    place = _s(step.get("at"))
    law_id = L.law_at(simulation, place)
    if not law_id:
        return []
    uid = _s(undertaking.get("id"))
    act = {"id": f"act:{uid}", "kind": "threat", "law_id": law_id, "place_id": place, "account": "", "from": "",
           "coins": 0, "minute": int(step.get("from") or today * T.DAY), "day": today, "undertaking": uid,
           "victim": doer, "band": "failure", "cover": 0, "doers": [leader], "looks_at": [], "seen": [],
           "evidence": [{"kind": "told", "source": doer, "day": today, "points": {leader: "name"}, "found": True}],
           "state": "reported"}
    return [OtherActCommitted(act=act)]


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    if not trouble or trouble.get("state") != "open":
        return T.ended(undertaking, today, "dropped", {"settled_before": True})
    leader, doer = T.leader(undertaking), _s(_d(undertaking.get("aim")).get("from"))
    theirs = T.character(simulation, doer)
    if theirs.trait("candour") >= REPORTS or theirs.trait("temper") >= REPORTS:
        return [*_reported(simulation, undertaking, leader, doer, today),
                *T.ended(undertaking, today, "failed", {"reported": doer})]
    pays = 40 + 10 * (theirs.trait("caution") - 3) - 10 * (theirs.trait("greed") - 3)
    if T.roll(simulation, "blackmail", _s(undertaking.get("id")), today) >= pays:
        return T.ended(undertaking, today, "failed", {"refused": doer})
    want = int(trouble.get("sum") or 0)
    moved, amount = _paid(simulation, leader, doer, want)
    out: list[StateChange] = list(moved)
    if amount and amount >= want:
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"paid": amount})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "fit", "follows", "known_of", "means", "raised", "settled",
           "weight"]

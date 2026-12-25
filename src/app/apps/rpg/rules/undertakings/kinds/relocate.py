"""``relocate``: someone leaves for another settlement where they have kin or a friend (docs/rpg/design/
lives-that-change.md, section 3; Q-726 to Q-728). Pure.

It answers its leader's open ``wants_out`` (no work worth staying for) or a ``wronged`` against someone who lives in
the same settlement, free. The way is a settlement where close kin of theirs live, or someone warm toward them (a tie
at 1 or more). One talk, a farewell with whoever they are closest to at home. Done, ``HomeMoved``: they live there
from then (``rules/homes.py``), their old work left behind, and the trouble is answered. The limits (Q-727): one a
month from a settlement, never below six named adults, never the only one to heal, mend or officiate, never one who
keeps a counter, nor anyone undertakings never picks.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import HomeMoved, StateChange, TroubleSettled, WorkChanged
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "relocate"
ANSWERS = ("wants_out", "wronged")
LAWLESS = False
MONTH = 30
ADULTS_LEAST = 6  # a settlement keeps at least this many named adults


def weight(character: Any) -> int:
    return max(0, 5 - character.trait("caution")) + max(0, 4 - character.trait("warmth"))


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.crime.others import held_now
    from app.apps.rpg.rules.word.reputation import person_settlement

    if _s(trouble.get("kind")) == "wants_out":
        return True
    about, who = _s(trouble.get("about")), _s(trouble.get("who"))
    return (K.is_person(simulation, about) and about not in held_now(simulation, int(trouble.get("since") or 0))
            and person_settlement(simulation, about) == person_settlement(simulation, who))


def _closest(simulation: Mapping[str, Any], npc_id: str, people: list[str]) -> list[str]:
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.people import unasked

    never = unasked(simulation, lawless=False) | {npc_id}
    return sorted((one for one in people if one not in never), key=lambda one: (-ties.warmth(simulation, npc_id, one),
                                                                             -ties.warmth(simulation, one, npc_id),
                                                                             one))


def destinations(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[str]:
    """Settlements other than theirs, whose households the economy keeps, where close kin of theirs live, or someone
    warm toward them."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.politics.effective import quarantined
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.people import residents

    shut = quarantined(simulation)  # no one plans a move through a quarantine's gates (disease-and-medicine.md, 7)
    if settlement in shut:
        return []
    kin = set(K.close_kin(simulation, npc_id))
    book = market_trade.book_of(simulation)
    return [place for place, people in residents(simulation).items() if place != settlement and place not in shut
            and B.part_of(book, B.households_of(place)) and any(one in kin or ties.warmth(simulation, one, npc_id) >= 1 for one in people)]


def successor(simulation: Mapping[str, Any], keeper: str, settlement: str) -> str:
    """Who takes the counter of a keeper who leaves (Q-727): an adult of their household in the settlement who keeps
    no counter of their own and whom undertakings may take, first by id, while the record of work has room; '' for
    none, and then the keeper stays."""
    from app.apps.rpg.foundation.state import jobs_book
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.acquaintance import household
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.occupation import jobs_of
    from app.apps.rpg.rules.undertakings.people import residents, unasked

    jobs = jobs_of(simulation)
    never = unasked(simulation, lawless=False) | K.minors(simulation)
    for one in sorted(residents(simulation).get(settlement) or ()):
        if one == keeper or one in never or N.keeps_counter(simulation, one) or not household(simulation, keeper, one):
            continue
        return one if one in jobs or len(jobs) < jobs_book.CAP else ""
    return ""


def _counter(simulation: Mapping[str, Any], keeper: str, heir: str, day: int, undertaking_id: str
             ) -> list[StateChange]:
    """The counter handed over: the heir's work from today is a hand at the keeper's counter, for the keeper, at the
    keeper's hours (a span the jobs book keeps, else a stall's)."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.ventures import job_row
    from app.apps.rpg.rules.occupation import HANDED, job_hours, trades_from, work_of
    from app.apps.rpg.rules import undertaking_figures as F

    place = trades_from(_d(_sections.world_model_of(simulation)), keeper)
    if not place or not heir:
        return []
    hours = list(job_hours(work_of(simulation, keeper), F.VENTURE_HOURS))
    row = job_row(simulation, heir, place, day, undertaking_id)
    return [WorkChanged(npc_id=heir, row={**row, "what": "hand", "for": keeper, "hours": hours,
                                          "undertaking": f"{HANDED}{undertaking_id}"})]


def may_leave(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int) -> bool:
    """Q-727's limits for someone leaving ``settlement`` on ``day``."""
    from app.apps.rpg.rules.aspirations import kinds as A
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.homes import living, room_to_move

    from app.apps.rpg.foundation.state import broker_record as broker_state
    from app.apps.rpg.rules.health.sick import laid_up

    if npc_id in laid_up(simulation, day) or not room_to_move(simulation, npc_id):
        return False
    if broker_state.worker_of(simulation, npc_id)[0]:  # a broker's floor is in their town (as a counter keeper)
        return False
    from app.apps.rpg.rules.economy import ventures
    from app.apps.rpg.rules.occupation import handed_from

    if handed_from(simulation, npc_id):  # who was handed a counter keeps it
        return False

    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.occupation import trades_from

    if N.keeps_counter(simulation, npc_id) and (ventures.own_stall(simulation, npc_id)
                                                or not trades_from(_d(_sections.world_model_of(simulation)), npc_id)
                                                or not successor(simulation, npc_id, settlement)):
        return False  # a counter is handed to one of their household, or they stay (a stall always there included)
    if A.essential_alone(simulation, npc_id, settlement):
        return False
    if A.adults(simulation, settlement) - 1 < ADULTS_LEAST:
        return False
    return not any(_s(row.get("from")) == settlement and day - int(row.get("since") or 0) < MONTH
                   for row in living(simulation).values())


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(where to, [the one they say farewell to]) for each settlement they could go to."""
    from app.apps.rpg.rules.undertakings.people import residents

    farewell = _closest(simulation, npc_id, list(residents(simulation).get(settlement) or ()))
    return [(place, farewell[:1]) for place in destinations(simulation, npc_id, settlement)] if farewell else []


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    place, people = trade
    if not people or place == settlement or not may_leave(simulation, npc_id, settlement, day):
        return None
    steps = T.talks(simulation, [(npc_id, people[0], T.place_for(simulation, people[0], settlement))], settlement,
                    day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"to": place, "farewell": people[0]}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.undertakings.troubles import troubles

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    leader, settlement = T.leader(undertaking), _s(undertaking.get("settlement"))
    place = _s(_d(undertaking.get("aim")).get("to"))
    from app.apps.rpg.rules.politics.effective import quarantined

    if {place, settlement} & quarantined(simulation, today):  # its gates shut: they wait for them to open
        return []
    if not may_leave(simulation, leader, settlement, today):  # someone else went first this month, or so
        return T.ended(undertaking, today, "dropped", {"stayed": True})
    from app.apps.rpg.rules.aspirations import nature as N

    heir = successor(simulation, leader, settlement) if N.keeps_counter(simulation, leader) else ""
    out: list[StateChange] = [*_counter(simulation, leader, heir, today, _s(undertaking.get("id"))),
                              HomeMoved(npc_id=leader, settlement=place, from_settlement=settlement, day=today)]
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if trouble and _s(trouble.get("state")) == "open":
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"moved": place})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "destinations", "follows", "may_leave", "means", "raised",
           "settled", "successor", "takes", "weight"]

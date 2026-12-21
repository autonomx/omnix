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
from app.apps.rpg.foundation.state.changes import HomeMoved, StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "relocate"
ANSWERS = ("wants_out", "wronged")
LAWLESS = False
MONTH = 30
ADULTS_LEAST = 6  # a settlement keeps at least this many named adults


def weight(character: Any) -> int:
    return max(0, 5 - character.trait("caution")) + max(0, 4 - character.trait("warmth"))


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.crime.others import held_now
    from app.apps.rpg.rules.word.reputation import person_settlement

    if _s(trouble.get("kind")) == "wants_out":
        return True
    about, who = _s(trouble.get("about")), _s(trouble.get("who"))
    return (about.startswith("npc:") and about not in held_now(simulation, int(trouble.get("since") or 0))
            and person_settlement(simulation, about) == person_settlement(simulation, who))


def _closest(simulation: Mapping[str, Any], npc_id: str, people: list[str]) -> list[str]:
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.people import never_picked

    never = never_picked(simulation, lawless=False) | {npc_id}
    return sorted((one for one in people if one not in never), key=lambda one: (-ties.warmth(simulation, npc_id, one),
                                                                             -ties.warmth(simulation, one, npc_id),
                                                                             one))


def destinations(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[str]:
    """Settlements other than theirs, whose households the economy keeps, where close kin of theirs live, or someone
    warm toward them."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.people import residents

    kin = set(K.close_kin(simulation, npc_id))
    book = market_trade.book_of(simulation)
    return [place for place, people in residents(simulation).items() if place != settlement
            and B.part_of(book, B.households_of(place)) and any(one in kin or ties.warmth(simulation, one, npc_id) >= 1 for one in people)]


def may_leave(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int) -> bool:
    """Q-727's limits for someone leaving ``settlement`` on ``day``."""
    from app.apps.rpg.rules.aspirations import kinds as A
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.homes import living, room_to_move

    from app.apps.rpg.rules.brokers import state as broker_state

    if not room_to_move(simulation, npc_id):
        return False
    if broker_state.worker_of(simulation, npc_id)[0]:  # a broker's floor is in their town (as a counter keeper)
        return False
    if N.keeps_counter(simulation, npc_id) or A.essential_alone(simulation, npc_id, settlement):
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
    if not may_leave(simulation, leader, settlement, today):  # someone else went first this month, or so
        return T.ended(undertaking, today, "dropped", {"stayed": True})
    out: list[StateChange] = [HomeMoved(npc_id=leader, settlement=place, from_settlement=settlement, day=today)]
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if trouble and _s(trouble.get("state")) == "open":
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"moved": place})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "destinations", "follows", "may_leave", "means", "raised",
           "settled", "takes", "weight"]

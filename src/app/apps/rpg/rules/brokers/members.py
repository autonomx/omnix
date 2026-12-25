"""Joining, leaving, rivals and expulsion (guilds-and-fixers.md, section 6).

Joining asks what the world wrote, every ask required: a fee (into the broker's reserve), a test job passed, an
introduction by a member of the broker's group who trusts the hero (at least 75: a friend, real-people.md) or, in its
place, five jobs completed for that broker (Q-1082), standing
neutral or better with the group, a level. A broker won't take a member of a broker it names as a rival (Q-309).
Leaving abandons every job taken through the broker, each costing its renown and its giver's regard once, then the
rest of leaving: for a rival, standing with the group left and renown (to 0 at a certified broker, to half at a
reputed one). Rejoining starts a grade below what the kept renown reaches.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import (
    AskGranted,
    AskMade,
    AskMet,
    BrokerMembershipChanged,
    GradeChanged,
    PurseChanged,
    QuestStatusChanged,
    RenownChanged,
    StandingChanged,
    StateChange,
    standing_band,
)
from app.apps.rpg.rules.brokers import ladder as L
from app.apps.rpg.rules.brokers import state as S
from app.apps.rpg.rules.brokers import world as W

FRIEND_TRUST = 75  # a friend's trust (real-people.md): who can vouch for the hero
RIVAL_STANDING = -10  # leaving for a rival
EXPELLED_DAYS = 30
EXPEL_TRUST = -50
INTRODUCE = "introduce"
PROVEN_JOBS = 5  # jobs completed for a broker that stand in for an introduction (Q-1082)


@dataclass(frozen=True)
class Done:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False


def refused(line: str) -> Done:
    return Done(lines=[line], refused=True)


def today(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return routines.clock(simulation) // (24 * 60)


def meal(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.economy.pricing import staple_price

    return staple_price(_d(_sections.world_model_of(simulation)), "meal")


def reserve_account(simulation: Mapping[str, Any], broker_id: str) -> str:
    """Where a broker's coin goes (section 10): its reserve in the economy's book, else a named sink."""
    from app.apps.rpg.rules.economy import market_trade

    return f"reserve:{broker_id}" if market_trade.active(simulation) else f"sink:broker:{broker_id}"


def trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    relation = _d(_d(simulation.get("relationship_state")).get(npc_id))
    return int(relation.get("trust") or relation.get("score") or 0)


def group_of(simulation: Mapping[str, Any]) -> dict[str, str]:
    from app.apps.rpg.rules.consequences import group_members

    return group_members(simulation)


def standing(simulation: Mapping[str, Any], group_id: str) -> int:
    return int(_d(_sections.group_standing_of(simulation)).get(group_id) or 0)


def rival_holding(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """A rival this broker names whose member the hero is ("" for none): it won't take them (Q-309)."""
    return next((_s(rival) for rival in row.get("rivals") or () if S.is_member(simulation, _s(rival))), "")


def introduced(simulation: Mapping[str, Any], broker_id: str) -> bool:
    asks = _d(_sections.npc_asks_of(simulation))
    return any(_d(ask).get("kind") == INTRODUCE and _d(ask).get("subject") == f"{INTRODUCE}:{broker_id}"
               and _d(ask).get("status") in {"met", "granted"} for ask in asks.values())


def proven_jobs(simulation: Mapping[str, Any], broker_id: str) -> int:
    """The jobs the hero completed for this broker, its tests aside: a passed test is counted among the completed."""
    record = S.record(simulation, broker_id)
    passed = sum(_d(test).get("passed") is True for test in _d(record.get(B.TESTS)).values())
    return max(0, int(_d(record.get(B.COUNTS)).get("completed") or 0) - passed)


def vouched_for(simulation: Mapping[str, Any], broker_id: str) -> bool:
    """Whether the introduction is settled without anyone at the hero's side: given before, or earned by good work."""
    return introduced(simulation, broker_id) or proven_jobs(simulation, broker_id) >= PROVEN_JOBS


def voucher(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """A member of the broker's group with the hero who trusts them as a friend does ("" for none)."""
    from app.apps.rpg.rules import routines

    at, present = routines.present_now(simulation)
    here = set(present) if at == routines.hero_location(simulation) else set()
    here |= set(routines.with_hero(simulation))
    groups = group_of(simulation)
    return next((npc for npc in sorted(here) if groups.get(npc) == _s(row.get("group_id"))
                 and trust(simulation, npc) >= FRIEND_TRUST), "")


def vouching(simulation: Mapping[str, Any], npc_id: str, broker_ids: Iterable[str]) -> str:
    """What someone asked to vouch for the hero with a broker can do about it, as the introduction rule stands: one of
    its group who trusts the hero as a friend vouches by being there when the hero joins; no roll makes anyone else
    able to. Empty for its keeper, who does the taking on, and where no introduction is asked."""
    from app.apps.rpg.rules.intrigue.gate import fooled

    for broker_id in broker_ids:
        row = W.broker(simulation, broker_id)
        if (not row or npc_id in W.keepers(row) or S.is_member(simulation, broker_id)
                or not _d(row.get("joining")).get("introduction") or vouched_for(simulation, broker_id)):
            continue
        title, word = W.name(row), W.word(row, "join")
        if group_of(simulation).get(npc_id) != _s(row.get("group_id")):
            return f"Not one of {title}'s own people, so their word counts for nothing there: only one of those can vouch for the hero."
        if fooled(simulation, npc_id):
            return f"One of {title}'s own people, but vouches for nobody they don't know."
        if trust(simulation, npc_id) < FRIEND_TRUST:
            return f"One of {title}'s own people, but does not trust the hero enough yet to vouch for them; a friend would."
        return f"One of {title}'s own people and a friend: vouches for the hero gladly, by being with them when they ask to {word}."
    return ""


def joining_asks(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """What joining still asks of the hero, in words ([] when nothing does)."""
    from app.apps.rpg.rules.ecology import hero_level
    from app.apps.rpg.rules.economy.trade import coins, purse

    asks = _d(row.get("joining"))
    broker_id = _s(row.get("id"))
    missing = []
    fee = int(asks.get("fee") or 0) * meal(simulation)
    if fee and purse(simulation) < fee:
        missing.append(f"a fee of {coins(fee, simulation)}")
    if asks.get("test") and _d(_d(S.record(simulation, broker_id).get(B.TESTS)).get(L.grade_id(row, 0))).get(
            "passed") is not True:
        missing.append("a test job done first")
    if asks.get("introduction") and not vouched_for(simulation, broker_id) and not voucher(simulation, row):
        missing.append("someone of theirs who trusts you to vouch for you "
                       f"(or {PROVEN_JOBS} jobs completed for them; you have {proven_jobs(simulation, broker_id)})")
    if asks.get("standing") and standing_band(standing(simulation, _s(row.get("group_id")))) in {"wary", "hostile"}:
        missing.append("a better name with them")
    if int(asks.get("level") or 0) > hero_level(simulation):
        missing.append(f"more experience (level {int(asks.get('level'))})")
    return missing


def rejoin_grade(row: Mapping[str, Any], renown: int) -> tuple[int, int]:
    """Rejoining: one grade below the highest whose floor the kept renown reaches, never below the first; renown set to
    that grade's floor, so the record and the grade agree (section 6)."""
    index = max(0, L.read_index(row, renown) - 1)
    return index, L.floors(row)[index] if L.floors(row) else 0


def join(simulation: Mapping[str, Any], broker_id: str) -> Done:
    row = W.broker(simulation, broker_id)
    if not row or not W.kept(row):
        return refused("There is no one to take you on there.")
    title = W.name(row)
    record = S.record(simulation, broker_id)
    day = today(simulation)
    if record.get(B.MEMBER) is True:
        return refused(f"You are already {W.word(row, 'member')} with {title}.")
    if record.get(B.FOR_GOOD) is True:
        return refused(f"{title} will never take you again.")
    if S.expelled(simulation, broker_id, day):
        return refused(f"{title} won't have you back yet.")
    if not W.at_post(simulation, row) or (W.channel(row) != "message" and not W.keeper_here(simulation, row)):
        return refused(f"You need to see the {W.word(row, 'keeper')} of {title} to {W.word(row, 'join')} them.")
    if stranger := W.stranger_to(simulation, row):
        return refused(stranger)
    rival = rival_holding(simulation, row)
    if rival:
        return refused(f"{title} won't take one of {W.name(W.broker(simulation, rival))}'s: leave them first.")
    missing = joining_asks(simulation, row)
    if missing:
        return refused(f"To {W.word(row, 'join')} {title} you need " + ", and ".join(missing) + ".")
    changes: list[StateChange] = []
    asks = _d(row.get("joining"))
    if asks.get("introduction") and not vouched_for(simulation, broker_id):
        friend = voucher(simulation, row)
        ask_id = f"ask:{INTRODUCE}:{broker_id}:{friend}"[:200]
        changes += [AskMade(ask_id=ask_id, npc_id=friend, subject=f"{INTRODUCE}:{broker_id}", kind=INTRODUCE,
                            about=f"vouching for you with {title}", made_at=_minute(simulation)),
                    AskMet(ask_id=ask_id, way="favour", met_at=_minute(simulation)), AskGranted(ask_id=ask_id)]
    fee = int(asks.get("fee") or 0) * meal(simulation)
    if fee:
        changes.append(PurseChanged(delta_copper=-fee, reason=f"joining fee: {title}",
                                    counterparty=reserve_account(simulation, broker_id)))
    again = isinstance(record.get(B.JOINED_AT), int)
    kept = S.renown(simulation, broker_id)
    index, renown = rejoin_grade(row, kept) if again else (0, 0)
    changes.append(BrokerMembershipChanged(broker_id=broker_id, member=True, why="rejoined" if again else "joined",
                                           grade=L.grade_id(row, index) if W.certified(row) else "",
                                           renown=renown, day=day))
    lines = [f"You {W.word(row, 'join')} {title}: {W.word(row, 'grade')} {L.label(row, index)}."]
    return Done(changes, lines)


def _minute(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return routines.clock(simulation)


def for_a_rival(simulation: Mapping[str, Any], broker_id: str) -> bool:
    """Leaving counts as leaving for a rival when another broker names this one a rival: leaving clears the way there."""
    return any(broker_id in {_s(rival) for rival in other.get("rivals") or ()}
               for other in W.brokers(simulation) if other.get("id") != broker_id)


def abandon_jobs(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[list[StateChange], int]:
    """Every job still under way through a broker, abandoned: the quest's status, its giver's regard once, and its
    renown (a test's own loss, once). Returns the changes and the renown lost."""
    from app.apps.rpg.rules.quest.progress import giver_failed

    changes: list[StateChange] = []
    lost = 0
    for _job_id, job in S.running_jobs(simulation, _s(row.get("id"))):
        quest = S.quest_of(simulation, _s(job.get("quest_id")))
        changes.append(QuestStatusChanged(quest_id=_s(job.get("quest_id")), status="abandoned",
                                          cause="given_up"))
        changes += giver_failed(simulation, quest, "abandoned")
        if not job.get("open"):
            lost += -L.failed_renown(L.index_of(row, _s(job.get("grade"))))
    return changes, lost


def leave(simulation: Mapping[str, Any], broker_id: str) -> Done:
    """Leaving, computed whole here (section 6): the jobs first, then the rest of leaving."""
    row = W.broker(simulation, broker_id)
    if not S.is_member(simulation, broker_id):
        return refused(f"You are not {W.word(row, 'member')} with {W.name(row) or 'them'}.")
    title = W.name(row)
    changes, lost = abandon_jobs(simulation, row)
    renown = S.renown(simulation, broker_id)
    after_jobs = max(0, renown - lost)
    final = after_jobs
    rival = for_a_rival(simulation, broker_id)
    if rival:
        final = 0 if W.certified(row) else after_jobs // 2
        changes.append(StandingChanged(group_id=_s(row.get("group_id")), delta=RIVAL_STANDING, source="left:" + broker_id))
    if final != renown:
        changes.append(RenownChanged(broker_id=broker_id, delta=final - renown, source="left",
                                     ceiling=L.ceiling(row)))
    changes.append(BrokerMembershipChanged(broker_id=broker_id, member=False, why="left", day=today(simulation)))
    jobs = sum(1 for change in changes if isinstance(change, QuestStatusChanged))
    lines = [f"You leave {title}." + (f" The {W.word(row, 'jobs')} you held are given up." if jobs else "")]
    return Done(changes, lines)


def expulsion(simulation: Mapping[str, Any], row: Mapping[str, Any], *, killed: bool, renown_after: int,
              index_after: int, day: int) -> BrokerMembershipChanged | None:
    """Expelled for good for killing one of the group; for 30 days when a keeper's trust is at -50 or below, or a
    failure left renown at 0 on the lowest grade (section 6). None when not due."""
    broker_id = _s(row.get("id"))
    if not S.is_member(simulation, broker_id):
        return None
    if killed:
        return BrokerMembershipChanged(broker_id=broker_id, member=False, why="expelled", day=day, for_good=True,
                                       renown=0)
    soured = any(trust(simulation, npc) <= EXPEL_TRUST for npc in W.keepers(row))
    if soured or (renown_after <= 0 and index_after <= 0):
        return BrokerMembershipChanged(broker_id=broker_id, member=False, why="expelled", day=day,
                                       until=day + EXPELLED_DAYS)
    return None


def take_promotion(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A certified promotion taken on a turn the hero is with a keeper (or reports to a message broker): one grade."""
    grade = L.promotion_ready(simulation, row)
    if not grade:
        return [], []
    return ([GradeChanged(broker_id=_s(row.get("id")), grade=grade, why="promoted")],
            [f"{W.opening_name(row)}: your {W.word(row, 'grade')} is now {L.label(row, L.index_of(row, grade))}."])


__all__ = ["Done", "EXPELLED_DAYS", "FRIEND_TRUST", "abandon_jobs", "expulsion", "for_a_rival", "join",
           "joining_asks", "leave", "meal", "rejoin_grade", "reserve_account", "rival_holding", "take_promotion", "vouching",
           "today", "trust", "voucher"]

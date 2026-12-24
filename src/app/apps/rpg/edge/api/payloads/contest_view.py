"""The fair's contest in the "Around you" strip (docs/rpg/design/leisure.md, sections 2.6 and 5): what is held today,
what it costs and pays, what the hero can do about it now, and, once decided, its rounds. Pure.

The strip's threads have a setting of their own; a contest is shown whether it is on or not, and the key is there only
when there is a contest.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.edge.api.payloads.trades_view import turn_card
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import contests, leisure

FAMILY = "game"
SAID = {"enter": "At noon. Names are taken until then.", "entered": "You are entered: noon.", "open": "It is time: take your place.",
        "watch": "It is about to begin.", "decided": "It is over.", "cancelled": "Called off.", "shut": "Called off: its place can't be used.",
        "forfeited": "You came too late: your place is forfeited.", "past": "It is over, and you weren't there."}


def contest_view(document: Mapping[str, Any]) -> dict[str, Any] | None:
    """Today's contest in the hero's settlement as it stands for them, or None."""
    simulation = _d(_sections.simulation_state_of(document))
    contest = contests.announced(simulation) if simulation else None
    if contest is None:
        return None
    record, stage = contests.record_of(simulation, contest.id), contests.stage_of(simulation, contest)
    asked = contests.terms(simulation, contest) if stage in {"enter", "entered", "open"} else contests.Terms(0, 0, 0)
    places = _d(leisure.world_of(simulation).get("locations"))
    turn = _sections.turn_count_of(document)
    fight = _d(_sections.combat_state_of(simulation)).get("active") is True

    def coin(sum_: int) -> str:
        return leisure.said(simulation, sum_) if sum_ else ""

    first = [one for one in (coin(asked.first), contests.thing_name(simulation, contest.prize)) if one]
    return {
        "id": contest.id, "name": leisure.capital(contests.the(contest.name)), "festival": contest.festival,
        "place": _s(_d(places.get(contest.fair)).get("name")), "stage": stage, "said": SAID[stage], "fee": coin(asked.fee),
        "first_prize": " and ".join(first) if stage in {"enter", "entered", "open"} else "", "second_prize": coin(asked.second),
        "actions": [] if fight else [
            {"label": one["label"], "command": one["command"],
             "card": turn_card(turn, "", family=FAMILY, play=one["play"], game=one["game"])} for one in contests.cards(simulation)],
        "rounds": _rounds(simulation, record),
    }


def _rounds(simulation: Mapping[str, Any], record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The bouts by round, each with its deciding throw, the winner's first."""
    def called(who: str) -> str:
        return "You" if who == contests.HERO else leisure.name_of(simulation, who)

    bouts = [_d(row) for row in _l(record.get("bouts"))]
    last = max((_i(row.get("round")) for row in bouts), default=0)
    rounds: list[dict[str, Any]] = []
    for turn in range(1, last + 1):
        rows = []
        for bout in bouts:
            if _i(bout.get("round")) != turn:
                continue
            first, second, winner = _s(bout.get("first")), _s(bout.get("second")), _s(bout.get("winner"))
            own, other = _l(_l(bout.get("rolls"))[-1])
            own = _i(own) + _i(bout.get("lead"))
            won, lost = (own, _i(other)) if winner == first else (_i(other), own)
            rows.append({"winner": called(winner), "loser": called(second if winner == first else first), "score": f"{won} to {lost}"})
        rounds.append({"name": "Final" if turn == last else f"Round {turn}", "bouts": rows})
    return rounds


def with_contest(strip: dict[str, Any], document: Mapping[str, Any]) -> dict[str, Any]:
    """The strip with today's contest in it, when there is one."""
    contest = contest_view(document)
    return {**strip, "contest": contest} if contest else strip


__all__ = ["contest_view", "with_contest"]

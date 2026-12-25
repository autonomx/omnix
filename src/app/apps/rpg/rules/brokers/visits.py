"""The broker's consequence rule where the hero is (guilds-and-fixers.md, section 9).

After quest progress, each turn: a broker's first board, posted at once on the hero's first turn at it (a message
broker's on the first turn after it exists); a default broker given its keeper once its settlement is peopled; the
workers named for the settlement the hero stands in; a certified promotion taken on a turn the hero is with a keeper
(or reports to a message broker).
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import BrokerKeeperSet, GroupMemberAdded, StateChange
from app.apps.rpg.rules.brokers import board as Board
from app.apps.rpg.rules.brokers import floor as Floor
from app.apps.rpg.rules.brokers import members as M
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W
from app.apps.rpg.foundation.state.settlements import settlement_of


def _here(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules import routines

    return W.channel(row) == "message" or routines.hero_location(simulation) in {
        _s(place) for place in _l(row.get("location_ids"))} or bool(W.keeper_here(simulation, row))


def keeper_given(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[StateChange]:
    """A default broker with no keeper is given one once its settlement is peopled (section 15): its group's person
    there, else as the genre default chooses; a new group when the keeper has none."""
    if W.kept(row) or not row.get("default"):
        return []
    from app.apps.rpg.rules.consequences import group_members

    world = _d(_sections.world_model_of(simulation))
    settlement = _s(row.get("settlement")) or next(iter(W.served(simulation, row)), "")
    keeper = W.default_keeper(world, settlement) if settlement else ""
    if not keeper:
        return []
    broker_id = _s(row.get("id"))
    group = group_members(simulation).get(keeper, "")
    changes: list[StateChange] = []
    if not group:
        group = _s(row.get("group_id")) or f"{W.DEFAULT_GROUP_PREFIX}{settlement}"
        known = group in _d(world.get("groups"))
        name = _s(row.get("name")) or "Brokers"
        changes.append(GroupMemberAdded(group_id=group, npc_id=keeper, group={} if known else {
            "name": name[:1].upper() + name[1:], "summary": "brokers of paid work"}))
    changes.append(BrokerKeeperSet(broker_id=broker_id, npc_id=keeper, group_id=group))
    return changes


def visits(simulation: Mapping[str, Any], applied: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """The broker's changes where the hero is this turn, and what is told of them."""
    from app.apps.rpg.rules import routines

    changes: list[StateChange] = []
    lines: list[str] = []
    day = M.today(simulation)
    world = _d(_sections.world_model_of(simulation))
    settlement = settlement_of(world, routines.hero_location(simulation))
    reported = {_s(getattr(change, "broker_id", "")) for change in applied
                if getattr(change, "type", "") == "broker_report_requested"}
    for row in W.brokers(simulation):
        given = keeper_given(simulation, row) if settlement and settlement in W.served(simulation, row) else []
        if given:
            changes += given
            continue  # its board and floor come on a later turn, once the keeper is written
        if not W.kept(row):
            continue
        if _here(simulation, row):
            changes += Board.first_board(simulation, row, day)
        # one broker's floor a turn, so no person is chosen by two (each reads the workers already named)
        if settlement and settlement == W.home_settlement(simulation, row) and not any(
                getattr(change, "type", "") == "workers_named" for change in changes):
            changes += Floor.named(simulation, row, settlement)
        # a promotion waits while every keeper here takes the hero for somebody else (stealth-and-intrigue.md, 7)
        with_keeper = (W.channel(row) != "message" and bool(W.keeper_here(simulation, row))
                       and not W.stranger_to(simulation, row)) or (
            W.channel(row) == "message" and _s(row.get("id")) in reported)
        if with_keeper and S.is_member(simulation, _s(row.get("id"))):
            made, said = M.take_promotion(simulation, row)
            changes += made
            lines += said
    return changes, lines


__all__ = ["keeper_given", "visits"]

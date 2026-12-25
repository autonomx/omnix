"""Clicks on the map in a fight, as structured-action turns (RQ-2.6; docs/rpg/design/combat.md, action-points.md).

The tactical grid is the fight seen on the map, not a second fight: a walk and a blow are the fight rule's
(``rules/combat/fight.py``), paid for in the hero's points, and the hero's way is the map's change, committed with the
turn. What the fight refuses (no way there, a foe out of reach or sight, too few points) refuses the request; no turn is
taken.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.fight import Command, FightTurn
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.session.turn.fighting import fought
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
from app.apps.rpg.world.tactical_spatial import TacticalSpatialError, hero_on_map
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.session.turn.asked import Act, Answer, Asked, button, Offered, Refused
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import Resolution


class GridRefusal(Exception):
    """The fight said no, in its own words; ``asks``: the foes that would strike as the hero leaves them."""

    def __init__(self, said: str, *, asks: tuple[str, ...] = ()) -> None:
        self.said, self.asks = said, asks
        super().__init__(said)


def map_for_turn(map_instance_id: str, *, campaign_id: str) -> tuple[GridMapDefinition, CampaignMapInstanceSnapshot]:
    """The map instance the command names, and its definition, as they stand (the campaign's own maps only)."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work() as work:
        instance = work.map_instances.get_instance(context, map_instance_id)
        if instance is None:
            raise KeyError(f"map_instance_not_found:{map_instance_id}")
        if str(instance["campaign_id"]) != campaign_id:
            raise TacticalSpatialError("tactical_map_campaign_mismatch")
        stored = work.map_instances.get_definition(context, instance["map_id"], instance["definition_revision"])
        work.rollback()
    if stored is None:
        raise KeyError(f"map_definition_not_found:{instance['map_id']}:{instance['definition_revision']}")
    return (GridMapDefinition.model_validate(stored["document"]),
            CampaignMapInstanceSnapshot.model_validate(instance["snapshot"]))


def grid_command(session: Mapping[str, Any], snapshot: CampaignMapInstanceSnapshot, *, action: Mapping[str, Any],
                 command_id: str) -> tuple[FightTurn, Resolution]:
    """A click on the map: a walk to a square (``tactical_move``) or a blow at a foe (``tactical_attack``), as the fight
    rule plays it with what is in the hero's hand. What it refuses raises, with the foes to ask about first."""
    simulation = _d(_sections.simulation_state_of(session))
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is not True:
        raise TacticalSpatialError("tactical_combat_not_active")
    if _s(_d(session.get("state")).get("current_map_instance_id")) != snapshot.map_instance_id or combat.get("off_grid"):
        raise GridRefusal("There is no room to fight this out on the map: say what you do.")
    if action.get("type") == "tactical_move":
        done = fought(session, Command("step", to=tuple(action.get("destination") or ()) or None,
                                       confirmed=tuple(map(_s, _l(action.get("leaving"))))), command_id=command_id)
    else:
        target = _s(action.get("target_id"))
        if _s(participant(dict(combat), target).get("side")) != "enemy":
            raise TacticalSpatialError("tactical_target_not_hostile", target)
        done = fought(session, Command("keep_striking" if action.get("keep") is True else "attack", target), command_id=command_id)
    if done is None:
        raise TacticalSpatialError("tactical_target_not_in_fight")
    turn, resolution = done
    if turn.refused:
        raise GridRefusal(" ".join(turn.lines), asks=turn.asks)
    return turn, resolution


def grid_answer(snapshot: CampaignMapInstanceSnapshot, action: Mapping[str, Any], turn: FightTurn,
                resolution: Resolution) -> dict[str, Any]:
    """What the tactical route answers with: where the hero stands, and what is left of their turn."""
    hero, event = hero_on_map(snapshot.campaign_id), resolution.map_event
    after = CampaignMapInstanceSnapshot.model_validate(event["snapshot"]) if event else snapshot
    blow = {"target_id": _s(action.get("target_id"))} if action.get("type") == "tactical_attack" else {}
    return {"kind": _s(action.get("type")), "map_instance_id": snapshot.map_instance_id, "actor_id": hero,
            "actor_cell": list(after.actor(hero).cell), "map_state_revision": after.map_state_revision, **blow,
            **({"map_event_id": event["event_id"]} if event else {}),
            "lines": list(turn.lines),  # the game's own short account, shown at once (action-points.md, 8)
            "tactical": {"ended": turn.ended, "open": turn.open, "hit": bool(turn.report.get("hit")),
                         "damage": int(turn.report.get("damage_applied") or 0), "path": [list(cell) for cell in turn.path],
                         **_d(turn.report.get("hero_turn"))}}


def grid(asked: Asked) -> Answer:
    """The click's turn: what the fight refuses refuses the request, with whom to ask about first."""
    action, attacks = asked.action, asked.action.get("type") == "tactical_attack"
    try:
        _, snapshot = map_for_turn(_s(action.get("map_instance_id")), campaign_id=asked.session_id)
        turn, resolution = grid_command(asked.session, snapshot, action=action,
                                        command_id=_s(action.get("command_id")) or f"grid:{asked.turn}")
    except GridRefusal as exc:
        return Refused("fight_refused", exc.said, more={"asks": list(exc.asks)} if exc.asks else {})
    except (KeyError, TacticalSpatialError) as exc:
        return Refused(str(exc).strip("'"), "", 404 if isinstance(exc, KeyError) else 409)
    if attacks and action.get("roll_first") is True:
        # The grid's attack, rolled by the player (dice.md): offered first; Roll sends it again without the ask.
        from app.apps.rpg.rules.dice import offered

        shown = offered(resolution.rolls)
        if shown is not None:
            return Offered({**shown, "card": {}})
    target, reason = _s(action.get("target_id")), "grid_attack" if attacks else "grid_move"
    return Act(PlannedAction(mechanic="fight", target_id=target, ticks=0, reason=reason),
               button("attack" if attacks else "move", target_id=target or None, reason=reason),
               replace(resolution, action_result=grid_answer(snapshot, action, turn, resolution)))


__all__ = ["GridRefusal", "grid", "grid_answer", "grid_command", "hero_on_map", "map_for_turn"]

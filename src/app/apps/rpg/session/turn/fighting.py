"""The fight rule, asked by a turn (docs/rpg/design/action-points.md, 7 and 9): given the ground it is fought on and what
else the hero could still do, and answered with the turn's resolution.

A typed line, a card, a hotbar ability, something used from the pack and a click on the map all come here, so each is the
same action for the same points. While the hero's turn goes on no minute passes and no model is called: the lines are
the game's own. The command that ends it is told, with everything the turn held.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CombatAdvanced, ItemEquipped, ItemUnequipped, ResourcesChanged, StateChange
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import offers, quickened
from app.apps.rpg.rules.combat.fight import FightTurn, fight
from app.apps.rpg.rules.powers import noticed

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.resolution import Resolution


def campaign_id_of(document: Mapping[str, Any]) -> str:
    manifest = _d(document.get("manifest"))
    return _s(manifest.get("session_id") or manifest.get("id"))


def _seen_there(campaign_id: str, map_instance_id: str) -> frozenset[tuple[int, int]]:
    """The squares of a map the hero has seen, as its grid shows them."""
    from app.apps.rpg.world.tactical_spatial import hero_on_map
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        row = work.observers.get_knowledge(current_tenant(), campaign_id=campaign_id, map_instance_id=map_instance_id,
                                           observer_actor_id=hero_on_map(campaign_id))
        work.rollback()
    return frozenset((int(cell[0]), int(cell[1])) for cell in (row or {}).get("known_cells") or ())


def ground_of(document: Mapping[str, Any], written: Sequence[Mapping[str, Any]] = (), *,
              remembered: bool = False) -> tuple[Any, Any] | None:
    """The map the fight under way is fought on: what the fight may ask of it (``TacticalField``), and the map's own
    snapshot, which the hero's way is written on; ``None`` for a fight in text. ``written``: what the turn under way
    has done to the maps and not yet committed (``local_map.as_left``). ``remembered``: with the squares the hero has
    seen on it, which an order to hold one needs."""
    from app.apps.rpg.rules.combat.distance import on_the_grid
    from app.apps.rpg.session.turn.local_map import as_left
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
    from app.apps.rpg.world.tactical_field import field_of

    simulation = _d(_sections.simulation_state_of(document))
    combat = _d(_sections.combat_state_of(simulation))
    current = _s(_d(document.get("state")).get("current_map_instance_id"))
    if combat.get("active") is not True or not current or not on_the_grid(combat):
        return None
    found = as_left(campaign_id_of(document), current, written)
    if found is None or not isinstance(found[0], GridMapDefinition):
        return None
    ground = field_of(found[0], found[1], simulation, combat, _d(_sections.runtime_state_of(document)),
                      known=_seen_there(campaign_id_of(document), current) if remembered else None)
    return (ground, found[1]) if ground is not None else None


def way_event(snapshot: Any, path: Sequence[tuple[int, int]], cost: int, command_id: str) -> dict[str, Any]:
    """The hero's way as the map's own event, as the turn commits it (``path``: from where they stood, walked square by
    square, with everyone who stood in the way already counted)."""
    from app.apps.rpg.world.map_instance_runtime import moved_along
    from app.apps.rpg.world.tactical_spatial import hero_on_map

    if command_id in snapshot.applied_command_ids:  # a turn number comes round again after a rewind (rewind.md)
        command_id = f"{command_id}:{snapshot.applied_event_sequence + 1}"
    event, moved = moved_along(snapshot, actor_id=hero_on_map(snapshot.campaign_id), path=tuple(path), cost=cost,
                               command_id=command_id)
    return {"map_instance_id": snapshot.map_instance_id, "command_id": command_id, "event_id": event.event_id,
            "event_type": event.event_type, "event_sequence": event.event_sequence,
            "revision_before": event.map_state_revision_before, "revision_after": event.map_state_revision_after,
            "event": event.model_dump(mode="json"), "snapshot": moved.model_dump(mode="json")}


def way_back(document: Mapping[str, Any], revision: int) -> dict[str, Any] | None:
    """The hero put back on the square they stood on at ``revision``, whose game is ``document`` (rewind.md): the
    map's event; ``None`` when they haven't moved on that map since, or it has no grid."""
    from app.apps.rpg.session.turn.local_map import as_left
    from app.apps.rpg.world.tactical_spatial import hero_on_map
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    campaign_id, current = campaign_id_of(document), _s(_d(document.get("state")).get("current_map_instance_id"))
    found = as_left(campaign_id, current) if current else None
    if found is None:
        return None
    hero = hero_on_map(campaign_id)
    with unit_of_work() as work:
        stood = work.map_instances.stood_at(current_tenant(), campaign_id=campaign_id, map_instance_id=current,
                                            actor_id=hero, revision=revision)
        work.rollback()
    now = next((actor.cell for actor in found[1].actors if actor.actor_id == hero), None)
    if stood is None or now is None or tuple(now) == stood:
        return None
    return way_event(found[1], (tuple(now), stood), 0, f"rewind:{found[1].applied_event_sequence + 1}")


def fought(session: Mapping[str, Any], action: str, *, after: Mapping[str, Any] | None = None,
           spent: Sequence[StateChange] = (), said: Sequence[str] = (), command_id: str = "",
           **asked: Any) -> "tuple[FightTurn, Resolution] | None":
    """One command of a fight, resolved. ``after``: the campaign with what the action used up already gone
    (``spent``, whose lines are ``said``), which is what the fight is fought with. ``None`` as the fight rule's."""
    from app.apps.rpg.session.turn.resolution import Resolution, next_turn, timed_changes

    document = after if after is not None else session
    count = next_turn(session).turn_count
    ground = ground_of(document)
    turn = fight(_d(_sections.simulation_state_of(document)), action=action, turn_key=str(count),  # type: ignore[arg-type]
                 costs=lambda left: offers.others({**document, "simulation_state": left}),
                 field=ground[0] if ground else None, said=said,
                 quickens=quickened.gains(spent),
                 rearms=any(isinstance(change, (ItemEquipped, ItemUnequipped)) for change in spent), **asked)
    if turn is None:
        return None
    if turn.refused:
        return turn, Resolution([next_turn(session)], turn.lines, refused=True, told=False)
    event = (way_event(ground[1], turn.path, len(turn.path) - 1, command_id or f"fight:{count}")
             if ground and len(turn.path) > 1 else None)
    again = _price_again(document, spent) if turn.report.get("drained_again") else []
    # Whoever owns the place and whoever saw the powers used in it (powers.md, 9): a case on the record, no arrest yet.
    before = _d(_sections.simulation_state_of(document))
    fight_now = next((change.combat_state for change in reversed(turn.changes) if isinstance(change, CombatAdvanced)), {})
    seen = noticed.after(before, noticed.in_fight(before, fight_now, getattr(asked.get("ability"), "power", None)), fighting=True)
    return turn, Resolution(timed_changes(session, [*spent, *again, *turn.changes, *seen.changes], turn.minutes),
                            [*turn.lines, *seen.lines],
                            minutes=turn.minutes, needs="standard_turn" if turn.minutes else None, told=not turn.open,
                            notices=(turn.word,) if turn.word else (), map_event=event, rolls=tuple(turn.report.get("rolls") or ()))


def _price_again(document: Mapping[str, Any], spent: Sequence[StateChange]) -> list[StateChange]:
    """What a power that turned on the hero takes of their pools: its price once more, or whatever is left (powers.md, 9)."""
    pools = ability_use.pools(document)
    paid = {pool: min(-sum(getattr(change, pool) for change in spent if isinstance(change, ResourcesChanged) and getattr(change, pool) < 0),
                      int(_d(pools.get(pool)).get("current") or 0)) for pool in ("stamina", "mana")}
    if not any(paid.values()):
        return []
    return [ResourcesChanged(stamina=-paid["stamina"], mana=-paid["mana"], reason="backlash")]


def asks_first(session: Mapping[str, Any], turn: FightTurn, go_on: Any) -> tuple[Any, ...]:
    """The cards that answer "they will strike as you go": the same again, the foes named, or stepping clear
    (edge-reactions-and-sustain.md, 3.5); and "Mira is standing in it": the same again, with whom it would catch named
    (fight-tactics.md, 11). ``go_on``: the card of the action asked about."""
    from app.apps.rpg.rules.combat import hero_turn
    from app.apps.rpg.session.turn.suggestions import card

    if turn.catching:
        return (go_on.model_copy(update={"action": {**go_on.action, "catching": list(turn.catching)}}),)
    if not turn.asks:
        return ()
    combat = _d(_sections.combat_state_of(_d(_sections.simulation_state_of(session))))
    clear = () if hero_turn.acted(combat) else (card("Step clear", "I step clear of them.", "attack", fight_move="step_clear"),)
    return (go_on.model_copy(update={"action": {**go_on.action, "leaving": list(turn.asks)}}), *clear)


__all__ = ["asks_first", "campaign_id_of", "fought", "ground_of", "way_event"]

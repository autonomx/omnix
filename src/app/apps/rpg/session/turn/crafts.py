"""An act of a trade in the turn (docs/rpg/design/professions.md, sections 6.1 and 10): what a reading aims at, what it
plans, and what it comes to. The rules are ``rules/crafts``; here they get the turn, and their questions become cards.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crafts import acts, orders, patterns, teachers, trades
from app.apps.rpg.rules.crafts.asking import Questions
from app.apps.rpg.rules.economy import crafting
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes

LISTED = 12  # the things of a trade the intent prompt is shown (section 12)
_THING = frozenset({"item", "offer"})
# what each act is aimed at; "" is nothing
AIMED_AT: dict[str, frozenset[str]] = {
    acts.MAKE: _THING, acts.TAKE_APART: frozenset({"item"}), acts.IMPROVE: frozenset({"item"}),
    acts.STUDY: frozenset({"item"}),
    acts.LESSON: frozenset({"person"}), acts.PATTERN: _THING, acts.LEAVE: frozenset(),
}
# what is asked of a line that names nothing; to a making the rule says what can be made here
_ASKS = {acts.TAKE_APART: "What do you want to take apart?",
         acts.IMPROVE: "What do you want to improve?",
         acts.STUDY: "What do you want to study?", acts.PATTERN: "What do you want to learn to make?"}


def aimed(act: Any, target: str, kind: str) -> tuple[str, str]:
    """The target of a reading of the ``craft`` family, or none when the act isn't aimed at such a thing."""
    return (target, kind) if kind in AIMED_AT.get(_s(act) or acts.MAKE, _THING) else ("", "")


def planned(reading: IntentCandidate) -> PlannedAction:
    act = reading.slots.craft or acts.MAKE
    if not reading.target_id and act in _ASKS:
        return PlannedAction(mechanic="clarify", ticks=0, reason="craft_without_target", question=_ASKS[act])
    return PlannedAction(mechanic="craft", target_id=reading.target_id or "", ticks=0, reason=reading.reason,
                         second_target_id=reading.second_target_id or "")


def things(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What of the trades a line may name besides what is carried or on sale: the patterns the hero knows, and those
    somebody here could teach."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    here = teachers.here(simulation)
    sold = patterns.sold_by(simulation) if here else {}
    found = [*trades.patterns(simulation), *(one for who in here for one in patterns.taught_ids(simulation, who, sold))]
    named = ((one, _s(definition(simulation, one).get("name"))) for one in dict.fromkeys(found))
    return [(one, name) for one, name in named if name]


def with_thing(scene: SceneView, simulation: Mapping[str, Any], card: Mapping[str, Any]) -> SceneView:
    """The scene with the thing a trade's card is about, when the hero knows of it: a card may name more than a line
    can (10.3). A thing the hero doesn't know of stays out, and the card is refused."""
    from app.apps.rpg.rules.crafts import knowing
    from app.apps.rpg.rules.interactions.gear_items import definition

    target = _s(card.get("target_id"))
    if _s(card.get("family")) != "craft" or not target or scene.entity(target) is not None:
        return scene
    name = _s(definition(simulation, target).get("name"))
    if not name or target not in knowing.names(simulation, knowing.known(simulation)):
        return scene
    return replace(scene, entities=(*scene.entities, SceneEntity(target, "item", (name,))))


def _cards(asks: tuple[dict[str, Any], ...]) -> tuple[Any, ...]:
    from app.apps.rpg.session.turn.suggestions import card

    made = []
    for ask in asks:
        row = card(_s(ask.get("label")), _s(ask.get("command")), _s(ask.get("family")), _s(ask.get("target")),
                   second_target_id=_s(ask.get("second")), craft=ask.get("craft"), trade=ask.get("trade"),
                   quantity=ask.get("quantity"), **{"with": ask.get("with")})
        made.append(row.model_copy(update={"action": {**row.action, "agreed": list(ask.get("agreed") or ())}}))
    return tuple(made)


def handed_over(session: Mapping[str, Any], given: PlannedAction) -> tuple[PlannedAction, Resolution | None]:
    """What the hero hands to somebody who waits for a piece they ordered (professions.md, 9): a line means that very
    piece where it is carried. Another one like it is a gift, and is asked about before it goes."""
    simulation = _d(_sections.simulation_state_of(session))
    own = orders.not_the_order(simulation, given.target_id, given.second_target_id)
    if own is None:
        return given, None
    if own and given.reason != "card":
        return given.model_copy(update={"target_id": own}), None
    asks = Questions(given.agreed)
    asks.ask(f"unmarked:{given.target_id}", orders.NOT_IT)
    asked = asks.put("Give it all the same", "I give it all the same.", {
        "family": "give", "target": given.target_id, "second": given.second_target_id, "quantity": given.slots.quantity})
    return given, None if asked is None else Resolution([next_turn(session)], asked.lines, refused=True, told=False,
                                                        choices=_cards(asked.asks))


def resolve(session: Mapping[str, Any], planned_act: PlannedAction) -> Resolution:
    from app.apps.rpg.session.turn.world_tick import clock_minute

    simulation = _d(_sections.simulation_state_of(session))
    slots = planned_act.slots
    act, turn = slots.craft or acts.MAKE, str(next_turn(session).turn_count)
    if act == acts.MAKE:
        second = planned_act.second_target_id  # somebody named beside a making is no material
        second = "" if second in _d(_sections.world_model_of(simulation).get("npcs")) else second
        done = crafting.craft(simulation, planned_act.target_id, turn_key=turn, number=slots.quantity or 0,
                              agreed=planned_act.agreed, things=(slots.with_thing, second))
    else:
        done = acts.act(simulation, act, target_id=planned_act.target_id, second_id=planned_act.second_target_id,
                        trade=slots.trade, number=slots.quantity or 0, turn_key=turn, now=clock_minute(session),
                        agreed=planned_act.agreed)
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False, choices=_cards(done.asks))
    return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                      needs="standard_turn", rolls=done.rolls)


__all__ = ["AIMED_AT", "LISTED", "aimed", "handed_over", "planned", "resolve", "things", "with_thing"]

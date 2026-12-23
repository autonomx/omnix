"""The player's words before they are read: a card's words, a slash command, the person spoken to."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneView
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.session.turn.planning import PlannedAction, lets_go, plan_action
from app.apps.rpg.foundation.state import access as _sections


def present_addressee(session: Mapping[str, Any], npc_id: str) -> str:
    """``npc_id`` when they are here to be spoken to; "" otherwise (gone since the player picked them, or no one)."""
    present = _d(_sections.present_npc_state_of(_d(_sections.simulation_state_of(session)))).get("present_npc_ids")
    return npc_id if npc_id and npc_id in (present if isinstance(present, list) else ()) else ""


def plan_player_text(session: Mapping[str, Any], text: str, *,
                     addressee: str = "") -> tuple[PlannedAction, IntentCandidate]:
    """What a typed line will do (steps 2 and 3, evolution roadmap EV-9): the intent call reads it, every time; its
    question when the line is unclear; a question when two readings stay close; in a fight, the fight's moves only;
    else a free action. With no model, the storyteller is unavailable and only the cards run (RQ-8.8).

    ``addressee``, a person here the player picked to say the line to, is the one being talked with for this line:
    the reading is told so, and talk that names no one else is said to them."""
    from dataclasses import replace

    from app.apps.rpg.session.turn.intent import read_with_model
    from app.apps.rpg.session.turn.scene import hero_abilities, scene_view

    simulation = _d(_sections.simulation_state_of(session))
    holding = held_abilities.sustained(simulation)
    dropped = lets_go(text, _s(holding.get("ability_id")), _s(holding.get("name")))
    if dropped is not None:
        return dropped, IntentCandidate(family="status", confidence=1.0, reason="let_go")
    runtime = _d(_sections.runtime_state_of(session))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    scene = scene_view(simulation, runtime, hero_abilities(session))
    if addressee and scene.entity(addressee) is not None:
        scene = replace(scene, focus_id=addressee)
    model = read_with_model(session, scene, text)
    if addressee and model.reading is not None and model.reading.family == "talk" and not model.reading.target_id:
        model = replace(model, reading=replace_reading(model.reading, target_id=addressee, target_kind="person"))
    unread = IntentCandidate(family="clarify", reason="no_reading")
    if model.unavailable:  # the storyteller is down: the cards the game offers still run (RQ-8.8)
        from app.apps.rpg.narration.presentation.visible_response import NOTHING_COMES_OF_IT

        return PlannedAction(mechanic="clarify", ticks=0, reason="storyteller_unavailable",
                             question=NOTHING_COMES_OF_IT), unread
    if model.question:  # its answers are cards for what it asks about (whom to attack, where to go, whom to talk to)
        reason = f"unclear:{model.question_about}" if model.question_about else "unclear"
        return PlannedAction(mechanic="clarify", ticks=0, reason=reason, question=model.question), unread
    if model.between:  # an ending the hero can't take yet is never offered as what they meant (deep-quests.md, 6)
        from app.apps.rpg.rules.quest.matters import out_of_reach

        meant = tuple(row for row in model.between if row.family != "settle"
                      or not out_of_reach(simulation, row.target_id or ""))
        model = replace(model, between=meant if len(meant) > 1 else (),
                        reading=meant[0] if len(meant) == 1 else model.reading if meant else model.between[0])
    if model.between:
        options = tuple(command_for(candidate, scene) for candidate in model.between)
        return PlannedAction(mechanic="clarify", ticks=0, reason="two_readings",
                             question=f"Do you mean {options[0]!r} or {options[1]!r}?", options=options,
                             option_actions=tuple(card_action(candidate) for candidate in model.between)), unread
    if model.reading is not None:
        if model.reading.family == "undertaking" and model.reading.target_id:  # words of a loan are never a gift
            from app.apps.rpg.rules.undertakings.giving import meant

            model = replace(model, reading=replace_reading(model.reading, target_id=meant(model.reading.target_id, text)))
        planned = plan_action(model.reading, fighting=fighting)
        if planned is not None:
            return planned, model.reading
    if fighting:  # a fight goes on: strike, break away, or use something
        return PlannedAction(mechanic="fight", ticks=0, reason="busy"), model.reading or unread
    return PlannedAction(mechanic="act", ticks=1, reason="free_action"), model.reading or unread


def card_action(reading: IntentCandidate) -> dict[str, Any]:
    """A reading as the card that plays it (EV-9): the question's answers are cards."""
    from app.apps.rpg.rules.intent.reading import NO_SLOTS

    return {"family": reading.family, **({"target_id": reading.target_id} if reading.target_id else {}),
            **({"second_target_id": reading.second_target_id} if reading.second_target_id else {}),
            **({"check": reading.reason.removeprefix("check:")} if reading.reason.startswith("check:") else {}),
            **({"slots": reading.slots.model_dump(mode="json", exclude_defaults=True)}
               if reading.slots != NO_SLOTS else {})}


def replace_reading(reading: IntentCandidate, **changes: Any) -> IntentCandidate:
    from dataclasses import replace

    return replace(reading, **changes)


def command_for(reading: IntentCandidate, scene: SceneView) -> str:
    """A reading as the command that says it, for a question's answers."""
    names = {entity.entity_id: (entity.names[0] if entity.names else entity.entity_id) for entity in scene.entities}
    name = names.get(reading.target_id or "", "")
    if reading.family == "check":
        return f"I try to {reading.reason.removeprefix('check:').replace('_', ' ')}" + (f" {name}" if name else "")
    said = {"move": f"go to {name}", "talk": f"Talk to {name}", "attack": f"I attack {name}", "buy": f"I buy {name}",
            "sell": f"I sell my {name}", "take": f"I take the {name}", "drop": f"I drop the {name}",
            "give": f"I give the {name}" + (f" to {names[reading.second_target_id]}"
                                             if reading.second_target_id in names else ""),
            "use_item": f"I use the {name}", "equip": f"I equip the {name}", "unequip": f"I take off the {name}",
            "quest": f"I accept the quest {name}", "practice": f"I practise {name}", "party": f"I invite {name} to join me",
            "ability": f"I use {name}", "look": f"look at {name}" if name else "look around"}
    return said.get(reading.family, reading.family.replace("_", " "))

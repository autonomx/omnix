"""The player's words before they are read: a card's words, a slash command, the person spoken to."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Mapping
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.combat.yielded import spared_in_words, yielded
from app.apps.rpg.rules.intent.reading import IntentCandidate, NO_SLOTS, SceneView
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.quest.matters import out_of_reach
from app.apps.rpg.rules.undertakings.giving import meant as choice_meant
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.session.turn.intent import choice_names
from app.apps.rpg.session.turn.intent_rows import valid_readings
from app.apps.rpg.session.turn.planning import lets_go, plan_action, PlannedAction, StillToDo
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.party_book import ORDERS
from app.apps.rpg.session.turn.scene import scene_of
from app.apps.rpg.session.turn.waiting import content
from app.apps.rpg.session.turn.unplayed import not_read

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.intent_line import ModelReading

NOT_READ_NOW = ("The storyteller didn't answer in time, so this wasn't read and nothing was done. Say it again, or press "
                "one of the cards.")
MOST_MEANT = 4  # how many people or things a question back names
_ACT_ON = {"person": "talk", "item": "look", "offer": "buy"}  # what a line about one of these asks for, when that isn't known
# A question the reader named no family for, whose answers are the people here.
_ASKS_WHOM = re.compile(r"\b(?:who|whom|whose|someone|somebody|which (?:person|one)|talk|speak|say)\b", re.I)


def present_addressee(session: Mapping[str, Any], npc_id: str) -> str:
    """``npc_id`` when they are here to be spoken to; "" otherwise (gone since the player picked them, or no one)."""
    present = _d(_sections.present_npc_state_of(_d(_sections.simulation_state_of(session)))).get("present_npc_ids")
    return npc_id if npc_id and npc_id in (present if isinstance(present, list) else ()) else ""


def plan_player_text(session: Mapping[str, Any], text: str, *,
                     addressee: str = "") -> tuple[PlannedAction, IntentCandidate]:
    """What a typed line will do (steps 2 and 3, evolution roadmap EV-9): the intent call reads it, every time; its
    question when the line is unclear; a question when two readings stay close; in a fight, the fight's moves only.
    A line with no reading sure enough is asked about, with no time taken (``unplayed.not_read``): only a reading that
    says so is an attempt no rule covers. With no model, the storyteller is unavailable and only the cards run (RQ-8.8).

    ``addressee``, a person here the player picked to say the line to, is the one being talked with for this line:
    the reading is told so, and talk that names no one else is said to them."""
    from app.apps.rpg.session.turn.intent import read_with_model
    from app.apps.rpg.session.turn.scene import hero_abilities

    simulation = _d(_sections.simulation_state_of(session))
    holding = held_abilities.sustained(simulation)
    dropped = lets_go(text, _s(holding.get("ability_id")), _s(holding.get("name")), [row[1] for row in hero_abilities(session)])
    if dropped is not None:
        return dropped, IntentCandidate(family="status", confidence=1.0, reason="let_go")

    spared = spared_in_words(simulation, text)
    if spared is not None:
        return (PlannedAction(mechanic="spare", target_id=spared, ticks=1, reason="words"),
                IntentCandidate(family="status", confidence=1.0, reason="spare"))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    scene = scene_of(session)
    if addressee and scene.entity(addressee) is not None:
        scene = replace(scene, focus_id=addressee)
    model = read_with_model(session, scene, text)
    if addressee and model.reading is not None and model.reading.family == "talk" and not model.reading.target_id:
        model = replace(model, reading=replace_reading(model.reading, target_id=addressee, target_kind="person"))
    planned, reading = _plan_read(session, text, model, scene, fighting=fighting)
    if model.left or model.answers:  # what else the line asks for: not done by this turn (second_act.py)
        planned = planned.model_copy(update={"answers": model.answers, "left": tuple(
            StillToDo(said=act.said, action=card_action(act.reading) if act.reading is not None else {})
            for act in model.left)})
    return planned, reading


def _plan_read(session: Mapping[str, Any], text: str, model: ModelReading, scene: SceneView, *,
               fighting: bool) -> tuple[PlannedAction, IntentCandidate]:
    """What the reading decided on does, or what is asked or said in its place."""
    simulation = _d(_sections.simulation_state_of(session))
    unread = IntentCandidate(family="clarify", reason="no_reading")
    if model.unavailable:  # the storyteller is down: the cards the game offers still run (RQ-8.8)
        return PlannedAction(mechanic="clarify", ticks=0, reason="storyteller_unavailable",
                             question=NOT_READ_NOW), unread
    if model.nothing_to_give:
        return PlannedAction(mechanic="clarify", ticks=0, reason="nothing_to_give",
                             question="You carry nothing like that to give."), unread
    if model.question:  # its answers are cards for what it asks about (whom to attack, where to go, whom to talk to)
        about = model.question_about or ("" if _ASKS_WHOM.search(model.question) else "what")
        reason = f"unclear:{about}" if about else "unclear"
        asked = _which_of(scene, text, model.question_about)  # "Which person do you mean?": those the line may mean
        return PlannedAction(mechanic="clarify", ticks=0, reason=reason, question=model.question,
                             options=tuple(command_for(row, scene) for row in asked),
                             option_actions=tuple(map(card_action, asked))), unread
    if model.between:  # an ending the hero can't take yet is never offered as what they meant (deep-quests.md, 6)

        meant = tuple(row for row in model.between if row.family != "settle"
                      or not out_of_reach(simulation, row.target_id or ""))
        model = replace(model, between=meant if len(meant) > 1 else (),
                        reading=meant[0] if len(meant) == 1 else model.reading if meant else model.between[0])
    if model.between:
        called = choice_names(session, [candidate.slots.choice for candidate in model.between])
        options = tuple(command_for(candidate, scene, called) for candidate in model.between)
        return PlannedAction(mechanic="clarify", ticks=0, reason="two_readings",
                             question=f"Do you mean {' or '.join(repr(option) for option in options)}?", options=options,
                             option_actions=tuple(card_action(candidate) for candidate in model.between)), unread
    if model.reading is not None:
        whom = scene.entity(model.reading.target_id or "")
        if fighting and model.reading.family in {"lend", "pay"} and whom is not None and whom.kind == "person" and not whom.here:
            # "I repay Brother Static what I owe", with a toll asked on the road to them, paid the toll.
            return PlannedAction(mechanic="clarify", ticks=0, reason="unclear",
                                 question=f"{whom.names[0]} is not here, and those in front of you are waiting."), model.reading
        if model.reading.family == "party" and model.reading.slots.parting and model.reading.target_id in yielded(simulation):
            # "Go, before I change my mind", to one who yielded: let go, not dismissed from a party they were never in
            return PlannedAction(mechanic="spare", target_id=model.reading.target_id or "", ticks=1, reason="words"), model.reading
        if model.reading.family == "undertaking" and model.reading.target_id:  # words of a loan are never a gift

            model = replace(model, reading=replace_reading(model.reading, target_id=choice_meant(model.reading.target_id, text)))
        reading = model.reading
        planned = plan_action(reading, fighting=fighting) if reading is not None else None
        if reading is not None and planned is not None:
            return planned, reading
    if fighting:  # a fight goes on: strike, break away, or use something
        return PlannedAction(mechanic="fight", ticks=0, reason="busy"), model.reading or unread

    return not_read(text, broken=model.broken, missing=model.reading.family if model.reading is not None else
                    model.missing), model.reading or unread


def _which_of(scene: SceneView, text: str, family: str) -> list[IntentCandidate]:
    """The people or things here the line's words fit alike, each with the act it asks for (talk to a person, look at a
    thing, when none is known); none unless two or more do. "I talk to the guard", with two of them at the gate."""
    said = content(text)
    called = [entity for entity in scene.entities if entity.here and entity.kind in _ACT_ON
              and any(said & content(name) for name in entity.names)]
    if not 2 <= len(called) <= MOST_MEANT:
        return []
    return [reading for entity in called if (reading := next(iter(valid_readings([{
        "family": family if family not in {"", "what", "talk", "look"} else _ACT_ON[entity.kind],
        "target_id": entity.entity_id, "confidence": 1.0}], scene)), None)) is not None]


def card_action(reading: IntentCandidate) -> dict[str, Any]:
    """A reading as the card that plays it (EV-9): the question's answers are cards."""
    return {"family": reading.family, **({"target_id": reading.target_id} if reading.target_id else {}),
            **({"second_target_id": reading.second_target_id} if reading.second_target_id else {}),
            **({"check": reading.reason.removeprefix("check:")} if reading.reason.startswith("check:") else {}),
            **({"slots": reading.slots.model_dump(mode="json", exclude_defaults=True)}
               if reading.slots != NO_SLOTS else {})}


def replace_reading(reading: IntentCandidate, **changes: Any) -> IntentCandidate:
    return replace(reading, **changes)


def command_for(reading: IntentCandidate, scene: SceneView, called: Mapping[str, str] | None = None) -> str:
    """A reading as the command that says it, for a question's answers. ``called``: growth choices' names, where their
    ids do not say them."""
    names = {entity.entity_id: (entity.names[0] if entity.names else entity.entity_id) for entity in scene.entities}
    name = in_sentence(names.get(reading.target_id or "", ""))  # "I buy a plain meal", its label "A plain meal"
    if reading.family == "check":
        return f"I try to {reading.reason.removeprefix('check:').replace('_', ' ')}" + (f" {name}" if name else "")
    if reading.family == "grow" and reading.slots.choice:
        kind, _, value = reading.slots.choice.partition(":")
        value = (called or {}).get(reading.slots.choice) or value.replace("_", " ")
        return {"skill": f"put a point in {value}", "attribute": f"raise {value}",
                "learn": f"learn {value} from someone here"}.get(kind, f"learn {value}")
    if reading.family == "attack" and reading.slots.fight_move == "reload":
        return "I reload"
    if reading.family == "attempt":
        return "just do as I said"
    if reading.family == "order" and name:
        aimed = names.get(reading.second_target_id or "", "")
        return f"{name}, {ORDERS.get(reading.slots.order, 'follow')}" + (f" {aimed}" if aimed else "")
    if reading.family == "pay" and reading.target_kind == "ask":  # what the coin does, not the other ways to it
        return name.replace(" or convincing", "").replace(" for: ", " for ")
    if reading.family in {"pay", "law", "broker", "politics", "word", "rite", "undertaking", "settle", "build", "animal"} and name:
        return name[:1].lower() + name[1:]  # what the scene lists for these is the act itself, in words
    if reading.family == "game":  # leisure.md, 2
        game, coin = reading.slots.game or "a game", f" for {reading.slots.money}" if reading.slots.money else ""
        return {"give_back": "I give the stake back", "enter": f"I enter {game}", "take_part": f"I take my turn at {game}",
                "watch": f"I watch {game}"}.get(reading.slots.play, f"I play {game}" + (f" with {name}" if name else "") + coin)
    if reading.family == "stealth":  # the same, but for a person: that is following them
        whom = scene.entity(reading.target_id or "")
        if whom is None or whom.kind == "person":
            return f"I follow {name or 'them'} unseen"
        return name[:1].lower() + name[1:]
    if reading.family == "own" and name and (holding := reading.slots.holding) in {"store", "fetch"}:
        return f"I put the {name} away" if holding == "store" else f"I fetch the {name}"
    said = {"move": f"go to {name}", "talk": f"Talk to {name}", "attack": f"I attack {name}".rstrip(),
            "buy": f"I buy {name}" + (f", {reading.slots.quantity} in all" if (reading.slots.quantity or 1) > 1 else ""),
            "sell": f"I sell my {name}", "take": f"I take the {name}", "drop": f"I drop the {name}",
            "give": f"I give the {name}" + (f" to {names[reading.second_target_id]}"
                                             if reading.second_target_id in names else ""),
            "use_item": f"I use the {name}", "equip": f"I equip the {name}", "unequip": f"I take off the {name}",
            "quest": f"I accept the quest {name}", "practice": f"I practise {name}", "party": f"I invite {name} to join me",
            "ability": f"I use {name}", "look": f"look at {name}" if name else "look around",
            "flee": "I break away", "defend": "I hold back and guard", "rest": "I rest", "wait": "I wait",
            "explore": "I hunt" if reading.slots.hunt else "I search the area", "status": "how do I stand?",
            "provision": "I look for food or water", "work": "I work for pay", "steal": f"I steal {name}",
            "craft": f"I make {name}", "ride": f"see to {name or 'my ride'}", "wayside": "deal with what is on the road",
            "treat": f"I tend {name or 'my hurts'}", "lend": "deal in a loan", "own": "deal with a holding", "grow": "spend a point",
            "build": "see to a building", "burn": f"set fire to {name or 'this building'}"}
    return said.get(reading.family, reading.family.replace("_", " "))

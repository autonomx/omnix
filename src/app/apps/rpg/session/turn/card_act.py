"""A card the player clicked (EV-9): the reading it carries, planned directly, with no model call."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.combat.yielded import spare as let_go
from app.apps.rpg.session.turn import crafts, second_act
from app.apps.rpg.session.turn.answering import kept_choice, still_so
from app.apps.rpg.session.turn.asked import Act, Answer, Asked, button, Offered, Refused
from app.apps.rpg.session.turn.intent import valid_readings
from app.apps.rpg.session.turn.nature_stop import asked_first
from app.apps.rpg.session.turn.planning import means_fields, plan_action, PlannedAction
from app.apps.rpg.session.turn.player_text import replace_reading
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.resolved import done_in, Resolution
from app.apps.rpg.session.turn.roll_offer import offer_card, roll_offer
from app.apps.rpg.session.turn.scene import fighters, scene_of


def spare(asked: Asked, npc_id: str) -> Answer:
    """Someone who yielded let go by choice, from their card (conduct-and-character.md, 3): a minute, and only them."""
    done = let_go(asked.simulation, npc_id)
    if done is None:
        return Refused("card_refused")
    changes, lines, minutes = done
    resolution = done_in(asked.session, minutes, changes, lines, needs="standard_turn", paced=True,
                         action_result={"kind": "spare", "target_id": npc_id, "detail": " ".join(lines)})
    return Act(PlannedAction(mechanic="spare", target_id=npc_id, ticks=1, reason="card"), button(reason="spare"),
               resolution)


def _as_the_card_says(planned: PlannedAction, card: Mapping[str, Any]) -> PlannedAction:
    """What the card settles beside its reading: what the player already agreed to, and the way they chose."""
    mechanic = planned.mechanic
    more: dict[str, Any] = {}
    if card.get("confirm_supplies") is True:  # asked first, the player went on
        more["confirmed"] = True
    if mechanic in {"craft", "give"} and isinstance(card.get("agreed"), list):
        more["agreed"] = tuple(map(_s, card["agreed"]))  # (professions.md, 6.1)
    if mechanic == "fight" and isinstance(card.get("leaving"), list):
        more["leaving"] = tuple(map(_s, card["leaving"]))  # struck as they go
    if mechanic == "ability" and isinstance(card.get("catching"), list):
        more["catching"] = tuple(map(_s, card["catching"]))  # caught by an area
    if mechanic in {"travel", "ride"}:  # the means a card chose (travel-modes, 11)
        more.update(means_fields(card))
    if mechanic == "travel" and card.get("enter") in {"open", "sneak"}:
        more["entering"] = card["enter"]  # going in anyway (crime-and-law.md, 6)
    if mechanic == "trade" and _s(card.get("for_journey")):  # stocking up
        more["for_journey"] = _s(card.get("for_journey"))
    return planned.model_copy(update=more) if more else planned


def card(asked: Asked) -> Answer:
    """The card's turn. One from an older turn, or one whose reading the scene cannot take, is refused."""
    session, simulation, shown = asked.session, asked.simulation, _d(asked.action.get("card"))
    # The open question's choices and the acts that wait are good for as long as they are kept (after-hollowmere-plan.md, 1).
    if shown.get("offered_turn") is not None and int(shown["offered_turn"]) != asked.turn - 1 and not kept_choice(session, shown):
        return Refused("stale_card", "That choice was offered before your last turn; choose again.")
    if _s(shown.get("family")) == "spare":  # its own turn: not a reading, so no scene has it
        return spare(asked, _s(shown.get("target_id")))
    if (changed := still_so(asked, shown, card)) is not None:
        return changed
    scene = crafts.with_thing(scene_of(session), simulation, shown)
    readings = valid_readings([{**shown, "confidence": 1.0}], scene, fighters=fighters(simulation))
    if not readings:
        return Refused("card_refused")
    reading = replace_reading(readings[0], reason=readings[0].reason if readings[0].family == "check" else "card")
    planned = plan_action(reading, fighting=asked.fighting)
    if planned is None:
        return Refused("card_refused")
    # what else the line this card rolls for asked
    planned = second_act.carried(_as_the_card_says(planned, shown), shown, scene)

    def resolve(plan: PlannedAction) -> Resolution | None:
        return resolve_turn(plan, session, asked.text)

    resolution = asked_first(planned, reading, session, resolve_turn(planned, session, asked.text), shown)
    # A card the player has not rolled yet (a suggestion, an answer) is offered first, as a typed line is (dice.md).
    offer = None if shown.get("rolled") is True else roll_offer(session, resolution, offer_card(planned, reading, shown))
    return Offered(offer) if offer is not None else Act(planned, reading, resolution, resolve)


__all__ = ["card", "spare"]

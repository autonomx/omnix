"""Click to roll (docs/rpg/design/dice.md, Q-124, Q-126): an action that needs a roll is shown before it is made.

The play screen names the player's setting on each turn (``X-Omnix-Rpg-Roll-First``); the turn runs in its scope. A
turn whose plan makes a roll of the hero's choosing (a check, a forage, an attack, breaking away) is resolved as
always, by its pure and seeded rule, and then, instead of being committed, answered with an offer: the roll's name,
die, bonus and what it is against, and the card that plays it. Nothing is saved, no time passes, and the roll itself
is not shown. The player's Roll plays the card (``card_act.py``), marked ``rolled``: the rule runs again on the same
campaign and turn, so the numbers offered are the numbers rolled. A card from an older turn is refused, and the play
screen asks again.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dice import offered

_ROLL_FIRST: ContextVar[bool] = ContextVar("RPG_ROLL_FIRST", default=False)

ROLL_OFFERED = "roll_offered"


def roll_first(value: object) -> bool:
    """Whether a client asked to see rolls before they are made ("1", "true", "on")."""
    return str(value or "").strip().casefold() in {"1", "true", "on", "yes"}


@contextmanager
def roll_first_scope(value: object) -> Iterator[bool]:
    first = roll_first(value)
    token = _ROLL_FIRST.set(first)
    try:
        yield first
    finally:
        _ROLL_FIRST.reset(token)


def rolls_first() -> bool:
    return _ROLL_FIRST.get()


#: What a card says that its reading does not carry: what the player was asked about first and went on with (whom a
#: burst catches, whose reach they leave, the supplies), and what they buy it for.
CONFIRMED = ("catching", "leaving", "confirm_supplies", "for_journey")


def offer_card(planned: Any, reading: Any, played: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The card that plays the planned action again: a check as the check it is (a search read as handling something
    is a check), anything else as its reading's card. A check keeps what it is about (a claim, a topic), and a way in
    that was said ("sneak into") stays said, so that the roll made is the one offered. ``played``: the card the player
    chose, when it was one; what they confirmed with it stays confirmed, and is not asked again (fight-tactics.md, 15)."""
    from app.apps.rpg.session.turn.planning import means_fields
    from app.apps.rpg.session.turn.run import card_action
    from app.apps.rpg.session.turn.second_act import with_then

    said = card_action(reading)
    if planned.mechanic == "check":
        return with_then({"family": "check", "check": planned.reason,
                          **({"target_id": planned.target_id} if planned.target_id else {}),
                          **({"slots": said["slots"]} if "slots" in said else {})}, planned)
    played = dict(played or {})
    # What an act of a trade was asked about and agreed to goes along, or the roll would ask again (professions.md, 6.1).
    return with_then({**said, **means_fields(played), **{key: played[key] for key in CONFIRMED if key in played},
                      **({"agreed": list(planned.agreed)} if planned.agreed else {}),
                      **({"enter": planned.entering} if planned.entering else {})}, planned)


def roll_offer(session: Mapping[str, Any], resolution: Any, card: Mapping[str, Any]) -> dict[str, Any] | None:
    """The offer for a resolved turn whose chosen roll the player rolls themselves; ``None`` when the setting is off,
    the turn was refused, or the action makes no roll of the hero's choosing."""
    if not rolls_first() or resolution is None or resolution.refused:
        return None
    shown = offered(resolution.rolls)
    if shown is None:
        return None
    return {**shown, "card": {**dict(card), "offered_turn": _sections.turn_count_of(session), "rolled": True}}


def offer_result(session_id: str, text: str, offer: Mapping[str, Any], *, trace_id: str = "") -> dict[str, Any]:
    """The turn's result when it is offered, not taken: not ``ok``, so nothing is committed (``commit_interaction``),
    and the turn route answers with the offer (``turn_pipeline``)."""
    return {"ok": False, "outcome": ROLL_OFFERED, "roll_offer": dict(offer), "session_id": session_id,
            "player_input": text, **({"trace_id": trace_id} if trace_id else {})}


def offered_turn(result: Any) -> bool:
    return isinstance(result, Mapping) and result.get("outcome") == ROLL_OFFERED and isinstance(result.get("roll_offer"),
                                                                                                    Mapping)


__all__ = ["ROLL_OFFERED", "offer_card", "offer_result", "offered_turn", "roll_first", "roll_first_scope", "roll_offer",
           "rolls_first"]

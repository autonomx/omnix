"""A structured action's turn: what the play screen asks for by name, each type with the one act that answers it.

An act (``ACTIONS``) reads the campaign the turn starts from and says what comes of it (``asked.py``); it writes nothing
and calls no model. ``run.py`` loads the campaign, takes the turn an act makes, or hands its refusal back."""
from __future__ import annotations

from typing import Callable

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.session.turn import screen_acts
from app.apps.rpg.session.turn.answering import set_aside
from app.apps.rpg.session.turn.asked import Answer, Asked, Refused
from app.apps.rpg.session.turn.card_act import card
from app.apps.rpg.session.turn.map_travel import map_travel
from app.apps.rpg.session.turn.matter import life_story, matter
from app.apps.rpg.session.turn.tactical import grid

ACTIONS: dict[str, Callable[[Asked], Answer]] = {
    "ability": screen_acts.ability,
    "card": card,
    "direction": screen_acts.direction,
    "grow": screen_acts.grow,
    "hotbar": screen_acts.hotbar,
    "learn": screen_acts.grow,
    "let_go": screen_acts.let_go,
    "life_story": life_story,
    "loadout": screen_acts.loadout,
    "map_travel": map_travel,
    "matter": matter,
    "preference": screen_acts.preference,
    "rewind": screen_acts.rewind,
    "set_aside": set_aside,
    "settings": screen_acts.settings,
    "story_arc": screen_acts.story_arc,
    "tactical_attack": grid,
    "tactical_move": grid,
    "undertaking": screen_acts.undertaking,
}


def answered(asked: Asked) -> Answer:
    act = ACTIONS.get(_s(asked.action.get("type")))
    return act(asked) if act else Refused("rpg_action_unknown", "The play screen has no such action.", 400)


__all__ = ["ACTIONS", "answered"]

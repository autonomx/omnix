"""A game or a contest in the turn (docs/rpg/design/leisure.md, section 2): whom it is with, what it comes to, and the
cards its refusals and questions offer. The rules are ``rules/leisure`` and what it names; here they get the turn.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import contests, leisure
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import Resolution, _crime_reaction, next_turn, timed_changes

FAMILY = "game"
WITH_WHOM = "Whom do you want to play with?"
CONTEST = {"enter": contests.enter, "take_part": contests.take_part, "watch": contests.watch}


def cards(asks: tuple[dict[str, Any], ...]) -> tuple[Any, ...]:
    from app.apps.rpg.session.turn.suggestions import card

    return tuple(card(_s(ask.get("label")), _s(ask.get("command")), FAMILY, _s(ask.get("target")), play=ask.get("play"),
                      game=ask.get("game"), money=ask.get("money"), cheat=ask.get("cheat")) for ask in asks)


def table_cards(simulation: Mapping[str, Any]) -> list[Any]:
    """What can be done now that the hero may not think of: the stake they have just won, given back (section 2.7),
    and the contest at the fair they stand at (2.6)."""
    from app.apps.rpg.session.turn.suggestions import card

    offered = [card(_s(one["label"]), _s(one["command"]), FAMILY, play=one["play"], game=one["game"])
               for one in contests.cards(simulation)]
    if last := leisure.returnable(simulation):
        name = leisure.name_of(simulation, _s(last.get("who")))
        offered.insert(0, card("Give the stake back", f"I give {name} back the stake I won.", FAMILY, play="give_back"))
    return offered


def _somebody(simulation: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """Those here who would sit down to a game, for a line that names nobody."""
    from app.apps.rpg.rules import routines

    willing = [who for who in routines.present_now(simulation)[1] if not leisure.not_with(simulation, who)][:4]
    return tuple({"label": f"With {name}", "command": f"I ask {name} for a game.", "target": who, "play": "play"}
                 for who in willing if (name := leisure.name_of(simulation, who)))


def resolve(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    from app.apps.rpg.session.turn.dialogue import under_way
    from app.apps.rpg.session.turn.resolution import _not_here

    simulation = _d(_sections.simulation_state_of(session))
    act, slots = planned.reason, planned.slots
    if act == "give_back":
        done = leisure.give_back(simulation)
    elif act in CONTEST:
        done = CONTEST[act](simulation, slots.game)
    else:
        who = planned.target_id or under_way(session)
        if not who:
            some = _somebody(simulation)
            done = leisure.refused(WITH_WHOM if some else "There is nobody here to play with.",
                                   tuple({**ask, "game": slots.game, "money": slots.money, "cheat": slots.cheat or None} for ask in some))
        elif away := _not_here(session, simulation, who):
            return away
        else:
            done = leisure.play(simulation, who, game_words=slots.game, money=slots.money, cheat=slots.cheat,
                                turn_key=str(next_turn(session).turn_count))
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False, choices=cards(done.asks))
    changes, lines, minutes = list(done.changes), list(done.lines), done.minutes
    reacted = _crime_reaction(session, changes, arrest=done.arrest, attacker=done.attacker,
                              turn_key=str(next_turn(session).turn_count))
    if reacted is not None:  # a cheat somebody saw: the watch steps in, or the one cheated goes for the hero
        changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
    return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes,
                      needs="standard_turn", rolls=done.rolls)


__all__ = ["cards", "resolve", "table_cards"]

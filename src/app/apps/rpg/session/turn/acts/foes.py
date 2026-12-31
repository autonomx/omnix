"""Blows and words with those the hero fights: a round of it, letting go, and sparing whoever yielded."""
from __future__ import annotations

from dataclasses import replace

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules import wayside as W
from app.apps.rpg.rules.combat.fight import Action, Command
from app.apps.rpg.rules.combat.ways_out import busy_said, how_it_stands
from app.apps.rpg.rules.combat.yielded import spare as spared, spare_all
from app.apps.rpg.session.turn import animals
from app.apps.rpg.session.turn.acts import powers
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.acts.road import wayside
from app.apps.rpg.session.turn.fighting import asks_first, fought
from app.apps.rpg.session.turn.resolved import done_in, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card
from app.apps.rpg.session.turn.unplayed import nothing_for

NOTHING_TO_USE = "You carry nothing like that to use. The fight goes on: strike, break away, or use something you carry."
# What the reading calls the move, as the fight's rule knows it; any other reason is a blow.
MOVES: dict[str, Action] = {"flee": "flee", "defend": "defend", "end_turn": "end_turn", "sneak": "sneak", "persuade": "parley",
         "intimidate": "parley", "deceive": "parley", "pay": "pay", "go_quietly": "go_quietly", "bribe": "bribe",
         "handle": "handle", "ask_hearing": "ask_hearing"}


def fight(play: Play) -> Resolution:
    planned, session, simulation, slots = play.planned, play.session, play.simulation, play.slots
    if planned.reason == "nothing_to_use":
        return refuse(session, [NOTHING_TO_USE])
    if planned.reason == "sizing_up":
        return refuse(session, [how_it_stands(simulation)])
    if planned.reason == "busy":
        return refuse(session, [busy_said(_d(_sections.combat_state_of(simulation)), simulation)])
    if planned.reason == "attack" and W.struck(simulation, planned.target_id):  # joins others' fight on the road
        return wayside(play.instead(mechanic="wayside", reason="strike"))
    moved = slots.fight_move if planned.reason == "attack" else ""  # closing, charging, falling back (combat.md, 3)
    done = fought(session, Command(moved or MOVES.get(planned.reason, "attack"), planned.target_id,
                                   parley=planned.reason if planned.reason in {"intimidate", "deceive"} else "persuade",  # type: ignore[arg-type]
                                   weakness=slots.weakness, confirmed=planned.leaving,
                                   blows=(slots.quantity or 0) if planned.reason == "attack" else 0))
    if done is None:
        return nothing_for(session, "attack")  # not a creature the world knows
    turn, resolved = done
    if not turn.asks:
        return resolved
    # Foes would strike as the hero goes: asked first (edge-reactions-and-sustain.md, 3.5).
    if planned.reason == "handle":  # another beast is being won: this ends that (living-nature.md, 5.2)
        return replace(resolved, choices=(animals.instead(simulation, turn.asks),))
    go_on = card("Go anyway", play.text or "I go anyway.", "attack", planned.target_id, fight_move=moved,
                 weakness=slots.weakness)
    return replace(resolved, choices=asks_first(session, turn, go_on))


def let_go(play: Play) -> Resolution:
    return powers.let_go(play.session, play.planned.target_id)


def spare(play: Play) -> Resolution:
    """Those who yielded, let go in words (conduct-and-character.md, 3); with nobody named, all of them."""
    target_id = play.planned.target_id
    done = spared(play.simulation, target_id) if target_id else spare_all(play.simulation)
    if done is None:
        return refuse(play.session, ["No one here is yours to let go."])
    changes, lines, minutes = done
    return done_in(play.session, minutes, changes, lines, paced=True, needs="standard_turn",
                   action_result={"kind": "spare", "target_id": target_id, "detail": " ".join(lines)})


__all__ = ["fight", "let_go", "spare"]

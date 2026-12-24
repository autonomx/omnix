"""What becomes of a line no rule carries out (improvements-after-vesper-9.md, section 1): an attempt the game means to
tell, with its ten minutes; an act whose target or rule isn't here, with what is missing named and no time; or a line
that wasn't understood, asked about, and no time."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes

FREE_ACTION_MINUTES = 10
FREE_ACTION_TOLD = ("with what is here and what you carry, and a few minutes pass. Nothing that is neither here nor in "
                    "your pack comes to hand: no dish, drink or thing the scene does not hold. No wound is mended, "
                    "nothing changes hands and no one's mind is changed by it.")
FREE_ACTION_SAID = 200  # how much of the player's line the attempt is told by

# What an act of each family lacks when nothing in the scene is what it was aimed at: said alone, with no time taken.
_MISSING = {
    "move": "You know of no such place to go to from here.",
    "talk": "There is no one here by that name to speak to.",
    "buy": "Nothing like that is on offer here.", "sell": "You carry nothing like that to sell.",
    "attack": "There is no one like that here to fight.", "take": "There is nothing like that here to pick up.",
    "drop": "You carry nothing like that to put down.", "give": "You carry nothing like that to give.",
    "use_item": "You carry nothing like that to use.", "equip": "You carry nothing like that to put on or take in hand.",
    "unequip": "You are wearing and holding nothing like that.", "quest": "No one here has offered you that quest.",
    "practice": "You have no such skill to practise.", "party": "There is no one like that here to travel with.",
    "order": "No one like that travels with you.", "ability": "You know no ability like that.",
    "pay": "No one here is asking you for that.", "steal": "There is no one like that here to steal from.",
    "look": "There is nothing like that here to look at.", "check": "There is nothing like that here to try it on.",
    "treat": "No one like that is here to tend.",
    "flee": "No one is fighting you now: there is nothing to flee from.",  # read rightly, and no fight is on
    "defend": "No one is fighting you now: there is nothing to guard against.",
    "wayside": "There is no such matter in your way now.", "burn": "There is no building like that here.",
}
_NOTHING_SUCH = "There is nothing like that here to do it with."
NOT_READ = ("What you wrote couldn't be read just now, and nothing was done. Say it once more, in the same words or in "
            "others.")  # the model's answer came back broken: the fault is said to be no part of the story
NOT_UNDERSTOOD = "I couldn't tell what you mean to do. What do you do, and with whom or with what?"
NO_ANSWER = "I couldn't tell whom you are asking, or about what. Who here do you mean to ask?"


def free_action(session: Mapping[str, Any], said: str = "") -> Resolution:
    """What no rule of the game decides (a song, a gesture, a look at the sky): the attempt is told and takes its few
    minutes; the game keeps nothing of it (RQ-3.2). The narrator is told it as an attempt with what is here and what
    the hero carries: the 2026-12-06 playtest's "I sit and eat the broth you slid over", broth no one had, was told
    ("You do so") as a meal eaten, and "nothing comes of it that the world keeps" came back as "the world keeps no
    record of the moment". ``said``, the player's line, names what was tried: without it, a telling that said so (the
    hero bent over a companion's wound) was refused twice as unsupported, and the player read this line alone."""
    line = " ".join(said.replace('"', "'").split())
    line = line if len(line) <= FREE_ACTION_SAID else line[:FREE_ACTION_SAID].rsplit(" ", 1)[0] + "..."
    tried = f'You try it ("{line}"), {FREE_ACTION_TOLD}' if line else f"You try it, {FREE_ACTION_TOLD}"
    return Resolution(timed_changes(session, [next_turn(session)], FREE_ACTION_MINUTES),
                      [tried], minutes=FREE_ACTION_MINUTES, needs="standard_turn", paced=True)


def nothing_for(session: Mapping[str, Any], family: str, *, choices: tuple[Any, ...] = (), line: str = "") -> Resolution:
    """An act the game knows and can't do here: what is missing is named (``line``, when its rule says it better), and
    no time passes."""
    return Resolution([next_turn(session)], [line or _MISSING.get(family, _NOTHING_SUCH)], refused=True, told=False,
                      choices=choices)


def takes_no_orders(session: Mapping[str, Any], npc_id: str) -> Resolution:
    """An order given to someone who isn't of the party: they are told of, and saying it to them is one press away."""
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _d(_sections.simulation_state_of(session))
    name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name"))
    here = npc_id in (_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ())
    return nothing_for(session, "order", line=f"{name} doesn't travel with you, and takes no orders from you." if name else "",
                       choices=(card(f"Talk to {name}", f"Talk to {name}", "talk", npc_id),) if name and here else ())


def not_read(line: str, *, broken: bool = False, missing: str = "") -> PlannedAction:
    """A line none of whose readings is sure enough to do: its answer from the model was broken, or named something that
    isn't here (``missing``: the family of that reading; "ask": it asks, and nobody here is the one asked), or there was
    nothing to go by. Nothing is done and no time passes: having no reading is never proof that the hero tried something
    harmless."""
    if broken:
        return PlannedAction(mechanic="clarify", ticks=0, reason="not_read", question=NOT_READ)
    if missing in _MISSING:
        return PlannedAction(mechanic="clarify", ticks=0, reason=f"missing:{missing}", question=_MISSING[missing])
    asks = missing == "ask" or line.rstrip(" \"'\u201d").endswith("?")
    return PlannedAction(mechanic="clarify", ticks=0, reason="unclear", question=NO_ANSWER if asks else NOT_UNDERSTOOD)


__all__ = ["FREE_ACTION_MINUTES", "FREE_ACTION_TOLD", "free_action", "not_read", "nothing_for", "takes_no_orders"]

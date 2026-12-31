"""A try with a roll: the check kinds, a lock, and a hand in somebody's pocket."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CheckResolved, StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks, wayside
from app.apps.rpg.rules.brokers.dealings import vouching_asked
from app.apps.rpg.rules.combat.aftermath import beaten_here
from app.apps.rpg.rules.crime import locks, trespass
from app.apps.rpg.rules.crime.steal import steal as stolen
from app.apps.rpg.rules.dialogue import asks, disposition, threats
from app.apps.rpg.rules.economy.trade import sellers_here
from app.apps.rpg.rules.economy.wares import SELLERS_ONE_BY_ONE
from app.apps.rpg.rules.intrigue import gate, hiding
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.progress import asked_here, try_asked_of
from app.apps.rpg.session.turn.acts.known_of import facts_recalled
from app.apps.rpg.session.turn.acts.law import with_the_law
from app.apps.rpg.session.turn.acts.play import not_here, Play, present
from app.apps.rpg.session.turn.acts.talking import talk
from app.apps.rpg.session.turn.claiming import claimed
from app.apps.rpg.session.turn.hidden import stealth
from app.apps.rpg.session.turn.looking import look_closer
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import done_in, refuse, Resolution


def check(play: Play) -> Resolution:
    """A check read from the line, or what else code has for it: a text to read, a lock, a claim, an ask to vouch."""
    if play.planned.reason == "notice" and play.planned.target_id and spots.spot_here(play.simulation, play.planned.target_id):
        play = play.instead(ticks=1, reason="search")  # watching a spot is a search of it
    planned, simulation = play.planned, play.simulation
    if planned.target_id and (closer := look_closer(planned, play.session)) is not None:
        return closer
    if planned.reason == "pick_lock" and planned.target_id and locks.lock_of(simulation, planned.target_id):
        return _picked(play)  # a door or a strongbox: a break-in (crime-and-law.md, 6)
    if play.slots.claim:  # what the hero claims to be, where code has a use for it
        told = claimed(play.session, simulation, planned.target_id, play.slots, play.text)
        return told if told is not None else talk(play)  # without a use it is only talk (stealth-and-intrigue.md, 6)
    if (planned.reason in {"persuade", "intimidate", "deceive"} and planned.target_id
            and vouching_asked(simulation, planned.target_id, play.slots.topics)):
        # "Would you vouch for me?": who can is a rule, not a roll, so they are spoken with (guilds-and-fixers.md, 6).
        return talk(play.instead(mechanic="talk"))
    if planned.reason == "search" and planned.target_id and (
            # Its body: what it carried is the hero's already. Someone standing here is neither lost nor a box.
            said := beaten_here(simulation, planned.target_id) or _in_plain_sight(simulation, planned.target_id)):
        return refuse(play.session, [said])
    if (planned.reason == "recall_lore" and not planned.target_id and not play.slots.topics  # no quest's or court's try
            and not any("recall_lore" in kinds for _said, kinds in asked_here(simulation, unnamed=True).values())
            and (known := facts_recalled(simulation, play.text))):
        return refuse(play.session, known)  # in the journal already: no roll can forget it
    return rolled(play)


def rolled(play: Play) -> Resolution:
    """The check itself: at whom it is aimed and at which ask of theirs, its roll, and what it sets off."""
    planned, session, simulation, slots = play.planned, play.session, play.simulation, play.slots
    target = planned.target_id
    if planned.reason == "haggle" and not target:  # haggling, unnamed: with the one who sells here
        sellers = sellers_here(simulation)
        target = _s(sellers[0].get("provider_id")) if len(sellers) == 1 else ""
    remembered = planned.reason == "recall_lore"  # what the hero knows of someone: they need not be here, or listen
    away = not_here(session, simulation, target) if target and not remembered else None
    if away is not None:  # persuading, intimidating, deceiving someone away: they are told where they are
        return away
    # A conversation ended for the day: no further check on them outside a fight (real-people.md, 4).
    if target and not play.fighting and not remembered and disposition.conversation_ended(simulation, target):
        return refuse(session, ["They won't hear another word from you today."])
    # Aimed at what the person asks of the hero, when it is (real-people.md, 2): at that ask's difficulty.
    aimed = disposition.aim(simulation, planned.reason, target, step=slots.step, topics=slots.topics)
    if aimed.question:  # two subjects named: the hero is asked which, and nothing is resolved
        return refuse(session, [aimed.question])
    if gate.joins(simulation, aimed.subject) and (stranger := gate.only_knows(simulation, target)):
        return refuse(session, [stranger])  # stealth-and-intrigue.md, 7
    if planned.reason == "haggle" and target and (priceless := _asks_no_price(simulation, target)):
        return refuse(session, [priceless])
    # The quest the try is for, when the line says and that quest asks for it here: its step alone is done by it.
    asked = asked_here(simulation)
    quest = next((topic for topic in slots.topics
                  if planned.reason in asked.get(topic, ("", ()))[1]), "")
    if (planned.reason == "sneak" and not target and not quest and hiding.worth_hiding(simulation)
            and not any("sneak" in kinds for _said, kinds in asked_here(simulation, unnamed=True).values())):
        return stealth(session, PlannedAction(mechanic="stealth", target_id=hiding.HIDE))  # no quest's: it is to hide
    tried = checks.check(simulation, planned.reason, target, turn_key=play.turn_key, difficulty=aimed.difficulty,
                         ask_id=aimed.ask_id, subject=aimed.subject or quest, about=aimed.about, second_chance=True,
                         quick_work=True)
    changes, lines, minutes = list(tried.changes), list(tried.lines), tried.minutes
    if planned.reason == "sneak":  # hiding where the hero may not be sets the visit's band (crime-and-law.md, 6)
        changes += trespass.sneaked(simulation, tried.band)
    parted, told = wayside.talked_down(simulation, planned.reason, target, tried.band)  # others' fight, ended by words
    changes, lines = [*changes, *parted], [*lines, *told]
    answered = _threat_answered(session, simulation, target, tried.changes, turn_key=play.turn_key)
    if answered is not None:  # a threat that went wrong turns on the hero (real-people.md, 4, Q-137)
        changes, lines, minutes = [*changes, *answered[0]], [*lines, *answered[1]], minutes + answered[2]
    return done_in(session, minutes, changes, lines, needs="standard_turn",
                   action_result={"kind": "check", **tried.record}, paced=True, rolls=tried.rolls)


def steal(play: Play) -> Resolution:
    """A pocket or a stall (crime-and-law.md, 6 and 7): the watch steps in, or the victim goes for the hero, in this
    resolution."""
    tried = stolen(play.simulation, play.planned.target_id, turn_key=play.turn_key)
    if tried.refused:
        return refuse(play.session, tried.lines)
    changes, lines, minutes = with_the_law(play.session, tried, turn_key=play.turn_key)
    return done_in(play.session, minutes, changes, lines, needs="standard_turn", paced=True, rolls=tried.rolls)


def _picked(play: Play) -> Resolution:
    picked = locks.pick(play.simulation, play.planned.target_id, turn_key=play.turn_key)
    if picked.refused:
        return refuse(play.session, picked.lines)
    changes, lines, minutes = with_the_law(play.session, picked, turn_key=play.turn_key)
    return done_in(play.session, minutes, changes, lines, needs="standard_turn",
                   action_result={"kind": "check", **picked.record}, paced=True, rolls=picked.rolls)


def _in_plain_sight(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The answer to a search aimed at a person who is here, or "": "I look for Sefa" was ten minutes of poking about
    with Sefa beside the hero, and "I search Imre" went through their coat unasked with nobody minding."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    if not person or npc_id not in present(simulation):
        return ""
    return (f"{_s(person.get('name')) or 'They'} is right here. You can look at them, talk to them, or try to take "
            "something from them unseen.")


def _asks_no_price(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The answer to haggling with somebody who names no price, or "": they sell nothing, ask nothing for what they
    know, and no quest step is a haggle here. A roll was made, and won, over goods they never had."""
    if (any(_s(seller.get("provider_id")) == npc_id for seller in sellers_here(simulation))
            or any(asks.coin_asked(row) > 0 for row in asks.unresolved_asks_of(simulation, npc_id))
            or try_asked_of(simulation, "haggle", npc_id)):
        return ""
    others = [_s(seller.get("provider_name")) for seller in sellers_here(simulation) if _s(seller.get("provider_name"))]
    name = asks.person_name(simulation, npc_id) or "They"
    return (f"{name} has nothing for sale, so there is no price to talk down."
            + (f" Selling here: {', '.join(others[:SELLERS_ONE_BY_ONE])}." if others else ""))


def _threat_answered(session: Mapping[str, Any], simulation: Mapping[str, Any], target: str,
                     changes: Sequence[StateChange], *, turn_key: str
                     ) -> tuple[list[StateChange], list[str], int] | None:
    """How a person answers an intimidate that failed outright (``rules/dialogue/threats.py``), on the campaign as
    the check leaves it; None when the check sets nothing off."""
    resolved = next((change for change in changes if isinstance(change, CheckResolved)), None)
    if resolved is None or not threats.sets_off(simulation, target, kind=resolved.kind, band=resolved.band):
        return None
    after, _ = reduce(dict(session), list(changes))
    return threats.answer_threat(_d(_sections.simulation_state_of(after)), target, turn_key=turn_key)


__all__ = ["check", "rolled", "steal"]

"""Steps 3-4 for every mechanic on the pipeline: the planned action's resolution by its own rule.

``RESOLVERS`` names the one resolver of each mechanic (``acts/``). It answers with a ``Resolution``: its changes, the
facts the narrator is told, the in-game minutes it took, whether it was refused, and the survival profile its turn
presses on the hero's needs with. A rule with nothing to do here says so itself: what is missing is named and no time
passes, or it is an attempt the game means to tell (``unplayed.py``).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import band_of, people
from app.apps.rpg.rules.crime import cells
from app.apps.rpg.rules.crime.court import standing_for
from app.apps.rpg.rules.crime.dealings import choices
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.session.turn import animals, bed, building, crafts, hidden, leisure, telling
from app.apps.rpg.session.turn.acts import asking, body, dealing, exploring, foes, items, powers, road, talking, trying, watching
from app.apps.rpg.session.turn.acts.law import law_around
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.days_asked import days_pass
from app.apps.rpg.session.turn.hidden import out_first
from app.apps.rpg.session.turn.nature_stop import held_off
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card
from app.apps.rpg.session.turn.unplayed import free_action, nothing_for


def _law_cards(simulation: Mapping[str, Any]) -> tuple[Any, ...]:
    return tuple(card(name, f"I {name[0].lower()}{name[1:]}.", "law", law_id) for law_id, name in choices(simulation))


def resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution:
    """The planned action's resolution by its own rule, from the plan's ids and slots (EV-9: no rule reads the
    player's words; ``text`` is only the line a person answers). The law comes first (crime-and-law.md, 9 and 10):
    in the cells only their choices and the game's own are open, waiting and resting wait out the day; elsewhere a
    pending arrest or a wanted hero's stop opens before the action."""
    simulation = _d(_sections.simulation_state_of(session))
    if cells.held(simulation):
        if planned.mechanic in {"wait", "rest", "days_pass"}:  # before the court, waiting is waiting for what it finds
            choice = "finding" if standing_for(simulation) else "wait_day"
            planned = PlannedAction(mechanic="law", target_id=f"law:{choice}", ticks=0, reason=choice)
        elif not MECHANICS[planned.mechanic].in_the_cells:
            return refuse(session, [
                "You are before the court. Speak, or hear what it finds." if standing_for(simulation) else
                "You are in the cells. Wait out the day, serve the rest, or try to get out."],
                           choices=_law_cards(simulation))
        return _resolve_turn(planned, session, text)
    ill = bed.refusal(session, planned)
    if ill:  # too ill for it (disease-and-medicine.md, section 8)
        return refuse(session, [ill], choices=tuple(bed.cards(session) or ()))
    if MECHANICS[planned.mechanic].before_the_law:
        return _resolve_turn(planned, session, text)
    return held_off(planned, session, out_first(planned, session, lambda out: law_around(  # what can't be done unseen
        planned, out, lambda current: _resolve_turn(planned, current, text))))  # comes out of hiding first


def _minor_refusal(planned: PlannedAction, session: Mapping[str, Any]) -> Resolution | None:
    """An act no one may aim at a child or a youth (family.md, section 4, Q-387): an attack, a threat, a theft from
    them, taking them into the party, and romance. Refused with the reason, before any rule makes a change."""
    simulation = _d(_sections.simulation_state_of(session))
    target = _s(planned.target_id)
    aimed = MECHANICS[planned.mechanic].never_at_a_minor or (
        planned.mechanic == "check" and "intimidate" in _s(planned.reason))
    if not aimed or not target or target not in people(simulation):
        return None
    band = band_of(simulation, target)
    if band not in ("child", "youth"):
        return None
    name = _s(_d(people(simulation).get(target)).get("name")) or "They"
    young = "a child" if band == "child" else "too young"
    return refuse(session, [f"{name} is {young}. That is not something you will do."])


def _resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution:
    refusal = _minor_refusal(planned, session)
    return refusal if refusal is not None else RESOLVERS[planned.mechanic](Play(planned, session, text))


Resolver = Callable[[Play], Resolution]


def _of_the_plan(rule: Callable[[Mapping[str, Any], PlannedAction], Resolution]) -> Resolver:
    return lambda play: rule(play.session, play.planned)


def _by_its_own_route(play: Play) -> Resolution:
    """An act of the screens alone, played by its own route (``screen_acts.py``); a line that comes to one names nothing
    the turn can do."""
    return nothing_for(play.session, play.planned.mechanic)


# The one resolver of every mechanic in ``rules/mechanics.MECHANICS``: a mechanic without a row here fails its test.
RESOLVERS: Mapping[str, Resolver] = {
    "look": watching.look, "wait": watching.wait, "clarify": watching.clarify,
    "check": trying.check, "steal": trying.steal,
    "talk": talking.talk, "quest": talking.quest, "tell_story": _of_the_plan(telling.tell_story),
    "travel": road.travel, "wayside": road.wayside, "ride": dealing.ride,
    "explore": exploring.explore,
    "use_item": items.use, "drop": items.drop, "take": items.take, "equip": items.equip, "unequip": items.unequip,
    "give": items.give,
    "ability": lambda play: powers.use_ability(play.planned, play.session, play.simulation, play.text),
    "fight": foes.fight, "let_go": foes.let_go, "spare": foes.spare,
    "party": asking.party, "order": asking.order, "romance": asking.romance, "kin": asking.kin,
    "practice": asking.practice, "status": asking.status,
    "treat": body.treat, "provision": body.provision, "rest": body.rest, "days_pass": days_pass,
    "grow": body.grow, "growth_service": body.growth_service, "learn_power": body.learn_power,
    "trade": dealing.trade, "lend": dealing.lend, "work": dealing.work, "own": _of_the_plan(building.owning),
    "build": _of_the_plan(building.building), "burn": _of_the_plan(building.burning),
    "craft": _of_the_plan(crafts.resolve), "game": _of_the_plan(leisure.resolve),
    "animal": _of_the_plan(animals.tending), "stealth": _of_the_plan(hidden.stealth),
    "law": dealing.law, "broker": dealing.broker, "politics": dealing.politics, "word": dealing.word,
    "undertaking": dealing.undertaking, "settle": dealing.settle, "rite": dealing.rite,
    "act": lambda play: free_action(play.session, play.text),
    "hotbar": _by_its_own_route, "rewind": _by_its_own_route, "note_preference": _by_its_own_route,
    "set_aside": _by_its_own_route, "settings": _by_its_own_route, "story_arc": _by_its_own_route, "life_story": _by_its_own_route,
}


__all__ = ["RESOLVERS", "Resolution", "resolve_turn"]

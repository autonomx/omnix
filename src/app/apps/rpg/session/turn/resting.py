"""A rest taken as a turn (``rules/rest.py``): the sleep or the short rest with what cuts it short, or, when it can't
end at the hour named, the refusal and its presses. No time passes for a refusal."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import place_name
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.rules.rest_hours import RestOffer, clock_time
from app.apps.rpg.rules.waiting import said as said_length
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.session.turn.cut_short import camp_attacked, night_cut_short
from app.apps.rpg.session.turn.nature_stop import cut_to
from app.apps.rpg.session.turn.resolved import done_in, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import Suggestion, card


BEDS = 3  # the most beds offered as presses


def offered(offer: RestOffer) -> Suggestion:
    """An offer of the rule's as a press."""
    ends = clock_time(offer.ends)
    if offer.act == "wait":
        return card(f"Wait until {ends}", f"wait until {ends}", "wait", until_hour=offer.until_hour)
    if offer.act == "while":
        return card(f"Rest for {said_length(offer.minutes or 0)}, until {ends}", f"rest until {ends}", "rest",
                    rest="while", wait_minutes=offer.minutes)
    where = "Sleep rough" if offer.act == "camp" else "Sleep"
    return card(f"{where} now, until {ends}", f"{where.lower()} until {ends}", "rest", rest=offer.act,
                wait_minutes=offer.minutes, until_hour=offer.until_hour)


def _bed(offer_id: str, provider_id: str, label: str) -> Suggestion:
    """A bed let here as a press: a tired hero was told of a night's lodging and had to ask for it in another line."""
    called = in_sentence(label)
    return card(f"Take {called}", f"I take {called}", "buy", offer_id, second_target_id=provider_id)


def _home(simulation: Mapping[str, Any], place_id: str) -> Suggestion:
    """The way to the hero's own house, a few doors off, as a press."""
    name = place_name(simulation, place_id)
    return card(f"Go to {name}", f"go to {name}", "move", place_id)


def rested(session: Mapping[str, Any], slots: ReadingSlots) -> Resolution:
    """The rest the reading names, or why it can't be taken."""
    simulation = _d(_sections.simulation_state_of(session))
    taken = rest(simulation, slots.rest, slots.until_hour, slots.wait_minutes)
    if taken.refused:
        return refuse(session, taken.lines, choices=(*((_home(simulation, taken.home),) if taken.home else ()), *(_bed(*one) for one in taken.beds[:BEDS]),
                                                     *(offered(one) for one in taken.offers)))
    flooded = cut_to(session, taken.minutes)  # a flood or a fire comes here first (living-nature.md, 4.4)
    if flooded and taken.kind == "while":
        taken = rest(simulation, "while", None, flooded.minutes)
    slept = done_in(session, taken.minutes, taken.changes, taken.lines, needs="rest" if taken.kind == "while" else "sleep")
    if taken.kind == "while":
        return slept
    return camp_attacked(session, taken, flooded) or night_cut_short(session, slept, taken, flooded)


__all__ = ["offered", "rested"]

"""A rest taken as a turn (``rules/rest.py``): the sleep or the short rest with what cuts it short, or, when it can't
end at the hour named, the refusal and its presses. No time passes for a refusal."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.rules.rest_hours import RestOffer, clock_time
from app.apps.rpg.rules.waiting import said as said_length
from app.apps.rpg.session.turn.cut_short import _camp_attacked, _night_cut_short
from app.apps.rpg.session.turn.nature_stop import cut_to
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes
from app.apps.rpg.session.turn.suggestions import Suggestion, card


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


def rested(session: Mapping[str, Any], slots: ReadingSlots) -> Resolution:
    """The rest the reading names, or why it can't be taken."""
    simulation = _d(_sections.simulation_state_of(session))
    taken = rest(simulation, slots.rest, slots.until_hour, slots.wait_minutes)
    if taken.refused:
        return Resolution([next_turn(session)], taken.lines, refused=True, told=False,
                          choices=tuple(offered(one) for one in taken.offers))
    flooded = cut_to(session, taken.minutes)  # a flood or a fire comes here first (living-nature.md, 4.4)
    if flooded and taken.kind == "while":
        taken = rest(simulation, "while", None, flooded.minutes)
    slept = Resolution(timed_changes(session, taken.changes, taken.minutes), taken.lines, minutes=taken.minutes,
                       needs="rest" if taken.kind == "while" else "sleep")
    if taken.kind == "while":
        return slept
    return _camp_attacked(session, taken, flooded) or _night_cut_short(session, slept, taken, flooded)


__all__ = ["offered", "rested"]

"""A turn spent on a building (docs/rpg/design/building-and-places.md, sections 6.6 and 14): the plan resolved by the
rule that owns it (``rules/places/dealings.py``), its answers as cards, and what the scene offers of it."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion

from app.apps.rpg.rules.places import dealings
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes

MOST = 2  # of the scene's six


def building(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The turn of a ``build`` plan, or of ``work`` aimed at a building."""
    simulation, slots = _d(_sections.simulation_state_of(session)), planned.slots
    done = (dealings.labour(simulation, planned.target_id.removeprefix(dealings.WORK), slots.quantity,
                            unpaid=slots.unpaid, turn_key=str(next_turn(session).turn_count))
            if planned.mechanic == "work" else
            dealings.act(simulation, planned.target_id, money=slots.money, quantity=slots.quantity,
                         item_id=planned.second_target_id, unpaid=slots.unpaid))
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False, choices=cards_of(done.cards))
    return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                      needs="standard_turn", rolls=done.rolls)


def cards_of(rows: tuple[dealings.Card, ...]) -> tuple[Suggestion, ...]:
    from app.apps.rpg.session.turn.suggestions import card

    return tuple(card(row.label, row.command, "build", row.target, second_target_id=row.second, **dict(row.slots))
                 for row in rows)


def building_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The works at hand, the hero's own first: "Work on …" where hands are any use, "Give to …" where coin is."""
    from app.apps.rpg.session.turn.suggestions import card

    return [card(row.label, row.command, "build", row.target, group="more")
            for key, work in dealings.here(simulation).items() for row in dealings.offers(simulation, key, work)
            if row.target.startswith(dealings.WORK) or _s(work.get("payer")) == coin_book.HERO][:MOST]


__all__ = ["MOST", "building", "building_cards", "cards_of"]

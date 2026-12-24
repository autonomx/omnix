"""A turn spent on a building (docs/rpg/design/building-and-places.md, sections 6.6, 8 and 14): the plan resolved by the
rule that owns it (``rules/places/dealings.py`` for a hand in a work, ``orders.py`` for what is built or taken down for
the hero), its answers as cards, and what the scene offers of it."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion

from app.apps.rpg.rules.places import bought, dealings, orders, plots
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.plots import lots_to_buy, plots_here
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes

MOST = 2  # of the scene's six


def building(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The turn of a ``build`` plan, or of ``work`` aimed at a building."""
    simulation, slots = _d(_sections.simulation_state_of(session)), planned.slots
    done = (dealings.labour(simulation, planned.target_id.removeprefix(dealings.WORK), slots.quantity,
                            unpaid=slots.unpaid, turn_key=str(next_turn(session).turn_count))
            if planned.mechanic == "work" else
            orders.act(simulation, planned.target_id, money=slots.money, extra=slots.build_rooms,
                       lots=(lots_to_buy if planned.target_id.startswith(bought.FIND) else plots_here)(session),
                       named=(slots.place_name, slots.place_words), minute=clock(simulation))
            if orders.is_order(planned.target_id) else
            dealings.act(simulation, planned.target_id, money=slots.money, quantity=slots.quantity,
                         item_id=planned.second_target_id, unpaid=slots.unpaid))
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False, choices=cards_of(done.cards))
    return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                      needs="standard_turn", rolls=done.rolls, choices=cards_of(done.cards))


def burning(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The turn of a ``burn`` plan (section 4.2): the act, then what becomes at once of whoever is in a building that
    can't be used any more, the hero first, so that an arrest or a fight it brings on finds them outside."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.crime.arson import burn
    from app.apps.rpg.rules.places.aftermath import aftermath
    from app.apps.rpg.session.turn.resolution_acts import _crime_reaction

    turn_key = str(next_turn(session).turn_count)
    done = burn(_d(_sections.simulation_state_of(session)), planned.target_id, turn_key=turn_key)
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False)
    changes, lines, minutes = list(done.changes), list(done.lines), done.minutes
    after, _ = reduce(dict(session), changes)
    burnt = _d(_sections.simulation_state_of(after))
    out, said = aftermath(burnt, changes, clock(burnt))
    changes, lines = [*changes, *out], [*lines, *said]
    reacted = _crime_reaction(session, changes, arrest=done.arrest, attacker=done.attacker, turn_key=turn_key)
    if reacted is not None:
        changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
    return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn",
                      action_result={"kind": "check", **done.record}, paced=True, rolls=done.rolls)


def owning(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The turn of an ``own`` plan: a holding bought, sold or run (rules/economy/property.py). One that is bought may be
    a building with a place of its own, for which the town's free lots are handed in."""
    from app.apps.rpg.rules.economy import property as holdings
    from app.apps.rpg.session.turn.resolution_acts import DEALING_MINUTES

    simulation, slots = _d(_sections.simulation_state_of(session)), planned.slots
    done = holdings.act(simulation, slots.holding, target_id=planned.target_id or "", money=slots.money,
                        quantity=slots.quantity, everything=slots.everything,
                        lots=lots_to_buy(session) if slots.holding.startswith("buy_") else ())
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False, choices=cards_of(done.cards, "own"))
    minutes = max(done.minutes, DEALING_MINUTES)
    return Resolution(timed_changes(session, done.changes, minutes), done.lines, minutes=minutes, needs="standard_turn")


def cards_of(rows: tuple[dealings.Card, ...], family: str = "build") -> tuple[Suggestion, ...]:
    from app.apps.rpg.session.turn.suggestions import card

    return tuple(card(row.label, row.command, "build" if row.target.startswith(dealings.PREFIX) else family, row.target,
                      second_target_id=row.second, **dict(row.slots)) for row in rows)


def building_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The works at hand, the hero's own first: "Work on …" where hands are any use, "Give to …" where coin is; and
    where somebody answers for plots, to ask about them."""
    from app.apps.rpg.session.turn.suggestions import card

    offered = [card(row.label, row.command, "build", row.target, group="more")
               for key, work in dealings.here(simulation).items() for row in dealings.offers(simulation, key, work)
               if row.target.startswith(dealings.WORK) or _s(work.get("payer")) == coin_book.HERO]
    market, _ = orders.asker(simulation)
    if market and plots.left(simulation, market):
        offered.append(card("Ask about plots", "I ask whether there is a plot here I could build on.", "build",
                            f"{orders.ASK}{market}", group="more"))
    return offered[:MOST]


__all__ = ["MOST", "building", "building_cards", "cards_of", "owning"]

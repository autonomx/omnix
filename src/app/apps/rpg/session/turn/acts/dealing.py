"""Business with others: coin and goods, the law, work, property, politics, word, faith, and quests settled."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ride_acts
from app.apps.rpg.rules.belief import acts as belief
from app.apps.rpg.rules.brokers import dealings as brokers
from app.apps.rpg.rules.crime import dealings as crime
from app.apps.rpg.rules.crime.hush import HUSH_PREFIX, pay_hush
from app.apps.rpg.rules.crime.law import today
from app.apps.rpg.rules.economy import credit, livelihood
from app.apps.rpg.rules.economy.asked_coin import pay_ask
from app.apps.rpg.rules.politics import acts as politics_acts
from app.apps.rpg.rules.quest import matters
from app.apps.rpg.rules.undertakings import moves
from app.apps.rpg.rules import undertaking_figures as figures
from app.apps.rpg.rules.word import tales
from app.apps.rpg.session.turn.acts.law import with_the_law
from app.apps.rpg.session.turn.acts.play import not_here, Play
from app.apps.rpg.session.turn.building import building, DEALING_MINUTES
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import came_to, done_in, MINUTES_PER_TICK, next_turn, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card
from app.apps.rpg.session.turn.table import not_served
from app.apps.rpg.session.turn.trade import ABSENT, resolve_trade
from app.apps.rpg.session.turn.travel import resolve_travel, stock_up
from app.apps.rpg.session.turn.unplayed import nothing_for
from app.apps.rpg.session.turn.world_tick import clock_minute


def trade(play: Play) -> Resolution:
    planned, session, simulation, slots = play.planned, play.session, play.simulation, play.slots
    if planned.for_journey:
        return _stocked_up(play)
    if planned.reason == "pay":  # paying what a person asks (real-people.md, 2), or a witness for quiet (crime-and-law.md, 7)
        paid = (pay_hush if planned.target_id.startswith(HUSH_PREFIX) else pay_ask)(simulation, planned.target_id)
        return came_to(session, paid, paced=True)
    if refused := not_served(session, planned, slots, play.text):
        return refused
    dealt = resolve_trade(session, planned.target_id, planned.second_target_id, selling=planned.reason == "sell",
                          quantity=slots.quantity, bundles=slots.bundles, eaters=slots.topics, given=slots.swap,
                          given_quantity=slots.swap_quantity)
    if dealt is None:  # a world with no trade of its own
        return nothing_for(session, "sell" if planned.reason == "sell" else "buy", line="No one here buys or sells anything.")
    if dealt.kind == ABSENT:  # said by the game alone: told, a seller elsewhere was painted at the hero's side
        return Resolution(dealt.changes, dealt.lines, refused=True, told=False)
    return Resolution(dealt.changes, dealt.lines, minutes=dealt.minutes, refused=dealt.refused, paced=True)


def _stocked_up(play: Play) -> Resolution:
    """Stocking up for the road, then asked about it again (needs.md)."""
    session, goal_id = play.session, play.planned.for_journey
    bought, said, refused = stock_up(session, goal_id)
    if refused:
        return refuse(session, said)
    stocked, _ = reduce(dict(session), bought)
    again = resolve_travel(PlannedAction(mechanic="travel", target_id=goal_id), stocked)
    if again.refused and again.choices:
        said, choices = [*said, *again.lines], again.choices
    else:
        places = _d(_d(_sections.world_model_of(play.simulation)).get("locations"))
        goal = _s(_d(places.get(goal_id)).get("name")) or goal_id
        choices = (card(f"Go to {goal}", f"go to {goal}", "move", goal_id),)
    return done_in(session, MINUTES_PER_TICK, bought, said, told=False, choices=choices, paced=True)  # its minutes raise no need


def law(play: Play) -> Resolution:
    """Paying, turning oneself in, the cells' choices (crime-and-law.md, 9 and 10)."""
    dealt = crime.deal(play.simulation, play.planned.target_id, turn_key=play.turn_key)
    if dealt.refused:
        return refuse(play.session, dealt.lines)
    changes, lines, minutes = with_the_law(play.session, dealt, turn_key=play.turn_key)
    return done_in(play.session, minutes, changes, lines, rolls=dealt.rolls,
                   needs=None if play.planned.reason in {"wait_day", "serve", "appear"} else "standard_turn")


def broker(play: Play) -> Resolution:
    """A broker of paid work: its board, joining, taking, reporting (guilds-and-fixers.md, 8)."""
    planned = play.planned
    dealt = brokers.deal(play.session, planned.target_id)
    if dealt.refused:
        return refuse(play.session, dealt.lines)
    cards: tuple[Any, ...] = ()
    lines = list(dealt.lines)
    if planned.reason == "board":  # what can be taken there, as cards
        taking = f"broker:take:{planned.target_id.removeprefix('broker:board:')}|"
        cards = tuple(card(name, f"I {name[0].lower()}{name[1:]}.", "broker", request)
                      for request, name in brokers.choices(play.simulation) if request.startswith(taking))[:8]
        if not cards:  # a hero with no coin asked for work, and "Nothing is posted just now" was all they heard
            lines += livelihood.hands_wanted(play.simulation)
    return done_in(play.session, brokers.MINUTES.get(planned.reason, 10), dealt.changes, lines,
                   needs="standard_turn", choices=cards, paced=True)


def politics(play: Play) -> Resolution:
    """Petitions, favours, bribes, backing (politics.md, 18)."""
    return came_to(play.session, politics_acts.act(play.simulation, play.planned.target_id, turn_key=play.turn_key,
                                                   day=today(play.simulation)))


def word(play: Play) -> Resolution:
    """A claim, a boast, a denial, a tale, word carried, a crier (news-and-reputation.md, 9)."""
    return came_to(play.session, tales.act(play.simulation, play.planned.target_id, turn_key=play.turn_key))


def undertaking(play: Play) -> Resolution:
    """A hand in what someone is up to (undertakings.md, 9)."""
    made = moves.chosen(play.simulation, play.planned.target_id, turn_key=f"turn:{play.turn_key}", money=play.slots.money,
                        days=play.slots.quantity)
    if made.refused:
        return refuse(play.session, made.lines)
    return done_in(play.session, figures.MOVE_MINUTES.get(play.planned.reason, 10), made.changes, made.lines, rolls=made.rolls)


def settle(play: Play) -> Resolution:
    """A deep quest's question settled, let lie or followed (deep-quests.md, 2 and 4)."""
    planned = play.planned
    closed = matters.act(play.simulation, planned.target_id, turn_key=play.turn_key, confirmed=planned.confirmed)
    if closed.refused or not closed.changes:
        if not closed.asks:
            return refuse(play.session, closed.lines)
        sure = card(f"Yes: {closed.asks}", f"yes, {closed.asks}", "settle", planned.target_id)
        sure = sure.model_copy(update={"action": {**sure.action, "confirm_supplies": True}})
        return refuse(play.session, closed.lines, choices=(sure,))
    # An ending is told; a question let lie or taken up is the log's own line.
    return done_in(play.session, closed.minutes, closed.changes, closed.lines, told=planned.reason == "settle",
                   rolls=closed.rolls,
                   action_result={"kind": "settle", "move": planned.reason, "detail": " ".join(closed.lines)})


def rite(play: Play) -> Resolution:
    """An act of faith (belief-and-culture.md, 6)."""
    kept = belief.act(play.simulation, play.planned.target_id, money=play.slots.money)
    if kept.refused:
        return refuse(play.session, kept.lines)
    offered = tuple(card(label, command, "rite", target) for label, command, target in kept.cards)
    return done_in(play.session, kept.minutes, kept.changes, kept.lines, choices=offered)


def lend(play: Play) -> Resolution:
    """Credit, given or taken (rules/economy/credit.py)."""
    planned, session, slots = play.planned, play.session, play.slots
    if planned.target_id and (away := not_here(session, play.simulation, planned.target_id)):
        return away  # lending to someone elsewhere: where they are, not "Lend to whom?"
    done = credit.act(play.simulation, slots.finance, target_id=planned.target_id or "", money=slots.money,
                      days=slots.quantity)
    if done.refused:
        return refuse(session, done.lines)
    return done_in(session, max(done.minutes, DEALING_MINUTES), done.changes, done.lines, needs="standard_turn")


def work(play: Play) -> Resolution:
    """A hand in a building's work (building-and-places.md, 6.6), else a day's livelihood (world-economy.md)."""
    if play.planned.target_id:
        return building(play.session, play.planned)
    if play.planned.reason == "work_asked":
        return Resolution([next_turn(play.session)], livelihood.told(play.simulation), told=False)
    done = livelihood.work(play.simulation, play.slots.quantity, turn_key=play.turn_key,
                           workplace=play.slots.choice.partition("workplace:")[2])
    return came_to(play.session, done, needs="standard_turn")


def ride(play: Play) -> Resolution:
    """A ride parked, taken back, filled or kept hired longer (travel-modes.md, 12)."""
    planned = play.planned
    done = ride_acts.act(play.simulation, planned.ride_act, planned.ride_id, days=planned.days, now=clock_minute(play.session))
    return came_to(play.session, done, needs="standard_turn")


__all__ = ["broker", "law", "lend", "politics", "ride", "rite", "settle", "trade", "undertaking", "word", "work"]
